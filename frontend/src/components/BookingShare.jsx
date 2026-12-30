import { useState } from "react";

export function BookingShare({ host }) {
  const [guestEmail, setGuestEmail] = useState("");
  const bookingLink = `${window.location.origin}/book/${host.slug}`;

  function openGmail(event) {
    event.preventDefault();
    const composeUrl = new URL("https://mail.google.com/mail/");
    composeUrl.search = new URLSearchParams({
      view: "cm",
      fs: "1",
      to: guestEmail,
      su: `Book a meeting with ${host.name}`,
      body: `Choose a time with ${host.name}:\n${bookingLink}`,
    }).toString();
    window.open(composeUrl.toString(), "_blank", "noopener,noreferrer");
  }

  return (
    <form className="panel booking-share" onSubmit={openGmail}>
      <h2>Share your booking link</h2>
      <label className="field">
        <span>Guest email</span>
        <input required type="email" value={guestEmail} onChange={(event) => setGuestEmail(event.target.value)} />
      </label>
      <button className="button" type="submit">Send with Gmail</button>
    </form>
  );
}
