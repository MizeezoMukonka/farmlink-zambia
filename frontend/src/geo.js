// Small distance helpers for suggesting a district from the device's position.
// The server never trusts this: it only pre-fills a choice the person then reviews.

export function haversineKm([lat1, lon1], [lat2, lon2]) {
  const rad = (d) => (d * Math.PI) / 180;
  const h =
    Math.sin(rad(lat2 - lat1) / 2) ** 2 +
    Math.cos(rad(lat1)) * Math.cos(rad(lat2)) * Math.sin(rad(lon2 - lon1) / 2) ** 2;
  return 2 * 6371.0088 * Math.asin(Math.sqrt(h));
}

/** The district whose centre is closest to a position, from the /locations/areas list. */
export function nearestDistrict(areas, lat, lon) {
  let best = null;
  for (const province of areas) {
    for (const d of province.districts) {
      const km = haversineKm([lat, lon], [d.lat, d.lon]);
      if (!best || km < best.km) best = { province: province.name, district: d.name, km };
    }
  }
  return best;
}

/** "About 15 km" / "Under 5 km" for the rounded distance the server sends. */
export function distanceText(km) {
  if (km === null || km === undefined) return null;
  return km < 5 ? "Under 5 km" : `About ${km} km`;
}

/** Plain-language reasons the browser could not give a position (keyed by GeolocationPositionError.code). */
export const GEO_HELP = {
  1: "Location permission was declined. That is fine: choose your province and district instead.",
  2: "Your device could not work out its position. Choose your province and district instead.",
  3: "Finding your position took too long. Try again, or choose your province and district instead.",
};
