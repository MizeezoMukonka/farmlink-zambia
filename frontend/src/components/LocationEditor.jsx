import { Crosshair, MapPin, ShieldCheck } from "lucide-react";
import { useState } from "react";
import { api } from "../api";
import { useAuth } from "../auth";
import { nearestDistrict } from "../geo";
import { useAction, useLoad } from "../hooks";
import { ErrorNotice, Field, Loading, Notice } from "./Common";

const GEO_HELP = {
  1: "Location permission was declined. That is fine: choose your province and district below.",
  2: "Your device could not work out its position. Choose your province and district below.",
  3: "Finding your position took too long. Try again, or choose your province and district below.",
};

export default function LocationEditor({ role }) {
  const state = useLoad(() => Promise.all([api("/locations/areas"), api("/locations/me")]));
  if (state.loading && !state.data) return <Loading text="Loading places" />;
  if (state.error && !state.data) return <ErrorNotice error={state.error} retry={state.reload} />;
  const [areas, saved] = state.data;
  return <Editor areas={areas} saved={saved} role={role} reload={state.reload} />;
}

function Editor({ areas, saved, role, reload }) {
  const { refreshUser } = useAuth();
  const { busy, error, setError, run } = useAction();
  const [province, setProvince] = useState(saved?.province || "");
  const [district, setDistrict] = useState(saved?.district || "");
  const [town, setTown] = useState(saved?.town || "");
  const [coords, setCoords] = useState(saved?.latitude != null ? { lat: saved.latitude, lon: saved.longitude } : null);
  const [finding, setFinding] = useState(false);
  const [geoMsg, setGeoMsg] = useState("");
  const [done, setDone] = useState(false);

  const districts = areas.find((p) => p.name === province)?.districts || [];
  const noun = role === "farmer" ? "farm" : "business";

  const touch = () => setDone(false);

  const pickProvince = (e) => {
    touch();
    setProvince(e.target.value);
    setDistrict("");
    if (coords) {
      setCoords(null);
      setGeoMsg("The GPS point was removed because you chose a different place.");
    }
  };
  const pickDistrict = (e) => {
    touch();
    setDistrict(e.target.value);
    if (coords) {
      setCoords(null);
      setGeoMsg("The GPS point was removed because you chose a different place.");
    }
  };

  const useMyPosition = () => {
    setGeoMsg("");
    setError("");
    if (!("geolocation" in navigator)) {
      setGeoMsg("This browser cannot share its location. Choose your province and district below.");
      return;
    }
    setFinding(true);
    // The browser itself asks for permission here. Nothing is sent to FarmLink until you press Save.
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setFinding(false);
        const lat = Number(pos.coords.latitude.toFixed(5));
        const lon = Number(pos.coords.longitude.toFixed(5));
        const near = nearestDistrict(areas, lat, lon);
        if (!near || near.km > 250) {
          setGeoMsg("Your position does not look like it is in Zambia, so it was not used. Choose your district below.");
          return;
        }
        touch();
        setProvince(near.province);
        setDistrict(near.district);
        setCoords({ lat, lon });
        setGeoMsg(
          `Your device is near ${near.district}. Check this is where your ${noun} is, and change it if not.`
        );
      },
      (err) => {
        setFinding(false);
        setGeoMsg(GEO_HELP[err.code] || GEO_HELP[2]);
      },
      { enableHighAccuracy: false, timeout: 10000, maximumAge: 60000 }
    );
  };

  const save = (e) => {
    e.preventDefault();
    if (!province || !district) {
      setError("Please choose a province and a district.");
      return;
    }
    run(async () => {
      await api("/locations/me", {
        method: "PUT",
        json: { province, district, town, latitude: coords?.lat ?? null, longitude: coords?.lon ?? null },
      });
      await refreshUser();
      setDone(true);
      reload();
    });
  };

  return (
    <form onSubmit={save} className="locform" aria-label={`Where your ${noun} is`}>
      <p className="meta">
        <MapPin size={16} className="icon" aria-hidden="true" /> Other people see only your district and an approximate
        distance, never your exact position.
      </p>

      <div className="geobox">
        <button type="button" className="btn btn-quiet btn-small" onClick={useMyPosition} disabled={finding}>
          <Crosshair size={18} aria-hidden="true" />
          {finding ? "Finding you" : "Use my current location"}
        </button>
        <span className="hint">
          Only use this if you are at your {noun} right now. Your browser will ask permission first. Or skip it and choose
          below.
        </span>
      </div>
      {geoMsg && (
        <p role="status" className="meta">
          {geoMsg}
        </p>
      )}

      <div className="field-row">
        <Field label="Province" htmlFor="lprov">
          <select id="lprov" value={province} onChange={pickProvince} required>
            <option value="">Choose a province</option>
            {areas.map((p) => (
              <option key={p.name} value={p.name}>
                {p.name}
              </option>
            ))}
          </select>
        </Field>
        <Field label="District" htmlFor="ldist">
          <select id="ldist" value={district} onChange={pickDistrict} required disabled={!province}>
            <option value="">{province ? "Choose a district" : "Choose a province first"}</option>
            {districts.map((d) => (
              <option key={d.name} value={d.name}>
                {d.name}
              </option>
            ))}
          </select>
        </Field>
      </div>
      <Field label="Town or area (optional)" htmlFor="ltown" hint="For example the nearest town or compound. Do not enter a house address.">
        <input
          id="ltown"
          value={town}
          onChange={(e) => {
            touch();
            setTown(e.target.value);
          }}
          maxLength={80}
        />
      </Field>

      {coords && (
        <div className="privacy-note">
          <ShieldCheck size={20} aria-hidden="true" />
          <span>
            A GPS point will be saved with this location. Only you can see it. To save only your district, remove it.{" "}
            <button type="button" className="linklike" onClick={() => { touch(); setCoords(null); setGeoMsg(""); }}>
              Remove GPS point
            </button>
          </span>
        </div>
      )}

      <ErrorNotice error={error} />
      {done && (
        <Notice kind="good" title="Location saved">
          <p>
            {district}, {province} Province.
            {coords ? " Your GPS point is saved privately." : ""}
          </p>
        </Notice>
      )}
      <button className="btn" type="submit" disabled={busy}>
        {busy ? "Saving" : "Save location"}
      </button>
    </form>
  );
}
