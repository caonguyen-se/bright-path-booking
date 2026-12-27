"use client";

import { useEffect, useState } from "react";
import { ActionIcon, Button } from "@mantine/core";
import { type Booking, type Choices, Refused, getChoices, getDay } from "./api";
import { BookingForm, type Draft, type Slot, draftOf, newDraft } from "./BookingForm";
import { Changes } from "./Changes";
import { DayGrid } from "./DayGrid";
import { TutorLoad } from "./TutorLoad";

export default function SchedulePage() {
  const [choices, setChoices] = useState<Choices>();
  const [date, setDate] = useState("");
  // The day on screen. While another day loads, this one stays visible, dimmed.
  const [day, setDay] = useState<{ date: string; bookings: Booking[] }>();
  // What the booking form holds. It is always on screen, next to the tutors.
  const [draft, setDraft] = useState<Draft>();
  const [refusal, setRefusal] = useState<Refused>();
  const [done, setDone] = useState("");
  const [saving, setSaving] = useState(false);

  function start() {
    setRefusal(undefined);
    getChoices().then((found) => {
      const today = found.now.slice(0, 10);
      setChoices(found);
      setDate(today);
      setDraft(newDraft(today, found));
    }, setRefusal);
  }
  useEffect(start, []);

  useEffect(() => {
    if (!date) return;
    let current = true; // ignore a slow answer for a day we have left
    getDay(date).then((bookings) => current && setDay({ date, bookings }), setRefusal);
    return () => { current = false; };
  }, [date]);

  if (!choices || !draft) {
    return (
      <p className="loading" role="status">
        {refusal ? <>{refusal.message} <Button variant="default" onClick={start}>Try again</Button></> : "Opening the schedule…"}
      </p>
    );
  }

  function clearMessages() {
    setRefusal(undefined);
    setDone("");
  }

  // A change typed into the form. Changing its date also turns the calendar to that day.
  function change(part: Partial<Draft>) {
    setDraft({ ...draft!, ...part });
    if (part.date) setDate(part.date);
  }

  // A click in the calendar. A lesson opens for moving or cancelling. An empty
  // slot goes into the form as it is, so it also works as "move this lesson here".
  function select(next: Slot | Booking) {
    clearMessages();
    if ("id" in next) setDraft(draftOf(next, choices!));
    else if (draft!.join) setDraft({ ...newDraft(next.date, choices!), ...next }); // leave "add a student"
    else change(next);
  }

  function goTo(next: string) {
    clearMessages();
    setDate(next);
    // A new booking follows the day on screen. A lesson being moved keeps its own date.
    if (!draft!.booking) setDraft({ ...draft!, date: next });
  }

  async function submit(save: () => Promise<Booking>, success: string) {
    setSaving(true);
    try {
      const saved = await save();
      const savedOn = saved.starts_at.slice(0, 10);
      const found = await getChoices(); // there may be a new student
      setRefusal(undefined);
      setDone(success);
      setChoices(found);
      setDraft(newDraft(savedOn, found));
      setDate(savedOn);
      setDay({ date: savedOn, bookings: await getDay(savedOn) });
    } catch (error) {
      if (!(error instanceof Refused)) throw error;
      setDone("");
      setRefusal(error);
      if (error.clash) setDate(error.clash.starts_at.slice(0, 10)); // show the lesson in the way
    } finally {
      setSaving(false);
    }
  }

  const today = choices.now.slice(0, 10);
  const loaded = day?.date === date; // false while the day on screen is still the previous one
  const bookings = day?.bookings ?? [];
  const lessons = bookings.filter((b) => b.status === "booked" || b.status === "no_show");
  const changed = bookings.length - lessons.length;

  // The outline in the calendar: where the form points, once a start is chosen.
  // A lesson that has not been pointed anywhere new needs no outline.
  const from = draft.booking && draftOf(draft.booking, choices);
  const pointsElsewhere = !from || from.date !== draft.date || from.time !== draft.time
    || from.room_id !== draft.room_id || from.minutes !== draft.minutes;
  const target = draft.time && pointsElsewhere && !draft.join ? draft : undefined;

  return (
    <main>
      <header className="top">
        <div>
          <p className="eyebrow">Bright Path{date === today && ` · Today, ${choices.now.slice(11, 16)}`}</p>
          <h1>{longDate(date)}</h1>
        </div>
        <p className="quiet">
          {loaded ? count(lessons.length, "lesson") : "Loading…"}
          {loaded && changed > 0 && `, ${changed} cancelled or moved`}
        </p>

        <nav className="week" aria-label="Days of this week">
          {weekOf(date).map((d) => (
            <button key={d} onClick={() => goTo(d)} aria-current={d === date ? "date" : undefined}
              className={d === today ? "today" : ""} aria-label={longDate(d)}>
              <small>{weekday(d)}</small>{Number(d.slice(8))}
            </button>
          ))}
        </nav>
        <nav aria-label="Change day">
          <ActionIcon variant="default" size={36} aria-label="Previous day" onClick={() => goTo(addDays(date, -1))}>‹</ActionIcon>
          <Button variant="default" onClick={() => goTo(today)} disabled={date === today}>Today</Button>
          <ActionIcon variant="default" size={36} aria-label="Next day" onClick={() => goTo(addDays(date, 1))}>›</ActionIcon>
        </nav>
      </header>

      <div className={loaded ? "day" : "day waiting"}>
        <DayGrid
          date={date}
          now={choices.now}
          rooms={choices.rooms}
          tutors={choices.tutors}
          bookings={lessons}
          loaded={loaded}
          selectedId={(draft.booking ?? draft.join)?.id}
          target={target}
          minutes={draft.minutes}
          clashId={refusal?.clash?.booking_id}
          onSelect={select}
        />
      </div>

      <aside>
        <TutorLoad tutors={choices.tutors} lessons={lessons} />
        <section>
          {refusal && <p className="refused" role="alert"><strong>Not saved.</strong> {refusal.message}</p>}
          {done && <p className="done" role="status">{done}</p>}
          <BookingForm draft={draft} choices={choices} saving={saving} onChange={change} onSubmit={submit}
            onClear={() => { clearMessages(); setDraft(newDraft(date, choices)); }} />
        </section>
        <Changes bookings={bookings} />
        <p className="hint">
          Click an empty slot to book it, or a lesson to move or cancel it.
          “Late” marks a change made after 16:00 the day before, when the tutor had already been told.
        </p>
      </aside>
    </main>
  );
}

const count = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;

// Dates are handled as plain "2026-03-06" text and formatted in UTC, so the
// browser's own time zone can never shift a day.
function format(date: string, options: Intl.DateTimeFormatOptions) {
  return new Date(`${date}T00:00Z`).toLocaleDateString("en-GB", { ...options, timeZone: "UTC" });
}
const longDate = (date: string) => format(date, { weekday: "long", day: "numeric", month: "long" });
const weekday = (date: string) => format(date, { weekday: "short" });

function addDays(date: string, days: number) {
  const day = new Date(`${date}T00:00Z`);
  day.setUTCDate(day.getUTCDate() + days);
  return day.toISOString().slice(0, 10);
}

// Monday to Sunday of the week that holds `date`.
function weekOf(date: string) {
  const sinceMonday = (new Date(`${date}T00:00Z`).getUTCDay() + 6) % 7;
  return Array.from({ length: 7 }, (_, i) => addDays(date, i - sinceMonday));
}
