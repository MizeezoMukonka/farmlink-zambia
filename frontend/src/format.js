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
