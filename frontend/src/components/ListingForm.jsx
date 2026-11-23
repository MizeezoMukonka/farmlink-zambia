import { PackagePlus } from "lucide-react";
import { useState } from "react";
import { CROPS, ErrorNotice, Field, PLACES } from "./Common";
import { todayISO } from "../format";
import { useCatalog } from "../hooks";

const EMPTY = {
  crop: "tomatoes",
  category: "",
  unit: "kg",
  quantity_kg: "",
  asking_price_per_kg: "",
  minimum_order: "",
  expected_date: "",
  location: "Chongwe",
  quality: "",
  description: "",
};

/** Turn a saved listing into form text. */
export const toForm = (h) => ({
  crop: h.crop,
  category: h.category,
  unit: h.unit,
  quantity_kg: String(h.quantity_kg),
  asking_price_per_kg: String(Number(h.asking_price_per_kg)),
  minimum_order: h.minimum_order ? String(h.minimum_order) : "",
  expected_date: h.expected_date,
  location: h.location,
  quality: h.quality || "",
  description: h.description || "",
});

/** Turn form text into the body the API wants. */
export function toBody(f, { editing = false } = {}) {
  const body = {
    crop: f.crop,
    unit: f.unit,
    quantity_kg: Number(f.quantity_kg),
    expected_date: f.expected_date,
    asking_price_per_kg: f.asking_price_per_kg === "" ? "0" : f.asking_price_per_kg,
    location: f.location,
    quality: f.quality,
    description: f.description,
    minimum_order: f.minimum_order === "" ? null : Number(f.minimum_order),
  };
  if (f.category) body.category = f.category;
  if (!editing && body.minimum_order === null) delete body.minimum_order;
  return body;
}

/**
 * One form for adding and editing a listing.
 * `locked` means offers exist, so the product and unit cannot change.
 */
export default function ListingForm({ initial, submitLabel, busy, error, onSubmit, locked = false }) {
  const catalog = useCatalog();
  const [f, setF] = useState(initial || EMPTY);
  const set = (k) => (e) => setF((x) => ({ ...x, [k]: e.target.value }));
  const unitName = f.unit === "head" ? "animal" : f.unit;

  // The category follows the crop until the farmer picks one themselves.
  const guess = catalog?.crop_categories?.[f.crop.trim().toLowerCase()];
  const shownCategory = f.category || guess || "other";

  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        onSubmit(f);
      }}
    >
      <Field label="What are you selling?" htmlFor="crop" hint={locked ? "Cannot change while buyers have offers on this listing." : "Pick one or type your own."}>
        <input id="crop" list="crops" value={f.crop} onChange={set("crop")} required maxLength={60} disabled={locked} />
        <datalist id="crops">
          {CROPS.map((c) => (
            <option key={c} value={c} />
          ))}
        </datalist>
      </Field>

      <div className="field-row">
        <Field label="Category" htmlFor="cat">
          <select id="cat" value={shownCategory} onChange={set("category")}>
            {(catalog?.categories || [{ value: shownCategory, label: shownCategory }]).map((c) => (
              <option key={c.value} value={c.value}>
                {c.label}
              </option>
            ))}
          </select>
        </Field>
        <Field label="Sold by" htmlFor="unit" hint={f.unit !== "kg" ? "Not sold by the kilogram, so it is listed for buyers to enquire. Automatic buyer matching only works in kg." : undefined}>
          <select id="unit" value={f.unit} onChange={set("unit")} disabled={locked}>
            {(catalog?.units || [{ value: "kg", label: "Kilogram (kg)" }]).map((u) => (
              <option key={u.value} value={u.value}>
                {u.label}
              </option>
            ))}
          </select>
        </Field>
      </div>

      <div className="field-row">
        <Field label={`How many ${f.unit === "kg" ? "kilograms" : f.unit === "head" ? "animals" : `${f.unit}s`}?`} htmlFor="qty">
          <input id="qty" type="number" min="1" step="1" inputMode="numeric" value={f.quantity_kg} onChange={set("quantity_kg")} required placeholder="500" />
        </Field>
        <Field label={`Price you want (K per ${unitName})`} htmlFor="price">
          <input id="price" type="number" min="0" step="0.5" inputMode="decimal" value={f.asking_price_per_kg} onChange={set("asking_price_per_kg")} placeholder="18" />
        </Field>
      </div>

      <div className="field-row">
        <Field label="Smallest order you will sell" htmlFor="minorder" hint="Optional.">
          <input id="minorder" type="number" min="1" step="1" inputMode="numeric" value={f.minimum_order} onChange={set("minimum_order")} placeholder="50" />
        </Field>
        <Field label="Quality or grade" htmlFor="quality" hint="Optional. For example Grade A, or sun dried.">
          <input id="quality" value={f.quality} onChange={set("quality")} maxLength={120} />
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

      <Field label="About this produce" htmlFor="desc" hint={`Optional. ${f.description.length}/500`}>
        <textarea id="desc" rows={3} value={f.description} onChange={set("description")} maxLength={500} />
      </Field>

      <ErrorNotice error={error} />
      <button className="btn" type="submit" disabled={busy}>
        <PackagePlus size={20} aria-hidden="true" />
        {busy ? "Saving" : submitLabel}
      </button>
    </form>
  );
}
