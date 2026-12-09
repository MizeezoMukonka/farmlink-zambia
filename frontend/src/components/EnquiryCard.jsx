import { Check, CircleCheck, CircleX, Clock, PackageCheck, X } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { api, mediaUrl } from "../api";
import { useAction } from "../hooks";
import { localDay, money, qty, titleCase } from "../format";
import { Avatar, buyerTypeShort, ErrorNotice } from "./Common";
import DeliveryPanel from "./DeliveryPanel";

const STATUS = {
  pending: { buyer: "Waiting for the farmer", farmer: "Needs your answer", cls: "pill-pending", Icon: Clock },
  accepted: { buyer: "Accepted", farmer: "Accepted", cls: "pill-confirmed", Icon: CircleCheck },
  rejected: { buyer: "Declined", farmer: "Declined", cls: "pill-declined", Icon: CircleX },
  cancelled: { buyer: "Cancelled", farmer: "Cancelled", cls: "pill-cancelled", Icon: CircleX },
  completed: { buyer: "Sale completed", farmer: "Sale completed", cls: "pill-confirmed", Icon: PackageCheck },
};

/**
 * One purchase enquiry. Farmers accept or decline (with an optional note), mark an
 * accepted one completed, or cancel it. Buyers can cancel one that is waiting or accepted.
 */
export default function EnquiryCard({ enquiry: e, role, onChanged }) {
  const { busy, error, run } = useAction();
  const [note, setNote] = useState("");
  const [asking, setAsking] = useState(false); // confirm step before cancelling
  const s = STATUS[e.status];
  const farmer = role === "farmer";
  const other = farmer ? e.buyer : e.seller;

  const post = (path, json) =>
    run(async () => {
      await api(`/enquiries/${e.id}/${path}`, { method: "POST", json });
      setAsking(false);
      onChanged();
    });

  const canCancel = farmer ? e.status === "accepted" : e.status === "pending" || e.status === "accepted";

  return (
    <article className={`card enq${e.unread ? " unread" : ""}`} aria-label={`Enquiry about ${e.listing.crop}`}>
      <div className="enq-head">
        {e.listing.image_url ? (
          <img className="enq-img" src={mediaUrl(e.listing.image_url)} alt="" loading="lazy" />
        ) : (
          <div className="enq-img nophoto" aria-hidden="true">
            {e.listing.crop.slice(0, 1).toUpperCase()}
          </div>
        )}
        <div className="enq-main">
          <h3>
            {qty(e.quantity, e.unit)} <span className="cap">{e.listing.crop}</span>
          </h3>
          <div className="meta">
            About {money(e.estimated_total)} at {money(e.listing.price)} per {e.unit} (a guide only)
          </div>
          {e.proposed_price != null && (
            <div className="meta">
              <b>{farmer ? "Buyer offers" : "You offered"} {money(e.proposed_price)} per {e.unit}</b>
            </div>
          )}
          <div className="meta">Sent {localDay(e.created_at)}</div>
        </div>
        <span className={`pill ${s.cls}`}>
          <s.Icon size={15} aria-hidden="true" />
          {farmer ? s.farmer : s.buyer}
        </span>
      </div>

      <div className="enq-who">
        <Avatar name={other.name} src={other.picture_url} size={36} />
        <div>
          <b>
            <Link to={`/app/people/${other.id}`}>{other.name}</Link>
          </b>
          <div className="meta">
            {farmer ? `${titleCase(buyerTypeShort(other.buyer_type))}, ` : "Farmer, "}
            {other.area}
          </div>
        </div>
      </div>

      {e.message && (
        <blockquote className="enq-msg">
          <span className="sr-only">{farmer ? "Their message: " : "Your message: "}</span>
          {e.message}
        </blockquote>
      )}
      {e.response && (
        <blockquote className="enq-msg reply">
          <span className="sr-only">{farmer ? "Your reply: " : "Farmer's reply: "}</span>
          {e.response}
        </blockquote>
      )}

      <ErrorNotice error={error} />

      {farmer && e.status === "pending" && (
        <div className="enq-actions">
          <label htmlFor={`note${e.id}`} className="sr-only">
            Note to the buyer
          </label>
          <input id={`note${e.id}`} value={note} onChange={(ev) => setNote(ev.target.value)} maxLength={300} placeholder="Add a note, for example when and where to meet" />
          <div className="cta">
            <button type="button" className="btn btn-small" disabled={busy} onClick={() => post("respond", { action: "accept", note })}>
              <Check size={18} aria-hidden="true" /> Accept
            </button>
            <button type="button" className="btn btn-quiet btn-small" disabled={busy} onClick={() => post("respond", { action: "reject", note })}>
              <X size={18} aria-hidden="true" /> Decline
            </button>
          </div>
        </div>
      )}

      {farmer && e.status === "accepted" && (
        <div className="cta" style={{ marginTop: 12 }}>
          <button type="button" className="btn btn-small" disabled={busy} onClick={() => post("complete")}>
            <PackageCheck size={18} aria-hidden="true" /> Mark sale as completed
          </button>
        </div>
      )}

      <DeliveryPanel enquiry={e} onChanged={onChanged} />

      {canCancel && (
        <div style={{ marginTop: 12 }}>
          {asking ? (
            <div className="cta">
              <button type="button" className="btn btn-danger btn-small" disabled={busy} onClick={() => post("cancel")}>
                {busy ? "Cancelling" : "Yes, cancel it"}
              </button>
              <button type="button" className="btn btn-quiet btn-small" onClick={() => setAsking(false)}>
                Keep it
              </button>
            </div>
          ) : (
            <button type="button" className="linklike" onClick={() => setAsking(true)}>
              Cancel this enquiry
            </button>
          )}
        </div>
      )}
      <p className="meta" style={{ marginTop: 8 }}>
        <Link to={`/app/${farmer ? `harvests/${e.listing.id}` : `marketplace/${e.listing.id}`}`}>View the listing</Link>
      </p>
    </article>
  );
}
