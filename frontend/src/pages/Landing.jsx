import { ArrowRight, Banknote, CalendarDays, Check, Handshake, ShoppingBasket, Smartphone, TriangleAlert } from "lucide-react";
import { Link } from "react-router-dom";
import { Logo } from "../components/Layout";
import Photo from "../components/Photo";

// A small, honest sample so a visitor sees what the app does in one glance.
// These numbers are an illustration, not real data.
const SAMPLE = [
  { cls: "seg-confirmed", w: 30 },
  { cls: "seg-matched", w: 20 },
  { cls: "seg-alternative", w: 30 },
  { cls: "seg-unplaced", w: 20 },
];

export default function Landing() {
  return (
    <>
      <header className="pubbar">
        <Logo />
        <nav aria-label="Account">
          <Link to="/login" className="btn btn-quiet btn-small">
            Log in
          </Link>
          <Link to="/register" className="btn btn-small">
            Join free
          </Link>
        </nav>
      </header>

      <section className="hero">
        <div>
          <h1>Know who will buy your harvest before it is ready.</h1>
          <p className="lead">
            Tell FarmLink what you will harvest and when. We show you the buyers who want it, warn you early if some
            will go unsold, and help you find another place for it, before it spoils.
          </p>
          <div className="cta">
            <Link to="/register" className="btn">
              Add my first harvest
              <ArrowRight size={20} aria-hidden="true" />
            </Link>
            <Link to="/register" className="btn btn-quiet">
              <ShoppingBasket size={20} aria-hidden="true" />I buy produce
            </Link>
          </div>
        </div>

        <div className="hero-photo">
          <Photo name="hero" scene="field" alt="Rows of cabbages growing in a large farm field" />
          <div className="float-card" aria-label="Example of the harvest bar">
            <div className="row">
              <strong>500 kg cabbages</strong>
              <span className="tag">Example</span>
            </div>
            <div className="bar small" aria-hidden="true">
              {SAMPLE.map((s) => (
                <i key={s.cls} className={s.cls} style={{ width: `${s.w}%` }} />
              ))}
            </div>
            <p className="tag" style={{ marginTop: 8 }}>
              150 kg confirmed, 100 kg with suggested buyers, 150 kg for a processor, 100 kg still needs a buyer.
            </p>
          </div>
        </div>
      </section>

      <section className="section" aria-labelledby="how">
        <h2 id="how">How it works</h2>
        <p className="sub">Three steps. You can do all of it from a phone.</p>
        <ol className="steps">
          <li>
            <span className="stepicon" aria-hidden="true">
              <CalendarDays size={26} />
            </span>
            <h3>Tell us what is coming</h3>
            <p>Your crop, how many kilograms, the day it will be ready, and the price you want.</p>
          </li>
          <li>
            <span className="stepicon" aria-hidden="true">
              <TriangleAlert size={26} />
            </span>
            <h3>See the gap early</h3>
            <p>We compare your harvest with what buyers have asked for, and tell you how many kilograms have no buyer yet.</p>
          </li>
          <li>
            <span className="stepicon" aria-hidden="true">
              <Handshake size={26} />
            </span>
            <h3>Send an offer</h3>
            <p>Offer produce to a buyer, a processor or a community kitchen. It only counts once they say yes.</p>
          </li>
        </ol>
      </section>

      <section className="section" aria-labelledby="who">
        <h2 id="who">Made for both sides of the market</h2>
        <p className="sub">Farmers need buyers. Buyers need reliable supply. FarmLink puts them in one place.</p>
        <div className="audience">
          <article>
            <Photo name="farmers" scene="crate" alt="Ripe tomatoes growing on the vine" />
            <div className="body">
              <h3>For farmers</h3>
              <ul className="ticks">
                <li>
                  <Check size={20} className="icon" aria-hidden="true" />
                  See buyers before you harvest
                </li>
                <li>
                  <Check size={20} className="icon" aria-hidden="true" />
                  Get an early warning when produce may go unsold
                </li>
                <li>
                  <Banknote size={20} className="icon" aria-hidden="true" />
                  Compare what buyers will pay with your price
                </li>
                <li>
                  <Smartphone size={20} className="icon" aria-hidden="true" />
                  Works on a basic smartphone
                </li>
              </ul>
              <Link to="/register" className="btn btn-small">
                Join as a farmer
              </Link>
            </div>
          </article>
          <article>
            <Photo name="market" scene="market" alt="Crates of fresh tomatoes ready for market" />
            <div className="body">
              <h3>For buyers</h3>
              <ul className="ticks">
                <li>
                  <Check size={20} className="icon" aria-hidden="true" />
                  Post what you need and the price you will pay
                </li>
                <li>
                  <Check size={20} className="icon" aria-hidden="true" />
                  Get offers from farmers growing it now
                </li>
                <li>
                  <Check size={20} className="icon" aria-hidden="true" />
                  Traders, restaurants, shops, processors and community kitchens
                </li>
                <li>
                  <Check size={20} className="icon" aria-hidden="true" />
                  Accept all, part, or none of an offer
                </li>
              </ul>
              <Link to="/register" className="btn btn-small btn-quiet">
                Join as a buyer
              </Link>
            </div>
          </article>
        </div>
      </section>

      <section className="section" aria-labelledby="field">
        <h2 id="field">From the field to the market</h2>
        <p className="sub">Every kilogram you grow is worth more when it reaches a buyer on time.</p>
        <div className="gallery">
          <figure>
            <Photo name="machines" scene="field" alt="Tractors cutting a green field" />
            <figcaption>Grow</figcaption>
          </figure>
          <figure>
            <Photo name="fieldwork" scene="field" alt="Farm work: seedlings, greenhouses, maize and irrigation" position="center 30%" />
            <figcaption>Harvest</figcaption>
          </figure>
          <figure>
            <Photo name="harvest-tech" scene="market" alt="Farm, grain store, truck and handshake linked by a laptop dashboard" position="center 15%" />
            <figcaption>Sell</figcaption>
          </figure>
        </div>
      </section>

      <div className="band">
        <div className="section">
          <h2>Less food wasted. More money kept by farmers.</h2>
          <Link to="/register" className="btn">
            Start free
            <ArrowRight size={20} aria-hidden="true" />
          </Link>
        </div>
      </div>

      <footer className="footer">
        <p>
          FarmLink Zambia is an early pilot by SyntaxSavvy Technologies. Buyers, prices and demand you see come from people
          using the pilot. FarmLink does not handle payments or delivery yet: agree those directly with the other person.
        </p>
      </footer>
    </>
  );
}
