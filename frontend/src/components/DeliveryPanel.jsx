import { Truck } from "lucide-react";
import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { deliveryWords, vehicleLabel } from "../delivery";
import { useAction } from "../hooks";
import { ErrorNotice } from "./Common";

/** On an accepted enquiry: ask for a courier, see how the delivery is going, or cancel it. */
export default function DeliveryPanel({ enquiry: e, onChanged }) {
  const { busy, error, run } = useAction();
  const [open, setOpen] = useState(false);
  const [note, setNote] = useState("");
  const d = e.delivery;
  const live = d && ["requested", "accepted"].includes(d.status);

  const send = (path, json) =>
    run(async () => {
      await api(path, { method: "POST", json });
      setOpen(false);
      setNote("");
      onChanged();
    });

  if (!d && e.status !== "accepted") return null;
  return (
    <section className="delivery-panel" aria-label="Delivery">
      <h4>
        <Truck size={18} aria-hidden="true" /> Delivery
      </h4>
      {d ? (
        <>
          <p>
            <b>{deliveryWords(d.status)}</b>
            {d.courier_name ? (
              <>
                {" "}
                with <Link to={`/app/people/${d.courier_id}`}>{d.courier_name}</Link>
                {d.vehicle ? ` (${vehicleLabel(d.vehicle).toLowerCase()})` : ""}
              </>
            ) : null}
          </p>
          {live && (
            <button type="button" className="linklike" disabled={busy} onClick={() => send(`/deliveries/${d.id}/cancel`)}>
              Cancel the delivery
            </button>
          )}
        </>
      ) : open ? (
        <div className="stack-s">
          <label htmlFor={`dn${e.id}`}>Where to collect, and when</label>
          <input id={`dn${e.id}`} value={note} onChange={(ev) => setNote(ev.target.value)} maxLength={300} placeholder="For example: gate by the main road, ask for Mrs Banda, after 2pm" />
          <p className="meta">Do not write a phone number here. Couriers see this note only after they take the job.</p>
          <div className="cta">
            <button type="button" className="btn btn-small" disabled={busy} onClick={() => send("/deliveries", { enquiry_id: e.id, note })}>
              {busy ? "Sending" : "Ask for a courier"}
            </button>
            <button type="button" className="btn btn-quiet btn-small" onClick={() => setOpen(false)}>
              Not now
            </button>
          </div>
        </div>
      ) : (
        <button type="button" className="btn btn-quiet btn-small" onClick={() => setOpen(true)}>
          <Truck size={18} aria-hidden="true" /> Ask for a courier
        </button>
      )}
      <ErrorNotice error={error} />
    </section>
  );
}
