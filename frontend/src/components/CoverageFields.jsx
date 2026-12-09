import { api } from "../api";
import { useLoad } from "../hooks";
import { toggleProvince, VEHICLES } from "../delivery";
import { Field } from "./Common";

/** What a courier drives and which provinces they will work in. Used when joining and in the courier's own page. */
export default function CoverageFields({ vehicle, covers, onVehicle, onCovers, idPrefix = "cv" }) {
  const areas = useLoad(() => api("/locations/areas"));
  const all = (areas.data || []).map((p) => p.name);
  return (
    <>
      <Field label="What do you deliver with?" htmlFor={`${idPrefix}-vehicle`}>
        <select id={`${idPrefix}-vehicle`} value={vehicle} onChange={(e) => onVehicle(e.target.value)}>
          {VEHICLES.map((v) => (
            <option key={v.value} value={v.value}>
              {v.label}
            </option>
          ))}
        </select>
      </Field>
      <fieldset className="provinces">
        <legend>Provinces you will deliver in</legend>
        {areas.loading && !areas.data ? <p className="meta">Loading provinces</p> : null}
        {areas.error ? <p className="meta">Could not load the provinces. Please reload the page.</p> : null}
        <div className="chips">
          {all.map((name) => (
            <label key={name} className={`chip${covers.includes(name) ? " on" : ""}`}>
              <input type="checkbox" checked={covers.includes(name)} onChange={() => onCovers(toggleProvince(covers, name, all))} />
              <span>{name}</span>
            </label>
          ))}
        </div>
      </fieldset>
    </>
  );
}
