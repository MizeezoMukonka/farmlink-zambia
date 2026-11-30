import { KeyRound, MailCheck } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { api, tokenStore } from "../api";
import { useAuth } from "../auth";
import { ErrorNotice, Field, Notice } from "../components/Common";
import { Logo } from "../components/Layout";
import { useAction } from "../hooks";

function Frame({ title, sub, children }) {
  return (
    <div className="authpage">
      <div className="authform" style={{ margin: "0 auto" }}>
        <Logo />
        <h1>{title}</h1>
        <p className="sub">{sub}</p>
        {children}
      </div>
    </div>
  );
}

/** Step 1: ask for a link. The answer is the same for every address, so nothing is revealed. */
export function ForgotPage() {
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState(false);
  const { busy, error, run } = useAction();

  const submit = (e) => {
    e.preventDefault();
    run(async () => {
      await api("/auth/forgot", { method: "POST", json: { email: email.trim() } });
      setSent(true);
    });
  };

  if (sent)
    return (
      <Frame title="Check your email" sub="">
        <Notice kind="good" title="If that email has an account, a link is on its way">
          <p>
            It can take a few minutes. The link works for one hour and only once. Look in your spam folder if you do not
            see it.
          </p>
        </Notice>
        <p className="alt">
          <MailCheck size={16} aria-hidden="true" /> <Link to="/login">Back to log in</Link>
        </p>
      </Frame>
    );

  return (
    <Frame title="Forgot your password?" sub="Enter your email and we will send you a link to choose a new one.">
      <form onSubmit={submit}>
        <Field label="Email" htmlFor="fp-email">
          <input id="fp-email" type="email" value={email} onChange={(e) => setEmail(e.target.value)} required autoComplete="email" inputMode="email" />
        </Field>
        <ErrorNotice error={error} />
        <button type="submit" className="btn btn-block" disabled={busy}>
          {busy ? "Sending" : "Send me a link"}
        </button>
      </form>
      <p className="alt">
        <Link to="/login">Back to log in</Link>
      </p>
    </Frame>
  );
}

/** Step 2: the emailed link brings you here with ?token=... */
export function ResetPage() {
  const [params] = useSearchParams();
  const token = params.get("token") || "";
  const [pw, setPw] = useState({ next: "", again: "" });
  const { refreshUser } = useAuth();
  const navigate = useNavigate();
  const { busy, error, setError, run } = useAction();

  const submit = (e) => {
    e.preventDefault();
    if (pw.next !== pw.again) return setError("The two passwords are not the same.");
    run(async () => {
      const { access_token } = await api("/auth/reset", { method: "POST", json: { token, new_password: pw.next } });
      tokenStore.set(access_token);
      await refreshUser();
      navigate("/app", { replace: true });
    });
  };

  if (!token)
    return (
      <Frame title="This link is incomplete" sub="">
        <p>
          Open the link from your email again, or <Link to="/forgot">ask for a new one</Link>.
        </p>
      </Frame>
    );

  return (
    <Frame title="Choose a new password" sub="You will be signed in as soon as it is saved.">
      <form onSubmit={submit}>
        <Field label="New password" htmlFor="rp-new" hint="At least 8 characters, not a common password.">
          <input id="rp-new" type="password" autoComplete="new-password" minLength={8} value={pw.next} onChange={(e) => setPw((p) => ({ ...p, next: e.target.value }))} required />
        </Field>
        <Field label="New password again" htmlFor="rp-again">
          <input id="rp-again" type="password" autoComplete="new-password" value={pw.again} onChange={(e) => setPw((p) => ({ ...p, again: e.target.value }))} required />
        </Field>
        <ErrorNotice error={error} />
        {error && /not valid/.test(String(error.message || error)) && (
          <p className="alt">
            <Link to="/forgot">Ask for a new link</Link>
          </p>
        )}
        <button type="submit" className="btn btn-block" disabled={busy}>
          <KeyRound size={20} aria-hidden="true" /> {busy ? "Saving" : "Save new password"}
        </button>
      </form>
    </Frame>
  );
}
