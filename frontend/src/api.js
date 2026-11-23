const BASE = import.meta.env.VITE_API_URL || "/api";
const TOKEN_KEY = "farmlink_token";

// The token is kept in localStorage so people stay logged in on their phone.
// That is acceptable for this MVP. Before handling money, move to httpOnly cookies.
export const tokenStore = {
  get: () => {
    try {
      return localStorage.getItem(TOKEN_KEY);
    } catch {
      return null;
    }
  },
  set: (t) => {
    try {
      localStorage.setItem(TOKEN_KEY, t);
    } catch {
      /* private mode: the user will have to log in again next visit */
    }
  },
  clear: () => {
    try {
      localStorage.removeItem(TOKEN_KEY);
    } catch {
      /* nothing to clear */
    }
  },
};

let onUnauthorized = () => {};
export const setUnauthorizedHandler = (fn) => {
  onUnauthorized = fn;
};

const FIELD_NAMES = {
  email: "Email",
  password: "Password",
  name: "Name",
  location: "Location",
  crop: "Crop",
  quantity_kg: "Quantity",
  expected_date: "Harvest date",
  needed_by: "Needed-by date",
  asking_price_per_kg: "Price",
  price_per_kg: "Price",
  buyer_type: "Buyer type",
  description: "About you",
  file: "Picture",
  quantity: "Quantity",
  message: "Message",
  note: "Note",
  action: "Answer",
  category: "Category",
  unit: "Unit",
  minimum_order: "Minimum order",
  quality: "Quality",
};

function friendlyMessage(msg) {
  if (/greater than 0/i.test(msg)) return "must be more than 0";
  if (/at least (\d+) characters/i.test(msg)) return msg.replace(/^String should have /i, "needs ");
  if (/valid email/i.test(msg)) return "is not a valid email address";
  if (/valid date/i.test(msg)) return "is not a valid date";
  if (/valid number|valid integer/i.test(msg)) return "must be a number";
  return msg.charAt(0).toLowerCase() + msg.slice(1);
}

/** Turn a FastAPI error body into one readable sentence. */
export function describeError(detail) {
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail) && detail.length) {
    return detail
      .map((item) => {
        const field = item.loc?.[item.loc.length - 1];
        const name = FIELD_NAMES[field] || null;
        const msg = friendlyMessage(item.msg || "is not valid");
        return name ? `${name} ${msg}.` : `${item.msg}.`;
      })
      .join(" ");
  }
  return "Something went wrong. Please try again.";
}

/** Turn a server path such as /media/profiles/x.jpg into an address the browser can load. */
export const mediaUrl = (path) => (path ? `${BASE}${path}` : null);

export async function api(path, { method = "GET", json, form, file } = {}) {
  const headers = {};
  const token = tokenStore.get();
  if (token) headers.Authorization = `Bearer ${token}`;

  let body;
  if (json !== undefined) {
    headers["Content-Type"] = "application/json";
    body = JSON.stringify(json);
  } else if (form) {
    body = new URLSearchParams(form);
  } else if (file) {
    // The browser sets the multipart boundary itself, so no Content-Type here.
    body = new FormData();
    body.append("file", file);
  }

  let res;
  try {
    res = await fetch(`${BASE}${path}`, { method, headers, body });
  } catch {
    throw new Error("Cannot reach FarmLink. Check your connection and try again.");
  }

  let data = null;
  if (res.status !== 204) {
    try {
      data = await res.json();
    } catch {
      data = null;
    }
  }

  if (!res.ok) {
    // A 401 on /auth/login just means a wrong password, not an expired session.
    if (res.status === 401 && path !== "/auth/login") onUnauthorized();
    throw new Error(describeError(data?.detail));
  }
  return data;
}
