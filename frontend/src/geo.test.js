import { describe, expect, it } from "vitest";
import { distanceText, haversineKm, nearestDistrict } from "./geo";

const AREAS = [
  { name: "Lusaka", districts: [{ name: "Lusaka", lat: -15.42, lon: 28.28 }, { name: "Chongwe", lat: -15.33, lon: 28.68 }] },
  { name: "Copperbelt", districts: [{ name: "Kitwe", lat: -12.8, lon: 28.21 }, { name: "Ndola", lat: -12.97, lon: 28.63 }] },
];

describe("geo helpers", () => {
  it("measures Lusaka to Ndola at roughly 275 km", () => {
    const km = haversineKm([-15.42, 28.28], [-12.97, 28.63]);
    expect(km).toBeGreaterThan(265);
    expect(km).toBeLessThan(285);
  });
  it("is zero for the same point", () => {
    expect(haversineKm([-15, 28], [-15, 28])).toBe(0);
  });
  it("finds the nearest district and its province", () => {
    expect(nearestDistrict(AREAS, -15.4, 28.3)).toMatchObject({ province: "Lusaka", district: "Lusaka" });
    expect(nearestDistrict(AREAS, -12.85, 28.2)).toMatchObject({ province: "Copperbelt", district: "Kitwe" });
    expect(nearestDistrict(AREAS, -15.3, 28.7)).toMatchObject({ district: "Chongwe" });
  });
  it("words distances plainly", () => {
    expect(distanceText(0)).toBe("Under 5 km");
    expect(distanceText(45)).toBe("About 45 km");
    expect(distanceText(null)).toBeNull();
  });
});
