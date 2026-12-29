import React from "react";
import { createRoot } from "react-dom/client";
import { BookingPage } from "./pages/BookingPage.jsx";
import { HostCreatePage } from "./pages/HostCreatePage.jsx";
import { ManagePage } from "./pages/ManagePage.jsx";
import "./styles.css";

function App() {
  const bookingMatch = window.location.pathname.match(/^\/book\/([^/]+)\/?$/);
  const manageMatch = window.location.pathname.match(/^\/manage\/([^/]+)\/?$/);

  if (bookingMatch) return <BookingPage slug={decodeURIComponent(bookingMatch[1])} />;
  if (manageMatch) return <ManagePage slug={decodeURIComponent(manageMatch[1])} />;
  return <HostCreatePage />;
}

createRoot(document.getElementById("root")).render(<App />);
