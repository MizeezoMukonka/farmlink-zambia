import { Link } from "react-router-dom";
import { copyright } from "../legal";

/** Terms, Privacy and the rights notice. Shown in every footer. */
export default function LegalLine() {
  return (
    <p className="legal-line">
      <Link to="/terms">Terms of Use</Link> · <Link to="/privacy">Privacy Policy</Link> · {copyright()}
    </p>
  );
}
