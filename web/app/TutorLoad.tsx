import type { CSSProperties } from "react";
import { type Booking, type Choices, tutorColour } from "./api";

// Only for drawing the bar. The server is what refuses a seventh booking.
const DAILY_LIMIT = 6;

// How full each tutor's day is. It also explains the colours in the grid.
export function TutorLoad({ tutors, lessons }: { tutors: Choices["tutors"]; lessons: Booking[] }) {
  return (
    <section>
      <h3>Tutors</h3>
      <ul className="load">
        {tutors.map((tutor) => {
          const count = lessons.filter((b) => b.tutor_id === tutor.id).length;
          const style = {
            "--tutor": tutorColour(tutors, tutor.id),
            "--full": `${Math.min(count / DAILY_LIMIT, 1) * 100}%`,
          } as CSSProperties;
          return (
            <li key={tutor.id} style={style} className={count > DAILY_LIMIT ? "over" : ""}>
              <span className="dot" />
              <span>{tutor.name} <small>{tutor.subject}</small></span>
              <span className="count">{count} of {DAILY_LIMIT}</span>
              <span className="bar" />
            </li>
          );
        })}
      </ul>
    </section>
  );
}
