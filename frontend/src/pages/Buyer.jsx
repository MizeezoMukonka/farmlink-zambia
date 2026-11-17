import { ArrowLeft, ClipboardList, MapPin } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api";
import { CROPS, CropIcon, ErrorNotice, Field, Loading, PLACES } from "../components/Common";
import { kg, money, shortDate, todayISO } from "../format";
import { useAction, useLoad } from "../hooks";

export function BuyerHome() {
  const { data, error, loading, reload } = useLoad(() => api("/demands/mine"));
  const closer = useAction();

  if (loading) return <Loading text="Loading your demand" />;
  if (error) return <ErrorNotice error={error} retry={reload} />;

  const close = (id) =>
    closer.run(async () => {
      await api(`/demands/${id}/close`, { method: "POST" });
      reload();
    });

  return (
    <>
      <div className="pagehead">
        <div>
          <h1>What you want to buy</h1>
          <p>Farmers see this and send you offers.</p>
        </div>
        <Link to="/app/demands/new" className="btn">
          <ClipboardList size={20} aria-hidden="true" />
          Add demand
        </Link>
      </div>
      <ErrorNotice error={closer.error} />

      {data.length === 0 ? (
        <div className="empty">
          <CropIcon crop="tomatoes" size={28} />
          <h3>You have not posted any demand</h3>
          <p>Say what you need, how much, and the price you will pay. Farmers growing it will find you.</p>
          <Link to="/app/demands/new" className="btn">
            Post what I need
          </Link>
        </div>
      ) : (
        <div className="stack">
          {data.map((d) => {
            const confirmed = d.quantity_kg - d.remaining_kg;
            const open = d.is_open;
            return (
              <article className="card" key={d.id}>
                <div className="cardhead">
                  <CropIcon crop={d.crop} />
                  <div>
                    <h3>
                      {kg(d.quantity_kg)} {d.crop}
                    </h3>
                    <div className="meta">
                      <MapPin size={14} className="icon" aria-hidden="true" /> {d.location}, needed by {shortDate(d.needed_by)}, paying{" "}
                      {money(d.price_per_kg)} per kg
                    </div>
                  </div>
                  <div className="end">
                    <span className={`pill ${open ? "pill-confirmed" : "pill-cancelled"}`}>{open ? "Open" : "Closed"}</span>
                  </div>
                </div>
                <p>
                  <strong>{kg(confirmed)}</strong> confirmed, <strong>{kg(d.remaining_kg)}</strong> still wanted.
                </p>
                {open && (
                  <div className="actions">
                    <button type="button" className="btn btn-quiet btn-small" disabled={closer.busy} onClick={() => close(d.id)}>
                      Stop taking offers
                    </button>
                  </div>
                )}
              </article>
            );
          })}
        </div>
      )}
    </>
  );
}

export function NewDemand() {
  const navigate = useNavigate();
  const { busy, error, run } = useAction();
  const [f, setF] = useState({ crop: "tomatoes", quantity_kg: "", price_per_kg: "", needed_by: "", location: "Lusaka" });
  const set = (k) => (e) => setF((x) => ({ ...x, [k]: e.target.value }));

  const submit = (e) => {
    e.preventDefault();
    run(async () => {
      await api("/demands", {
        method: "POST",
        json: {
          crop: f.crop,
          quantity_kg: Number(f.quantity_kg),
          price_per_kg: f.price_per_kg === "" ? "0" : f.price_per_kg,
          needed_by: f.needed_by,
          location: f.location,
        },
      });
      navigate("/app");
    });
  };

  return (
    <div className="formcard">
      <Link to="/app" className="back">
        <ArrowLeft size={18} aria-hidden="true" /> Back
      </Link>
      <div className="pagehead">
        <div>
          <h1>What do you need?</h1>
          <p>Farmers growing it will see this and send offers.</p>
        </div>
      </div>
      <form onSubmit={submit}>
        <Field label="Crop" htmlFor="crop">
          <input id="crop" list="crops" value={f.crop} onChange={set("crop")} required maxLength={60} />
          <datalist id="crops">
            {CROPS.map((c) => (
              <option key={c} value={c} />
            ))}
          </datalist>
        </Field>
        <div className="field-row">
          <Field label="How many kilograms?" htmlFor="qty">
            <input id="qty" type="number" min="1" step="1" inputMode="numeric" value={f.quantity_kg} onChange={set("quantity_kg")} required placeholder="100" />
          </Field>
          <Field label="Price you will pay (K per kg)" htmlFor="price" hint="Use 0 if you take donations only.">
            <input id="price" type="number" min="0" step="0.5" inputMode="decimal" value={f.price_per_kg} onChange={set("price_per_kg")} placeholder="16" />
          </Field>
        </div>
        <div className="field-row">
          <Field label="Needed by" htmlFor="date">
            <input id="date" type="date" min={todayISO()} value={f.needed_by} onChange={set("needed_by")} required />
          </Field>
          <Field label="Where to deliver" htmlFor="loc">
            <input id="loc" list="places" value={f.location} onChange={set("location")} required maxLength={120} />
            <datalist id="places">
              {PLACES.map((p) => (
                <option key={p} value={p} />
              ))}
            </datalist>
          </Field>
        </div>
        <ErrorNotice error={error} />
        <button className="btn" type="submit" disabled={busy}>
          <ClipboardList size={20} aria-hidden="true" />
          {busy ? "Saving" : "Post my demand"}
        </button>
      </form>
    </div>
  );
}
