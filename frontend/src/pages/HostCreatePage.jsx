import { useState } from "react";
import { api, browserTimezone } from "../api.js";
import { BookingShare, ManageTokenDraft } from "../components/BookingShare.jsx";
import { GuestMeetings } from "../components/GuestMeetings.jsx";

const days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

export function HostCreatePage() {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [timezone, setTimezone] = useState(browserTimezone);
  const [duration, setDuration] = useState("30");
  const [availability, setAvailability] = useState([]);
  const [day, setDay] = useState("0");
  const [start, setStart] = useState("09:00");
  const [end, setEnd] = useState("17:00");
  const [created, setCreated] = useState(null);
  const [error, setError] = useState("");
  const [dashboardEmail, setDashboardEmail] = useState(null);

  function openDashboard() {
    const enteredEmail = (window.prompt("Enter your email:") || "").trim().toLowerCase();
    setDashboardEmail(enteredEmail);
    if (!enteredEmail) return;
    let slug = "";
    let hostEmail = "";
    try {
      slug = localStorage.getItem("last-host") || "";
      hostEmail = (localStorage.getItem("last-host-email") || "").trim().toLowerCase();
    } catch {
      // Guest meetings can still be checked if host details are unavailable.
    }
    if (slug && hostEmail === enteredEmail) {
      window.location.assign(`/manage/${encodeURIComponent(slug)}`);
    }
  }

  function addRange() {
    if (end <= start) {
      setError("End time must be after start time.");
      return;
    }
    const nextRange = { day_of_week: Number(day), start_time: start, end_time: end };
    const overlaps = availability.some((range) => (
      range.day_of_week === nextRange.day_of_week
      && nextRange.start_time < range.end_time
      && nextRange.end_time > range.start_time
    ));
    if (overlaps) {
      setError(`That range overlaps another ${days[nextRange.day_of_week]} range. Back-to-back ranges are allowed.`);
      return;
    }
    setAvailability([...availability, nextRange]);
    setError("");
  }

  function removeRange(index) {
    setAvailability(availability.filter((_, item) => item !== index));
    setError("");
  }

  async function createHost(event) {
    event.preventDefault();
    setError("");
    try {
      const host = await api("/api/hosts/", {
        method: "POST",
        body: JSON.stringify({ name, email, timezone, duration_minutes: Number(duration), availability }),
      });
      sessionStorage.setItem(`manage-token:${host.slug}`, host.manage_token);
      try {
        localStorage.setItem("last-host", host.slug);
        localStorage.setItem("last-host-email", email.trim().toLowerCase());
      } catch {
        // Host creation succeeds even when browser storage is unavailable.
      }
      setCreated(host);
    } catch (requestError) {
      setError(requestError.message);
    }
  }

  if (created) {
    const bookingLink = `${window.location.origin}/book/${created.slug}`;
    return (
      <main className="shell narrow">
        <header className="topbar"><a className="brand" href="/">Open time</a></header>
        <section className="panel created-panel">
          <p className="eyebrow">Host created</p><h1>{created.name}</h1>
          <label className="field"><span>Booking link</span><input readOnly value={bookingLink} onFocus={(event) => event.target.select()} /></label>
          <label className="field"><span>Manage token</span><textarea readOnly rows="2" value={created.manage_token} onFocus={(event) => event.target.select()} /></label>
          <p className="message warning">This token is shown only once. Save it somewhere safe before leaving this page.</p>
          <ManageTokenDraft host={created} email={email} token={created.manage_token} />
          <a className="button" href={`/manage/${created.slug}`}>Manage availability and bookings</a>
          <p><a href={`/book/${created.slug}`}>Open the booking page</a></p>
          <BookingShare host={created} />
        </section>
      </main>
    );
  }

  return (
    <main className="shell narrow">
      <header className="topbar"><a className="brand" href="/">Open time</a></header>
      <button className="button secondary dashboard-button" onClick={openDashboard} type="button">Dashboard</button>
      {dashboardEmail !== null && <GuestMeetings guestEmail={dashboardEmail} emptyMessage="No meetings found." />}
      <section className="page-heading"><p className="eyebrow">Host setup</p><h1>Make time for a conversation</h1><p className="muted">Create a booking page and set your weekly schedule.</p></section>
      <form className="panel form-stack" onSubmit={createHost}>
        <label className="field"><span>Your name</span><input required maxLength="120" value={name} onChange={(event) => setName(event.target.value)} /></label>
        <label className="field"><span>Your email</span><input required type="email" value={email} onChange={(event) => setEmail(event.target.value)} /></label>
        <label className="field"><span>Your time zone (IANA name)</span><input required value={timezone} onChange={(event) => setTimezone(event.target.value)} /></label>
        <label className="field"><span>Meeting length</span><select value={duration} onChange={(event) => setDuration(event.target.value)}>{[15, 30, 45, 60, 90, 120].map((minutes) => <option key={minutes} value={minutes}>{minutes} minutes</option>)}</select></label>
        <fieldset className="availability-setup">
          <legend className="availability-legend">
            <span>Weekly availability</span>
            <details className="availability-info" onMouseLeave={(event) => { event.currentTarget.open = false; }}>
              <summary aria-describedby="availability-info-text" aria-label="About weekly availability">i</summary>
              <span className="availability-tooltip" id="availability-info-text" role="tooltip">
                These hours repeat every week. Guests can book within the next 14 days.
              </span>
            </details>
          </legend>
          <div className="range-form">
            <label className="field"><span>Day</span><select value={day} onChange={(event) => setDay(event.target.value)}>{days.map((label, index) => <option key={label} value={index}>{label}</option>)}</select></label>
            <label className="field"><span>From</span><input type="time" value={start} onChange={(event) => setStart(event.target.value)} /></label>
            <label className="field"><span>To</span><input type="time" value={end} onChange={(event) => setEnd(event.target.value)} /></label>
            <button className="button secondary" onClick={addRange} type="button">Add range</button>
          </div>
          {availability.length === 0 ? <p className="muted">Add at least one range to enable booking.</p> : (
            <ul className="range-list">{availability.map((range, index) => <li key={`${range.day_of_week}-${range.start_time}-${index}`}><span>{days[range.day_of_week]} · {range.start_time}–{range.end_time}</span><button className="text-button" onClick={() => removeRange(index)} type="button">Remove</button></li>)}</ul>
          )}
        </fieldset>
        {error && <p className="message error" role="alert">{error}</p>}
        <button className="button" disabled={!availability.length} type="submit">Create booking page</button>
      </form>
    </main>
  );
}
