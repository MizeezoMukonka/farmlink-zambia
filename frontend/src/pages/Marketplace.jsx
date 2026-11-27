import { ArrowLeft, MapPin, MessageSquareText, Search, ShieldCheck, SlidersHorizontal } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, mediaUrl } from "../api";
import { useAuth } from "../auth";
import EnquiryCard from "../components/EnquiryCard";
import { Avatar, ErrorNotice, Field, Loading, Notice } from "../components/Common";
import { distanceText } from "../geo";
import { priceText, qty, shortDate, STATUS_TEXT, whenText } from "../format";
import { useAction, useCatalog, useLoad } from "../hooks";

/** The public marketplace returns a shorter record. Give it the same shape so one card shows both. */
function fromPublic(l) {
  return {
    ...l,
    quantity: l.available_quantity,
    distance_km: null,
    seller: {
      id: null,
      name: l.seller_name,
      picture_url: null,
      province: l.province,
      district: l.district,
      location: l.district || l.province || "",
      verification_status: "unverified",
    },
  };
}

const SORTS = [
  { value: "newest", label: "Newest first" },
  { value: "price_low", label: "Price: low to high" },
  { value: "price_high", label: "Price: high to low" },
  { value: "ready_soon", label: "Ready soonest" },
  { value: "nearest", label: "Nearest first" },
];
const RADII = ["", "25", "50", "100", "200"];
const BLANK = { q: "", category: "", farm_province: "", min_price: "", max_price: "", min_quantity: "", radius_km: "", sort: "newest", availability: "available" };

// Visitors without an account cannot search by distance or quantity.
const SIGNED_IN_ONLY = ["radius_km", "min_quantity", "availability"];

function toParams(c, offset, publicMode = false) {
  const q = new URLSearchParams({ limit: "12", offset: String(offset) });
  Object.entries(c).forEach(([k, v]) => {
    if (publicMode && SIGNED_IN_ONLY.includes(k)) return;
    if (String(v).trim() !== "") q.set(k, String(v).trim());
  });
  return q;
}

export default function Marketplace({ publicMode = false }) {
  const base = publicMode ? "/marketplace" : "/app/marketplace";
  const endpoint = publicMode ? "/public/listings" : "/marketplace/listings";
  const shape = publicMode ? fromPublic : (x) => x;
  const catalog = useCatalog();
  const areas = useLoad(() => api("/locations/areas"));
  const [form, setForm] = useState(BLANK);
  const [criteria, setCriteria] = useState(BLANK);
  const [showFilters, setShowFilters] = useState(false);
  const [st, setSt] = useState({ results: [], total: 0, area: null, loading: true, more: false, error: "" });
  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));

  useEffect(() => {
    let stale = false;
    setSt((s) => ({ ...s, loading: true, error: "" }));
    api(`${endpoint}?${toParams(criteria, 0, publicMode)}`)
      .then((d) => !stale && setSt({ results: d.results.map(shape), total: d.total, area: d.search_area, loading: false, more: false, error: "" }))
      .catch((e) => !stale && setSt({ results: [], total: 0, area: null, loading: false, more: false, error: e.message }));
    return () => {
      stale = true;
    };
  }, [criteria]);

  const more = useCallback(async () => {
    setSt((s) => ({ ...s, more: true }));
    try {
      const d = await api(`${endpoint}?${toParams(criteria, st.results.length, publicMode)}`);
      setSt((s) => ({ ...s, results: [...s.results, ...d.results.map(shape)], more: false }));
    } catch (e) {
      setSt((s) => ({ ...s, more: false, error: e.message }));
    }
  }, [criteria, st.results.length, endpoint, publicMode]);

  const submit = (e) => {
    e.preventDefault();
    setCriteria(form);
  };
  const reset = () => {
    setForm(BLANK);
    setCriteria(BLANK);
  };
  const needsPlace = (form.radius_km || form.sort === "nearest") && st.error.includes("location");

  return (
    <>
      <div className="pagehead">
        <div>
          <h1>Marketplace</h1>
          <p>{publicMode ? "Fresh produce from farmers across Zambia. Join free to ask a farmer to sell to you." : "Fresh produce from farmers across Zambia."}</p>
        </div>
      </div>

      <form className="card searchcard" onSubmit={submit} role="search">
        <div className="field-row">
          <Field label="Search produce" htmlFor="mq">
            <input id="mq" value={form.q} onChange={set("q")} maxLength={60} placeholder="tomatoes, goats, beans" />
          </Field>
          <Field label="Sort by" htmlFor="msort">
            <select id="msort" value={form.sort} onChange={set("sort")}>
              {SORTS.filter((s) => !publicMode || s.value !== "nearest").map((s) => (
                <option key={s.value} value={s.value}>
                  {s.label}
                </option>
              ))}
            </select>
          </Field>
        </div>

        <button type="button" className="linklike" aria-expanded={showFilters} onClick={() => setShowFilters((v) => !v)}>
          <SlidersHorizontal size={16} aria-hidden="true" /> {showFilters ? "Hide filters" : "More filters"}
        </button>

        {showFilters && (
          <div className="pickbox">
            <div className="field-row">
              <Field label="Category" htmlFor="mcat">
                <select id="mcat" value={form.category} onChange={set("category")}>
                  <option value="">All categories</option>
                  {(catalog?.categories || []).map((c) => (
                    <option key={c.value} value={c.value}>
                      {c.label}
                    </option>
                  ))}
                </select>
              </Field>
              <Field label="Farm province" htmlFor="mprov">
                <select id="mprov" value={form.farm_province} onChange={set("farm_province")}>
                  <option value="">Any province</option>
                  {(areas.data || []).map((p) => (
                    <option key={p.name} value={p.name}>
                      {p.name}
                    </option>
                  ))}
                </select>
              </Field>
            </div>
            <div className="field-row">
              <Field label="Lowest price (K)" htmlFor="mmin">
                <input id="mmin" type="number" min="0" step="0.5" inputMode="decimal" value={form.min_price} onChange={set("min_price")} />
              </Field>
              <Field label="Highest price (K)" htmlFor="mmax">
                <input id="mmax" type="number" min="0" step="0.5" inputMode="decimal" value={form.max_price} onChange={set("max_price")} />
              </Field>
            </div>
            <div className="field-row">
              {!publicMode && (
                <Field label="At least this many available" htmlFor="mqty">
                  <input id="mqty" type="number" min="1" inputMode="numeric" value={form.min_quantity} onChange={set("min_quantity")} />
                </Field>
              )}
              {!publicMode && (
                <Field label="Within" htmlFor="mrad" hint="Uses the location saved on your profile.">
                  <select id="mrad" value={form.radius_km} onChange={set("radius_km")}>
                    {RADII.map((r) => (
                      <option key={r} value={r}>
                        {r ? `${r} km` : "Any distance"}
                      </option>
                    ))}
                  </select>
                </Field>
              )}
            </div>
            {!publicMode && (
              <label className="check">
                <input
                  type="checkbox"
                  checked={form.availability === "all"}
                  onChange={(e) => setForm((f) => ({ ...f, availability: e.target.checked ? "all" : "available" }))}
                />
                Also show sold, reserved and past-date listings
              </label>
            )}
          </div>
        )}

        <div className="cta">
          <button className="btn" type="submit" disabled={st.loading}>
            <Search size={20} aria-hidden="true" /> {st.loading ? "Searching" : "Search"}
          </button>
          <button type="button" className="btn btn-quiet" onClick={reset}>
            Clear
          </button>
        </div>
      </form>

      {needsPlace ? (
        <Notice kind="warn" title="Set your location first">
          <p>
            Distance search needs a starting point. <Link to="/app/profile">Save your location on your profile</Link>, or
            choose another sort.
          </p>
        </Notice>
      ) : (
        <ErrorNotice error={st.error} />
      )}

      {st.loading && st.results.length === 0 && !st.error && <Loading text="Looking for produce" />}

      {!st.loading && !st.error && (
        <>
          <p className="meta" role="status">
            {st.total === 0 ? "Nothing matches." : `${st.total} ${st.total === 1 ? "listing" : "listings"}`}
            {st.area?.district ? ` · distances from ${st.area.district}` : ""}
          </p>
          {st.total === 0 && (
            <div className="empty">
              <h3>No produce found</h3>
              <p>Try fewer filters, or check again later as farmers add listings.</p>
            </div>
          )}
          <div className="mgrid">
            {st.results.map((l) => (
              <ListingCard key={l.id} l={l} base={base} />
            ))}
          </div>
          {st.results.length < st.total && (
            <button type="button" className="btn btn-quiet" onClick={more} disabled={st.more} style={{ marginTop: 16 }}>
              {st.more ? "Loading" : `Show more (${st.total - st.results.length} left)`}
            </button>
          )}
        </>
      )}
    </>
  );
}

function Cover({ l }) {
  const img = l.images[0];
  return img ? (
    <img className="cover" src={mediaUrl(img.url)} alt={`${l.crop} from ${l.seller.name}`} loading="lazy" />
  ) : (
    <div className="cover nophoto" aria-hidden="true">
      {l.crop.slice(0, 1).toUpperCase()}
    </div>
  );
}

function ListingCard({ l, base }) {
  const where = l.seller.district ? `${l.seller.district}, ${l.seller.province}` : l.seller.location;
  return (
    <Link to={`${base}/${l.id}`} className="mcard" aria-label={`${l.crop}, ${qty(l.available_quantity, l.unit)} from ${l.seller.name}`}>
      <Cover l={l} />
      <div className="mbody">
        <div className="mtop">
          <h3>{l.crop}</h3>
          <span className={`lstatus st-${l.status}`}>{STATUS_TEXT[l.status]}</span>
        </div>
        <div className="mprice">{priceText(l.price, l.unit, l.currency)}</div>
        <div className="meta">
          {qty(l.available_quantity, l.unit)} available
          {l.minimum_order ? ` · min ${qty(l.minimum_order, l.unit)}` : ""}
        </div>
        <div className="meta">
          <MapPin size={14} className="icon" aria-hidden="true" /> {where}
          {l.distance_km !== null && ` · ${distanceText(l.distance_km)} away`}
        </div>
        <div className="meta">
          {l.seller.name}
          {l.seller.verification_status === "verified" && (
            <span className="verified">
              {" · "}
              <ShieldCheck size={14} aria-hidden="true" /> Verified
            </span>
          )}
        </div>
      </div>
    </Link>
  );
}

export function ListingDetail({ publicMode = false }) {
  const { id } = useParams();
  const state = useLoad(() => api(publicMode ? `/public/listings/${id}` : `/marketplace/listings/${id}`).then((x) => (publicMode ? fromPublic(x) : x)), [id, publicMode]);
  const [photo, setPhoto] = useState(0);

  if (state.loading && !state.data) return <Loading text="Opening listing" />;
  if (state.error) return <ErrorNotice error={state.error} retry={state.reload} />;
  const l = state.data;
  const shown = l.images[photo] || l.images[0];
  const where = l.seller.district ? `${l.seller.district}, ${l.seller.province} Province` : l.seller.location;

  return (
    <>
      <Link to={publicMode ? "/marketplace" : "/app/marketplace"} className="back">
        <ArrowLeft size={18} aria-hidden="true" /> Marketplace
      </Link>
      <div className="detail-grid">
        <div>
          {shown ? (
            <img className="bigphoto" src={mediaUrl(shown.url)} alt={`${l.crop}, photo ${photo + 1}`} />
          ) : (
            <div className="bigphoto nophoto" aria-hidden="true">
              {l.crop.slice(0, 1).toUpperCase()}
            </div>
          )}
          {l.images.length > 1 && (
            <ul className="thumbs">
              {l.images.map((img, i) => (
                <li key={img.id}>
                  <button type="button" className={i === photo ? "on" : ""} onClick={() => setPhoto(i)} aria-label={`Show photo ${i + 1}`} aria-pressed={i === photo}>
                    <img src={mediaUrl(img.url)} alt="" />
                  </button>
                </li>
              ))}
            </ul>
          )}
        </div>
        <div>
          <h1 style={{ textTransform: "capitalize" }}>{l.crop}</h1>
          <p className="mprice big">{priceText(l.price, l.unit, l.currency)}</p>
          <p>
            <span className={`lstatus st-${l.status}`}>{STATUS_TEXT[l.status]}</span>
          </p>
          <dl className="facts">
            <dt>Available</dt>
            <dd>
              {qty(l.available_quantity, l.unit)} of {qty(l.quantity, l.unit)}
            </dd>
            {l.minimum_order && (
              <>
                <dt>Minimum order</dt>
                <dd>{qty(l.minimum_order, l.unit)}</dd>
              </>
            )}
            <dt>Ready</dt>
            <dd>
              {whenText(l.expected_date)} ({shortDate(l.expected_date)})
            </dd>
            {l.quality && (
              <>
                <dt>Quality</dt>
                <dd>{l.quality}</dd>
              </>
            )}
            <dt>Farm area</dt>
            <dd>
              {where}
              {l.distance_km !== null && l.distance_km !== undefined && ` · about ${distanceText(l.distance_km)} from you`}
            </dd>
          </dl>
          {l.description && <p className="listing-desc">{l.description}</p>}

          <div className="card seller">
            <Avatar name={l.seller.name} src={l.seller.picture_url} size={52} />
            <div>
              <b>
                {publicMode ? l.seller.name : <Link to={`/app/people/${l.seller.id}`}>{l.seller.name}</Link>}
              </b>
              <div className="meta">
                {publicMode ? "Farmer" : l.seller.verification_status === "verified" ? "Verified farmer" : "Not yet verified"}
              </div>
            </div>
          </div>
          {publicMode ? (
            <div className="card enquire">
              <h2 className="sect" style={{ marginTop: 0 }}>
                <MessageSquareText size={22} className="icon" aria-hidden="true" /> Interested?
              </h2>
              <p>Create a free buyer account to ask this farmer to sell to you. The farmer's profile, picture and distance from you are shown once you are signed in.</p>
              <div className="cta">
                <Link to="/register" className="btn">
                  Join free
                </Link>
                <Link to="/login" className="btn btn-quiet">
                  Log in
                </Link>
              </div>
            </div>
          ) : (
            <EnquireBox listing={l} />
          )}
          <p className="meta">
            Contact details are kept private. FarmLink does not handle payment or delivery: agree those directly once you are in touch.
          </p>
        </div>
      </div>
    </>
  );
}

const CLOSED_WHY = {
  sold: "This listing has been sold.",
  expired: "This listing is past its ready date.",
  reserved: "This listing is fully reserved by other buyers. Check back if a sale falls through.",
};

/** Buyers ask to buy here. Farmers see a note instead, and never a form that cannot work for them. */
function EnquireBox({ listing: l }) {
  const { user } = useAuth();
  const mine = useLoad(() => (user.role === "buyer" ? api(`/enquiries?listing_id=${l.id}`) : Promise.resolve([])), [l.id]);
  const [amount, setAmount] = useState(String(l.minimum_order || 1));
  const [message, setMessage] = useState("");
  const [offer, setOffer] = useState("");
  const { busy, error, setError, run } = useAction();

  if (user.role === "farmer") {
    return (
      <p className="notice-line">
        {l.seller.id === user.id ? (
          <>
            This is your listing. <Link to={`/app/harvests/${l.id}`}>Manage it</Link>
          </>
        ) : (
          "Only buyers can send enquiries."
        )}
      </p>
    );
  }
  if (mine.loading && !mine.data) return <Loading text="Checking your enquiries" />;
  const waiting = (mine.data || []).find((e) => e.status === "pending");
  if (waiting) {
    return (
      <div>
        <h2 className="sect" style={{ marginTop: 16 }}>
          Your enquiry
        </h2>
        <EnquiryCard enquiry={waiting} role="buyer" onChanged={mine.reload} />
      </div>
    );
  }
  if (CLOSED_WHY[l.status]) return <Notice kind="warn" title="Not taking enquiries"><p>{CLOSED_WHY[l.status]}</p></Notice>;

  const send = (e) => {
    e.preventDefault();
    const n = Number(amount);
    if (!Number.isInteger(n) || n < 1) return setError("Enter a whole number.");
    const price = offer.trim() === "" ? null : Number(offer);
    if (price !== null && !(price > 0)) return setError("Enter a price above zero, or leave it empty.");
    run(async () => {
      await api("/enquiries", { method: "POST", json: { listing_id: l.id, quantity: n, message, proposed_price: price } });
      setMessage("");
      setOffer("");
      mine.reload();
      window.dispatchEvent(new Event("enquiries:changed"));
    });
  };

  return (
    <form className="card enquire" onSubmit={send}>
      <h2 className="sect" style={{ marginTop: 0 }}>
        <MessageSquareText size={22} className="icon" aria-hidden="true" /> Ask to buy
      </h2>
      <Field label={`How many ${l.unit === "head" ? "head" : l.unit === "kg" ? "kg" : `${l.unit}s`}?`} htmlFor="eqty" hint={`Up to ${qty(l.available_quantity, l.unit)}${l.minimum_order ? `, at least ${qty(l.minimum_order, l.unit)}` : ""}.`}>
        <input id="eqty" type="number" min={l.minimum_order || 1} max={l.available_quantity} step="1" inputMode="numeric" value={amount} onChange={(e) => setAmount(e.target.value)} required />
      </Field>
      <Field label={`Your price per ${l.unit} (optional)`} htmlFor="eprice" hint={`The farmer asks ${priceText(l.price, l.unit, l.currency)}. Leave empty to accept it.`}>
        <input id="eprice" type="number" min="0.01" step="0.01" inputMode="decimal" value={offer} onChange={(e) => setOffer(e.target.value)} />
      </Field>
      <Field label="Message to the farmer" htmlFor="emsg" hint={`Optional. When you need it, how you will collect it. ${message.length}/500`}>
        <textarea id="emsg" rows={3} value={message} onChange={(e) => setMessage(e.target.value)} maxLength={500} />
      </Field>
      <ErrorNotice error={error} />
      <button className="btn" type="submit" disabled={busy}>
        {busy ? "Sending" : "Send enquiry"}
      </button>
      <p className="meta">The farmer sees your name and area, not your email. It is not a payment and nothing is bought until you both agree.</p>
    </form>
  );
}
