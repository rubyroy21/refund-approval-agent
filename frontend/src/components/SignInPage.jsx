// SignInPage.jsx - the first page: reviewers sign in here (calls POST /login).
// Accounts come from the REVIEWERS setting, or from the create-account page.
import { useState } from "react";
import { api, setToken } from "../api.js";
import Icon from "./Icon.jsx";
import AuthLayout, { PasswordField, friendlyError } from "./AuthLayout.jsx";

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
      setError(friendlyError(err.message));
      setBusy(false);
    }
  }

  return (
    <AuthLayout config={config}>
      <h1>Sign in to review refunds</h1>
      <p className="muted">
        {config?.signup_enabled
          ? <>New here? <a href="#/signup">Create an account</a></>
          : "Use the username and password the app owner gave you."}
      </p>

      {config && !config.reviewers_configured && !config.signup_enabled && (
        <div className="banner warn">
          No reviewer accounts are set up yet. Add a <code>REVIEWERS</code> line to the server's <code>.env</code> file
          (see <code>.env.example</code>), then restart the server.
        </div>
      )}

      <form className="stack" onSubmit={submit}>
        <label>Username
          <span className="field-with-icon">
            <Icon name="user" size={18} />
            <input value={username} onChange={(e) => setUsername(e.target.value)} placeholder="Enter your username"
                   autoComplete="username" autoCapitalize="none" spellCheck={false} autoFocus required maxLength={100} />
          </span>
        </label>
        <label>Password
          <PasswordField value={password} onChange={setPassword} placeholder="Enter your password"
                         autoComplete="current-password" />
        </label>
        {error && <div className="banner error" role="alert">{error}</div>}
        <button className="btn primary big" disabled={busy}>{busy ? "Signing in…" : "Sign in"}</button>
      </form>
    </AuthLayout>
  );
}
