import { useState } from "react";

function gmailDraftUrl(to, subject, body) {
  const composeUrl = new URL("https://mail.google.com/mail/");
  composeUrl.search = new URLSearchParams({ view: "cm", fs: "1", to, su: subject, body }).toString();
  return composeUrl.toString();
}

export function BookingShare({ host }) {
  const [guestEmail, setGuestEmail] = useState("");
  const bookingLink = `${window.location.origin}/book/${host.slug}`;

  function openGmail(event) {
    event.preventDefault();
    window.open(gmailDraftUrl(
      guestEmail,
      `Book a meeting with ${host.name}`,
      `Choose a time with ${host.name}:\n${bookingLink}`,
    ), "_blank", "noopener,noreferrer");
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

export function ManageTokenDraft({ host, email, token }) {
  function openGmail() {
    const dashboardLink = `${window.location.origin}/manage/${host.slug}`;
    // Gmail's compose URL includes the manage token in its body parameter.
    window.open(gmailDraftUrl(
      email,
      `Your ${host.name} dashboard access`,
      `Dashboard: ${dashboardLink}\nManage token: ${token}`,
    ), "_blank", "noopener,noreferrer");
  }

  return <button className="button secondary token-draft-button" onClick={openGmail} type="button">Email token to myself</button>;
}
