"""The HTTP layer: checks the shape of a request, hands it to scheduling.py, and
turns a refusal into a status code. It holds no rules and no SQL."""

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


class OneStudent(BaseModel):
    # Exactly one of these two.
    student_id: int | None = None
    new_student: Text | None = None  # the name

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
        return scheduling.book(conn, **new.model_dump())


@app.post("/lessons/{lesson_id}/students", status_code=201)
def add_student(lesson_id: int, student: OneStudent):
    """Puts one more student in a lesson that is already booked."""
    with connect() as conn:
        return scheduling.add_to_lesson(conn, lesson_id, **student.model_dump())


@app.post("/bookings/{booking_id}/move", status_code=201)
def move(booking_id: int, change: Move):
    """Returns the new booking. The old one stays, marked moved."""
    with connect() as conn:
        return scheduling.move(conn, booking_id, **change.model_dump())


@app.post("/bookings/{booking_id}/cancel")
def cancel(booking_id: int, cancellation: Cancellation):
    with connect() as conn:
        return scheduling.cancel(conn, booking_id, **cancellation.model_dump())


@app.get("/bookings")
def bookings_on(date: date):
    """One day in time order, including bookings that were cancelled or moved away."""
    with connect() as conn:
        return scheduling.read_day(conn, date)


@app.get("/choices")
def choices():
    """What the booking form can offer, and which day counts as today."""
    with connect() as conn:
        return scheduling.read_choices(conn)
