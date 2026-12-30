import { useEffect, useState } from "react";
import { AvailabilityEditor } from "../components/AvailabilityEditor.jsx";
import { BusyTimeEditor } from "../components/BusyTimeEditor.jsx";
import { BookingShare } from "../components/BookingShare.jsx";
import { DurationEditor } from "../components/DurationEditor.jsx";
import { MeetingsDashboard } from "../components/MeetingsDashboard.jsx";
import { api } from "../api.js";

export function ManagePage({ slug }) {
  const [host, setHost] = useState(null);
  const [token, setToken] = useState(() => sessionStorage.getItem(`manage-token:${slug}`) || "");
  const [tokenInput, setTokenInput] = useState("");
  const [bookings, setBookings] = useState([]);
  const [bookingsLoading, setBookingsLoading] = useState(() => Boolean(sessionStorage.getItem(`manage-token:${slug}`)));
  const [error, setError] = useState("");

  useEffect(() => {
    api(`/api/hosts/${slug}/`).then(setHost).catch((requestError) => setError(requestError.message));
  }, [slug]);

  useEffect(() => {
    if (!token) return;
    setBookingsLoading(true);
    api(`/api/hosts/${slug}/bookings/`, { token })
      .then(setBookings)
      .catch((requestError) => setError(requestError.message))
      .finally(() => setBookingsLoading(false));
  }, [slug, token]);

  function useToken(event) {
    event.preventDefault();
    sessionStorage.setItem(`manage-token:${slug}`, tokenInput);
    setToken(tokenInput);
    setBookingsLoading(true);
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
          <BookingShare host={host} />
          <DurationEditor
            slug={slug}
            token={token}
            value={host.duration_minutes}
            onSaved={(duration_minutes) => setHost({ ...host, duration_minutes })}
          />
          <BusyTimeEditor slug={slug} token={token} timezone={host.timezone} />
          <div className="dashboard-grid">
            <AvailabilityEditor slug={slug} token={token} />
            <MeetingsDashboard host={host} bookings={bookings} error={error} loading={bookingsLoading} />
          </div>
        </>
      )}
    </main>
  );
}
