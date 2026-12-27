import { type CSSProperties, type MouseEvent, useState } from "react";
import { type Booking, type Choices, isMonday, timeOf, tutorColour } from "./api";
import type { Slot } from "./BookingForm";

const OPENS = 9 * 60;
const CLOSES = 21 * 60 + 30;
const HOURS = Array.from({ length: 13 }, (_, i) => 9 + i);

type Props = {
  date: string;
  now: string;
  rooms: string[];
  tutors: Choices["tutors"];
  bookings: Booking[];
  loaded: boolean; // false while this day's lessons are still on their way
  selectedId?: number;
  // Where the booking form is pointing, drawn as a solid outline.
  target?: Slot;
  // The lesson length in the form. Both outlines are drawn this long.
  minutes: number;
  clashId?: number;
  onSelect: (next: Slot | Booking) => void;
};

// One column per room. Heights are percentages, so a whole day always fits the window.
export function DayGrid({ date, now, rooms, tutors, bookings, loaded, selectedId, target, minutes, clashId, onSelect }: Props) {
  // On a Monday the empty slots cannot be clicked. Lessons already there still can, to move or cancel them.
  const closed = isMonday(date);
  // The empty slot under the mouse, shown as a faint "+ 14:30".
  const [hover, setHover] = useState<Slot>();

  // Which slot the mouse is over, or nothing when it is over a lesson.
  function slotAt(event: MouseEvent<HTMLDivElement>, room_id: string): Slot | undefined {
    if (closed || event.target !== event.currentTarget) return undefined;
    const column = event.currentTarget.getBoundingClientRect();
    const at = OPENS + ((event.clientY - column.top) / column.height) * (CLOSES - OPENS);
    return { date, room_id, time: clock(Math.min(Math.floor(at / 30) * 30, CLOSES - minutes)) };
  }

  // Two outlines: solid for the slot chosen in the form, dashed for the slot under the mouse.
  const picked = !closed && target?.date === date ? target : undefined;
  const outlines = [{ slot: picked, look: "ghost picked" }, { slot: sameSlot(hover, picked) ? undefined : hover, look: "ghost" }];
  const nowMinutes = minutesOf(now);
  const showNow = now.slice(0, 10) === date && nowMinutes >= OPENS && nowMinutes <= CLOSES;

  return (
    <section className={closed ? "grid closed" : "grid"} aria-label="Schedule by room">
      <div className="hours">
        {HOURS.map((hour) => <span key={hour} style={{ top: percent(hour * 60) }}>{clock(hour * 60)}</span>)}
      </div>
      {rooms.map((room) => (
        <div className="room" key={room}>
          <h2>{room.replace("R", "Room ")}</h2>
          <div className="slots"
            onMouseMove={(event) => setHover(slotAt(event, room))}
            onMouseLeave={() => setHover(undefined)}
            onClick={(event) => { const slot = slotAt(event, room); if (slot) onSelect(slot); }}>
            {HOURS.map((hour) => <i key={hour} style={{ top: percent(hour * 60) }} />)}
            {showNow && <i className="now" style={{ top: percent(nowMinutes) }} />}
            {outlines.map(({ slot, look }) => slot?.room_id === room && (
              <span key={look} className={look} style={{ top: percent(minutesOf(slot.time)), height: height(minutes) }}>
                + {slot.time}
              </span>
            ))}
            {lessonsIn(bookings, room).map((students) => (
              <Lesson key={students[0].id} students={students} tutors={tutors}
                selectedId={selectedId} clashId={clashId} onSelect={onSelect} />
            ))}
          </div>
        </div>
      ))}
      {loaded && (closed || bookings.length === 0) && <p className="empty">{emptyDay(date)}</p>}
    </section>
  );
}

// `students` holds every booking of one lesson: one student, or a class of several.
function Lesson({ students, tutors, selectedId, clashId, onSelect }:
  { students: Booking[] } & Pick<Props, "tutors" | "selectedId" | "clashId" | "onSelect">) {
  const [first] = students;
  const from = minutesOf(first.starts_at);
  const style = {
    top: percent(from),
    height: height(minutesOf(first.ends_at) - from),
    "--tutor": tutorColour(tutors, first.tutor_id),
  } as CSSProperties;
  const state = students.some((b) => b.id === clashId) ? "clash"
    : students.some((b) => b.id === selectedId) ? "selected" : "";
  const size = students.length > 1 ? "shared" : ""; // two names need tighter lines to fit an hour

  const rule = students.find((b) => b.imported_exception)?.imported_exception;

  return (
    <div className={`lesson ${state} ${size}`} style={style} onClick={() => onSelect(first)}
      title={`${timeOf(first.starts_at)}–${timeOf(first.ends_at)}, ${first.tutor}`}>
      {students.map((b) => (
        <button key={b.id} onClick={(event) => { event.stopPropagation(); onSelect(b); }}>{b.student}</button>
      ))}
      <small>
        <span>{timeOf(first.starts_at)} {first.tutor}</span>
        {students.some((b) => b.status === "no_show") && <em className="tag">No-show</em>}
        {students.some((b) => b.changed_after_cutoff) && <em className="tag late">Late</em>}
        {rule && <em className="tag rule" title={rule}>Rule</em>}
      </small>
    </div>
  );
}

function lessonsIn(bookings: Booking[], room: string) {
  const lessons = new Map<number, Booking[]>();
  for (const b of bookings.filter((b) => b.room_id === room)) {
    lessons.set(b.lesson_id, [...(lessons.get(b.lesson_id) ?? []), b]);
  }
  return [...lessons.values()];
}

const sameSlot = (a?: Slot, b?: Slot) => a?.room_id === b?.room_id && a?.time === b?.time;

// Only what to say on an empty day. The server is what refuses a Monday booking.
function emptyDay(date: string) {
  return isMonday(date) ? "The centre is closed on Mondays." : "No lessons on this day. Click a slot to book one.";
}

// Takes "09:30" or a full "2026-03-06T09:30:00".
function minutesOf(at: string) {
  const [hours, minutes] = at.slice(at.length === 5 ? 0 : 11).split(":").map(Number);
  return hours * 60 + minutes;
}
const percent = (minutes: number) => `${((minutes - OPENS) / (CLOSES - OPENS)) * 100}%`;
const height = (minutes: number) => `${(minutes / (CLOSES - OPENS)) * 100}%`;
const clock = (minutes: number) =>
  `${String(Math.floor(minutes / 60)).padStart(2, "0")}:${String(minutes % 60).padStart(2, "0")}`;
