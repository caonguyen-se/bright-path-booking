"""Rebuild the database from the export. Wipes whatever was there.

Everything goes to Postgres as one message. The database is far away, and a
message per row spends about a minute just waiting for replies. Postgres runs one
message as one transaction, so a failure part way leaves the old data in place."""

import csv
import time
from datetime import datetime
from pathlib import Path

from psycopg import ClientCursor

import scheduling
from database import connect

HERE = Path(__file__).parent
ROOMS = ["R1", "R2", "R3", "R4", "R5", "R6"]

# Read by hand from the note column of the two cancelled rows.
CANCELLED_BY = {"L005": "family", "L017": "tutor"}

# Rows that really ran but that the booking rules refuse, and what the rules say.
# test_scheduling.py puts every row through the real rules to check this list.
EXCEPTIONS = {
    "L008": "Le Minh Chau already has a lesson with Le Thu in Room 3, Wed 4 March, 09:00 to 10:00.",
    "L027": "Ngoc Anh already has 6 bookings on Fri 6 March. The limit is 6.",
    "L032": "The centre is closed on Mondays.",
    "L034": "Ngoc Anh is already teaching Le Minh Chau in Room 1, Tue 10 March, 09:00 to 10:00.",
}


def seed():
    """Returns the rows marked as exceptions, as the database now holds them, and
    the seconds spent connecting and loading."""
    students, lessons, bookings = rows_to_load()
    # autocommit: otherwise BEGIN and COMMIT would each be a message of their own.
    # ClientCursor: puts the values into the SQL here, so it can all be sent at once.
    started = time.perf_counter()
    with connect(autocommit=True, cursor_factory=ClientCursor) as conn:
        connected = time.perf_counter()
        cursor = conn.cursor()
        cursor.execute("\n".join([
            (HERE / "schema.sql").read_text(),
            insert(cursor, "room", [{"id": room} for room in ROOMS]),
            insert(cursor, "tutor", [
                {"id": t["tutor_id"], "name": t["tutor_name"], "subject": t["subject"], "phone": t["phone"]}
                for t in read("tutors.csv")]),
            insert(cursor, "student", students),
            insert(cursor, "lesson", lessons),
            insert(cursor, "booking", bookings),
            # We chose the ids above, so tell Postgres where to carry on.
            f"ALTER TABLE student ALTER id RESTART WITH {len(students) + 1};",
            f"ALTER TABLE lesson  ALTER id RESTART WITH {len(lessons) + 1};",
            f"ALTER TABLE booking ALTER id RESTART WITH {len(bookings) + 1};",
            """SELECT export_ref, imported_exception,
                      (SELECT count(*) FROM booking) AS total
               FROM booking WHERE imported_exception IS NOT NULL ORDER BY id;""",
        ]))
        while cursor.nextset():  # one result per statement; the last is the SELECT
            pass
        exceptions = cursor.fetchall()
        return exceptions, connected - started, time.perf_counter() - connected


def rows_to_load():
    """The export as rows for the student, lesson and booking tables."""
    export = read("lessons_export.csv")
    # The export has no student id, so here the same name means the same student.
    student_ids = {name: id for id, name in enumerate(sorted({row["student"] for row in export}), start=1)}
    lessons, bookings, pairs = [], [], {}

    for row in export:
        ref = row["lesson_id"]
        cancelled = row["status"] == "cancelled"
        during = time_of(row)

        # The second student of an exam pair joins the first one's lesson.
        slot = (row["tutor_id"], row["room"], during)
        is_pair = row["note"].startswith("exam pair")
        lesson_id, seat = (pairs[slot], 2) if is_pair and slot in pairs else (len(lessons) + 1, 1)
        if seat == 1:
            lessons.append({"id": lesson_id, "tutor_id": row["tutor_id"], "room_id": row["room"], "during": during,
                            "active": not cancelled, "imported_exception": EXCEPTIONS.get(ref)})
        if is_pair:
            pairs[slot] = lesson_id

        bookings.append({
            "id": len(bookings) + 1, "lesson_id": lesson_id, "during": during,
            "student_id": student_ids[row["student"]], "seat": seat, "status": row["status"],
            # The export writes +07:00, which is the local time we store.
            "closed_at": datetime.fromisoformat(row["cancelled_at"]).replace(tzinfo=None) if cancelled else None,
            "closed_by": CANCELLED_BY[ref] if cancelled else None,
            "close_reason": row["note"] if cancelled else None,
            "export_ref": ref, "imported_exception": EXCEPTIONS.get(ref)})

    return [{"id": id, "name": name} for name, id in student_ids.items()], lessons, bookings


def time_of(row):
    return scheduling.slot(datetime.fromisoformat(f"{row['date']}T{row['start_time']}"), int(row["duration_min"]))


def insert(cursor, table, rows):
    """One INSERT for all the rows, as text. Table and column names come from this file."""
    one_row = "(" + ", ".join(["%s"] * len(rows[0])) + ")"
    return cursor.mogrify(
        f"INSERT INTO {table} ({', '.join(rows[0])}) OVERRIDING SYSTEM VALUE VALUES "
        + ", ".join([one_row] * len(rows)) + ";",
        [value for row in rows for value in row.values()])


def read(filename):
    with open(HERE / filename, encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


if __name__ == "__main__":
    exceptions, connecting, loading = seed()
    print(f"Connected in {connecting:.2f} seconds, loaded in {loading:.2f} seconds.")
    print(f"Loaded {exceptions[0]['total']} rows, {len(exceptions)} of them as imported exceptions:")
    for row in exceptions:
        print(f"  {row['export_ref']}  {row['imported_exception']}")
