import { ChevronDown, ClipboardList, Compass, House, LogOut, PackagePlus, Sprout, Store, Truck, Handshake, MessageSquareText, Settings as Cog, ShoppingBasket, UserRound } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { Link, NavLink, Outlet, useLocation } from "react-router-dom";
import LegalLine from "./LegalLine";
import { api, tokenStore } from "../api";
import { useAuth } from "../auth";
import { Avatar, buyerTypeLabel } from "./Common";

export function Logo({ to = "/" }) {
  return (
    <Link to={to} className="logo">
      <span className="logo-mark" aria-hidden="true">
        <Sprout size={22} />
      </span>
      FarmLink
    </Link>
  );
}

const FARMER_NAV = [
  { to: "/app", label: "Home", Icon: House, end: true },
  { to: "/app/harvests/new", label: "Add harvest", Icon: PackagePlus },
  { to: "/app/marketplace", label: "Marketplace", Icon: ShoppingBasket },
  { to: "/app/enquiries", label: "Enquiries", Icon: MessageSquareText },
  { to: "/app/offers", label: "Offers", Icon: Handshake },
  { to: "/app/profile", label: "Profile", Icon: UserRound },
  { to: "/app/settings", label: "Settings", Icon: Cog },
];
const BUYER_NAV = [
  { to: "/app", label: "My demand", Icon: Store, end: true },
  { to: "/app/demands/new", label: "Add demand", Icon: ClipboardList },
  { to: "/app/marketplace", label: "Marketplace", Icon: ShoppingBasket },
  { to: "/app/nearby", label: "Nearby", Icon: Compass },
  { to: "/app/enquiries", label: "Enquiries", Icon: MessageSquareText },
  { to: "/app/offers", label: "Offers", Icon: Handshake },
  { to: "/app/profile", label: "Profile", Icon: UserRound },
  { to: "/app/settings", label: "Settings", Icon: Cog },
];

const COURIER_NAV = [
  { to: "/app", label: "Deliveries", Icon: Truck, end: true },
  { to: "/app/profile", label: "Profile", Icon: UserRound },
  { to: "/app/settings", label: "Settings", Icon: Cog },
];

/** A small number on a tab. The words are for screen readers; sighted people see the number. */
function Badge({ n, what }) {
  if (!n) return null;
  return (
    <span className="badge">
      <span aria-hidden="true">{n > 9 ? "9+" : n}</span>
      <span className="sr-only">{`, ${n} ${what}`}</span>
    </span>
  );
}

function Links({ items }) {
  return items.map(({ to, label, Icon, end, badge, what }) => (
    <NavLink key={to} to={to} end={end} className={({ isActive }) => `navlink${isActive ? " active" : ""}`}>
      <span className="iconwrap">
        <Icon size={20} aria-hidden="true" />
        <Badge n={badge} what={what} />
      </span>
      {label}
    </NavLink>
  ));
}

/** One button in the header that opens everything else: pages, profile and log out. */
function AccountMenu({ user, items, onLogout, pending = 0 }) {
  const [open, setOpen] = useState(false);
  const wrap = useRef(null);
  const button = useRef(null);
  const { pathname } = useLocation();
  const role = user.role === "farmer" ? "Farmer" : user.role === "courier" ? "Courier" : buyerTypeLabel(user.buyer_type);
  const close = (returnFocus = false) => {
    setOpen(false);
    if (returnFocus) button.current?.focus();
  };

  useEffect(() => setOpen(false), [pathname]); // leaving a page closes the menu

  useEffect(() => {
    if (!open) return undefined;
    const outside = (e) => {
      if (wrap.current && !wrap.current.contains(e.target)) setOpen(false);
    };
    document.addEventListener("pointerdown", outside);
    wrap.current?.querySelector('[role="menuitem"]')?.focus();
    return () => document.removeEventListener("pointerdown", outside);
  }, [open]);

  const keys = (e) => {
    if (e.key === "Escape") {
      e.preventDefault();
      close(true);
      return;
    }
    if (e.key !== "ArrowDown" && e.key !== "ArrowUp") return;
    const els = [...wrap.current.querySelectorAll('[role="menuitem"]')].filter((el) => el.offsetParent !== null);
    if (els.length === 0) return;
    e.preventDefault();
    const i = els.indexOf(document.activeElement);
    const next = e.key === "ArrowDown" ? (i + 1) % els.length : (i - 1 + els.length) % els.length;
    els[next].focus();
  };

  return (
    <div className="menu-wrap" ref={wrap} onKeyDown={keys}>
      <button
        ref={button}
        type="button"
        className="menu-btn"
        aria-haspopup="menu"
        aria-expanded={open}
        aria-label="Open menu"
        onClick={() => setOpen((v) => !v)}
      >
        <Avatar name={user.name} src={user.picture_url} size={34} />
        {pending > 0 && <span className="dot-alert" aria-hidden="true" />}
        <b>{user.name}</b>
        <ChevronDown size={18} aria-hidden="true" className={open ? "flip" : ""} />
      </button>

      {open && (
        <div className="menu-pop" role="menu" aria-label="Account and pages">
          <div className="menu-head">
            <Avatar name={user.name} src={user.picture_url} size={44} />
            <div>
              <b>{user.name}</b>
              <span>{role}</span>
            </div>
          </div>
          <div className="menu-links">
            {items
              .filter((i) => i.to !== "/app/profile" && i.to !== "/app/settings")
              .map(({ to, label, Icon, end, badge, what }) => (
                <NavLink key={to} to={to} end={end} role="menuitem" className={({ isActive }) => `menuitem${isActive ? " active" : ""}`}>
                  <Icon size={20} aria-hidden="true" />
                  {label}
                  <Badge n={badge} what={what} />
                </NavLink>
              ))}
          </div>
          <div className="menu-sep" role="separator" />
          <NavLink to="/app/profile" role="menuitem" className={({ isActive }) => `menuitem${isActive ? " active" : ""}`}>
            <UserRound size={20} aria-hidden="true" />
            Your profile
          </NavLink>
          <button type="button" role="menuitem" className="menuitem" onClick={onLogout}>
            <LogOut size={20} aria-hidden="true" />
            Log out
          </button>
        </div>
      )}
    </div>
  );
}

/** New enquiries for a farmer, unread replies for a buyer. Checked on each page change and every minute. */
function useEnquiryCount() {
  const [n, setN] = useState(0);
  const { pathname } = useLocation();
  useEffect(() => {
    let live = true;
    const check = () =>
      api("/enquiries/count")
        .then((d) => live && setN(d.count))
        .catch(() => {});
    check();
    const t = setInterval(check, 60000);
    window.addEventListener("enquiries:changed", check); // pages tell us when they read or answer one
    return () => {
      live = false;
      clearInterval(t);
      window.removeEventListener("enquiries:changed", check);
    };
  }, [pathname]);
  return n;
}

export default function AppShell() {
  const { user } = useAuth();
  const base = user.role === "farmer" ? FARMER_NAV : user.role === "courier" ? COURIER_NAV : BUYER_NAV;
  const pending = useEnquiryCount();
  const what = user.role === "farmer" ? "new enquiries" : "new replies";
  const items = base.map((i) => (i.to === "/app/enquiries" ? { ...i, badge: pending, what } : i));
  // A full page load on purpose: it returns to the landing page and drops every
  // bit of the previous person's data from memory, which matters on shared phones.
  const leave = () => {
    tokenStore.clear();
    window.location.assign("/");
  };
  const tabs = items.filter((i) => i.to !== "/app/profile" && i.to !== "/app/settings");
  return (
    <>
      <header className="appbar">
        <div className="appbar-in">
          <Logo to="/app" />
          <AccountMenu user={user} items={items} onLogout={leave} pending={pending} />
        </div>
      </header>
      <main className="main">
        <Outlet />
        <footer className="footer applegal">
          <LegalLine />
        </footer>
      </main>
      {/* Profile is in the account menu, so the bottom bar keeps room for the labels. */}
      <nav className="tabbar" aria-label="Main" style={{ "--tabs": tabs.length }}>
        <Links items={tabs} />
      </nav>
    </>
  );
}
