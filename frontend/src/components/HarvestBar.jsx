import { barSegments } from "../bar";
import { kg } from "../format";

/**
 * Shows where every kilogram of a harvest stands. The colours repeat in the
 * legend with exact kilograms, so the bar never relies on colour alone.
 */
export default function HarvestBar({ status, small = false, legend = true }) {
  const parts = barSegments(status);
  const visible = parts.filter((p) => p.kg > 0);
  const summary = visible.map((p) => `${kg(p.kg)} ${p.label.toLowerCase()}`).join(", ");

  return (
    <div>
      <div className={`bar${small ? " small" : ""}`} role="img" aria-label={summary || "Nothing to show yet"}>
        {visible.map((p) => (
          <i key={p.key} className={`seg-${p.key}`} style={{ width: `${p.pct}%` }} />
        ))}
      </div>
      {legend && (
        <ul className="legend">
          {parts.map((p) => (
            <li key={p.key} className={p.kg === 0 ? "zero" : ""}>
              <span className={`dot seg-${p.key}`} aria-hidden="true" />
              {p.label}
              <span className="kgs">{kg(p.kg)}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
