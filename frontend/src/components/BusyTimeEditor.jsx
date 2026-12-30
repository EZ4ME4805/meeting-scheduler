import { useEffect, useState } from "react";
import { api } from "../api.js";

export function BusyTimeEditor({ slug, token, timezone }) {
  const [busyTimes, setBusyTimes] = useState([]);
  const [date, setDate] = useState("");
  const [start, setStart] = useState("14:00");
  const [end, setEnd] = useState("15:00");
  const [message, setMessage] = useState("");
  const [warning, setWarning] = useState(false);

  useEffect(() => {
    api(`/api/hosts/${slug}/busy-times/`, { token })
      .then(({ busy_times }) => setBusyTimes(busy_times))
      .catch((error) => setMessage(error.message));
  }, [slug, token]);

  async function addBusyTime(event) {
    event.preventDefault();
    setMessage("");
    setWarning(false);
    try {
      const result = await api(`/api/hosts/${slug}/busy-times/`, {
        method: "POST",
        token,
        body: JSON.stringify({ date, start_time: start, end_time: end }),
      });
      setBusyTimes([...busyTimes, result.busy_time].sort((a, b) => a.date.localeCompare(b.date) || a.start_time.localeCompare(b.start_time)));
      setWarning(Boolean(result.warning));
      setMessage(result.warning || "Busy time added.");
    } catch (error) {
      setMessage(error.message);
    }
  }

  async function removeBusyTime(id) {
    try {
      await api(`/api/hosts/${slug}/busy-times/${id}/`, { method: "DELETE", token });
      setBusyTimes(busyTimes.filter((row) => row.id !== id));
      setWarning(false);
      setMessage("Busy time removed.");
    } catch (error) {
      setMessage(error.message);
    }
  }

  return (
    <section className="panel busy-time-panel">
      <p className="eyebrow">Host settings</p>
      <h2>Date-specific busy time</h2>
      <p className="muted">Times use {timezone}. A busy time hides overlapping slots on that date only.</p>
      <form className="busy-time-form" onSubmit={addBusyTime}>
        <label className="field"><span>Date</span><input required type="date" value={date} onChange={(event) => setDate(event.target.value)} /></label>
        <label className="field"><span>From</span><input required type="time" value={start} onChange={(event) => setStart(event.target.value)} /></label>
        <label className="field"><span>To</span><input required type="time" value={end} onChange={(event) => setEnd(event.target.value)} /></label>
        <button className="button secondary" type="submit">Add busy time</button>
      </form>
      {busyTimes.length > 0 && (
        <ul className="range-list">
          {busyTimes.map((row) => (
            <li key={row.id}>
              <span>{row.date} · {row.start_time.slice(0, 5)}–{row.end_time.slice(0, 5)}</span>
              <button className="text-button" onClick={() => removeBusyTime(row.id)} type="button">Remove</button>
            </li>
          ))}
        </ul>
      )}
      {message && <p className={warning ? "message warning" : "muted"} role="status">{message}</p>}
    </section>
  );
}
