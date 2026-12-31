// SignUpPage.jsx - create a reviewer account (calls POST /signup).
// The server checks everything again; the hints here just help people get it right first time.
import { useState } from "react";
import { api, setToken } from "../api.js";
import Icon from "./Icon.jsx";
import AuthLayout, { PasswordField, friendlyError } from "./AuthLayout.jsx";

export default function SignUpPage({ config, onSignedIn }) {
  const [name, setName] = useState("");
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event) {
    event.preventDefault();
    setBusy(true); setError("");
    try {
      const { token, ...account } = await api.signup(name, username, password);
      setToken(token);          // a new account is signed in straight away
      onSignedIn(account);
    } catch (err) {
      setError(friendlyError(err.message));
      setBusy(false);
    }
  }

  return (
    <AuthLayout config={config}>
      <h1>Create your account</h1>
      <p className="muted">Already have one? <a href="#/login">Sign in</a></p>

      <form className="stack" onSubmit={submit}>
        <label>Your name
          <span className="field-with-icon">
            <Icon name="user" size={18} />
            <input value={name} onChange={(e) => setName(e.target.value)} placeholder="Shown in the audit log"
                   autoComplete="name" autoFocus required minLength={2} maxLength={60} />
          </span>
        </label>
        <label>Username
          <span className="field-with-icon">
            <Icon name="user" size={18} />
            <input value={username} onChange={(e) => setUsername(e.target.value)} placeholder="At least 3 letters or numbers"
                   autoComplete="username" autoCapitalize="none" spellCheck={false} required minLength={3} maxLength={30} />
          </span>
        </label>
        <label>Password
          <PasswordField value={password} onChange={setPassword} placeholder="At least 8 characters"
                         autoComplete="new-password" minLength={8} />
        </label>
        {error && <div className="banner error" role="alert">{error}</div>}
        <button className="btn primary big" disabled={busy}>{busy ? "Creating account…" : "Create account"}</button>
      </form>
    </AuthLayout>
  );
}
