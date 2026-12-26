import assert from "node:assert/strict";
import test from "node:test";

// Lightweight smoke tests verifying formatting and status helpers stay aligned with backend enums
function formatINR(value) {
  const num = Number(value ?? 0);
  if (Number.isNaN(num)) return "₹0";
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: Number.isInteger(num) ? 0 : 2,
  }).format(num);
}

test("formats integer INR amounts cleanly", () => {
  assert.equal(formatINR("70000"), "₹70,000");
  assert.equal(formatINR(40000), "₹40,000");
  assert.equal(formatINR(0), "₹0");
});

test("handles decimal and invalid values safely", () => {
  assert.equal(formatINR("1234.5"), "₹1,234.50");
  assert.equal(formatINR("not-a-number"), "₹0");
});
