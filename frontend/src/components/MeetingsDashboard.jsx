import { formatInZone } from "../api.js";

function groupUpcomingMeetings(bookings, zone) {
  const now = Date.now();
  // Sort by UTC instants first, then use the host zone only for date grouping.
  const upcoming = bookings
    .filter((booking) => new Date(booking.start_time_utc).getTime() > now)
    .sort((a, b) => new Date(a.start_time_utc) - new Date(b.start_time_utc));
  const groups = new Map();

  for (const booking of upcoming) {
    const parts = new Intl.DateTimeFormat("en-CA", {
      timeZone: zone,
      year: "numeric",
      month: "2-digit",
      day: "2-digit",
    }).formatToParts(new Date(booking.start_time_utc));
    const date = Object.fromEntries(parts.map(({ type, value }) => [type, value]));
    const key = `${date.year}-${date.month}-${date.day}`;
    groups.set(key, [...(groups.get(key) || []), booking]);
  }

  return { upcoming, groups };
}

export function MeetingsDashboard({ host, bookings, error, loading }) {
  const { upcoming, groups } = groupUpcomingMeetings(bookings, host.timezone);

  return (
    <section className="panel meeting-dashboard">
      <div className="meeting-header">
        <div><p className="eyebrow">Private</p><h2>Upcoming meetings</h2></div>
        <strong className="meeting-count">{upcoming.length} upcoming</strong>
      </div>
      <p className="muted">All times shown in {host.timezone}.</p>
      {error && <p className="message error" role="alert">{error}</p>}
      {loading ? (
        <p className="meeting-empty">Loading meetings…</p>
      ) : !error && upcoming.length === 0 ? (
        <p className="meeting-empty">No upcoming meetings scheduled.</p>
      ) : !error && [...groups.entries()].map(([key, dayMeetings]) => (
        <section className="meeting-day" key={key}>
          <h3>{formatInZone(dayMeetings[0].start_time_utc, host.timezone, { dateStyle: "full" })}</h3>
          <ul className="booking-list">
            {dayMeetings.map((meeting) => {
              const duration = Math.round(
                (new Date(meeting.end_time_utc) - new Date(meeting.start_time_utc)) / 60000,
              );
              return (
                <li className="meeting-card" key={meeting.start_time_utc}>
                  <strong>{meeting.guest_name}</strong>
                  <a href={`mailto:${meeting.guest_email}`}>{meeting.guest_email}</a>
                  <p>
                    Start {formatInZone(meeting.start_time_utc, host.timezone, { timeStyle: "short" })}
                    {" · "}End {formatInZone(meeting.end_time_utc, host.timezone, { timeStyle: "short" })}
                    {` (${host.timezone})`}
                  </p>
                  <span className="muted">{duration} minutes</span>
                </li>
              );
            })}
          </ul>
        </section>
      ))}
    </section>
  );
}
