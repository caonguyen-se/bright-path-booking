"""The HTTP layer: checks the shape of a request and hands it to scheduling.py."""

from datetime import date
from typing import Annotated, Literal

from fastapi import FastAPI
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse
from pydantic import BaseModel, NaiveDatetime, StringConstraints, model_validator

import scheduling
from database import connect

app = FastAPI(title="Bright Path scheduling")

Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class NewStudent(BaseModel):
    name: Text
    family_phone: Text | None = None


class OneStudent(BaseModel):
    # Exactly one of these two.
    student_id: int | None = None
    new_student: NewStudent | None = None

    @model_validator(mode="after")
    def one_student(self):
        if (self.student_id is None) == (self.new_student is None):
            raise ValueError("Give either student_id or new_student.")
        return self


class NewBooking(OneStudent):
    tutor_id: str
    room_id: str
    starts_at: NaiveDatetime  # Da Nang time; a value with a zone is rejected
    minutes: Literal[60, 90]


class Cancellation(BaseModel):
    by: Literal["family", "tutor", "centre"]
    reason: Text


class Move(Cancellation):
    # Leave out whatever is not changing.
    tutor_id: str | None = None
    room_id: str | None = None
    starts_at: NaiveDatetime | None = None
    minutes: Literal[60, 90] | None = None
    # Or join a lesson that is already booked, which settles all four.
    lesson_id: int | None = None

    @model_validator(mode="after")
    def one_destination(self):
        if self.lesson_id is not None and (self.tutor_id or self.room_id or self.starts_at or self.minutes):
            raise ValueError("Give either lesson_id or a new tutor, room, time or length.")
        return self


@app.exception_handler(scheduling.Refused)
def refused(request, refusal):
    return JSONResponse(
        status_code=refusal.http_status,
        content=jsonable_encoder({"message": refusal.message, "clashes_with": refusal.clashes_with}))


@app.post("/bookings", status_code=201)
def book(new: NewBooking):
    """Starts a new lesson. Never joins one: a taken tutor or room is refused."""
    with connect() as conn:
        booking_id = scheduling.book(conn, **new.model_dump())
        return show(conn, "b.id = %s", booking_id)[0]


@app.post("/lessons/{lesson_id}/students", status_code=201)
def add_student(lesson_id: int, student: OneStudent):
    """Puts one more student in a lesson that is already booked."""
    with connect() as conn:
        booking_id = scheduling.add_to_lesson(conn, lesson_id, **student.model_dump())
        return show(conn, "b.id = %s", booking_id)[0]


@app.post("/bookings/{booking_id}/move", status_code=201)
def move(booking_id: int, change: Move):
    """Returns the new booking. The old one stays, marked moved."""
    with connect() as conn:
        new_id = scheduling.move(conn, booking_id, **change.model_dump())
        return show(conn, "b.id = %s", new_id)[0]


@app.post("/bookings/{booking_id}/cancel")
def cancel(booking_id: int, cancellation: Cancellation):
    with connect() as conn:
        scheduling.cancel(conn, booking_id, **cancellation.model_dump())
        return show(conn, "b.id = %s", booking_id)[0]


@app.get("/bookings")
def bookings_on(date: date):
    """One day in time order, including bookings that were cancelled or moved away."""
    with connect() as conn:
        return show(conn, "lower(b.during)::date = %s", date)


@app.get("/choices")
def choices():
    """What the booking form can offer, and which day counts as today."""
    with connect() as conn:
        tutors = conn.execute("SELECT id, name, subject FROM tutor ORDER BY id").fetchall()
        rooms = conn.execute("SELECT id FROM room ORDER BY id").fetchall()
        students = conn.execute("SELECT id, name, family_phone FROM student ORDER BY name, id").fetchall()
    return {"now": scheduling.NOW, "tutors": tutors,
            "rooms": [room["id"] for room in rooms], "students": students}


def show(conn, where, value):
    # `where` is always one of the fixed strings above, never user input.
    # changed_after_cutoff: made or closed after 16:00 the day before, which is
    # when the tutor counts as told. Worked out here, not stored.
    return conn.execute(
        f"""SELECT b.id, b.lesson_id, lower(b.during) AS starts_at, upper(b.during) AS ends_at,
                   b.student_id, s.name AS student, l.tutor_id, t.name AS tutor, l.room_id,
                   b.status, b.booked_at, b.closed_at, b.closed_by, b.close_reason,
                   b.moved_from, later.id AS moved_to,
                   coalesce(greatest(b.booked_at, b.closed_at)
                            >= lower(b.during)::date - 1 + time '16:00', false) AS changed_after_cutoff,
                   b.export_ref, b.imported_exception
            FROM booking b
            JOIN lesson l ON l.id = b.lesson_id
            JOIN tutor t ON t.id = l.tutor_id
            JOIN student s ON s.id = b.student_id
            LEFT JOIN booking later ON later.moved_from = b.id
            WHERE {where}
            ORDER BY lower(b.during), l.room_id, b.id""", [value]).fetchall()
