// examples.js - one-click example requests for the demo (amounts in rupees).
// With the default ₹100 threshold: the first is paid automatically, the other
// three wait for a reviewer (one to approve, one to edit, one to reject).
export const EXAMPLES = [
  { label: "Broken phone cover, ₹99", order: "1001", reason: "The phone cover arrived broken", amount: 99 },
  { label: "Defective laptop, ₹54,990", order: "1004", reason: "The laptop screen is defective", amount: 54990 },
  { label: "Jacket no longer wanted, ₹2,999", order: "1002", reason: "I changed my mind about the jacket", amount: 2999 },
  { label: "Damaged smartwatch, ₹3,499", order: "1006", reason: "The smartwatch screen is damaged", amount: 3499 },
];
