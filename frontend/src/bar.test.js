import { describe, expect, it } from "vitest";
import { describeError } from "./api";
import { barSegments, sumStatuses } from "./bar";
import { daysUntil, kg, money, whenText } from "./format";

// The 500 kg tomato example after a processor confirmed 150 kg.
const status = {
  expected_kg: 500,
  confirmed_kg: 150,
  offered_kg: 0,
  matched_market_kg: 250,
  alternative_kg: 0,
  unplaced_kg: 100,
  surplus_kg: 100,
};

describe("harvest bar", () => {
  it("splits the harvest into parts that add up to 100%", () => {
    const parts = barSegments(status);
    const total = parts.reduce((n, p) => n + p.pct, 0);
    expect(total).toBeCloseTo(100);
    expect(parts.find((p) => p.key === "confirmed").pct).toBeCloseTo(30);
    expect(parts.find((p) => p.key === "unplaced").kg).toBe(100);
  });

  it("does not divide by zero", () => {
    expect(barSegments({ ...status, expected_kg: 0 }).every((p) => p.pct === 0)).toBe(true);
  });

  it("adds harvests together for the season bar", () => {
    const sum = sumStatuses([status, status]);
    expect(sum.expected_kg).toBe(1000);
    expect(sum.confirmed_kg).toBe(300);
  });
});

describe("formatting", () => {
  it("formats kilograms and Kwacha without extra zeros", () => {
    expect(kg(500)).toBe("500 kg");
    expect(kg(1250)).toBe("1,250 kg");
    expect(money("18.00")).toBe("K18");
    expect(money("16.5")).toBe("K16.5");
  });

  it("describes how soon a harvest is ready", () => {
    const today = new Date(2026, 9, 29);
    expect(daysUntil("2026-11-03", today)).toBe(5);
    expect(whenText("2026-11-03", today)).toBe("ready in 5 days");
    expect(whenText("2026-10-29", today)).toBe("ready today");
    expect(whenText("2026-10-30", today)).toBe("ready tomorrow");
    expect(whenText("2026-10-01", today)).toBe("date has passed");
  });
});

describe("error messages", () => {
  it("passes plain messages through", () => {
    expect(describeError("Only 20 kg of this harvest is still uncommitted.")).toBe(
      "Only 20 kg of this harvest is still uncommitted."
    );
  });

  it("turns validation errors into readable sentences", () => {
    const detail = [{ loc: ["body", "quantity_kg"], msg: "Input should be greater than 0" }];
    expect(describeError(detail)).toBe("Quantity must be more than 0.");
  });

  it("has a fallback", () => {
    expect(describeError(undefined)).toMatch(/Something went wrong/);
  });
});
