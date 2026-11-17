/**
 * The harvest bar splits the expected quantity into five parts that always add
 * up to the whole. Each part has its own meaning, and only "confirmed" counts
 * as produce that has a destination.
 */
export const SEGMENTS = [
  { key: "confirmed", label: "Confirmed by a buyer", field: "confirmed_kg" },
  { key: "offered", label: "Offer sent, waiting for reply", field: "offered_kg" },
  { key: "matched", label: "Suggested buyers", field: "matched_market_kg" },
  { key: "alternative", label: "Suggested for processors and community kitchens", field: "alternative_kg" },
  { key: "unplaced", label: "No buyer yet", field: "unplaced_kg" },
];

export function barSegments(status) {
  const total = status.expected_kg;
  return SEGMENTS.map((s) => {
    const value = status[s.field] || 0;
    return { ...s, kg: value, pct: total > 0 ? (value / total) * 100 : 0 };
  });
}

/** Add several harvest statuses together so one bar can show the whole season. */
export function sumStatuses(statuses) {
  const keys = [
    "expected_kg",
    "confirmed_kg",
    "offered_kg",
    "matched_market_kg",
    "alternative_kg",
    "unplaced_kg",
    "surplus_kg",
  ];
  const out = Object.fromEntries(keys.map((k) => [k, 0]));
  for (const s of statuses) for (const k of keys) out[k] += s[k] || 0;
  return out;
}
