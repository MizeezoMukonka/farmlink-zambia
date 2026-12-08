import LegalLine from "./LegalLine";
import { Link } from "react-router-dom";
import { Logo } from "./Layout";

/** The top bar for people who are not signed in: browse, learn how it works, sign in or join. */
export function PublicHeader() {
  return (
    <header className="pubbar">
      <Logo />
      <nav aria-label="Main">
        <Link to="/marketplace" className="btn btn-quiet btn-small">
          Marketplace
        </Link>
        <a href="/#how" className="btn btn-quiet btn-small hide-small">
          How it works
        </a>
        <Link to="/login" className="btn btn-quiet btn-small">
          Log in
        </Link>
        <Link to="/register" className="btn btn-small">
          Join free
        </Link>
      </nav>
    </header>
  );
}

export function PublicFooter() {
  return (
    <footer className="footer">
      <p>
        FarmLink Zambia is an early pilot by SyntaxSavvy Technologies. Buyers, prices and demand you see come from people
        using the pilot. FarmLink does not handle payments or delivery yet: agree those directly with the other person.
      </p>
      <LegalLine />
    </footer>
  );
}

/** Page frame for the public marketplace. */
export default function PublicShell({ children }) {
  return (
    <>
      <PublicHeader />
      <main className="main">{children}</main>
      <PublicFooter />
    </>
  );
}
