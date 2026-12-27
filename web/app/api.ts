// Every call to the FastAPI server. No booking rules live in the web app.

export type Booking = {
  id: number;
  lesson_id: number; // bookings with the same lesson_id are one class
  starts_at: string; // "2026-03-06T09:00:00", Da Nang time
  ends_at: string;
  student_id: number;
  student: string; // the name
  tutor_id: string;
  tutor: string;
  room_id: string;
  status: "booked" | "no_show" | "cancelled" | "moved";
  closed_by: string | null;
  close_reason: string | null;
  moved_from: number | null;
  moved_to: number | null;
  changed_after_cutoff: boolean;
  imported_exception: string | null;
};

export type Choices = {
  now: string;
  tutors: { id: string; name: string; subject: string }[];
  rooms: string[];
  students: { id: number; name: string; family_phone: string | null }[];
};

// The server said no. `clash` is the lesson in the way, when there is one.
export class Refused extends Error {
  constructor(message: string, readonly clash: { booking_id: number; starts_at: string } | null) {
    super(message);
  }
}

async function call<T>(path: string, body?: object): Promise<T> {
  const response = await fetch(`/api${path}`, body && {
    method: "POST",
    headers: { "content-type": "application/json" },
    body: JSON.stringify(body),
  }).catch(() => null); // no connection at all
  if (!response) throw new Refused("Cannot reach the booking server. Check the connection and try again.", null);
  const data = await response.json().catch(() => null);
  if (response.ok) return data;
  const fallback = response.status === 422 ? "Please check the form." : "The booking server is not answering.";
  throw new Refused(data?.message ?? fallback, data?.clashes_with ?? null);
}

export const getChoices = () => call<Choices>("/choices");
export const getDay = (date: string) => call<Booking[]>(`/bookings?date=${date}`);
export const book = (details: object) => call<Booking>("/bookings", details);
// Puts one more student in a lesson that is already booked.
export const addStudent = (lesson_id: number, student: object) =>
  call<Booking>(`/lessons/${lesson_id}/students`, student);
export const move = (id: number, change: object) => call<Booking>(`/bookings/${id}/move`, change);
export const cancel = (id: number, why: object) => call<Booking>(`/bookings/${id}/cancel`, why);

// Each tutor keeps one colour everywhere on the screen. The colours are in globals.css.
export function tutorColour(tutors: Choices["tutors"], tutor_id: string) {
  return `var(--tutor-${tutors.findIndex((t) => t.id === tutor_id) % 6})`;
}

// The centre is closed on Mondays. The server is what refuses a Monday booking; the
// screen uses this only so that Mai cannot fill in a form that can never be saved.
export const isMonday = (date: string) => new Date(`${date}T00:00Z`).getUTCDay() === 1;

// "09:00" from "2026-03-06T09:00:00".
export const timeOf = (at: string) => at.slice(11, 16);
