import { Bell, KeyRound } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { api, tokenStore } from "../api";
import { useAuth } from "../auth";
import { ErrorNotice, Field, Notice } from "../components/Common";
import { useAction } from "../hooks";

/** Change password. The server revokes every older sign-in, so this one is replaced with the new token. */
export default function Settings() {
  const [form, setForm] = useState({ current: "", next: "", again: "" });
  const [done, setDone] = useState(false);
  const { busy, error, setError, run } = useAction();
  const { user, refreshUser } = useAuth();
  const mail = useAction();
  const [mailOn, setMailOn] = useState(user?.email_notifications !== false);
  const toggleMail = (e) => {
    const want = e.target.checked;
    setMailOn(want); // show the change at once; undo it if saving fails
    mail.run(async () => {
      try {
        await api("/auth/notifications", { method: "PUT", json: { enabled: want } });
        await refreshUser();
      } catch (err) {
        setMailOn(!want);
        throw err;
      }
    });
  };
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));

  const submit = (e) => {
    e.preventDefault();
    setDone(false);
    if (form.next !== form.again) return setError("The two new passwords are not the same.");
    run(async () => {
      const { access_token } = await api("/auth/password", {
        method: "POST",
        json: { current_password: form.current, new_password: form.next },
      });
      tokenStore.set(access_token);
      setForm({ current: "", next: "", again: "" });
      setDone(true);
    });
  };

  return (
    <div className="formcard">
      <h1>Settings</h1>
      <section className="card form" style={{ marginBottom: 16 }}>
        <h2 className="sect" style={{ marginTop: 0 }}>
          <Bell size={22} className="icon" aria-hidden="true" /> Email notifications
        </h2>
        <label className="check">
          <input type="checkbox" checked={mailOn} onChange={toggleMail} />
          Email me when someone sends, answers or cancels an enquiry
        </label>
        <p className="meta">Emails never contain phone numbers, messages or exact locations. Open FarmLink to read the details.</p>
        <ErrorNotice error={mail.error} />
      </section>
      <section className="card form" style={{ marginBottom: 16 }}>
        <h2 className="sect" style={{ marginTop: 0 }}>Your information</h2>
        <p>
          Read why FarmLink collects your information and what you can ask us to do with it in the{" "}
          <Link to="/privacy">Privacy Policy</Link>. The rules for using FarmLink are in the{" "}
          <Link to="/terms">Terms of Use</Link>.
        </p>
      </section>
      <form className="card form" onSubmit={submit}>
        <h2 className="sect" style={{ marginTop: 0 }}>
          <KeyRound size={22} className="icon" aria-hidden="true" /> Change password
        </h2>
        <Field label="Current password" htmlFor="pw-cur">
          <input id="pw-cur" type="password" autoComplete="current-password" value={form.current} onChange={set("current")} required />
        </Field>
        <Field label="New password" htmlFor="pw-new" hint="At least 8 characters, not a common password.">
          <input id="pw-new" type="password" autoComplete="new-password" minLength={8} value={form.next} onChange={set("next")} required />
        </Field>
        <Field label="New password again" htmlFor="pw-again">
          <input id="pw-again" type="password" autoComplete="new-password" value={form.again} onChange={set("again")} required />
        </Field>
        <ErrorNotice error={error} />
        {done && (
          <Notice kind="good" title="Password changed">
            <p>You stay signed in here. Any other phone or computer signed in with the old password has been signed out.</p>
          </Notice>
        )}
        <button className="btn" type="submit" disabled={busy}>
          {busy ? "Saving" : "Change password"}
        </button>
      </form>
    </div>
  );
}
