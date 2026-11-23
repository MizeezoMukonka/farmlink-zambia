const num = (n) => Number(n).toLocaleString("en-GB", { maximumFractionDigits: 2 });

export const kg = (n) => `${num(n)} kg`;

export const money = (p) => `K${num(p)}`;

export function shortDate(iso) {
  const d = new Date(`${iso}T00:00:00`);
  return d.toLocaleDateString("en-GB", { day: "numeric", month: "short" });
}

export function daysUntil(iso, today = new Date()) {
  const a = new Date(`${iso}T00:00:00`);
  const b = new Date(today.getFullYear(), today.getMonth(), today.getDate());
  return Math.round((a - b) / 86400000);
}

export function whenText(iso, today = new Date()) {
  const d = daysUntil(iso, today);
  if (d < 0) return "date has passed";
  if (d === 0) return "ready today";
  if (d === 1) return "ready tomorrow";
  return `ready in ${d} days`;
}

export function todayISO(now = new Date()) {
  const p = (n) => String(n).padStart(2, "0");
  return `${now.getFullYear()}-${p(now.getMonth() + 1)}-${p(now.getDate())}`;
}

export const titleCase = (s) => (s ? s.charAt(0).toUpperCase() + s.slice(1) : s);

const UNIT_WORDS = { kg: ["kg", "kg"], bag: ["bag", "bags"], crate: ["crate", "crates"], head: ["head", "head"] };

/** "500 kg", "12 head", "1 bag", "3 bags". */
export function qty(n, unit = "kg") {
  const [one, many] = UNIT_WORDS[unit] || [unit, unit];
  return `${num(n)} ${Number(n) === 1 ? one : many}`;
}

/** "K18 per kg", or a note when no price was set. */
export function priceText(price, unit = "kg", currency = "ZMW") {
  if (!(Number(price) > 0)) return "Price on request";
  const sign = currency === "ZMW" ? "K" : `${currency} `;
  return `${sign}${num(price)} per ${unit}`;
}

export const STATUS_TEXT = {
  available: "Available",
  partially_available: "Partly promised",
  reserved: "Reserved",
  sold: "Sold",
  expired: "Date passed",
};

/**
 * The server stores times in UTC but sends them without a zone marker.
 * Treat them as UTC and show the date in the viewer's own timezone.
 */
export function localDay(iso) {
  const d = new Date(/(Z|[+-]\d\d:?\d\d)$/.test(iso) ? iso : `${iso}Z`);
  return d.toLocaleDateString("en-GB", { day: "numeric", month: "short" });
}
