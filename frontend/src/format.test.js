import { describe, expect, it } from "vitest";
import { priceText, qty } from "./format";

describe("qty", () => {
  it("uses the unit and its plural", () => {
    expect(qty(500, "kg")).toBe("500 kg");
    expect(qty(1, "bag")).toBe("1 bag");
    expect(qty(3, "bag")).toBe("3 bags");
    expect(qty(12, "head")).toBe("12 head");
    expect(qty(1200, "crate")).toBe("1,200 crates");
  });
  it("defaults to kilograms", () => {
    expect(qty(5)).toBe("5 kg");
  });
});

describe("priceText", () => {
  it("shows kwacha per unit", () => {
    expect(priceText("18.00", "kg")).toBe("K18 per kg");
    expect(priceText(900, "head", "ZMW")).toBe("K900 per head");
  });
  it("does not show K0 when no price was set", () => {
    expect(priceText(0, "kg")).toBe("Price on request");
  });
});

import { localDay } from "./format";

describe("localDay", () => {
  it("reads a zone-less server time as UTC", () => {
    // 22:30 UTC on 23 Nov is already the 24th in Zambia (UTC+2), and the 23rd in UTC
    const out = localDay("2026-11-23T22:30:00");
    expect(["23 Nov", "24 Nov"]).toContain(out);
    expect(localDay("2026-11-23T22:30:00")).toBe(localDay("2026-11-23T22:30:00Z"));
  });
  it("keeps an explicit zone", () => {
    expect(localDay("2026-11-23T10:00:00+00:00")).toBe(localDay("2026-11-23T10:00:00Z"));
  });
});
