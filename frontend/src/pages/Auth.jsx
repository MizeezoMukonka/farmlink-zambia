import { LEGAL_VERSION } from "../legal";
import { Eye, EyeOff, LogIn, Store, Tractor, Truck, UserPlus } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../auth";
import { BUYER_TYPES, ErrorNotice, Field, PLACES } from "../components/Common";
import { Logo } from "../components/Layout";
import Photo from "../components/Photo";
import CoverageFields from "../components/CoverageFields";
import { useAction } from "../hooks";

function PasswordInput({ id, value, onChange, autoComplete }) {
  const [show, setShow] = useState(false);
  return (
    <div style={{ position: "relative" }}>
      <input
        id={id}
        type={show ? "text" : "password"}
        value={value}
        onChange={onChange}
        autoComplete={autoComplete}
        required
        minLength={8}
        style={{ paddingRight: 52 }}
      />
      <button
        type="button"
        onClick={() => setShow((s) => !s)}
        aria-label={show ? "Hide password" : "Show password"}
        style={{
          position: "absolute",
          right: 4,
          top: 4,
          width: 40,
          height: 40,
          border: 0,
          background: "transparent",
          cursor: "pointer",
          color: "var(--muted)",
        }}
      >
        {show ? <EyeOff size={20} aria-hidden="true" /> : <Eye size={20} aria-hidden="true" />}
      </button>
    </div>
  );
}

export function AuthPage({ mode }) {
  const isRegister = mode === "register";
  const { login, register } = useAuth();
  const navigate = useNavigate();
  const { busy, error, setError, run } = useAction();

  const [role, setRole] = useState("farmer");
  const [form, setForm] = useState({
    name: "",
    email: "",
    password: "",
    location: "Lusaka",
    buyer_type: "trader",
  });
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));
  const [agreed, setAgreed] = useState(false);
  const [vehicle, setVehicle] = useState("motorbike");
  const [covers, setCovers] = useState([]);

  const submit = (e) => {
    e.preventDefault();
    if (isRegister && !agreed) {
      setError("Please tick the box to agree to the Terms of Use and the Privacy Policy.");
      return;
    }
    if (isRegister && role === "courier" && covers.length === 0) {
      setError("Choose at least one province you will deliver in.");
      return;
    }
    run(async () => {
      if (isRegister) {
        await register({
          accept_terms: true,
          terms_version: LEGAL_VERSION,
          email: form.email.trim(),
          password: form.password,
          name: form.name,
          role,
          location: form.location,
          buyer_type: role === "buyer" ? form.buyer_type : null,
          ...(role === "courier" ? { vehicle, covers } : {}),
        });
      } else {
        await login(form.email, form.password);
      }
      navigate("/app", { replace: true });
    });
  };

  return (
    <div className="authpage">
      <aside className="authside">
        <Photo name="farmers" scene="crate" alt="" />
        <blockquote>Sell what you grow, before it spoils.</blockquote>
      </aside>
      <div className="authform">
        <Logo />
        <h1>{isRegister ? "Join FarmLink" : "Welcome back"}</h1>
        <p className="sub">
          {isRegister ? "It is free. Choose what describes you." : "Log in to see your harvests and offers."}
        </p>

        <form onSubmit={submit} noValidate={false}>
          {isRegister && (
            <>
              <div className="role-choice" role="radiogroup" aria-label="I am a">
                <div>
                  <input type="radio" id="r-farmer" name="role" checked={role === "farmer"} onChange={() => setRole("farmer")} />
                  <label htmlFor="r-farmer">
                    <Tractor size={28} aria-hidden="true" />
                    Farmer
                    <small>I grow and sell</small>
                  </label>
                </div>
                <div>
                  <input type="radio" id="r-buyer" name="role" checked={role === "buyer"} onChange={() => setRole("buyer")} />
                  <label htmlFor="r-buyer">
                    <Store size={28} aria-hidden="true" />
                    Buyer
                    <small>I buy produce</small>
                  </label>
                </div>
                <div>
                  <input type="radio" id="r-courier" name="role" checked={role === "courier"} onChange={() => setRole("courier")} />
                  <label htmlFor="r-courier">
                    <Truck size={28} aria-hidden="true" />
                    Courier
                    <small>I deliver</small>
                  </label>
                </div>
              </div>

              <Field label={role === "farmer" ? "Your name or farm name" : role === "courier" ? "Your name or delivery business" : "Business or trading name"} htmlFor="name">
                <input id="name" value={form.name} onChange={set("name")} required maxLength={120} autoComplete="name" />
              </Field>
              {role === "buyer" && (
                <Field label="What kind of buyer are you?" htmlFor="btype">
                  <select id="btype" value={form.buyer_type} onChange={set("buyer_type")}>
                    {BUYER_TYPES.map((b) => (
                      <option key={b.value} value={b.value}>
                        {b.label}
                      </option>
                    ))}
                  </select>
                </Field>
              )}
              {role === "courier" && <CoverageFields vehicle={vehicle} covers={covers} onVehicle={setVehicle} onCovers={setCovers} />}
              <Field label="Where are you based?" htmlFor="loc">
                <input id="loc" list="places" value={form.location} onChange={set("location")} required maxLength={120} />
                <datalist id="places">
                  {PLACES.map((p) => (
                    <option key={p} value={p} />
                  ))}
                </datalist>
              </Field>
            </>
          )}

          <Field label="Email" htmlFor="email">
            <input id="email" type="email" value={form.email} onChange={set("email")} required autoComplete="email" inputMode="email" />
          </Field>
          <Field label="Password" htmlFor="pw" hint={isRegister ? "At least 8 characters." : undefined}>
            <PasswordInput id="pw" value={form.password} onChange={set("password")} autoComplete={isRegister ? "new-password" : "current-password"} />
          </Field>

          {isRegister && (
            <label className="check agree">
              <input id="accept" type="checkbox" checked={agreed} onChange={(e) => setAgreed(e.target.checked)} />
              <span>
                I am 18 or older and I agree to the{" "}
                <Link to="/terms" target="_blank" rel="noopener">Terms of Use</Link> and the{" "}
                <Link to="/privacy" target="_blank" rel="noopener">Privacy Policy</Link>, including that my information
                is stored on servers outside Zambia.
              </span>
            </label>
          )}

          {!isRegister && (
            <p className="alt" style={{ margin: "0 0 12px", textAlign: "right" }}>
              <Link to="/forgot">Forgot your password?</Link>
            </p>
          )}

          <ErrorNotice error={error} />

          <button type="submit" className="btn btn-block" disabled={busy}>
            {isRegister ? <UserPlus size={20} aria-hidden="true" /> : <LogIn size={20} aria-hidden="true" />}
            {busy ? "Please wait" : isRegister ? "Create my account" : "Log in"}
          </button>
        </form>

        <p className="alt">
          {isRegister ? (
            <>
              Already have an account? <Link to="/login">Log in</Link>
            </>
          ) : (
            <>
              New to FarmLink? <Link to="/register">Join free</Link>
            </>
          )}
        </p>
      </div>
    </div>
  );
}
