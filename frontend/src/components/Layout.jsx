import { ClipboardList, House, LogOut, PackagePlus, Sprout, Store, Handshake, UserRound } from "lucide-react";
import { Link, NavLink, Outlet } from "react-router-dom";
import { tokenStore } from "../api";
import { useAuth } from "../auth";
import { Avatar } from "./Common";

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
  { to: "/app/offers", label: "Offers", Icon: Handshake },
  { to: "/app/profile", label: "Profile", Icon: UserRound },
];
const BUYER_NAV = [
  { to: "/app", label: "My demand", Icon: Store, end: true },
  { to: "/app/demands/new", label: "Add demand", Icon: ClipboardList },
  { to: "/app/offers", label: "Offers", Icon: Handshake },
  { to: "/app/profile", label: "Profile", Icon: UserRound },
];

function Links({ items }) {
  return items.map(({ to, label, Icon, end }) => (
    <NavLink key={to} to={to} end={end} className={({ isActive }) => `navlink${isActive ? " active" : ""}`}>
      <Icon size={20} aria-hidden="true" />
      {label}
    </NavLink>
  ));
}

export default function AppShell() {
  const { user } = useAuth();
  const items = user.role === "farmer" ? FARMER_NAV : BUYER_NAV;
  // A full page load on purpose: it returns to the landing page and drops every
  // bit of the previous person's data from memory, which matters on shared phones.
  const leave = () => {
    tokenStore.clear();
    window.location.assign("/");
  };
  return (
    <>
      <header className="appbar">
        <div className="appbar-in">
          <Logo to="/app" />
          <nav className="topnav" aria-label="Main">
            <Links items={items} />
          </nav>
          <div className="who">
            <Link to="/app/profile" className="whoname" aria-label="Your profile">
              <Avatar name={user.name} src={user.picture_url} size={34} />
              <b>{user.name}</b>
            </Link>
            <button type="button" className="btn btn-quiet btn-small" onClick={leave}>
              <LogOut size={18} aria-hidden="true" />
              Log out
            </button>
          </div>
        </div>
      </header>
      <main className="main">
        <Outlet />
      </main>
      <nav className="tabbar" aria-label="Main" style={{ "--tabs": items.length }}>
        <Links items={items} />
      </nav>
    </>
  );
}
