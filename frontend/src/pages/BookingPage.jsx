import { useEffect, useMemo, useState } from "react";
import { api, browserTimezone, formatInZone } from "../api.js";
import { GuestMeetings } from "../components/GuestMeetings.jsx";

const fallbackZones = ["UTC", "America/New_York", "America/Los_Angeles", "Europe/London", "Asia/Kolkata", "Asia/Tokyo"];

function dateKey(value, zone) {
  const parts = new Intl.DateTimeFormat("en-CA", {
    timeZone: zone, year: "numeric", month: "2-digit", day: "2-digit",
  }).formatToParts(new Date(value));
  return Object.fromEntries(parts.map(({ type, value: part }) => [type, part]));
}

function groupByGuestDate(slots, zone) {
  const groups = new Map();
  for (const slot of slots) {
    const parts = dateKey(slot.start_time_utc, zone);
    const key = `${parts.year}-${parts.month}-${parts.day}`;
    groups.set(key, [...(groups.get(key) || []), slot]);
  }
  return groups;
}

function BookingConfirmation({ host, booking, timezone, guestEmail }) {
  return (
    <section className="panel confirmation" aria-live="polite">
      <p className="eyebrow">Booking confirmed</p>
      <h1>You're booked with {host.name}</h1>
      <p>{formatInZone(booking.start_time_utc, timezone, { dateStyle: "full", timeStyle: "short" })}</p>
      <p className="muted">Shown in {timezone}. Your booking has been recorded.</p>
      <a className="button secondary" href={`/book/${host.slug}`}>Back to available times</a>
      <GuestMeetings booking={booking} guestEmail={guestEmail} host={host} timezone={timezone} />
    </section>
  );
}

export function BookingPage({ slug }) {
  const [timezone, setTimezone] = useState(browserTimezone);
  const [host, setHost] = useState(null);
  const [slots, setSlots] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [selected, setSelected] = useState(null);
  const [guestName, setGuestName] = useState("");
  const [guestEmail, setGuestEmail] = useState("");
  const [confirmed, setConfirmed] = useState(null);

  async function loadSlots(zone = timezone) {
    setLoading(true);
    setError("");
    try {
      const [hostData, slotData] = await Promise.all([
        api(`/api/hosts/${slug}/`),
        api(`/api/hosts/${slug}/slots/?timezone=${encodeURIComponent(zone)}`),
      ]);
      setHost(hostData);
      setSlots(slotData.slots);
    } catch (requestError) {
      setError(requestError.message);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { loadSlots(timezone); }, [slug, timezone]);
  const grouped = useMemo(() => groupByGuestDate(slots, timezone), [slots, timezone]);

  async function book(event) {
    event.preventDefault();
    setError("");
    try {
      const booking = await api(`/api/hosts/${slug}/bookings/?timezone=${encodeURIComponent(timezone)}`, {
        method: "POST",
        body: JSON.stringify({ start_time_utc: selected.start_time_utc, guest_name: guestName, guest_email: guestEmail }),
      });
      setConfirmed(booking);
    } catch (requestError) {
      if (requestError.status === 409) {
        setSelected(null);
        await loadSlots();
        setError("This slot was just taken, please pick another");
      } else {
        setError(requestError.message);
      }
    }
  }

  if (confirmed && host) {
    return <main className="shell"><BookingConfirmation host={host} booking={confirmed} guestEmail={guestEmail} timezone={timezone} /></main>;
  }

  const zones = [...new Set([timezone, "UTC", ...(Intl.supportedValuesOf?.("timeZone") || fallbackZones)])].sort();
  return (
    <main className="shell">
      <header className="topbar"><a className="brand" href="/">Open time</a></header>
      <section className="page-heading">
        <p className="eyebrow">Schedule a conversation</p>
        <h1>{host ? `Book time with ${host.name}` : "Find a time"}</h1>
        {host && <p className="muted">{host.duration_minutes} minutes</p>}
      </section>
      <section className="panel">
        <label className="field timezone-field">
          <span>Your time zone</span>
          <select value={timezone} onChange={(event) => { setSelected(null); setTimezone(event.target.value); }}>
            {zones.map((zone) => <option key={zone} value={zone}>{zone.replaceAll("_", " ")}</option>)}
          </select>
        </label>
        {loading && <p className="muted">Loading available times…</p>}
        {error && <p className="message error" role="alert">{error}</p>}
        {!loading && !error && grouped.size === 0 && <p className="muted">No available times in the next 14 days.</p>}
        {[...grouped.entries()].map(([key, daySlots]) => (
          <section className="day-group" key={key}>
            <h2>{formatInZone(daySlots[0].start_time_utc, timezone, { weekday: "long", month: "long", day: "numeric" })}</h2>
            <div className="slot-list">
              {daySlots.map((slot) => (
                <button
                  className={`slot-button${selected?.start_time_utc === slot.start_time_utc ? " selected" : ""}`}
                  key={slot.start_time_utc} onClick={() => setSelected(slot)} type="button"
                >{formatInZone(slot.start_time_utc, timezone, { timeStyle: "short" })}</button>
              ))}
            </div>
          </section>
        ))}
      </section>
      {host && guestEmail && <GuestMeetings guestEmail={guestEmail} host={host} timezone={timezone} />}
      {selected && (
        <form className="panel booking-form" onSubmit={book}>
          <h2>Reserve {formatInZone(selected.start_time_utc, timezone, { dateStyle: "medium", timeStyle: "short" })}</h2>
          <label className="field"><span>Your name</span><input required maxLength="120" value={guestName} onChange={(event) => setGuestName(event.target.value)} /></label>
          <label className="field"><span>Email</span><input required type="email" value={guestEmail} onChange={(event) => setGuestEmail(event.target.value)} /></label>
          <button className="button" type="submit">Confirm booking</button>
        </form>
      )}
    </main>
  );
}
