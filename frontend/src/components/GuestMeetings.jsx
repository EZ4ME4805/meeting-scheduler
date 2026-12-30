import { useEffect, useState } from "react";
import { formatInZone } from "../api.js";

const STORAGE_KEY = "open-time:my-meetings";

function readMeetings() {
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) || "[]");
    return Array.isArray(saved) ? saved : [];
  } catch {
    return [];
  }
}

export function GuestMeetings({ booking, host, timezone, guestEmail, emptyMessage }) {
  const [meetings, setMeetings] = useState(readMeetings);

  useEffect(() => {
    if (!booking || !host) return;
    const meeting = {
      slug: host.slug,
      hostName: host.name,
      startTime: booking.start_time_utc,
      endTime: booking.end_time_utc,
      timezone,
      guestEmail: guestEmail.trim().toLowerCase(),
    };
    const nextMeetings = [
      ...readMeetings().filter((saved) => !(saved.slug === meeting.slug && saved.startTime === meeting.startTime)),
      meeting,
    ];
    setMeetings(nextMeetings);
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(nextMeetings));
    } catch {
      // Keep this booking visible until the page closes if storage is unavailable.
    }
  }, [booking, host, timezone]);

  const upcoming = meetings
    .filter((meeting) => guestEmail === undefined || meeting.guestEmail === guestEmail.trim().toLowerCase())
    .filter((meeting) => new Date(meeting.startTime).getTime() > Date.now())
    .sort((a, b) => new Date(a.startTime) - new Date(b.startTime));

  return (
    <section className="panel guest-meetings" aria-labelledby="my-meetings-title">
      <p className="eyebrow">Saved in this browser</p>
      <h2 id="my-meetings-title">My meetings</h2>
      {upcoming.length === 0 ? (
        <p className="muted">{emptyMessage || "No upcoming meetings saved in this browser."}</p>
      ) : (
        <ul className="booking-list">
          {upcoming.map((meeting) => (
            <li key={`${meeting.slug}-${meeting.startTime}`}>
              <strong>{meeting.hostName}</strong>
              <span>{formatInZone(meeting.startTime, meeting.timezone, { dateStyle: "full", timeStyle: "short" })}</span>
              <span className="muted">{meeting.timezone}</span>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
