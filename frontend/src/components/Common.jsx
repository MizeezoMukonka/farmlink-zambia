import {
  Apple,
  CircleAlert,
  CircleCheck,
  CircleX,
  Clock,
  Leaf,
  LoaderCircle,
  Salad,
  Sprout,
  TriangleAlert,
  Wheat,
} from "lucide-react";
import { useState } from "react";
import { mediaUrl } from "../api";

export const BUYER_TYPES = [
  { value: "trader", label: "Market trader" },
  { value: "restaurant", label: "Restaurant or caterer" },
  { value: "retailer", label: "Shop or supermarket" },
  { value: "institution", label: "School, hospital or hotel" },
  { value: "processor", label: "Processor (drying, canning, sauces)" },
  { value: "food_recovery", label: "Community kitchen or food bank" },
];
export const buyerTypeLabel = (v) => BUYER_TYPES.find((b) => b.value === v)?.label || v;

// Short names for tight spaces such as cards on a phone.
const SHORT_TYPES = {
  trader: "market trader",
  restaurant: "restaurant",
  retailer: "shop",
  institution: "institution",
  processor: "processor",
  food_recovery: "community kitchen",
};
export const buyerTypeShort = (v) => SHORT_TYPES[v] || v;

export const CROPS = ["tomatoes", "cabbage", "onions", "rape", "green maize", "carrots", "green beans"];

const CROP_ICONS = { tomatoes: Apple, cabbage: Salad, onions: Leaf, "green maize": Wheat };
export function CropIcon({ crop, size = 22 }) {
  const Icon = CROP_ICONS[crop] || Sprout;
  return (
    <span className="cropicon" aria-hidden="true">
      <Icon size={size} />
    </span>
  );
}

/** A person's picture, or their initials on a green circle when they have none. */
export function Avatar({ name, src, size = 40 }) {
  const [failed, setFailed] = useState(false);
  const initials = (name || "?")
    .split(/\s+/)
    .filter(Boolean)
    .slice(0, 2)
    .map((w) => w[0].toUpperCase())
    .join("");
  return (
    <span className="avatar" style={{ width: size, height: size, fontSize: size * 0.4 }}>
      {src && !failed ? (
        <img src={mediaUrl(src)} alt="" onError={() => setFailed(true)} />
      ) : (
        <span aria-hidden="true">{initials}</span>
      )}
    </span>
  );
}

export function Loading({ text = "Loading" }) {
  return (
    <div className="loading" role="status">
      <LoaderCircle className="icon spin" size={22} aria-hidden="true" />
      {text}
    </div>
  );
}

const NOTICE_ICONS = { error: CircleAlert, warn: TriangleAlert, good: CircleCheck };
export function Notice({ kind = "error", title, children }) {
  const Icon = NOTICE_ICONS[kind];
  return (
    <div className={`notice notice-${kind}`} role={kind === "error" ? "alert" : "status"}>
      <Icon className="icon" size={22} aria-hidden="true" />
      <div>
        {title && <strong>{title}</strong>}
        {children}
      </div>
    </div>
  );
}

export function ErrorNotice({ error, retry }) {
  if (!error) return null;
  return (
    <Notice kind="error" title="That did not work">
      <p>{error}</p>
      {retry && (
        <button type="button" className="linklike" onClick={retry}>
          Try again
        </button>
      )}
    </Notice>
  );
}

const STATUS = {
  pending: { label: "Waiting for reply", cls: "pill-pending", Icon: Clock },
  accepted: { label: "Confirmed", cls: "pill-confirmed", Icon: CircleCheck },
  partially_accepted: { label: "Part confirmed", cls: "pill-confirmed", Icon: CircleCheck },
  rejected: { label: "Declined", cls: "pill-declined", Icon: CircleX },
  cancelled: { label: "Cancelled", cls: "pill-cancelled", Icon: CircleX },
  completed: { label: "Completed", cls: "pill-confirmed", Icon: CircleCheck },
};
export function StatusPill({ status }) {
  const s = STATUS[status] || STATUS.pending;
  return (
    <span className={`pill ${s.cls}`}>
      <s.Icon size={15} aria-hidden="true" />
      {s.label}
    </span>
  );
}

export function Field({ label, hint, htmlFor, children }) {
  return (
    <div className="field">
      <label htmlFor={htmlFor}>{label}</label>
      {children}
      {hint && <span className="hint">{hint}</span>}
    </div>
  );
}

export const PLACES = [
  "Lusaka",
  "Chongwe",
  "Kafue",
  "Chilanga",
  "Chibombo",
  "Mazabuka",
  "Kabwe",
  "Ndola",
  "Kitwe",
  "Livingstone",
  "Chipata",
];
