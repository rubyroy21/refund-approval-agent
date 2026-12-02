// SignInPage.jsx - reviewers sign in here (calls POST /login).
// Accounts are set by the person running the server, in the REVIEWERS setting in .env.
import { useState } from "react";
import { api, setToken } from "../api.js";
import Icon from "./Icon.jsx";

export default function SignInPage({ config, onSignedIn }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function submit(event) {
    event.preventDefault();
    setBusy(true); setError("");
    try {
      const { token, ...account } = await api.login(username, password);
      setToken(token);          // remember the sign-in in this browser
      onSignedIn(account);      // App.jsx switches to the reviewer pages
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  }

  return (
    <section className="panel auth-card">
      <span className="auth-icon"><Icon name="lock" size={24} /></span>
      <h1>Reviewer sign in</h1>
      <p className="muted">Sign in to review refunds above the limit. Every decision is recorded under your name.</p>

      {config && !config.reviewers_configured && (
        <div className="banner warn">
          No reviewer accounts are set up yet. Add a <code>REVIEWERS</code> line to the server's <code>.env</code> file
          (see <code>.env.example</code>), then restart the server.
        </div>
      )}

      <form className="stack" onSubmit={submit}>
        <label>Username
          <input value={username} onChange={(e) => setUsername(e.target.value)}
                 autoComplete="username" autoFocus required maxLength={100} />
        </label>
        <label>Password
          <input type="password" value={password} onChange={(e) => setPassword(e.target.value)}
                 autoComplete="current-password" required maxLength={200} />
        </label>
        {error && <div className="banner error" role="alert">{error}</div>}
        <button className="btn primary" disabled={busy}>{busy ? "Signing in…" : "Sign in"}</button>
      </form>
    </section>
  );
}
