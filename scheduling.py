"""Book, move and cancel, and read the schedule back. Every function here runs
inside the caller's transaction, so a refusal part way through leaves the
schedule untouched."""

from datetime import datetime, time, timedelta

import psycopg
from psycopg.types.range import TimestampRange

# The tool's "now": a Friday inside the export's week. Never the real clock.
NOW = datetime(2026, 3, 6, 8, 0)

MAX_BOOKINGS_PER_TUTOR_PER_DAY = 6
# Tomorrow is final at this time today. From then on its tutors count as told.
CUTOFF = time(16, 0)
SEATS = (1, 2)  # in every lesson; seat_exists in schema.sql says the same


class Refused(Exception):
    def __init__(self, message, http_status=409, clashes_with=None):
        super().__init__(message)
        self.message = message
        self.http_status = http_status
        self.clashes_with = clashes_with


# What to say when Postgres itself refuses. Keys are constraint names in schema.sql.
DATABASE_REFUSALS = {
    "one_lesson_per_tutor": ("That tutor already has a lesson then.", 409),
    "one_lesson_per_room": ("That room is already taken then.", 409),
    "one_place_per_student": ("That student already has a lesson then.", 409),
    "closed_on_monday": ("The centre is closed on Mondays.", 422),
    "opening_hours": ("Lessons run between 09:00 and 21:30.", 422),
    "sixty_or_ninety_minutes": ("A lesson is 60 or 90 minutes.", 422),
    "known_tutor": ("No such tutor.", 404),
    "known_room": ("No such room.", 404),
    "known_student": ("No such student.", 404),
    "one_student_per_name": (
        "A student with that name already exists. Pick them from the list. If this is "
        "someone else, make the name different, for example by adding an initial.", 409),
}


def book(conn, student_id, tutor_id, room_id, starts_at, minutes, new_student=None):
    """Start a new lesson with one student in it. Give either the id of a known
    student, or new_student with the name of a new one."""
    lock_schedule(conn)
    refuse_if_started(starts_at)
    if new_student:
        student_id = add_student(conn, new_student)
    return read_booking(conn, place(conn, student_id, tutor_id, room_id, slot(starts_at, minutes), booked_at=NOW))


def add_to_lesson(conn, lesson_id, student_id=None, new_student=None):
    """Put one more student in a lesson that is already booked."""
    lock_schedule(conn)
    lesson = find_lesson(conn, lesson_id)
    if new_student:
        student_id = add_student(conn, new_student)
    return read_booking(conn, place(conn, student_id, *lesson, lesson_id=lesson_id, booked_at=NOW))


def cancel(conn, booking_id, by, reason):
    lock_schedule(conn)
    close(conn, booking_id, "cancelled", by, reason)
    return read_booking(conn, booking_id)


def move(conn, booking_id, by, reason, tutor_id=None, room_id=None,
         starts_at=None, minutes=None, lesson_id=None):
    """Close one student's booking and open a new one that points back to it.
    Returns the new one. Give
    lesson_id to join a lesson that is already booked. Otherwise the student gets a
    new lesson, and anything left as None stays as it was."""
    lock_schedule(conn)
    old = close(conn, booking_id, "moved", by, reason)
    if lesson_id == old["lesson_id"]:
        raise Refused("The student is already in that lesson.")
    if lesson_id:
        return read_booking(conn, place(conn, old["student_id"], *find_lesson(conn, lesson_id),
                                        lesson_id=lesson_id, booked_at=NOW, moved_from=booking_id))

    was = (old["tutor_id"], old["room_id"], old["during"])
    old_start, old_end = old["during"].lower, old["during"].upper
    starts_at = starts_at or old_start
    refuse_if_started(starts_at)
    during = slot(starts_at, minutes) if minutes else TimestampRange(starts_at, starts_at + (old_end - old_start))
    to = (tutor_id or was[0], room_id or was[1], during)
    if to == was:
        raise Refused("The booking is already there. Nothing to move.")
    return read_booking(conn, place(conn, old["student_id"], *to, booked_at=NOW, moved_from=booking_id))


# --- reading the schedule ------------------------------------------------

def read_day(conn, day):
    """One day in time order, including bookings that were cancelled or moved away."""
    return read(conn, "lower(b.during)::date = %(value)s", day)


def read_booking(conn, booking_id):
    return read(conn, "b.id = %(value)s", booking_id)[0]


def read_choices(conn):
    """What the booking form can offer, and which moment counts as now."""
    tutors = conn.execute("SELECT id, name, subject FROM tutor ORDER BY id").fetchall()
    rooms = conn.execute("SELECT id FROM room ORDER BY id").fetchall()
    students = conn.execute("SELECT id, name FROM student ORDER BY name").fetchall()
    return {"now": NOW, "tutors": tutors, "rooms": [room["id"] for room in rooms], "students": students}


def read(conn, where, value):
    """Bookings as the API returns them. `where` is one of the fixed strings above,
    never user input.

    changed_after_cutoff is the cut-off rule: true when the booking was made or
    closed after CUTOFF on the day before the lesson, which is when the tutor
    counts as told. It is worked out here from the recorded times, not stored."""
    return conn.execute(
        f"""SELECT b.id, b.lesson_id, lower(b.during) AS starts_at, upper(b.during) AS ends_at,
                   b.student_id, s.name AS student, l.tutor_id, t.name AS tutor, l.room_id,
                   b.status, b.booked_at, b.closed_at, b.closed_by, b.close_reason,
                   b.moved_from, later.id AS moved_to,
                   coalesce(greatest(b.booked_at, b.closed_at)
                            >= lower(b.during)::date - 1 + %(cutoff)s::time, false) AS changed_after_cutoff,
                   b.export_ref, b.imported_exception
            FROM booking b
            JOIN lesson l ON l.id = b.lesson_id
            JOIN tutor t ON t.id = l.tutor_id
            JOIN student s ON s.id = b.student_id
            LEFT JOIN booking later ON later.moved_from = b.id
            WHERE {where}
            ORDER BY lower(b.during), l.room_id, b.id""",
        {"cutoff": CUTOFF, "value": value}).fetchall()


# --- the rules -----------------------------------------------------------

def place(conn, student_id, tutor_id, room_id, during, lesson_id=None, **details):
    """Put a student in a new lesson, or in the one given by lesson_id, or raise
    Refused. Sharing a slot without lesson_id is always a double booking."""
    refuse_if_clash(conn, student_id, tutor_id, room_id, during, lesson_id)
    seat = free_seat(conn, lesson_id) if lesson_id else SEATS[0]
    refuse_if_tutor_full(conn, tutor_id, during)
    return insert(conn, student_id, tutor_id, room_id, during, lesson_id, seat, **details)


def find_lesson(conn, lesson_id):
    """The tutor, room and time of a lesson that can still take a student."""
    lesson = conn.execute("SELECT * FROM lesson WHERE id = %s", [lesson_id]).fetchone()
    if not lesson:
        raise Refused("No such lesson.", 404)
    if not lesson["active"]:
        raise Refused("Nobody is in that lesson any more. Book a new one.")
    refuse_if_started(lesson["during"].lower)
    # Its own row skips the rules, so a student added to it would skip them too.
    if lesson["imported_exception"]:
        raise Refused(f"That lesson already breaks a rule, so nobody can be added: {lesson['imported_exception']}")
    return lesson["tutor_id"], lesson["room_id"], lesson["during"]


def free_seat(conn, lesson_id):
    taken = conn.execute("SELECT seat FROM booking WHERE lesson_id = %s AND active", [lesson_id]).fetchall()
    free = set(SEATS) - {row["seat"] for row in taken}
    if not free:
        raise Refused(f"That lesson already has {len(SEATS)} students, which is the most it can hold.")
    return min(free)


def refuse_if_clash(conn, student_id, tutor_id, room_id, during, lesson_id):
    """The constraints in schema.sql would refuse most of these too. Checking here
    lets us name the lesson in the way, and covers imported exceptions, which
    the constraints skip."""
    clash = conn.execute(
        """SELECT b.id AS booking_id, b.lesson_id, b.student_id, s.name AS student,
                  l.tutor_id, t.name AS tutor, l.room_id,
                  lower(l.during) AS starts_at, upper(l.during) AS ends_at
           FROM booking b JOIN lesson l ON l.id = b.lesson_id
           JOIN student s ON s.id = b.student_id JOIN tutor t ON t.id = l.tutor_id
           WHERE b.active AND l.during && %(during)s
             AND (b.student_id = %(student)s
                  OR (l.id IS DISTINCT FROM %(lesson)s::integer
                      AND (l.tutor_id = %(tutor)s OR l.room_id = %(room)s)))
           ORDER BY b.student_id = %(student)s DESC, l.tutor_id = %(tutor)s DESC, b.id
           LIMIT 1""",
        {"during": during, "student": student_id, "tutor": tutor_id, "room": room_id,
         "lesson": lesson_id}).fetchone()
    if not clash:
        return
    student, tutor, room = clash["student"], clash["tutor"], room_name(clash["room_id"])
    if clash["student_id"] == student_id:
        what = f"{student} already has a lesson with {tutor} in {room}"
    elif clash["tutor_id"] == tutor_id:
        what = f"{tutor} is already teaching {student} in {room}"
    else:
        what = f"{room} is already taken by {student} with {tutor}"
    raise Refused(
        f"{what}, {day_name(clash['starts_at'])}, {clash['starts_at']:%H:%M} to {clash['ends_at']:%H:%M}.",
        clashes_with=clash)


def refuse_if_tutor_full(conn, tutor_id, during):
    day = during.lower.date()
    count = conn.execute(
        """SELECT count(*) AS n FROM booking b JOIN lesson l ON l.id = b.lesson_id
           WHERE b.active AND l.tutor_id = %s AND lower(l.during)::date = %s""",
        [tutor_id, day]).fetchone()["n"]
    if count >= MAX_BOOKINGS_PER_TUTOR_PER_DAY:
        tutor = conn.execute("SELECT name FROM tutor WHERE id = %s", [tutor_id]).fetchone()["name"]
        raise Refused(f"{tutor} already has {count} bookings on {day_name(day)}. "
                      f"The limit is {MAX_BOOKINGS_PER_TUTOR_PER_DAY}.")


def refuse_if_started(starts_at):
    if starts_at <= NOW:
        raise Refused("That lesson time has already passed.")


# --- writing to the database ----------------------------------------------

def lock_schedule(conn):
    """One change at a time; reading is not blocked. The limit of 6 and "is anyone
    left in this lesson?" both read several rows and then write, so two changes at
    once could each miss the other. One front desk will never notice the wait."""
    conn.execute("LOCK TABLE lesson IN SHARE ROW EXCLUSIVE MODE")


def add_student(conn, name):
    return write(conn, "INSERT INTO student (name) VALUES (%s) RETURNING id", [name]).fetchone()["id"]


def insert(conn, student_id, tutor_id, room_id, during, lesson_id=None, seat=SEATS[0], *,
           booked_at=None, moved_from=None):
    if not lesson_id:
        lesson_id = write(
            conn,
            "INSERT INTO lesson (tutor_id, room_id, during) VALUES (%s, %s, %s) RETURNING id",
            [tutor_id, room_id, during],
        ).fetchone()["id"]
    return write(
        conn,
        """INSERT INTO booking (lesson_id, during, student_id, seat, status, booked_at, moved_from)
           VALUES (%s, %s, %s, %s, 'booked', %s, %s) RETURNING id""",
        [lesson_id, during, student_id, seat, booked_at, moved_from],
    ).fetchone()["id"]


def close(conn, booking_id, status, by, reason):
    """Mark a booking cancelled or moved, and free the lesson if nobody is left in it."""
    old = conn.execute(
        """SELECT b.*, l.tutor_id, l.room_id FROM booking b JOIN lesson l ON l.id = b.lesson_id
           WHERE b.id = %s""", [booking_id]).fetchone()
    if not old:
        raise Refused("No such booking.", 404)
    if old["status"] != "booked":
        raise Refused(f"That booking is already marked {old['status']}.")
    refuse_if_started(old["during"].lower)
    conn.execute(
        "UPDATE booking SET status = %s, closed_at = %s, closed_by = %s, close_reason = %s WHERE id = %s",
        [status, NOW, by, reason, booking_id])
    conn.execute(
        """UPDATE lesson SET active = false WHERE id = %(id)s
           AND NOT EXISTS (SELECT 1 FROM booking WHERE lesson_id = %(id)s AND active)""",
        {"id": old["lesson_id"]})
    return old


def write(conn, sql, values):
    """Run an insert, turning a broken constraint into a Refused."""
    try:
        return conn.execute(sql, values)
    except psycopg.IntegrityError as error:
        refusal = DATABASE_REFUSALS.get(error.diag.constraint_name)
        if not refusal:
            raise
        raise Refused(*refusal) from error


# --- small helpers --------------------------------------------------------

def room_name(room_id):
    """R2 is "Room 2" to Mai, here and on the screen."""
    return room_id.replace("R", "Room ")


def day_name(day):
    return f"{day:%a} {day.day} {day:%B}"  # Fri 6 March


def slot(starts_at, minutes):
    return TimestampRange(starts_at, starts_at + timedelta(minutes=minutes))
