import { Handshake } from "lucide-react";
import { api } from "../api";
import { useAuth } from "../auth";
import OfferCard from "../components/OfferCard";
import { ErrorNotice, Loading } from "../components/Common";
import { useLoad } from "../hooks";

const GROUPS = [
  { title: "Waiting for a reply", match: (o) => o.status === "pending" },
  { title: "Confirmed", match: (o) => o.status === "accepted" || o.status === "partially_accepted" },
  { title: "Closed", match: (o) => ["rejected", "cancelled"].includes(o.status) },
];

export default function Offers() {
  const { user } = useAuth();
  const { data, error, loading, reload } = useLoad(() => api("/offers"));

  if (loading) return <Loading text="Loading offers" />;
  if (error) return <ErrorNotice error={error} retry={reload} />;

  return (
    <>
      <div className="pagehead">
        <div>
          <h1>Offers</h1>
          <p>{user.role === "farmer" ? "Offers you have sent." : "Offers farmers have sent you."}</p>
        </div>
      </div>

      {data.length === 0 ? (
        <div className="empty">
          <Handshake size={32} aria-hidden="true" />
          <h3>No offers yet</h3>
          <p>
            {user.role === "farmer"
              ? "Open a harvest and offer produce to one of the suggested buyers."
              : "When a farmer offers you produce, it will show up here for you to accept or decline."}
          </p>
        </div>
      ) : (
        GROUPS.map((g) => {
          const rows = data.filter(g.match);
          if (rows.length === 0) return null;
          return (
            <section key={g.title}>
              <h2 className="sect">
                {g.title} ({rows.length})
              </h2>
              <div className="stack">
                {rows.map((o) => (
                  <OfferCard key={o.id} offer={o} role={user.role} onChanged={reload} />
                ))}
              </div>
            </section>
          );
        })
      )}
    </>
  );
}
