import type { FormEvent } from "react";
import { Button, Checkbox, CloseButton, Input, SegmentedControl, Select, TextInput } from "@mantine/core";
import { DatePickerInput } from "@mantine/dates";
import { type Booking, type Choices, addStudent, book, cancel, isMonday, move, timeOf } from "./api";

export type Slot = { date: string; time: string; room_id: string };

// Everything the form holds. The page keeps it, so the calendar can show where
// the form is pointing. Dropdowns hold text, so student_id is text until it is sent.
export type Draft = Slot & {
  booking?: Booking; // set when moving or cancelling; empty for a new booking
  join?: Booking; // set when adding a student to this booking's lesson
  student_id: string;
  is_new_student: boolean;
  name: string;
  family_phone: string;
  tutor_id: string;
  minutes: number;
  by: string;
  reason: string;
};

// A blank form for a new booking. The start stays empty until a slot or a time is picked.
export function newDraft(date: string, choices: Choices): Draft {
  return {
    student_id: "", is_new_student: false, name: "", family_phone: "",
    tutor_id: choices.tutors[0].id, room_id: choices.rooms[0], date, time: "", minutes: 60,
    by: "family", reason: "",
  };
}

// The form filled in from an existing booking, ready to move or cancel it.
export function draftOf(booking: Booking, choices: Choices): Draft {
  return {
    ...newDraft(booking.starts_at.slice(0, 10), choices),
    booking,
    tutor_id: booking.tutor_id,
    room_id: booking.room_id,
    time: timeOf(booking.starts_at),
    minutes: (Date.parse(booking.ends_at) - Date.parse(booking.starts_at)) / 60000,
  };
}

type Props = {
  draft: Draft;
  choices: Choices;
  saving: boolean;
  onChange: (change: Partial<Draft>) => void;
  onSubmit: (change: () => Promise<Booking>, success: string) => void;
  onClear: () => void;
};

// Books a new lesson, adds a student to a lesson, or moves or cancels a booking. It does not check
// the rules itself: the server does, and its refusal is shown above the form.
export function BookingForm({ draft, choices, saving, onChange, onSubmit, onClear }: Props) {
  const { booking, join } = draft;

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const button = (event.nativeEvent as SubmitEvent).submitter as HTMLButtonElement;
    const slot = {
      tutor_id: draft.tutor_id,
      room_id: draft.room_id,
      starts_at: `${draft.date}T${draft.time}`,
      minutes: draft.minutes,
    };
    const why = { by: draft.by, reason: draft.reason };

    // Who the lesson is for: a student already on the list, or a new one.
    const student = draft.is_new_student
      ? { new_student: { name: draft.name, family_phone: draft.family_phone || null } }
      : { student_id: Number(draft.student_id) };
    const name = draft.is_new_student
      ? draft.name
      : choices.students.find((s) => s.id === Number(draft.student_id))?.name;

    if (booking && button.value === "cancel") {
      onSubmit(() => cancel(booking.id, why), `Cancelled ${booking.student}.`);
    } else if (booking) {
      onSubmit(() => move(booking.id, { ...slot, ...why }), `Moved ${booking.student}.`);
    } else if (join) {
      onSubmit(() => addStudent(join.lesson_id, student), `Added ${name} to the lesson.`);
    } else {
      onSubmit(() => book({ ...slot, ...student }), `Booked ${name}.`);
    }
  }

  const hasStudent = draft.is_new_student ? draft.name.trim() !== "" : draft.student_id !== "";
  // A lesson cannot be booked on, or moved to, a Monday. Cancelling one is still allowed.
  const closed = !join && isMonday(draft.date);
  const filled = booking ? draft.time !== "" : join ? hasStudent : hasStudent && draft.time !== "";
  const ready = filled && !closed;

  return (
    <form onSubmit={submit}>
      <header>
        <div>
          <p className="eyebrow">{booking ? "Move or cancel" : join ? "Add a student" : "New booking"}</p>
          <h2>{booking ? booking.student : join ? `${timeOf(join.starts_at)} with ${join.tutor}` : "Book a lesson"}</h2>
        </div>
        {(booking || join) && <CloseButton aria-label="Back to a new booking" onClick={onClear} />}
      </header>
      {booking?.imported_exception && <p className="note">Breaks a rule: {booking.imported_exception}</p>}

      {!booking && <>
        {draft.is_new_student ? <>
          <TextInput label="Student's name" value={draft.name} required autoComplete="off"
            onChange={(e) => onChange({ name: e.target.value })} />
          <TextInput label="Family phone" description="Needed if the name is already taken" type="tel"
            value={draft.family_phone} autoComplete="off" onChange={(e) => onChange({ family_phone: e.target.value })} />
        </> : (
          <Select label="Student" placeholder="Choose a student" searchable nothingFoundMessage="No student with that name"
            data={choices.students.map((s) => ({
              value: String(s.id),
              label: s.family_phone ? `${s.name} (${s.family_phone})` : s.name,
            }))}
            value={draft.student_id || null} onChange={(id) => onChange({ student_id: id ?? "" })} />
        )}
        <Checkbox label="This is a new student" checked={draft.is_new_student}
          onChange={(e) => onChange({ is_new_student: e.target.checked })} />
      </>}

      {!join && <>
        <Select label="Tutor" allowDeselect={false}
          data={choices.tutors.map((t) => ({ value: t.id, label: `${t.name} (${t.subject})` }))}
          value={draft.tutor_id} onChange={(id) => id && onChange({ tutor_id: id })} />
        <div className="row">
          <Select label="Room" allowDeselect={false}
            data={choices.rooms.map((room) => ({ value: room, label: room.replace("R", "Room ") }))}
            value={draft.room_id} onChange={(room) => room && onChange({ room_id: room })} />
          <Select label="Start" placeholder="Pick a slot" allowDeselect={false}
            data={STARTS.includes(draft.time) || !draft.time ? STARTS : [draft.time, ...STARTS].sort()}
            value={draft.time || null} onChange={(time) => time && onChange({ time })} />
        </div>
        <div className="row">
          <DatePickerInput label="Date" valueFormat="ddd D MMM" firstDayOfWeek={1} excludeDate={isMonday}
            value={draft.date} onChange={(date) => date && onChange({ date })} />
          <Input.Wrapper label="Length">
            <SegmentedControl fullWidth data={[{ value: "60", label: "60 min" }, { value: "90", label: "90 min" }]}
              value={String(draft.minutes)} onChange={(minutes) => onChange({ minutes: Number(minutes) })} />
          </Input.Wrapper>
        </div>
      </>}

      {booking && <>
        <Input.Wrapper label="Who asked for the change?">
          <SegmentedControl fullWidth value={draft.by} onChange={(by) => onChange({ by })}
            data={[{ value: "family", label: "Family" }, { value: "tutor", label: "Tutor" }, { value: "centre", label: "Centre" }]} />
        </Input.Wrapper>
        <TextInput label="Reason" placeholder="For example: student is ill" value={draft.reason} required
          autoComplete="off" onChange={(e) => onChange({ reason: e.target.value })} />
      </>}

      {closed && <p className="note">The centre is closed on Mondays. Pick another day.</p>}
      <div className="actions">
        <Button type="submit" value="save" loading={saving} disabled={!ready} fullWidth>
          {booking ? "Move lesson" : join ? "Add student" : "Book lesson"}
        </Button>
        {booking && (
          <Button type="submit" value="cancel" variant="default" c="red.8" disabled={saving} fullWidth>Cancel lesson</Button>
        )}
      </div>
      {booking && (
        // The server decides whether the lesson has room for one more.
        <Button variant="subtle" onClick={() => onChange({ ...newDraft(draft.date, choices), booking: undefined, join: booking })}>
          Add a student to this lesson
        </Button>
      )}
    </form>
  );
}

// Every half hour a lesson can start: 09:00 to 20:30. Only what the dropdown offers; the server decides.
const STARTS = Array.from({ length: 24 }, (_, i) =>
  `${String(9 + Math.floor(i / 2)).padStart(2, "0")}:${i % 2 ? "30" : "00"}`);
