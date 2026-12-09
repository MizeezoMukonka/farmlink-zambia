import { describe, expect, it } from "vitest";
import { deliveryWords, stepIndex, toggleProvince, vehicleLabel } from "./delivery";

describe("delivery words", () => {
  it("speaks to each side", () => {
    expect(deliveryWords("accepted")).toBe("Courier on the way to collect");
    expect(deliveryWords("accepted", true)).toBe("Accepted, go and collect");
    expect(deliveryWords("delivered")).toBe("Delivered");
  });
  it("never shows a blank for an unknown status", () => {
    expect(deliveryWords("mystery")).toBe("mystery");
  });
  it("orders the steps", () => {
    expect(["requested", "accepted", "picked_up", "delivered"].map(stepIndex)).toEqual([0, 1, 2, 3]);
    expect(stepIndex("cancelled")).toBe(-1);
  });
  it("names vehicles", () => {
    expect(vehicleLabel("van")).toBe("Van or pickup");
    expect(vehicleLabel("hovercraft")).toBe("hovercraft");
  });
});

describe("toggleProvince", () => {
  const all = ["Central", "Copperbelt", "Lusaka"];
  it("adds and removes while keeping the list order", () => {
    expect(toggleProvince(["Lusaka"], "Central", all)).toEqual(["Central", "Lusaka"]);
    expect(toggleProvince(["Central", "Lusaka"], "Central", all)).toEqual(["Lusaka"]);
  });
  it("ignores names that are not real provinces", () => {
    expect(toggleProvince([], "Narnia", all)).toEqual([]);
  });
});
