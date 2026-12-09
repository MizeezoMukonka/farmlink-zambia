// Words and steps for deliveries, kept in one place so every screen says the same thing.
export const VEHICLES = [
  { value: "bicycle", label: "Bicycle" },
  { value: "motorbike", label: "Motorbike" },
  { value: "car", label: "Car" },
  { value: "van", label: "Van or pickup" },
  { value: "truck", label: "Truck" },
];
export const vehicleLabel = (v) => VEHICLES.find((x) => x.value === v)?.label || v;

const WORDS = {
  requested: { party: "Waiting for a courier", courier: "Waiting for a courier" },
  accepted: { party: "Courier on the way to collect", courier: "Accepted, go and collect" },
  picked_up: { party: "Picked up, on the way", courier: "Picked up, on the way" },
  delivered: { party: "Delivered", courier: "Delivered" },
  cancelled: { party: "Cancelled", courier: "Cancelled" },
};
export const deliveryWords = (status, asCourier = false) => (WORDS[status] || { party: status, courier: status })[asCourier ? "courier" : "party"];

// The order a delivery moves through, used to draw the progress line.
export const STEPS = ["requested", "accepted", "picked_up", "delivered"];
export const stepIndex = (status) => STEPS.indexOf(status);

// Toggle a province in a list of chosen ones, keeping the order of the full list.
export function toggleProvince(chosen, name, all) {
  const next = chosen.includes(name) ? chosen.filter((p) => p !== name) : [...chosen, name];
  return all.filter((p) => next.includes(p));
}
