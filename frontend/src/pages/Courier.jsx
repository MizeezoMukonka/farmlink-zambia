import { Check, MapPin, PackageCheck, PackageOpen, RotateCcw, Truck } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import CoverageFields from "../components/CoverageFields";
import { ErrorNotice, Loading } from "../components/Common";
import { deliveryWords, STEPS, stepIndex } from "../delivery";
import { localDay, qty } from "../format";
import { useAction, useLoad } from "../hooks";

function Progress({ status }) {
  const at = stepIndex(status);
  return (
    <ol className="progress" aria-label="Progress">
      {STEPS.map((s, i) => (
        <li key={s} className={i <= at ? "done" : ""} aria-current={i === at ? "step" : undefined}>
          {deliveryWords(s, true).split(",")[0]}
        </li>
      ))}
    </ol>
  );
}

function JobCard({ job, onChanged }) {
  const { busy, error, run } = useAction();
  const step = (path) =>
    run(async () => {
      await api(`/deliveries/${job.id}/${path}`, { method: "POST" });
      onChanged();
    });
  const open = job.status === "requested";
  return (
    <article className="card job" aria-label={`Delivery of ${job.crop}`}>
      <div className="enq-head">
        <div className="enq-main">
          <h3>
            {qty(job.quantity, job.unit)} <span className="cap">{job.crop}</span>
          </h3>
          <div className="meta">
            <MapPin size={15} aria-hidden="true" /> From {job.pickup_area} to {job.dropoff_area}
          </div>
          <div className="meta">Asked {localDay(job.created_at)}</div>
        </div>
        <span className={`pill ${job.status === "delivered" ? "pill-confirmed" : job.status === "cancelled" ? "pill-cancelled" : "pill-pending"}`}>
          {deliveryWords(job.status, true)}
        </span>
      </div>

      {!open && job.mine && (
        <>
          <dl className="job-people">
            <div>
              <dt>Collect from</dt>
              <dd>{job.farmer_name}, {job.pickup_area}</dd>
            </div>
            <div>
              <dt>Deliver to</dt>
              <dd>{job.buyer_name}, {job.dropoff_area}</dd>
            </div>
            {job.note && (
              <div>
                <dt>Note</dt>
                <dd>{job.note}</dd>
              </div>
            )}
          </dl>
          {job.status !== "cancelled" && <Progress status={job.status} />}
        </>
      )}
      {open && <p className="meta">Names and the collection note are shown once you take the job.</p>}

      <ErrorNotice error={error} />
      <div className="cta" style={{ marginTop: 12 }}>
        {open && (
          <button type="button" className="btn btn-small" disabled={busy} onClick={() => step("accept")}>
            <Check size={18} aria-hidden="true" /> Take this job
          </button>
        )}
        {job.mine && job.status === "accepted" && (
          <>
            <button type="button" className="btn btn-small" disabled={busy} onClick={() => step("pickup")}>
              <PackageOpen size={18} aria-hidden="true" /> I have collected it
            </button>
            <button type="button" className="btn btn-quiet btn-small" disabled={busy} onClick={() => step("release")}>
              <RotateCcw size={18} aria-hidden="true" /> Give the job back
            </button>
          </>
        )}
        {job.mine && job.status === "picked_up" && (
          <button type="button" className="btn btn-small" disabled={busy} onClick={() => step("deliver")}>
            <PackageCheck size={18} aria-hidden="true" /> I have delivered it
          </button>
        )}
      </div>
    </article>
  );
}

function MyDetails() {
  const state = useLoad(() => api("/courier/profile"));
  const { busy, error, run } = useAction();
  const [form, setForm] = useState(null);
  const [saved, setSaved] = useState(false);
  useEffect(() => {
    if (state.data) setForm(state.data);
  }, [state.data]);
  if (state.loading && !form) return <Loading text="Loading your details" />;
  if (state.error) return <ErrorNotice error={state.error} retry={state.reload} />;
  if (!form) return null;
  const save = (next) =>
    run(async () => {
      setSaved(false);
      const out = await api("/courier/profile", { method: "PUT", json: next });
      setForm(out);
      setSaved(true);
    });
  return (
    <section className="card form" aria-label="Your delivery details">
      <h2>Your delivery details</h2>
      <label className="check">
        <input
          id="avail"
          type="checkbox"
          checked={form.available}
          onChange={(e) => {
            const next = { ...form, available: e.target.checked };
            setForm(next);
            save(next);
          }}
        />
        <span>I am available for jobs. Switch this off to stop seeing new ones.</span>
      </label>
      <CoverageFields vehicle={form.vehicle} covers={form.covers} onVehicle={(vehicle) => setForm({ ...form, vehicle })} onCovers={(covers) => setForm({ ...form, covers })} idPrefix="mine" />
      <ErrorNotice error={error} />
      <button type="button" className="btn btn-small" disabled={busy || form.covers.length === 0} onClick={() => save(form)}>
        {busy ? "Saving" : "Save my details"}
      </button>
      {saved && <p className="meta" role="status">Saved.</p>}
    </section>
  );
}

const TABS = [
  { value: "open", label: "Open jobs" },
  { value: "mine", label: "My jobs" },
  { value: "details", label: "My details" },
];

export default function CourierHome() {
  const [tab, setTab] = useState("open");
  const open = useLoad(() => api("/deliveries/open"));
  const mine = useLoad(() => api("/deliveries"));
  const changed = () => {
    open.reload();
    mine.reload();
  };
  const jobs = tab === "open" ? open : mine;
  const active = (mine.data || []).filter((j) => ["accepted", "picked_up"].includes(j.status)).length;

  return (
    <>
      <div className="pagehead">
        <div>
          <h1>Deliveries</h1>
          <p>Carry produce from farms to buyers. You see jobs in the provinces you cover.</p>
        </div>
      </div>
      <div className="tabs" role="tablist" aria-label="Deliveries">
        {TABS.map((t) => (
          <button key={t.value} type="button" role="tab" aria-selected={tab === t.value} className={`tab${tab === t.value ? " on" : ""}`} onClick={() => setTab(t.value)}>
            {t.label}
            {t.value === "open" && open.data ? <span className="tabn">{open.data.length}</span> : null}
            {t.value === "mine" && active ? <span className="tabn">{active}</span> : null}
          </button>
        ))}
      </div>

      {tab === "details" ? (
        <MyDetails />
      ) : jobs.loading && !jobs.data ? (
        <Loading text="Loading jobs" />
      ) : jobs.error ? (
        <ErrorNotice error={jobs.error} retry={jobs.reload} />
      ) : (jobs.data || []).length === 0 ? (
        <div className="empty">
          <Truck size={32} aria-hidden="true" />
          <h3>{tab === "open" ? "No open jobs right now" : "You have not taken a job yet"}</h3>
          <p>{tab === "open" ? "When a farmer or buyer asks for a courier in your provinces, it shows up here. Check that your provinces are right under My details." : "Take a job from Open jobs and it will be listed here."}</p>
          {tab === "mine" && (
            <button type="button" className="btn" onClick={() => setTab("open")}>
              See open jobs
            </button>
          )}
        </div>
      ) : (
        <div className="stack">
          {jobs.data.map((j) => (
            <JobCard key={j.id} job={j} onChanged={changed} />
          ))}
        </div>
      )}
    </>
  );
}
