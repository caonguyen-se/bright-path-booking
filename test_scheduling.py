"""Runs on the server in TEST_DATABASE_URL, in its own database, reseeded before every test.

Never falls back to DATABASE_URL, because that may be the live database.
"""

import os
from concurrent.futures import ThreadPoolExecutor

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.conninfo import make_conninfo

import database
import main
import scheduling
import seed

client = TestClient(main.app)


@pytest.fixture(scope="session", autouse=True)
def test_database():
    server = os.environ.get("TEST_DATABASE_URL")
    if not server:
        pytest.exit("TEST_DATABASE_URL is not set. See .env.example.", returncode=1)
    with psycopg.connect(server, autocommit=True) as conn:
        conn.execute("DROP DATABASE IF EXISTS bright_test")
        conn.execute("CREATE DATABASE bright_test")
    database.DATABASE_URL = make_conninfo(server, dbname="bright_test")


@pytest.fixture(autouse=True)
def fresh_export(test_database):
    seed.seed()


def student_id(name):
    return next(s["id"] for s in client.get("/choices").json()["students"] if s["name"] == name)


def book(student="Vu Ha My", tutor_id="T2", room_id="R4", starts_at="2026-03-07T15:00", minutes=60, **more):
    """`student` is a known student's name. Pass new_student instead to add one."""
    if "new_student" not in more and "student_id" not in more:
        more["student_id"] = student_id(student)
    return client.post("/bookings", json=dict(
        tutor_id=tutor_id, room_id=room_id, starts_at=starts_at, minutes=minutes, **more))


def add(lesson_id, student):
    return client.post(f"/lessons/{lesson_id}/students", json={"student_id": student_id(student)})


def move(booking_id, **change):
    return client.post(f"/bookings/{booking_id}/move", json={"by": "family", "reason": "asked", **change})


def cancel(booking_id, by="family"):
    return client.post(f"/bookings/{booking_id}/cancel", json={"by": by, "reason": "ill"})


def day(date):
    return client.get("/bookings", params={"date": date}).json()


def booking_id(export_ref, date):
    return next(b["id"] for b in day(date) if b["export_ref"] == export_ref)


# --- double bookings: L030 is Bui An Nhien with T1 in R1, Saturday 15:00 to 16:00 ---

@pytest.mark.parametrize("same, says", [
    ({"student": "Bui An Nhien"}, "Bui An Nhien already has a lesson with Ngoc Anh in Room 1, Sat 7 March, 15:00 to 16:00."),
    ({"tutor_id": "T1"}, "Ngoc Anh is already teaching Bui An Nhien in Room 1, Sat 7 March, 15:00 to 16:00."),
    ({"room_id": "R1"}, "Room 1 is already taken by Bui An Nhien with Ngoc Anh, Sat 7 March, 15:00 to 16:00."),
])
def test_double_booking_is_refused_and_names_the_lesson_in_the_way(same, says):
    response = book(**{"starts_at": "2026-03-07T14:30", **same})
    assert response.status_code == 409
    assert response.json()["message"] == says
    assert response.json()["clashes_with"]["booking_id"] == booking_id("L030", "2026-03-07")


def test_back_to_back_is_allowed():
    assert book(student="Bui An Nhien", tutor_id="T1", room_id="R1", starts_at="2026-03-07T16:00").status_code == 201


def test_two_requests_at_once_cannot_both_win():
    with ThreadPoolExecutor(8) as pool:
        codes = list(pool.map(lambda room: book(room_id=room).status_code, ["R2", "R3", "R4", "R5"] * 2))
    assert sorted(codes) == [201] + [409] * 7


def test_new_booking_is_checked_against_imported_exceptions():
    # L034 (T1 in R2, Tuesday 10 March) is an exception, so only the code guards R2 here.
    response = book(tutor_id="T3", room_id="R2", starts_at="2026-03-10T09:00")
    assert response.status_code == 409
    assert "Room 2 is already taken" in response.json()["message"]


# --- the database refuses on its own, with the code out of the way ---

LESSON = "INSERT INTO lesson (tutor_id, room_id, during) VALUES (%s, %s, %s)"


@pytest.mark.parametrize("tutor, room, during, constraint", [
    ("T1", "R5", "[2026-03-07 15:30, 2026-03-07 16:30)", "one_lesson_per_tutor"),
    ("T2", "R1", "[2026-03-07 15:30, 2026-03-07 16:30)", "one_lesson_per_room"),
    ("T2", "R5", "[2026-03-16 10:00, 2026-03-16 11:00)", "closed_on_monday"),
    ("T2", "R5", "[2026-03-07 21:00, 2026-03-07 22:00)", "opening_hours"),
    ("T2", "R5", "[2026-03-07 12:00, 2026-03-07 12:45)", "sixty_or_ninety_minutes"),
])
def test_database_refuses_a_bad_lesson(tutor, room, during, constraint):
    with pytest.raises(psycopg.IntegrityError) as error, database.connect() as conn:
        conn.execute(LESSON, [tutor, room, during])
    assert error.value.diag.constraint_name == constraint


@pytest.mark.parametrize("seat, student, constraint", [
    (1, "Bui An Nhien", "one_place_per_student"),
    (3, "Vu Ha My", "seat_exists"),
])
def test_database_refuses_a_bad_booking(seat, student, constraint):
    during = "[2026-03-07 15:30, 2026-03-07 16:30)"
    with pytest.raises(psycopg.IntegrityError) as error, database.connect() as conn:
        lesson = conn.execute(LESSON + " RETURNING id", ["T2", "R5", during]).fetchone()["id"]
        conn.execute(
            """INSERT INTO booking (lesson_id, during, student_id, seat, status)
               SELECT %s, %s, id, %s, 'booked' FROM student WHERE name = %s""",
            [lesson, during, seat, student])
    assert error.value.diag.constraint_name == constraint


# --- the other rules ---

def test_seventh_booking_in_a_day_is_refused():
    # T1 has 7 on Friday 6 March. Cancelling one leaves 6, which is still full.
    assert cancel(booking_id("L021", "2026-03-06")).status_code == 200
    response = book(tutor_id="T1", starts_at="2026-03-06T10:15")
    assert response.status_code == 409
    assert "The limit is 6" in response.json()["message"]
    assert cancel(booking_id("L022", "2026-03-06")).status_code == 200
    assert book(tutor_id="T1", starts_at="2026-03-06T10:15").status_code == 201


def test_two_requests_at_once_cannot_both_take_the_last_place():
    # T2 has one booking on Saturday. Four more leaves one place under the limit of 6.
    for hour in ("09:00", "13:00", "14:00", "15:00"):
        assert book(starts_at=f"2026-03-07T{hour}").status_code == 201
    with ThreadPoolExecutor(4) as pool:
        codes = list(pool.map(lambda hour: book(starts_at=f"2026-03-07T{hour}").status_code,
                              ["16:00", "17:00", "18:00", "19:00"]))
    assert sorted(codes) == [201, 409, 409, 409]


@pytest.mark.parametrize("change, status", [
    ({"starts_at": "2026-03-16T10:00"}, 422),         # a Monday
    ({"starts_at": "2026-03-07T08:30"}, 422),         # before opening
    ({"starts_at": "2026-03-07T15:00+07:00"}, 422),   # carries a zone
    ({"minutes": 45}, 422),
    ({"starts_at": "2026-03-05T18:00"}, 409),         # yesterday
    ({"tutor_id": "T9"}, 404),
    ({"room_id": "R9"}, 404),
    ({"student_id": 999}, 404),
    ({"student_id": 1, "new_student": {"name": "Ho Minh Tam"}}, 422),  # which one?
])
def test_bad_requests_are_refused(change, status):
    assert book(**change).status_code == status


def test_same_name_needs_a_phone_to_tell_students_apart():
    assert book(new_student={"name": "Vu Ha My"}).status_code == 409
    assert book(new_student={"name": "Vu Ha My", "family_phone": "0901112233"}).status_code == 201
    # A different person, so the first Vu Ha My is free to have a lesson at the same time.
    assert book(tutor_id="T3", room_id="R5").status_code == 201


# --- two students in one lesson ---

def test_a_lesson_takes_a_second_student_but_not_a_third():
    lesson = book().json()["lesson_id"]
    assert add(lesson, "Do Van Kien").json()["lesson_id"] == lesson
    response = add(lesson, "Le Minh Chau")
    assert response.status_code == 409
    assert "already has 2 students" in response.json()["message"]


def test_booking_the_same_slot_never_joins_the_lesson():
    lesson = book().json()["lesson_id"]
    response = book(student="Do Van Kien")
    assert response.status_code == 409
    assert response.json()["clashes_with"]["lesson_id"] == lesson


def test_a_new_student_can_be_added_to_a_lesson():
    lesson = book().json()["lesson_id"]
    response = client.post(f"/lessons/{lesson}/students", json={"new_student": {"name": "Ho Minh Tam"}})
    assert (response.status_code, response.json()["student"]) == (201, "Ho Minh Tam")


def test_added_student_must_be_free():
    # Bui An Nhien has L030 at 15:00.
    assert add(book().json()["lesson_id"], "Bui An Nhien").status_code == 409


def test_added_student_counts_towards_the_tutors_limit():
    # T1 has 7 on Friday. L026 is at 19:00.
    l026 = next(b for b in day("2026-03-06") if b["export_ref"] == "L026")
    response = add(l026["lesson_id"], "Do Van Kien")
    assert response.status_code == 409
    assert "The limit is 6" in response.json()["message"]


def test_nobody_joins_a_lesson_that_is_over_empty_missing_or_an_exception():
    past = next(b for b in day("2026-03-04") if b["export_ref"] == "L011")["lesson_id"]
    monday = next(b for b in day("2026-03-09") if b["export_ref"] == "L032")["lesson_id"]
    empty = book().json()
    cancel(empty["id"])
    assert [add(lesson, "Le Minh Chau").status_code for lesson in (past, monday, empty["lesson_id"], 999)] \
        == [409, 409, 409, 404]


def test_two_requests_at_once_cannot_both_take_the_second_seat():
    lesson = book().json()["lesson_id"]
    names = ["Do Van Kien", "Le Minh Chau", "Tran Bao Long", "Nguyen Thi Ha"]
    with ThreadPoolExecutor(4) as pool:
        codes = list(pool.map(lambda name: add(lesson, name).status_code, names))
    assert sorted(codes) == [201, 409, 409, 409]


def test_shared_lesson_keeps_its_room_until_both_students_cancel():
    first = book().json()
    second = add(first["lesson_id"], "Do Van Kien").json()
    cancel(first["id"])
    assert book(student="Le Minh Chau").status_code == 409
    third = add(first["lesson_id"], "Le Minh Chau")  # takes the seat that was freed
    assert third.status_code == 201
    cancel(second["id"])
    cancel(third.json()["id"])
    assert book(student="Le Minh Chau").status_code == 201


def test_two_students_can_be_moved_one_after_the_other():
    first = book().json()
    second = add(first["lesson_id"], "Do Van Kien").json()
    moved = move(first["id"], room_id="R5", tutor_id="T3").json()
    joined = move(second["id"], lesson_id=moved["lesson_id"])
    assert joined.status_code == 201
    assert (joined.json()["lesson_id"], joined.json()["moved_from"]) == (moved["lesson_id"], second["id"])
    assert book(student="Le Minh Chau").status_code == 201  # the old slot is free


def test_move_into_a_lesson_is_refused_if_already_there_or_ambiguous():
    booking = book().json()
    assert move(booking["id"], lesson_id=booking["lesson_id"]).status_code == 409
    assert move(booking["id"], lesson_id=booking["lesson_id"], room_id="R5").status_code == 422


# --- cancelling and moving ---

def test_cancelling_frees_the_slot_and_keeps_the_record():
    l030 = booking_id("L030", "2026-03-07")
    cancelled = cancel(l030, by="tutor").json()
    assert (cancelled["status"], cancelled["closed_by"], cancelled["close_reason"]) == ("cancelled", "tutor", "ill")
    assert book(tutor_id="T1", room_id="R1").status_code == 201
    assert l030 in [b["id"] for b in day("2026-03-07")]
    assert cancel(l030).status_code == 409  # already cancelled


def test_no_show_keeps_its_slot():
    # L015 was a no-show: T2 in R2, Thursday 5 March, 13:00.
    with pytest.raises(psycopg.errors.ExclusionViolation), database.connect() as conn:
        conn.execute(LESSON, ["T3", "R2", "[2026-03-05 13:00, 2026-03-05 14:00)"])


def test_move_links_old_and_new():
    l030 = booking_id("L030", "2026-03-07")
    new = move(l030, starts_at="2026-03-07T15:30").json()  # overlaps its own old slot
    assert (new["moved_from"], new["tutor_id"], new["room_id"]) == (l030, "T1", "R1")
    old = next(b for b in day("2026-03-07") if b["id"] == l030)
    assert (old["status"], old["moved_to"]) == ("moved", new["id"])


def test_refused_move_leaves_the_booking_where_it_was():
    l030 = booking_id("L030", "2026-03-07")
    assert move(l030, tutor_id="T3", room_id="R3", starts_at="2026-03-07T09:30").status_code == 409
    old = next(b for b in day("2026-03-07") if b["id"] == l030)
    assert (old["status"], old["moved_to"]) == ("booked", None)


def test_move_to_the_same_place_is_refused():
    assert move(booking_id("L030", "2026-03-07"), room_id="R1").status_code == 409


def test_past_lessons_cannot_be_changed():
    assert cancel(booking_id("L001", "2026-03-03")).status_code == 409


def test_change_after_cutoff_is_marked():
    # It is 08:00 on Friday. Friday was final at 16:00 yesterday, Saturday is not final yet.
    assert cancel(booking_id("L027", "2026-03-06")).json()["changed_after_cutoff"] is True
    assert cancel(booking_id("L030", "2026-03-07")).json()["changed_after_cutoff"] is False
    assert book(starts_at="2026-03-06T12:00").json()["changed_after_cutoff"] is True


# --- the export ---

def test_choices_offer_the_tutors_rooms_and_students():
    choices = client.get("/choices").json()
    assert choices["now"] == "2026-03-06T08:00:00"
    assert [tutor["id"] for tutor in choices["tutors"]] == ["T1", "T2", "T3"]
    assert (len(choices["rooms"]), len(choices["students"])) == (6, 6)
    assert set(choices["students"][0]) == {"id", "name", "family_phone"}


def test_all_34_rows_load_and_the_rule_breakers_are_marked():
    with database.connect() as conn:
        rows = conn.execute("SELECT export_ref, imported_exception FROM booking").fetchall()
    assert len(rows) == 34
    assert {r["export_ref"]: r["imported_exception"] for r in rows if r["imported_exception"]} == seed.EXCEPTIONS


def test_the_real_rules_refuse_exactly_the_rows_marked_as_exceptions():
    """seed.py only lists the exceptions. Take the rows out from last to first, and
    ask the real rules about each one with only the rows before it in place."""
    said = {}
    with database.connect() as conn:
        for row in reversed(seed.read("lessons_export.csv")):
            old = conn.execute("DELETE FROM booking WHERE export_ref = %s RETURNING *", [row["lesson_id"]]).fetchone()
            shared = conn.execute("SELECT 1 FROM booking WHERE lesson_id = %s", [old["lesson_id"]]).fetchone()
            if not shared:
                conn.execute("DELETE FROM lesson WHERE id = %s", [old["lesson_id"]])
            if row["status"] == "cancelled":
                continue  # it held no slot, so the rules have nothing to say
            try:
                with conn.transaction(force_rollback=True):
                    scheduling.place(conn, old["student_id"], row["tutor_id"], row["room"], seed.time_of(row),
                                     lesson_id=old["lesson_id"] if shared else None)
            except scheduling.Refused as refusal:
                said[row["lesson_id"]] = refusal.message
    assert said == seed.EXCEPTIONS


def test_ids_carry_on_after_the_export():
    booked = book(new_student={"name": "Ho Minh Tam"}).json()
    assert (booked["id"], booked["lesson_id"], booked["student_id"]) == (35, 34, 7)


def test_a_failed_load_leaves_the_old_data(monkeypatch):
    monkeypatch.setitem(seed.EXCEPTIONS, "L032", None)  # the database refuses a Monday
    with pytest.raises(psycopg.errors.CheckViolation):
        seed.seed()
    assert len(day("2026-03-06")) == 10
