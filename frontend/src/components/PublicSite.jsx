// PublicSite.jsx - what people see when they are NOT signed in.
// Two pages:  #/request  a customer asks for a refund (or checks one)
//             #/login    a reviewer signs in
import CustomerPage from "./CustomerPage.jsx";
import SignInPage from "./SignInPage.jsx";

export default function PublicSite({ page, config, onSignedIn }) {
  // The sign-in page fills the whole screen (it has its own logo), so no top bar there.
  if (page === "login") return <SignInPage config={config} onSignedIn={onSignedIn} />;

  return (
    <div className="public">
      <header className="public-top">
        <a className="brand dark" href="#/request">
          <span className="brand-mark" aria-hidden="true">₹</span>
          <span className="brand-text">
            <span className="brand-name">Refund Desk</span>
            <span className="brand-sub">Refund approvals</span>
          </span>
        </a>
        <nav className="public-nav" aria-label="Main">
          <a href="#/request" aria-current={page === "request" ? "page" : undefined}>Ask for a refund</a>
          <a href="#/login" aria-current={page === "login" ? "page" : undefined}>Reviewer sign in</a>
        </nav>
      </header>

      <main className="public-main">
        <CustomerPage config={config} />
      </main>
    </div>
  );
}
