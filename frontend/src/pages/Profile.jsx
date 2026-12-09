import { Camera, MapPin, ShieldCheck, Trash2, UserRound } from "lucide-react";
import { useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api } from "../api";
import { useAuth } from "../auth";
import { Avatar, buyerTypeLabel, ErrorNotice, Field, Loading, Notice } from "../components/Common";
import LocationEditor from "../components/LocationEditor";
import { distanceText } from "../geo";
import { kg, money, shortDate } from "../format";
import { useAction, useLoad } from "../hooks";

const MAX_PICTURE = 2 * 1024 * 1024;
const PICTURE_TYPES = ["image/jpeg", "image/png", "image/webp"];

function memberSince(iso) {
  return new Date(iso).toLocaleDateString("en-GB", { month: "long", year: "numeric" });
}

/* ---------- picture: choose, replace or remove ---------- */

function PictureEditor({ profile, onChanged }) {
  const input = useRef(null);
  const { busy, error, setError, run } = useAction();
  const [confirmRemove, setConfirmRemove] = useState(false);

  const choose = (e) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    if (!PICTURE_TYPES.includes(file.type)) {
      setError("Please choose a JPEG, PNG or WebP picture.");
      return;
    }
    if (file.size > MAX_PICTURE) {
      setError("That picture is too large. Please choose one under 2 MB.");
      return;
    }
    run(async () => {
      await api("/profiles/me/picture", { method: "POST", file });
      await onChanged();
    });
  };

  const remove = () =>
    run(async () => {
      await api("/profiles/me/picture", { method: "DELETE" });
      setConfirmRemove(false);
      await onChanged();
    });

  return (
    <div className="picedit">
      <Avatar name={profile.name} src={profile.picture_url} size={96} />
      <div>
        <div className="actions">
          <input
            ref={input}
            id="picture"
            type="file"
            accept="image/jpeg,image/png,image/webp"
            className="sr-only"
            onChange={choose}
          />
          <button type="button" className="btn btn-small btn-quiet" disabled={busy} onClick={() => input.current.click()}>
            <Camera size={18} aria-hidden="true" />
            {profile.picture_url ? "Change picture" : "Add a picture"}
          </button>
          {profile.picture_url && !confirmRemove && (
            <button type="button" className="btn btn-small btn-quiet" disabled={busy} onClick={() => setConfirmRemove(true)}>
              <Trash2 size={18} aria-hidden="true" />
              Remove
            </button>
          )}
        </div>
        {confirmRemove && (
          <div className="actions" role="group" aria-label="Confirm removing your picture">
            <span>Remove your picture?</span>
            <button type="button" className="btn btn-danger btn-small" disabled={busy} onClick={remove}>
              Yes, remove it
            </button>
            <button type="button" className="btn btn-quiet btn-small" onClick={() => setConfirmRemove(false)}>
              Keep it
            </button>
          </div>
        )}
        <p className="hint">JPEG, PNG or WebP, up to 2 MB. We remove any location data hidden in the photo.</p>
        {busy && <p className="hint">Saving</p>}
        {error && (
          <div role="alert" style={{ color: "var(--tomato)" }}>
            {error}
          </div>
        )}
      </div>
    </div>
  );
}

/* ---------- my profile (private view, editable) ---------- */

export function MyProfile() {
  const { refreshUser } = useAuth();
  const { data, error, loading, reload } = useLoad(() => api("/profiles/me"));

  // Only show the loading screen the first time. Reloading after a picture change
  // must not rebuild the form, or text typed but not yet saved would be lost.
  if (loading && !data) return <Loading text="Loading your profile" />;
  if (error && !data) return <ErrorNotice error={error} retry={reload} />;
  return <MyProfileForm key={data.id} profile={data} reload={reload} refreshUser={refreshUser} />;
}

function MyProfileForm({ profile, reload, refreshUser }) {
  const { busy, error, run } = useAction();
  const [saved, setSaved] = useState(false);
  const [f, setF] = useState({ name: profile.name, description: profile.description });
  const set = (k) => (e) => {
    setSaved(false);
    setF((x) => ({ ...x, [k]: e.target.value }));
  };

  const afterPicture = async () => {
    await refreshUser();
    reload();
  };

  const submit = (e) => {
    e.preventDefault();
    run(async () => {
      await api("/profiles/me", { method: "PUT", json: f });
      await refreshUser();
      setSaved(true);
    });
  };

  return (
    <div className="formcard">
      <div className="pagehead">
        <div>
          <h1>Your profile</h1>
          <p>This is what other people on FarmLink see about you.</p>
        </div>
        <Link to={`/app/people/${profile.id}`} className="btn btn-quiet btn-small">
          See how others see it
        </Link>
      </div>

      <PictureEditor profile={profile} onChanged={afterPicture} />

      <form onSubmit={submit}>
        <Field label={profile.role === "farmer" ? "Your name or farm name" : "Your name or business name"} htmlFor="pname">
          <input id="pname" value={f.name} onChange={set("name")} required maxLength={120} />
        </Field>
        <Field
          label="About you"
          htmlFor="pdesc"
          hint={`${f.description.length} of 500 characters. Say what you grow or what you buy.`}
        >
          <textarea id="pdesc" rows={4} value={f.description} onChange={set("description")} maxLength={500} />
        </Field>

        <div className="privacy-note">
          <ShieldCheck size={20} aria-hidden="true" />
          <span>
            Your email <b>{profile.email}</b> is private. Other people never see it.
          </span>
        </div>

        <ErrorNotice error={error} />
        {saved && (
          <Notice kind="good" title="Profile saved">
            <p>Your changes are live.</p>
          </Notice>
        )}
        <button className="btn" type="submit" disabled={busy}>
          {busy ? "Saving" : "Save profile"}
        </button>
      </form>

      <h2 className="sect">{profile.role === "farmer" ? "Where your farm is" : "Where your business is"}</h2>
      <LocationEditor role={profile.role} />
    </div>
  );
}

/* ---------- someone's public profile ---------- */

export function PublicProfile() {
  const { id } = useParams();
  const { data, error, loading, reload } = useLoad(() => api(`/profiles/${Number(id)}`), [id]);

  if (loading) return <Loading text="Loading profile" />;
  if (error) return <ErrorNotice error={error} retry={reload} />;

  const p = data;
  const isFarmer = p.role === "farmer";
  return (
    <>
      <div className="profilehead card">
        <Avatar name={p.name} src={p.picture_url} size={88} />
        <div>
          <h1>{p.name}</h1>
          <p className="meta">
            <UserRound size={16} className="icon" aria-hidden="true" />
            {isFarmer ? "Farmer" : p.role === "courier" ? "Courier" : buyerTypeLabel(p.buyer_type)}
            {" · "}
            <MapPin size={16} className="icon" aria-hidden="true" />
            {p.district ? `${p.district}, ${p.province}` : p.location}
          </p>
          <p className="meta">
            {p.distance_km !== null ? (
              <b>{distanceText(p.distance_km)} from you</b>
            ) : (
              <>
                Distance unknown. <Link to="/app/profile">Set your location</Link> and ask them to do the same to see it.
              </>
            )}
          </p>
          <p className="meta">
            Member since {memberSince(p.member_since)}
            {" · "}
            {p.verification_status === "verified" ? (
              <span className="verified">
                <ShieldCheck size={16} aria-hidden="true" /> Verified
              </span>
            ) : (
              "Not yet verified"
            )}
          </p>
        </div>
      </div>

      <h2 className="sect">About</h2>
      <div className="card">
        {p.description ? <p style={{ whiteSpace: "pre-wrap" }}>{p.description}</p> : <p className="meta">No description yet.</p>}
      </div>

      {isFarmer && (
        <>
          <h2 className="sect">Coming harvests</h2>
          {p.listings.length === 0 ? (
            <div className="empty">
              <h3>No upcoming harvests</h3>
              <p>This farmer has not listed a harvest that is still to come.</p>
            </div>
          ) : (
            <div className="stack">
              {p.listings.map((l, i) => (
                <article className="card" key={i}>
                  <h3>
                    {kg(l.quantity_kg)} {l.crop}
                  </h3>
                  <div className="meta">
                    {l.location}, ready {shortDate(l.expected_date)}, asking {money(l.asking_price_per_kg)} per kg
                  </div>
                </article>
              ))}
            </div>
          )}
        </>
      )}
    </>
  );
}
