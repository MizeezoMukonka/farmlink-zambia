import { useEffect } from "react";
import { Link } from "react-router-dom";
import { CONTACT_EMAIL, LEGAL_UPDATED, LEGAL_VERSION, OPERATOR, PRODUCT } from "../legal";

function Page({ title, children }) {
  useEffect(() => {
    document.title = `${title} · FarmLink`;
    window.scrollTo(0, 0);
  }, [title]);
  return (
    <article className="legal">
      <h1>{title}</h1>
      <p className="meta">
        Last updated {LEGAL_UPDATED} (version {LEGAL_VERSION}).{" "}
        <Link to="/terms">Terms of Use</Link> · <Link to="/privacy">Privacy Policy</Link>
      </p>
      {children}
    </article>
  );
}

function Contact() {
  return CONTACT_EMAIL ? (
    <p>
      Write to us at <a href={`mailto:${CONTACT_EMAIL}`}>{CONTACT_EMAIL}</a>.
    </p>
  ) : (
    <p>Contact the FarmLink team through the people who invited you to the pilot.</p>
  );
}

export function PrivacyPage() {
  return (
    <Page title="Privacy Policy">
      <p>
        This explains what personal information {PRODUCT} collects, why, who can see it, and what you can ask us to do
        with it. {PRODUCT} is a pilot run by {OPERATOR} ("we", "us"). We try to follow Zambia's Data Protection Act, 2021.
      </p>

      <h2>1. What we collect, and why</h2>
      <table className="legal-table">
        <thead>
          <tr>
            <th>What</th>
            <th>Why we need it</th>
            <th>Who can see it</th>
          </tr>
        </thead>
        <tbody>
          <tr>
            <td>Your name, email address, password, whether you are a farmer, a buyer or a courier, and the place you typed when you joined</td>
            <td>To create your account, let you log in, and tell farmers and buyers apart. Your password is stored only as a scrambled code, so nobody, including us, can read it.</td>
            <td>Your name and place are shown with what you sell. Your email and password are never shown to anyone.</td>
          </tr>
          <tr>
            <td>Optional profile: picture and "about you" text</td>
            <td>So buyers and farmers can see who they are dealing with.</td>
            <td>People who are logged in to FarmLink</td>
          </tr>
          <tr>
            <td>Your province and district, and, only if you choose to give it, a more exact point on the map</td>
            <td>To show how far farms are from buyers. The exact point is used only to work out distances.</td>
            <td>Province and district can be seen with your listings. The exact point is never shown to anyone. Other people see only a rounded distance, for example "about 15 km".</td>
          </tr>
          <tr>
            <td>What you list for sale: crop, amounts, price, dates, description and photos</td>
            <td>To run the marketplace.</td>
            <td>Anyone, including visitors without an account, together with your name and district</td>
          </tr>
          <tr>
            <td>If you are a courier: what you deliver with and the provinces you cover. For a delivery: the note the person who asked for the courier wrote, and the steps (taken, collected, delivered) with their times</td>
            <td>To match couriers with delivery requests and show everyone how a delivery is going.</td>
            <td>
              Your vehicle and name are shown to the farmer and buyer whose delivery you take. Couriers browsing open jobs see only the produce and the general areas. The farmer's and buyer's names and the collection note are shown only to the courier who takes the job.
            </td>
          </tr>
          <tr>
            <td>Enquiries, offers, prices you propose and messages</td>
            <td>So a buyer and a farmer can agree a sale.</td>
            <td>Only the farmer and buyer in that conversation</td>
          </tr>
          <tr>
            <td>Technical records: your internet address and the time of requests</td>
            <td>To keep FarmLink secure, limit abuse such as repeated password guessing, and fix faults.</td>
            <td>Only our team and our hosting providers</td>
          </tr>
          <tr>
            <td>Emails we send you about your account and enquiries</td>
            <td>To tell you when something needs your attention. You can switch these off in Settings.</td>
            <td>You</td>
          </tr>
        </tbody>
      </table>
      <p>
        <strong>What we do not collect:</strong> your phone number, bank or mobile money details, your national ID, or
        your exact location unless you choose to give it. We do not show advertisements, we do not use analytics or
        tracking tools, and we do not sell your information.
      </p>
      <p>
        We use your information only for the reasons above. Please do not put phone numbers or other private details in
        your public descriptions or listings, because anyone can read them.
      </p>

      <h2>2. Why we are allowed to use it</h2>
      <p>
        You agree to this policy when you create an account, and we need your information to give you the service you
        asked for. You can withdraw your agreement at any time by asking us to delete your account (see section 7).
      </p>

      <h2>3. Cookies and similar technologies</h2>
      <p>
        FarmLink does <strong>not use cookies</strong>. To keep you logged in on your phone or computer, the website
        saves a small login token in your browser's local storage. It is needed for the service to work, it is used for
        nothing else, and it is removed when you log out. Because we use no tracking or advertising cookies, we do not
        show a cookie banner. If we ever add anything that tracks you, we will ask you first.
      </p>

      <h2>4. Where your information is kept, and who helps us</h2>
      <p>We use these services to run FarmLink. They handle your information on our behalf:</p>
      <ul>
        <li>Supabase: our database and the pictures and photos you upload (servers in Germany).</li>
        <li>Render: the servers that run FarmLink (servers in the United States or Europe).</li>
        <li>Vercel: delivers the website pages to your device.</li>
        <li>An email service, when we switch on emails, to send you messages.</li>
      </ul>
      <p>
        This means your information is stored and processed <strong>outside Zambia</strong>. By creating an account you
        agree to this. We choose providers that protect information with encryption in transit and access controls. We do
        not sell or share your information with anyone else, except where the law requires it.
      </p>

      <h2>5. How long we keep it</h2>
      <p>
        We keep your information while your account is open. If you ask us to delete your account, we delete or
        anonymise it within 30 days. Short-lived technical records and backups may stay for a limited time after that
        before they are removed, and we may keep what the law requires us to keep.
      </p>

      <h2>6. How we protect it</h2>
      <p>
        Passwords are stored scrambled, connections are encrypted, exact locations and email addresses are never shown
        to other users, uploaded pictures are cleaned of hidden location data, and repeated login attempts are limited.
        No system is perfectly secure. If something goes wrong that could harm you, we will tell you and the
        authorities as the law requires.
      </p>

      <h2>7. Your rights</h2>
      <p>You can ask us to:</p>
      <ul>
        <li>tell you what information we hold about you and give you a copy;</li>
        <li>correct information that is wrong (you can also change your profile and location yourself in the app);</li>
        <li>delete your account and your information;</li>
        <li>stop using your information for a purpose you object to, or stop emails (Settings).</li>
      </ul>
      <Contact />
      <p>
        If you are not happy with how we handled your information, you can complain to the Data Protection Commissioner
        or the authority responsible for data protection in Zambia.
      </p>

      <h2>8. Adults only</h2>
      <p>FarmLink is for people aged 18 and over. Please do not create an account if you are younger.</p>

      <h2>9. Changes</h2>
      <p>
        If we change this policy in an important way, we will update the date above and, where it matters, ask you to
        agree again.
      </p>
      <p className="meta">
        This policy is written in plain language for a pilot. It is not legal advice.
      </p>
    </Page>
  );
}

export function TermsPage() {
  return (
    <Page title="Terms of Use">
      <p>
        These terms are the rules for using {PRODUCT}, a pilot run by {OPERATOR} ("we", "us"). By creating an account or
        using FarmLink you agree to them and to our <Link to="/privacy">Privacy Policy</Link>.
      </p>

      <h2>1. What FarmLink is</h2>
      <p>
        FarmLink helps farmers and buyers in Zambia find each other and agree sales. We introduce you. We are{" "}
        <strong>not a party to any sale</strong>. We do not buy or sell produce, handle payments or delivery, inspect
        quality, or promise that a buyer will buy or a farmer will deliver. Agree price, quantity, collection and payment
        directly with the other person, and check the produce yourself.
      </p>

      <h2>2. Your account</h2>
      <ul>
        <li>You must be 18 or older.</li>
        <li>Give true information, keep your password private, and keep one account.</li>
        <li>You are responsible for what happens on your account. Tell us if someone else has used it.</li>
      </ul>

      <h2>3. What you post</h2>
      <ul>
        <li>Listings, prices, quantities, dates and photos must be true and must be yours to share.</li>
        <li>Keep quantities up to date. Quantities held by accepted enquiries are reserved for that buyer.</li>
        <li>Do not post anything unlawful, misleading, offensive, or that belongs to someone else.</li>
        <li>
          You keep ownership of what you post. You allow us to show it on FarmLink, including to visitors without an
          account, so the service can work.
        </li>
        <li>Do not put phone numbers or private details in public descriptions: anyone can read them.</li>
      </ul>

      <h2>4. How to behave</h2>
      <p>Please do not:</p>
      <ul>
        <li>send fake enquiries, spam, or abusive messages;</li>
        <li>pretend to be someone else;</li>
        <li>collect other people's information, or copy the marketplace automatically;</li>
        <li>try to break, overload or get around the security of FarmLink.</li>
      </ul>
      <p>
        We may remove content, limit, suspend or close accounts that break these rules or put others at risk, and we may
        report unlawful activity.
      </p>

      <h2>5. Staying safe when you trade</h2>
      <p>
        Couriers are independent people, not employees or agents of {OPERATOR}. A courier is responsible for the produce
        from the moment they collect it until they deliver it, and farmers, buyers and couriers agree between themselves
        what happens if something is lost, damaged or late. We do not insure deliveries or handle payments. Do not put
        phone numbers or other private details in a delivery note.
      </p>
      <p>
        We do not check who people are or whether what they say is true. A "verified" label, where shown, means only what
        it says on the page. Meet in safe public places where you can, do not pay in advance to someone you do not know,
        and trust your judgement.
      </p>

      <h2>6. A pilot service</h2>
      <p>
        FarmLink is an early pilot. It is provided "as it is". It may be slow, change, or be unavailable, and we do not
        promise it will always be free of mistakes. Where the law allows, we are not responsible for losses that come
        from deals between users, from information users post, or from the service being unavailable. Nothing in these
        terms limits rights you have under Zambian law that cannot be limited.
      </p>

      <h2>7. Ownership</h2>
      <p>
        The FarmLink name, design, text and software belong to {OPERATOR}. © {new Date().getFullYear()} {OPERATOR}.{" "}
        {PRODUCT}. All rights reserved. You may use FarmLink for its intended purpose but may not copy, sell or reuse it
        without our written permission.
      </p>

      <h2>8. Ending your use</h2>
      <p>
        You can stop using FarmLink at any time and ask us to delete your account (see the Privacy Policy). We may end or
        change the pilot, and we will try to give notice when we can.
      </p>

      <h2>9. Changes and law</h2>
      <p>
        We may update these terms. If the change is important we will update the date above and may ask you to agree
        again. These terms are governed by the laws of Zambia.
      </p>

      <h2>10. Contact</h2>
      <Contact />
      <p className="meta">
        These terms are written in plain language for a pilot. They are not legal advice.
      </p>
    </Page>
  );
}
