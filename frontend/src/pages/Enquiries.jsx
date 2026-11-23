import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import EnquiryCard from "../components/EnquiryCard";
import { ErrorNotice, Loading } from "../components/Common";
import { useAuth } from "../auth";
import { useLoad } from "../hooks";

const TABS = [
  { value: "", label: "All" },
  { value: "pending", label: "Waiting" },
  { value: "accepted", label: "Accepted" },
  { value: "completed", label: "Completed" },
  { value: "closed", label: "Closed" }, // declined or cancelled, shown together
];

export default function Enquiries() {
  const { user } = useAuth();
  const farmer = user.role === "farmer";
  const [tab, setTab] = useState("");
  const state = useLoad(() => api("/enquiries?limit=100"));

  // Opening the page counts as reading the replies.
  // This waits until the list has loaded so the new replies are still highlighted once.
  useEffect(() => {
    if (!farmer && state.data) {
      api("/enquiries/seen", { method: "POST" })
        .then(() => window.dispatchEvent(new Event("enquiries:changed")))
        .catch(() => {});
    }
  }, [farmer, state.data]);

  const changed = () => {
    state.reload();
    window.dispatchEvent(new Event("enquiries:changed"));
  };

  const all = state.data || [];
  const shown = all.filter((e) => (tab === "" ? true : tab === "closed" ? e.status === "rejected" || e.status === "cancelled" : e.status === tab));
  const count = (v) => all.filter((e) => (v === "" ? true : v === "closed" ? e.status === "rejected" || e.status === "cancelled" : e.status === v)).length;

  return (
    <>
      <div className="pagehead">
        <div>
          <h1>Enquiries</h1>
          <p>{farmer ? "Buyers asking to buy from your listings." : "Produce you have asked farmers to sell you."}</p>
        </div>
      </div>

      {state.loading && !state.data ? (
        <Loading text="Loading enquiries" />
      ) : state.error ? (
        <ErrorNotice error={state.error} retry={state.reload} />
      ) : all.length === 0 ? (
        <div className="empty">
          <h3>No enquiries yet</h3>
          <p>
            {farmer
              ? "When a buyer asks about one of your listings, it shows up here."
              : "Find produce in the marketplace and ask the farmer to sell it to you."}
          </p>
          {!farmer && (
            <Link to="/app/marketplace" className="btn">
              Open marketplace
            </Link>
          )}
        </div>
      ) : (
        <>
          <div className="tabs" role="tablist" aria-label="Filter enquiries">
            {TABS.map((t) => (
              <button key={t.value} type="button" role="tab" aria-selected={tab === t.value} className={`tab${tab === t.value ? " on" : ""}`} onClick={() => setTab(t.value)}>
                {t.label} <span className="tabn">{count(t.value)}</span>
              </button>
            ))}
          </div>
          {shown.length === 0 ? (
            <p className="meta">Nothing here.</p>
          ) : (
            <div className="stack">
              {shown.map((e) => (
                <EnquiryCard key={e.id} enquiry={e} role={user.role} onChanged={changed} />
              ))}
            </div>
          )}
        </>
      )}
    </>
  );
}
