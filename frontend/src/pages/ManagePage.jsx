import { useEffect, useState } from "react";
import { AvailabilityEditor } from "../components/AvailabilityEditor.jsx";
import { DurationEditor } from "../components/DurationEditor.jsx";
import { api, formatInZone } from "../api.js";

export function ManagePage({ slug }) {
  const [host, setHost] = useState(null);
  const [token, setToken] = useState(() => sessionStorage.getItem(`manage-token:${slug}`) || "");
  const [tokenInput, setTokenInput] = useState("");
  const [bookings, setBookings] = useState([]);
  const [error, setError] = useState("");

  useEffect(() => {
    api(`/api/hosts/${slug}/`).then(setHost).catch((requestError) => setError(requestError.message));
  }, [slug]);

  useEffect(() => {
    if (!token) return;
    api(`/api/hosts/${slug}/bookings/`, { token })
      .then(setBookings)
      .catch((requestError) => setError(requestError.message));
  }, [slug, token]);

  function useToken(event) {
    event.preventDefault();
    sessionStorage.setItem(`manage-token:${slug}`, tokenInput);
    setToken(tokenInput);
    setError("");
  }

  if (!host) return <main className="shell"><p>{error || "Loading host…"}</p></main>;

  return (
    <main className="shell">
      <header className="topbar"><a className="brand" href="/">Open time</a><a href={`/book/${slug}`}>Public booking page</a></header>
      <section className="page-heading"><p className="eyebrow">Host dashboard</p><h1>{host.name}</h1><p className="muted">Bookings shown in {host.timezone} · {host.duration_minutes} minutes</p></section>
      {!token ? (
        <form className="panel token-form" onSubmit={useToken}>
          <h2>Enter your manage token</h2>
          <label className="field"><span>Manage token</span><input required value={tokenInput} onChange={(event) => setTokenInput(event.target.value)} /></label>
          <button className="button" type="submit">Open dashboard</button>
        </form>
      ) : (
        <>
          <DurationEditor
            slug={slug}
            token={token}
            value={host.duration_minutes}
            onSaved={(duration_minutes) => setHost({ ...host, duration_minutes })}
          />
          <div className="dashboard-grid">
            <AvailabilityEditor slug={slug} token={token} />
            <section className="panel">
              <p className="eyebrow">Private</p><h2>Bookings</h2>
              {error && <p className="message error" role="alert">{error}</p>}
              {bookings.length === 0 ? <p className="muted">No bookings yet.</p> : (
                <ul className="booking-list">
                  {bookings.map((booking) => (
                    <li key={booking.start_time_utc}>
                      <strong>{formatInZone(booking.start_time_utc, host.timezone, { dateStyle: "medium", timeStyle: "short" })}</strong>
                      <span>{booking.guest_name}</span>
                      <a href={`mailto:${booking.guest_email}`}>{booking.guest_email}</a>
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </div>
        </>
      )}
    </main>
  );
}
