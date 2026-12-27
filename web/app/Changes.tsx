import { type Booking, timeOf } from "./api";

// What was cancelled or moved away today. Nothing is ever deleted.
export function Changes({ bookings }: { bookings: Booking[] }) {
  const closed = bookings.filter((b) => b.status === "cancelled" || b.status === "moved");
  return (
    <section>
      <h3>Cancelled or moved</h3>
      {closed.length === 0 && <p className="quiet">Nothing has changed on this day.</p>}
      <ul className="changes">
        {closed.map((b) => (
          <li key={b.id}>
            <time>{timeOf(b.starts_at)}</time>
            <p>
              <strong>{b.student}</strong>
              {b.changed_after_cutoff && <em className="tag late">Late</em>}
              <br />
              {b.tutor}, {b.room_id.replace("R", "Room ")}
              <br />
              {b.status === "moved" ? "Moved" : "Cancelled"} by {b.closed_by}: {b.close_reason}
            </p>
          </li>
        ))}
      </ul>
    </section>
  );
}
