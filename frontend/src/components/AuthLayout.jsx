// AuthLayout.jsx - the look shared by the sign-in page and the create-account page.
//
// Layout: the page is split in two.
//   left  (white): logo, the form (passed in as "children"), a link for customers
//   right (blue):  a headline and a tilted tablet showing a preview of the review queue
// On phones the blue half is hidden, so only the form shows.
import { useState } from "react";
import { money } from "../api.js";
import Icon from "./Icon.jsx";
import AppPreview from "./AppPreview.jsx";

export default function AuthLayout({ config, children }) {
  return (
    <div className="login-page">
      <div className="login-card">
        <div className="login-form-side">
          <a className="brand dark" href="#/login">
            <span className="brand-mark" aria-hidden="true">₹</span>
            <span className="brand-name">Refund Desk</span>
          </a>
          <div className="login-form-wrap">{children}</div>
          <p className="login-foot">
            Are you a customer? <a href="#/request">Ask for a refund</a>
          </p>
        </div>

        <div className="login-showcase" aria-hidden="true">
          <h2>Refunds above {money(config?.threshold ?? 100)} wait for a person.</h2>
          <p>The agent pays small refunds on its own. You approve, edit or reject the rest, and every decision is saved under your name.</p>
          <AppPreview />
        </div>
      </div>
    </div>
  );
}

// A password box with a show / hide button.
export function PasswordField({ value, onChange, ...inputProps }) {
  const [show, setShow] = useState(false);
  return (
    <span className="field-with-icon">
      <Icon name="lock" size={18} />
      <input type={show ? "text" : "password"} value={value} onChange={(e) => onChange(e.target.value)}
             required maxLength={200} {...inputProps} />
      <button type="button" className="password-toggle" onClick={() => setShow((s) => !s)}
              aria-label={show ? "Hide password" : "Show password"} aria-pressed={show}>
        <Icon name={show ? "eyeOff" : "eye"} size={18} />
      </button>
    </span>
  );
}

// Server messages turned into words a reviewer understands.
export function friendlyError(message) {
  if (message === "Not Found") return "The server is running older code. Restart it so it runs the latest version.";
  if (message.startsWith("Failed to fetch")) return "Can't reach the server. Check that it is running.";
  return message;
}
