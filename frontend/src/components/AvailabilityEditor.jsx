import { useEffect, useState } from "react";
import { api } from "../api.js";

const days = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"];

export function AvailabilityEditor({ slug, token }) {
  const [ranges, setRanges] = useState([]);
  const [day, setDay] = useState("0");
  const [start, setStart] = useState("09:00");
  const [end, setEnd] = useState("17:00");
  const [message, setMessage] = useState("");

  useEffect(() => {
    api(`/api/hosts/${slug}/availability/`, { token })
      .then(({ availability }) => setRanges(availability.map((row) => ({
        ...row, start_time: row.start_time.slice(0, 5), end_time: row.end_time.slice(0, 5),
      }))))
      .catch((error) => setMessage(error.message));
  }, [slug, token]);

  function addRange(event) {
    event.preventDefault();
    if (end <= start) {
      setMessage("End time must be after start time.");
      return;
    }
    setRanges([...ranges, { day_of_week: Number(day), start_time: start, end_time: end }]
      .sort((a, b) => a.day_of_week - b.day_of_week || a.start_time.localeCompare(b.start_time)));
    setMessage("");
  }

  async function save() {
    try {
      await api(`/api/hosts/${slug}/availability/`, { method: "PUT", token, body: JSON.stringify(ranges) });
      setMessage("Weekly availability saved.");
    } catch (error) {
      setMessage(error.message);
    }
  }

  return (
    <section className="panel">
      <p className="eyebrow">Host settings</p><h2>Weekly availability</h2>
      <form className="range-form" onSubmit={addRange}>
        <label className="field"><span>Day</span><select value={day} onChange={(event) => setDay(event.target.value)}>{days.map((label, index) => <option key={label} value={index}>{label}</option>)}</select></label>
        <label className="field"><span>From</span><input required type="time" value={start} onChange={(event) => setStart(event.target.value)} /></label>
        <label className="field"><span>To</span><input required type="time" value={end} onChange={(event) => setEnd(event.target.value)} /></label>
        <button className="button secondary" type="submit">Add range</button>
      </form>
      <ul className="range-list">
        {ranges.map((range, index) => (
          <li key={`${range.day_of_week}-${range.start_time}-${index}`}>
            <span>{days[range.day_of_week]} · {range.start_time}–{range.end_time}</span>
            <button className="text-button" onClick={() => setRanges(ranges.filter((_, item) => item !== index))} type="button">Remove</button>
          </li>
        ))}
      </ul>
      <button className="button" disabled={!ranges.length} onClick={save} type="button">Save availability</button>
      {message && <p className="muted" role="status">{message}</p>}
    </section>
  );
}
