import { useEffect, useState } from "react";
import { api } from "../api.js";

export function DurationEditor({ slug, token, value, onSaved }) {
  const [duration, setDuration] = useState(String(value));
  const [message, setMessage] = useState("");

  useEffect(() => setDuration(String(value)), [value]);

  async function save() {
    try {
      const host = await api(`/api/hosts/${slug}/`, {
        method: "PATCH", token, body: JSON.stringify({ duration_minutes: Number(duration) }),
      });
      onSaved(host.duration_minutes);
      setMessage("Meeting length saved.");
    } catch (error) {
      setMessage(error.message);
    }
  }

  return (
    <section className="panel duration-panel">
      <label className="field"><span>Meeting length</span>
        <select value={duration} onChange={(event) => setDuration(event.target.value)}>
          {[15, 30, 45, 60, 90, 120].map((minutes) => <option key={minutes} value={minutes}>{minutes} minutes</option>)}
        </select>
      </label>
      <button className="button secondary" onClick={save} type="button">Save length</button>
      {message && <span className="muted" role="status">{message}</span>}
    </section>
  );
}
