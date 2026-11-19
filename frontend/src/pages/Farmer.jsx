import { ArrowLeft, ChevronRight, MapPin, PackagePlus, Scale, Send, TriangleAlert, CircleCheck, Recycle } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "../api";
import HarvestBar from "../components/HarvestBar";
import OfferCard from "../components/OfferCard";
import { buyerTypeShort, CROPS, CropIcon, ErrorNotice, Field, Loading, Notice, PLACES } from "../components/Common";
import { kg, money, shortDate, titleCase, todayISO, whenText } from "../format";
import { sumStatuses } from "../bar";
import { useAction, useLoad } from "../hooks";

/* ---------- home: everything at a glance ---------- */

export function FarmerHome() {
  const { data, error, loading, reload } = useLoad(() => api("/dashboard"));

  if (loading) return <Loading text="Loading your harvests" />;
  if (error) return <ErrorNotice error={error} retry={reload} />;

  const items = data.harvests;
  const season = sumStatuses(items.map((i) => i.status));

  return (
    <>
      <div className="pagehead">
        <div>
          <h1>Your harvests</h1>
          <p>See where every kilogram stands.</p>
        </div>
        <Link to="/app/harvests/new" className="btn">
          <PackagePlus size={20} aria-hidden="true" />
          Add a harvest
        </Link>
      </div>

      {items.length === 0 ? (
        <div className="empty">
          <CropIcon crop="tomatoes" size={28} />
          <h3>No harvests yet</h3>
          <p>Tell us what you expect to harvest. We will show you who wants to buy it.</p>
          <Link to="/app/harvests/new" className="btn">
            Add my first harvest
          </Link>
        </div>
      ) : (
        <>
          <div className="tiles">
            <div className="tile">
              <div className="lab">
                <Scale size={16} aria-hidden="true" /> Expected
              </div>
              <div className="num">{kg(data.total_expected_kg)}</div>
            </div>
            <div className="tile good">
              <div className="lab">
                <CircleCheck size={16} aria-hidden="true" /> Confirmed by buyers
              </div>
              <div className="num">{kg(data.total_confirmed_kg)}</div>
            </div>
            <div className={`tile ${season.unplaced_kg > 0 ? "warn" : ""}`}>
              <div className="lab">
                <TriangleAlert size={16} aria-hidden="true" /> Still has no buyer
              </div>
              <div className="num">{kg(season.unplaced_kg)}</div>
            </div>
          </div>

          {data.confirmed_to_alternatives_kg > 0 && (
            <Notice kind="good" title={`${kg(data.confirmed_to_alternatives_kg)} kept out of the bin`}>
              <p>
                Confirmed by processors and community kitchens. This only counts what a buyer has agreed to take.
              </p>
            </Notice>
          )}

          <h2 className="sect">All harvests</h2>
          <div className="stack">
            {items.map(({ harvest, status }) => (
              <Link key={harvest.id} to={`/app/harvests/${harvest.id}`} style={{ textDecoration: "none", color: "inherit", display: "block" }}>
                <article className="card">
                  <div className="cardhead">
                    <CropIcon crop={harvest.crop} />
                    <div>
                      <h3>
                        {kg(harvest.quantity_kg)} {harvest.crop}
                      </h3>
                      <div className="meta">
                        {harvest.location}, {whenText(harvest.expected_date)} ({shortDate(harvest.expected_date)})
                      </div>
                    </div>
                    <div className="end">
                      <ChevronRight size={22} aria-hidden="true" />
                    </div>
                  </div>
                  <HarvestBar status={status} small legend={false} />
                  <p className="meta" style={{ marginTop: 8, color: "var(--muted)" }}>
                    {status.confirmed_kg > 0 ? `${kg(status.confirmed_kg)} confirmed. ` : ""}
                    {status.unplaced_kg > 0 ? (
                      <strong style={{ color: "var(--tomato)" }}>{kg(status.unplaced_kg)} has no buyer yet.</strong>
                    ) : status.needs_attention_kg > 0 ? (
                      "Every kilogram has a suggested buyer."
                    ) : (
                      "Everything is confirmed."
                    )}
                  </p>
                </article>
              </Link>
            ))}
          </div>
        </>
      )}
    </>
  );
}

/* ---------- add a harvest ---------- */

export function NewHarvest() {
  const navigate = useNavigate();
  const { busy, error, run } = useAction();
  const [f, setF] = useState({ crop: "tomatoes", quantity_kg: "", expected_date: "", asking_price_per_kg: "", location: "Chongwe" });
  const set = (k) => (e) => setF((x) => ({ ...x, [k]: e.target.value }));

  const submit = (e) => {
    e.preventDefault();
    run(async () => {
      const created = await api("/harvests", {
        method: "POST",
        json: {
          crop: f.crop,
          quantity_kg: Number(f.quantity_kg),
          expected_date: f.expected_date,
          asking_price_per_kg: f.asking_price_per_kg === "" ? "0" : f.asking_price_per_kg,
          location: f.location,
        },
      });
      navigate(`/app/harvests/${created.id}`);
    });
  };

  return (
    <div className="formcard">
      <Link to="/app" className="back">
        <ArrowLeft size={18} aria-hidden="true" /> Back
      </Link>
      <div className="pagehead">
        <div>
          <h1>Add a harvest</h1>
          <p>What will you have ready, and when?</p>
        </div>
      </div>
      <form onSubmit={submit}>
        <Field label="Crop" htmlFor="crop" hint="Pick one or type your own.">
          <input id="crop" list="crops" value={f.crop} onChange={set("crop")} required maxLength={60} />
          <datalist id="crops">
            {CROPS.map((c) => (
              <option key={c} value={c} />
            ))}
          </datalist>
        </Field>
        <div className="field-row">
          <Field label="How many kilograms?" htmlFor="qty">
            <input id="qty" type="number" min="1" step="1" inputMode="numeric" value={f.quantity_kg} onChange={set("quantity_kg")} required placeholder="500" />
          </Field>
          <Field label="Price you want (K per kg)" htmlFor="price">
            <input id="price" type="number" min="0" step="0.5" inputMode="decimal" value={f.asking_price_per_kg} onChange={set("asking_price_per_kg")} placeholder="18" />
          </Field>
        </div>
        <div className="field-row">
          <Field label="Ready on" htmlFor="date">
            <input id="date" type="date" min={todayISO()} value={f.expected_date} onChange={set("expected_date")} required />
          </Field>
          <Field label="Where is it?" htmlFor="loc">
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
          <PackagePlus size={20} aria-hidden="true" />
          {busy ? "Saving" : "Save and find buyers"}
        </button>
      </form>
    </div>
  );
}

/* ---------- one harvest: status, suggestions, offers ---------- */

function Suggestion({ s, harvestId, alreadyOffered, onSent }) {
  const [qty, setQty] = useState(String(s.quantity_kg));
  const { busy, error, setError, run } = useAction();

  const send = () => {
    const n = Number(qty);
    if (!Number.isInteger(n) || n < 1) {
      setError("Enter a whole number of kilograms.");
      return;
    }
    run(async () => {
      await api("/offers", { method: "POST", json: { harvest_id: harvestId, demand_id: s.demand_id, quantity_kg: n } });
      onSent();
    });
  };

  return (
    <div className="suggest">
      <div>
        <div className="name">
          <Link to={`/app/people/${s.buyer_id}`}>{s.buyer_name}</Link>
        </div>
        <div className="detail">
          {titleCase(buyerTypeShort(s.buyer_type))}, wants {kg(s.quantity_kg)} at{" "}
          {s.price_per_kg > 0 ? `${money(s.price_per_kg)} per kg` : "no payment (donation)"}
        </div>
        {error && (
          <div role="alert" style={{ color: "var(--tomato)", fontSize: 15, marginTop: 4 }}>
            {error}
          </div>
        )}
      </div>
      {alreadyOffered ? (
        <span className="pill pill-pending">Offer sent</span>
      ) : (
        <div className="send">
          <label htmlFor={`o${s.demand_id}`} className="sr-only">
            Kilograms to offer {s.buyer_name}
          </label>
          <input id={`o${s.demand_id}`} type="number" min="1" inputMode="numeric" value={qty} onChange={(e) => setQty(e.target.value)} />
          <button type="button" className="btn btn-small" disabled={busy} onClick={send}>
            <Send size={16} aria-hidden="true" />
            Offer
          </button>
        </div>
      )}
    </div>
  );
}

export function HarvestDetail() {
  const { id } = useParams();
  const hid = Number(id);
  const state = useLoad(() => Promise.all([api(`/harvests/${hid}/status`), api("/offers")]), [hid]);

  if (state.loading) return <Loading text="Loading this harvest" />;
  if (state.error) return <ErrorNotice error={state.error} retry={state.reload} />;

  const [detail, allOffers] = state.data;
  const { harvest, status, market_suggestions, alternative_suggestions } = detail;
  const offers = allOffers.filter((o) => o.harvest_id === hid);
  const pendingDemandIds = new Set(offers.filter((o) => o.status === "pending").map((o) => o.demand_id));

  return (
    <>
      <Link to="/app" className="back">
        <ArrowLeft size={18} aria-hidden="true" /> All harvests
      </Link>
      <div className="pagehead">
        <div>
          <h1>
            {kg(harvest.quantity_kg)} {harvest.crop}
          </h1>
          <p>
            <MapPin size={16} className="icon" aria-hidden="true" /> {harvest.location}, {whenText(harvest.expected_date)} (
            {shortDate(harvest.expected_date)}), asking {money(harvest.asking_price_per_kg)} per kg
          </p>
        </div>
      </div>

      <div className="card">
        <HarvestBar status={status} />
      </div>

      {status.unplaced_kg > 0 ? (
        <Notice kind="warn" title={`${kg(status.unplaced_kg)} has no buyer yet`}>
          <p>
            Fresh produce spoils fast. Offer it to the buyers below, or tell us when you have more places to sell. New
            buyers appear here as they join.
          </p>
        </Notice>
      ) : status.surplus_kg > 0 ? (
        <Notice kind="warn" title={`${kg(status.surplus_kg)} is beyond what market buyers want`}>
          <p>It has a suggested place with a processor or community kitchen. Send an offer to lock it in.</p>
        </Notice>
      ) : status.available_kg > 0 ? (
        <Notice kind="good" title="Buyers want everything that is left">
          <p>Send offers to turn these suggestions into confirmed orders.</p>
        </Notice>
      ) : null}

      {market_suggestions.length > 0 && (
        <>
          <h2 className="sect">Buyers who want {harvest.crop}</h2>
          <div className="card">
            {market_suggestions.map((s) => (
              <Suggestion key={s.demand_id} s={s} harvestId={hid} alreadyOffered={pendingDemandIds.has(s.demand_id)} onSent={state.reload} />
            ))}
          </div>
        </>
      )}

      {alternative_suggestions.length > 0 && (
        <>
          <h2 className="sect">
            <Recycle size={22} className="icon" aria-hidden="true" /> Places for the extra
          </h2>
          <div className="card">
            {alternative_suggestions.map((s) => (
              <Suggestion key={s.demand_id} s={s} harvestId={hid} alreadyOffered={pendingDemandIds.has(s.demand_id)} onSent={state.reload} />
            ))}
          </div>
        </>
      )}

      {market_suggestions.length === 0 && alternative_suggestions.length === 0 && status.available_kg > 0 && (
        <div className="empty" style={{ marginTop: 16 }}>
          <h3>No buyers for {harvest.crop} yet</h3>
          <p>As buyers post what they need, they will show up here.</p>
        </div>
      )}

      {offers.length > 0 && (
        <>
          <h2 className="sect">Offers for this harvest</h2>
          <div className="stack">
            {offers.map((o) => (
              <OfferCard key={o.id} offer={o} role="farmer" onChanged={state.reload} />
            ))}
          </div>
        </>
      )}
    </>
  );
}
