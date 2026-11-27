import { ArrowLeft, ChevronRight, ImagePlus, MapPin, PackagePlus, Pencil, Scale, Send, Trash2, TriangleAlert, CircleCheck, Recycle, X } from "lucide-react";
import { useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, mediaUrl } from "../api";
import ListingForm, { toBody, toForm } from "../components/ListingForm";
import HarvestBar from "../components/HarvestBar";
import OfferCard from "../components/OfferCard";
import { buyerTypeShort, CropIcon, ErrorNotice, Loading, Notice } from "../components/Common";
import { kg, money, priceText, qty, shortDate, STATUS_TEXT, titleCase, whenText } from "../format";
import { sumStatuses } from "../bar";
import { useAction, useLoad } from "../hooks";
import EnquiryCard from "../components/EnquiryCard";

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
                        {qty(harvest.quantity_kg, harvest.unit)} {harvest.crop}
                      </h3>
                      <div className="meta">
                        {harvest.location}, {whenText(harvest.expected_date)} ({shortDate(harvest.expected_date)})
                        {" · "}
                        <span className={`lstatus st-${harvest.status}`}>{STATUS_TEXT[harvest.status]}</span>
                      </div>
                    </div>
                    <div className="end">
                      <ChevronRight size={22} aria-hidden="true" />
                    </div>
                  </div>
                  {harvest.unit === "kg" ? (
                  <HarvestBar status={status} small legend={false} />
                  ) : null}
                  {harvest.unit !== "kg" ? (
                    <p className="meta" style={{ marginTop: 8 }}>
                      {qty(harvest.available_quantity, harvest.unit)} still available. Buyers contact you from the marketplace.
                    </p>
                  ) : (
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
                  )}
                </article>
              </Link>
            ))}
          </div>
        </>
      )}
    </>
  );
}

/* ---------- add and edit a listing ---------- */

export function NewHarvest() {
  const navigate = useNavigate();
  const { busy, error, run } = useAction();
  const submit = (f) =>
    run(async () => {
      const created = await api("/harvests", { method: "POST", json: toBody(f) });
      navigate(`/app/harvests/${created.id}`);
    });

  return (
    <div className="formcard">
      <Link to="/app" className="back">
        <ArrowLeft size={18} aria-hidden="true" /> Back
      </Link>
      <div className="pagehead">
        <div>
          <h1>Add a harvest</h1>
          <p>What will you have ready, and when? You can add photos on the next page.</p>
        </div>
      </div>
      <ListingForm submitLabel="Save and find buyers" busy={busy} error={error} onSubmit={submit} />
    </div>
  );
}

export function EditHarvest() {
  const { id } = useParams();
  const navigate = useNavigate();
  const state = useLoad(() => api(`/harvests/${id}`), [id]);
  const { busy, error, run } = useAction();

  if (state.loading && !state.data) return <Loading text="Opening your listing" />;
  if (state.error) return <ErrorNotice error={state.error} retry={state.reload} />;
  const harvest = state.data;
  // Some of it is already promised to buyers (by offer or enquiry), so the product and unit are fixed.
  const locked = harvest.available_quantity < harvest.quantity_kg;

  const submit = (f) =>
    run(async () => {
      await api(`/harvests/${harvest.id}`, { method: "PUT", json: toBody(f, { editing: true }) });
      navigate(`/app/harvests/${harvest.id}`);
    });

  return (
    <div className="formcard">
      <Link to={`/app/harvests/${harvest.id}`} className="back">
        <ArrowLeft size={18} aria-hidden="true" /> Back
      </Link>
      <div className="pagehead">
        <div>
          <h1>Edit listing</h1>
          <p>Changes show to buyers straight away.</p>
        </div>
      </div>
      <ListingForm initial={toForm(harvest)} locked={locked} submitLabel="Save changes" busy={busy} error={error} onSubmit={submit} />
    </div>
  );
}

/** Up to four photos. Each is re-saved on the server without its hidden location data. */
function PhotoManager({ harvest, onChanged }) {
  const { busy, error, run } = useAction();
  const input = useRef(null);
  const full = harvest.images.length >= 4;

  const add = (e) => {
    const file = e.target.files?.[0];
    e.target.value = "";
    if (!file) return;
    run(async () => {
      await api(`/harvests/${harvest.id}/images`, { method: "POST", file });
      onChanged();
    });
  };
  const [removing, setRemoving] = useState(null); // photo waiting for a yes
  const remove = (img) => run(async () => {
    await api(`/harvests/${harvest.id}/images/${img.id}`, { method: "DELETE" });
    setRemoving(null);
    onChanged();
  });

  return (
    <section className="card" aria-labelledby="photos-h">
      <h2 id="photos-h" className="sect" style={{ marginTop: 0 }}>
        <ImagePlus size={22} className="icon" aria-hidden="true" /> Photos
      </h2>
      <p className="meta">Buyers trust listings with photos. Up to 4, each under 2 MB.</p>
      {harvest.images.length > 0 && (
        <ul className="thumbs">
          {harvest.images.map((img, i) => (
            <li key={img.id}>
              <img src={mediaUrl(img.url)} alt={`${harvest.crop}, photo ${i + 1}`} loading="lazy" />
              <button type="button" className="thumb-x" onClick={() => setRemoving(img)} disabled={busy} aria-label={`Remove photo ${i + 1}`}>
                <X size={16} aria-hidden="true" />
              </button>
            </li>
          ))}
        </ul>
      )}
      {removing && (
        <div className="notice notice-warn" role="alertdialog" aria-label="Remove this photo?">
          <p>Remove this photo? This cannot be undone.</p>
          <div className="actions">
            <button type="button" className="btn btn-danger btn-small" disabled={busy} onClick={() => remove(removing)}>
              Yes, remove it
            </button>
            <button type="button" className="btn btn-quiet btn-small" onClick={() => setRemoving(null)}>
              Keep it
            </button>
          </div>
        </div>
      )}
      <ErrorNotice error={error} />
      <input ref={input} type="file" accept="image/jpeg,image/png,image/webp" className="sr-only" id="photo-in" onChange={add} />
      <button type="button" className="btn btn-quiet btn-small" disabled={busy || full} onClick={() => input.current?.click()}>
        <ImagePlus size={18} aria-hidden="true" />
        {busy ? "Working" : full ? "4 of 4 photos added" : "Add a photo"}
      </button>
    </section>
  );
}

function DeleteListing({ harvest }) {
  const navigate = useNavigate();
  const { busy, error, run } = useAction();
  const [sure, setSure] = useState(false);
  const go = () =>
    run(async () => {
      await api(`/harvests/${harvest.id}`, { method: "DELETE" });
      navigate("/app");
    });
  return (
    <div style={{ marginTop: 24 }}>
      <ErrorNotice error={error} />
      {sure ? (
        <div className="card">
          <p>
            <b>Delete this listing and its photos?</b> This cannot be undone.
          </p>
          <div className="cta">
            <button type="button" className="btn btn-danger btn-small" onClick={go} disabled={busy}>
              <Trash2 size={18} aria-hidden="true" /> {busy ? "Deleting" : "Yes, delete it"}
            </button>
            <button type="button" className="btn btn-quiet btn-small" onClick={() => setSure(false)}>
              Keep it
            </button>
          </div>
        </div>
      ) : (
        <button type="button" className="btn btn-quiet btn-small" onClick={() => setSure(true)}>
          <Trash2 size={18} aria-hidden="true" /> Delete listing
        </button>
      )}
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
  const state = useLoad(() => Promise.all([api(`/harvests/${hid}/status`), api("/offers"), api(`/enquiries?listing_id=${hid}`)]), [hid]);

  if (state.loading && !state.data) return <Loading text="Loading this harvest" />;
  if (state.error) return <ErrorNotice error={state.error} retry={state.reload} />;

  const [detail, allOffers, enquiryList] = state.data;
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
            {qty(harvest.quantity_kg, harvest.unit)} {harvest.crop}
          </h1>
          <p>
            <MapPin size={16} className="icon" aria-hidden="true" /> {harvest.location}, {whenText(harvest.expected_date)} (
            {shortDate(harvest.expected_date)}), asking {priceText(harvest.asking_price_per_kg, harvest.unit)}
          </p>
          <p className="meta">
            <span className={`lstatus st-${harvest.status}`}>{STATUS_TEXT[harvest.status]}</span>
            {" · "}
            {qty(harvest.available_quantity, harvest.unit)} still available
            {harvest.minimum_order ? ` · minimum order ${qty(harvest.minimum_order, harvest.unit)}` : ""}
          </p>
        </div>
        <Link to={`/app/harvests/${harvest.id}/edit`} className="btn btn-quiet">
          <Pencil size={18} aria-hidden="true" /> Edit
        </Link>
      </div>

      {harvest.description && <p className="listing-desc">{harvest.description}</p>}

      <PhotoManager harvest={harvest} onChanged={state.reload} />

      {enquiryList.length > 0 && (
        <>
          <h2 className="sect">Enquiries for this listing</h2>
          <div className="stack">
            {enquiryList.map((e) => (
              <EnquiryCard
                key={e.id}
                enquiry={e}
                role="farmer"
                onChanged={() => {
                  state.reload();
                  window.dispatchEvent(new Event("enquiries:changed"));
                }}
              />
            ))}
          </div>
        </>
      )}

      {harvest.unit !== "kg" ? (
        <Notice kind="good" title="Listed in the marketplace">
          <p>
            This is sold by the {harvest.unit}, so automatic buyer matching does not apply. Buyers can see it in the
            marketplace and contact you.
          </p>
        </Notice>
      ) : (
      <>
      <div className="card" style={{ marginTop: 16 }}>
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
      )}

      <DeleteListing harvest={harvest} />
    </>
  );
}
