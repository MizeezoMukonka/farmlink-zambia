import { Compass, Crosshair, MapPin, ShieldCheck } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { Avatar, CROPS, ErrorNotice, Field, Loading, Notice } from "../components/Common";
import { shortDate, money, kg } from "../format";
import { distanceText, GEO_HELP, nearestDistrict } from "../geo";
import { useLoad } from "../hooks";

const RADII = [
  { value: "", label: "Any distance" },
  { value: "25", label: "Within 25 km" },
  { value: "50", label: "Within 50 km" },
  { value: "100", label: "Within 100 km" },
  { value: "200", label: "Within 200 km" },
];
const SOURCE_TEXT = { saved: "your saved location", chosen: "the place you chose", device: "your current position" };

export default function Nearby() {
  const setup = useLoad(() => Promise.all([api("/locations/areas"), api("/locations/me")]));
  if (setup.loading && !setup.data) return <Loading text="Opening Nearby farms" />;
  if (setup.error && !setup.data) return <ErrorNotice error={setup.error} retry={setup.reload} />;
  const [areas, saved] = setup.data;
  return <Finder areas={areas} saved={saved} />;
}

function Finder({ areas, saved }) {
  // What the buyer typed vs what was last searched, so results only change on Search.
  const [crop, setCrop] = useState("");
  const [radius, setRadius] = useState("");
  const [origin, setOrigin] = useState(saved ? { kind: "saved" } : null);
  const [picking, setPicking] = useState(!saved);
  const [pick, setPick] = useState({ province: "", district: "" });
  const [finding, setFinding] = useState(false);
  const [geoMsg, setGeoMsg] = useState("");
  const [criteria, setCriteria] = useState(saved ? { crop: "", radius: "", origin: { kind: "saved" } } : null);

  const [state, setState] = useState({ results: [], total: 0, unlocated: 0, area: null, loading: false, more: false, error: "" });

  const query = useCallback((c, offset) => {
    const q = new URLSearchParams({ limit: "20", offset: String(offset) });
    if (c.crop.trim()) q.set("crop", c.crop.trim());
    if (c.radius) q.set("radius_km", c.radius);
    if (c.origin.kind === "chosen") {
      q.set("province", c.origin.province);
      q.set("district", c.origin.district);
    } else if (c.origin.kind === "device") {
      q.set("lat", String(c.origin.lat));
      q.set("lon", String(c.origin.lon));
    }
    return api(`/farmers/nearby?${q}`);
  }, []);

  useEffect(() => {
    if (!criteria) return undefined;
    let stale = false;
    setState((s) => ({ ...s, loading: true, error: "" }));
    query(criteria, 0)
      .then((d) => !stale && setState({ results: d.results, total: d.total, unlocated: d.unlocated_count, area: d.search_area, loading: false, more: false, error: "" }))
      .catch((e) => !stale && setState((s) => ({ ...s, results: [], total: 0, loading: false, error: e.message })));
    return () => {
      stale = true;
    };
  }, [criteria, query]);

  const loadMore = async () => {
    setState((s) => ({ ...s, more: true }));
    try {
      const d = await query(criteria, state.results.length);
      setState((s) => ({ ...s, results: [...s.results, ...d.results], more: false }));
    } catch (e) {
      setState((s) => ({ ...s, more: false, error: e.message }));
    }
  };

  const districts = areas.find((p) => p.name === pick.province)?.districts || [];

  const useMyPosition = () => {
    setGeoMsg("");
    if (!("geolocation" in navigator)) {
      setGeoMsg("This browser cannot share its location. Choose a province and district instead.");
      return;
    }
    setFinding(true);
    // The browser asks for permission. The position is used for this search only and is not saved.
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setFinding(false);
        const lat = Number(pos.coords.latitude.toFixed(4));
        const lon = Number(pos.coords.longitude.toFixed(4));
        const near = nearestDistrict(areas, lat, lon);
        if (!near || near.km > 250) {
          setGeoMsg("Your position does not look like it is in Zambia, so it was not used. Choose a district instead.");
          return;
        }
        setOrigin({ kind: "device", lat, lon });
        setPicking(false);
        setGeoMsg(`Using your current position, near ${near.district}.`);
      },
      (err) => {
        setFinding(false);
        setGeoMsg(GEO_HELP[err.code] || GEO_HELP[2]);
      },
      { enableHighAccuracy: false, timeout: 10000, maximumAge: 60000 }
    );
  };

  const choose = () => {
    if (!pick.province || !pick.district) return;
    setOrigin({ kind: "chosen", ...pick });
    setPicking(false);
    setGeoMsg("");
  };

  const submit = (e) => {
    e.preventDefault();
    if (!origin) {
      setPicking(true);
      return;
    }
    setCriteria({ crop, radius, origin });
  };

  const originLabel =
    origin?.kind === "chosen"
      ? `${origin.district}, ${origin.province} Province`
      : origin?.kind === "device"
        ? "your current position"
        : saved
          ? `${saved.district}, ${saved.province} Province`
          : "";

  const searched = criteria?.crop?.trim();

  return (
    <>
      <div className="pagehead">
        <div>
          <h1>Nearby farms</h1>
          <p>Find farmers who have what you need, closest first.</p>
        </div>
      </div>

      <form className="card searchcard" onSubmit={submit}>
        <div className="field-row">
          <Field label="What do you need?" htmlFor="ncrop" hint="Leave empty to see every farm.">
            <input id="ncrop" list="ncrops" value={crop} onChange={(e) => setCrop(e.target.value)} maxLength={60} placeholder="tomatoes" />
            <datalist id="ncrops">
              {CROPS.map((c) => (
                <option key={c} value={c} />
              ))}
            </datalist>
          </Field>
          <Field label="How far?" htmlFor="nradius">
            <select id="nradius" value={radius} onChange={(e) => setRadius(e.target.value)}>
              {RADII.map((r) => (
                <option key={r.value} value={r.value}>
                  {r.label}
                </option>
              ))}
            </select>
          </Field>
        </div>

        <div className="searchfrom">
          <MapPin size={18} className="icon" aria-hidden="true" />
          <span>
            Searching from <b>{originLabel || "nowhere yet"}</b>
          </span>
          <button type="button" className="linklike" onClick={() => setPicking((v) => !v)}>
            {picking ? "Cancel" : origin ? "Change" : "Choose"}
          </button>
        </div>

        {picking && (
          <div className="pickbox">
            <button type="button" className="btn btn-quiet btn-small" onClick={useMyPosition} disabled={finding}>
              <Crosshair size={18} aria-hidden="true" />
              {finding ? "Finding you" : "Use my current location"}
            </button>
            <span className="hint">Your browser will ask permission first. This search does not save your position.</span>
            <div className="field-row">
              <Field label="Province" htmlFor="nprov">
                <select id="nprov" value={pick.province} onChange={(e) => setPick({ province: e.target.value, district: "" })}>
                  <option value="">Choose a province</option>
                  {areas.map((p) => (
                    <option key={p.name} value={p.name}>
                      {p.name}
                    </option>
                  ))}
                </select>
              </Field>
              <Field label="District" htmlFor="ndist">
                <select id="ndist" value={pick.district} disabled={!pick.province} onChange={(e) => setPick((x) => ({ ...x, district: e.target.value }))}>
                  <option value="">{pick.province ? "Choose a district" : "Choose a province first"}</option>
                  {districts.map((d) => (
                    <option key={d.name} value={d.name}>
                      {d.name}
                    </option>
                  ))}
                </select>
              </Field>
            </div>
            <button type="button" className="btn btn-quiet btn-small" disabled={!pick.province || !pick.district} onClick={choose}>
              Use this place
            </button>
          </div>
        )}
        {geoMsg && (
          <p role="status" className="meta">
            {geoMsg}
          </p>
        )}

        <button className="btn" type="submit" disabled={state.loading}>
          <Compass size={20} aria-hidden="true" />
          {state.loading ? "Searching" : "Find farms"}
        </button>
      </form>

      {!criteria && (
        <div className="empty">
          <h3>Choose where to search from</h3>
          <p>
            Pick a place above, or <Link to="/app/profile">save your location</Link> on your profile.
          </p>
        </div>
      )}

      <ErrorNotice error={state.error} />
      {criteria && state.loading && state.results.length === 0 && !state.error && <Loading text="Looking for farms" />}

      {criteria && !state.loading && !state.error && (
        <Results state={state} searched={searched} radius={criteria.radius} onMore={loadMore} />
      )}
    </>
  );
}

function Results({ state, searched, radius, onMore }) {
  const { results, total, unlocated, area } = state;
  return (
    <>
      <p className="meta" role="status">
        {total === 0 ? "No farms found." : `${total} ${total === 1 ? "farm" : "farms"}`}
        {area?.district ? ` · from ${area.district}, ${area.province} Province (${SOURCE_TEXT[area.source]})` : ""}
      </p>

      {unlocated > 0 && (
        <Notice kind="warn" title={`${unlocated} ${unlocated === 1 ? "farm has" : "farms have"} not shared a location`}>
          <p>They were left out because you asked for a distance limit. Choose "Any distance" to include them.</p>
        </Notice>
      )}

      {total === 0 && (
        <div className="empty">
          <h3>{searched ? `No farms have ${searched} available` : "No farms have produce available"}</h3>
          <p>{radius ? "Try a wider distance, " : "Try "}another product, or check again later as farmers add harvests.</p>
        </div>
      )}

      <div className="stack">
        {results.map((f) => (
          <FarmCard key={f.farmer_id} f={f} />
        ))}
      </div>

      {results.length < total && (
        <button type="button" className="btn btn-quiet" onClick={onMore} disabled={state.more} style={{ marginTop: 16 }}>
          {state.more ? "Loading" : `Show more farms (${total - results.length} left)`}
        </button>
      )}
    </>
  );
}

function FarmCard({ f }) {
  const where = f.district ? `${f.district}, ${f.province}` : f.location;
  return (
    <article className="card" aria-label={`Farm: ${f.name}`}>
      <div className="farmhead">
        <Avatar name={f.name} src={f.picture_url} size={52} />
        <div className="farmwho">
          <h3>
            <Link to={`/app/people/${f.farmer_id}`}>{f.name}</Link>
          </h3>
          <div className="meta">
            <MapPin size={15} className="icon" aria-hidden="true" /> {where}
            {" · "}
            {f.distance_km === null ? "Distance unknown" : `${distanceText(f.distance_km)} away`}
            {f.verification_status === "verified" && (
              <span className="verified">
                {" · "}
                <ShieldCheck size={15} aria-hidden="true" /> Verified
              </span>
            )}
          </div>
        </div>
        <Link to={`/app/people/${f.farmer_id}`} className="btn btn-quiet btn-small">
          View profile
        </Link>
      </div>
      <ul className="prodlist">
        {f.products.map((p, i) => (
          <li key={i}>
            <b>{p.crop}</b>
            <span>{kg(p.available_kg)} available</span>
            <span>{p.asking_price_per_kg > 0 ? `${money(p.asking_price_per_kg)} per kg` : "price not set"}</span>
            <span>ready {shortDate(p.expected_date)}</span>
          </li>
        ))}
      </ul>
    </article>
  );
}
