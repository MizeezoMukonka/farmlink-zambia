import { useState } from "react";
import { SCENES } from "./Scenes";

/**
 * A photo slot. It shows a drawn scene until a real photo exists at
 * /photos/<name>.jpg, then fades the photo in over it. If the file is missing
 * or fails to load, the drawing stays, so there is never a broken image.
 */
export default function Photo({ name, alt, scene = "field", className = "", position = "center" }) {
  const [loaded, setLoaded] = useState(false);
  const Scene = SCENES[scene];
  return (
    <div className={`photo ${className}`} role="img" aria-label={alt}>
      <Scene />
      <img
        src={`/photos/${name}.jpg`}
        alt=""
        loading="lazy"
        className={loaded ? "loaded" : ""}
        style={{ objectPosition: position }}
        onLoad={(e) => setLoaded(e.currentTarget.naturalWidth > 0)}
        onError={() => setLoaded(false)}
      />
    </div>
  );
}
