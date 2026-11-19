import { Check, X } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { useAction } from "../hooks";
import { kg, money, titleCase } from "../format";
import { buyerTypeShort, CropIcon, ErrorNotice, StatusPill } from "./Common";

/**
 * One offer. Farmers can cancel; buyers can accept (all or part), decline, or
 * cancel an order they already confirmed. Only a buyer's acceptance makes a
 * quantity "confirmed".
 */
export default function OfferCard({ offer, role, onChanged }) {
  const { busy, error, setError, run } = useAction();
  const [partial, setPartial] = useState(false);
  const [qty, setQty] = useState(String(offer.quantity_offered_kg));
  const [confirmCancel, setConfirmCancel] = useState(false);

  const pending = offer.status === "pending";
  const confirmed = offer.status === "accepted" || offer.status === "partially_accepted";
  const who = role === "farmer" ? offer.buyer_name : offer.farmer_name;
  const whoId = role === "farmer" ? offer.buyer_id : offer.farmer_id;

  const respond = (body) =>
    run(async () => {
      await api(`/offers/${offer.id}/respond`, { method: "POST", json: body });
      onChanged();
    });

  const cancel = () =>
    run(async () => {
      await api(`/offers/${offer.id}/cancel`, { method: "POST" });
      setConfirmCancel(false);
      onChanged();
    });

  const acceptPart = () => {
    const n = Number(qty);
    if (!Number.isInteger(n) || n < 1 || n > offer.quantity_offered_kg) {
      setError(`Enter a whole number from 1 to ${offer.quantity_offered_kg}.`);
      return;
    }
    respond({ accept: true, quantity_kg: n });
  };

  return (
    <article className="card" aria-label={`Offer of ${offer.crop} to ${who}`}>
      <div className="cardhead">
        <CropIcon crop={offer.crop} />
        <div>
          <h3>
            {kg(offer.quantity_offered_kg)} {offer.crop}
          </h3>
          <div className="meta">
            {role === "farmer" ? "To" : "From"} <Link to={`/app/people/${whoId}`}>{who}</Link>
            {role === "farmer" && offer.buyer_type ? ` (${buyerTypeShort(offer.buyer_type)})` : ""}
            {" · "}
            {offer.price_per_kg > 0 ? `${money(offer.price_per_kg)} per kg` : "donation"}
          </div>
        </div>
        <div className="end">
          <StatusPill status={offer.status} />
        </div>
      </div>

      {confirmed && (
        <p>
          <strong>{kg(offer.quantity_confirmed_kg)}</strong> confirmed
          {offer.status === "partially_accepted" ? ` of the ${kg(offer.quantity_offered_kg)} offered` : ""}.
        </p>
      )}
      {offer.status === "rejected" && <p className="meta">{titleCase(who)} declined this offer. Nothing was committed.</p>}

      <ErrorNotice error={error} />

      {role === "buyer" && pending && (
        <div className="actions">
          {!partial ? (
            <>
              <button type="button" className="btn btn-small" disabled={busy} onClick={() => respond({ accept: true })}>
                <Check size={18} aria-hidden="true" />
                Accept {kg(offer.quantity_offered_kg)}
              </button>
              <button type="button" className="btn btn-quiet btn-small" disabled={busy} onClick={() => setPartial(true)}>
                Accept less
              </button>
              <button type="button" className="btn btn-danger btn-small" disabled={busy} onClick={() => respond({ accept: false })}>
                <X size={18} aria-hidden="true" />
                Decline
              </button>
            </>
          ) : (
            <>
              <label htmlFor={`q${offer.id}`} className="sr-only">
                Kilograms to accept
              </label>
              <input
                id={`q${offer.id}`}
                type="number"
                min="1"
                max={offer.quantity_offered_kg}
                inputMode="numeric"
                value={qty}
                onChange={(e) => setQty(e.target.value)}
              />
              <span>kg</span>
              <button type="button" className="btn btn-small" disabled={busy} onClick={acceptPart}>
                Confirm this amount
              </button>
              <button type="button" className="btn btn-quiet btn-small" onClick={() => setPartial(false)}>
                Back
              </button>
            </>
          )}
        </div>
      )}

      {role === "farmer" && pending && (
        <div className="actions">
          <button type="button" className="btn btn-danger btn-small" disabled={busy} onClick={cancel}>
            Withdraw offer
          </button>
        </div>
      )}

      {confirmed && (
        <div className="actions">
          {!confirmCancel ? (
            <button type="button" className="btn btn-quiet btn-small" onClick={() => setConfirmCancel(true)}>
              Cancel this order
            </button>
          ) : (
            <>
              <span>Cancel this confirmed order?</span>
              <button type="button" className="btn btn-danger btn-small" disabled={busy} onClick={cancel}>
                Yes, cancel it
              </button>
              <button type="button" className="btn btn-quiet btn-small" onClick={() => setConfirmCancel(false)}>
                Keep it
              </button>
            </>
          )}
        </div>
      )}
    </article>
  );
}
