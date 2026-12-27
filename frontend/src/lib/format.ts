export function formatINR(value: string | number | null | undefined): string {
  const num = Number(value ?? 0);
  if (Number.isNaN(num)) return "₹0";
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: Number.isInteger(num) ? 0 : 2,
  }).format(num);
}

export function statusLabel(status: string): string {
  if (status === "likely_covered") return "Likely Covered";
  if (status === "likely_not_covered") return "Likely Not Covered";
  return "Needs Checking";
}

export function statusBadgeClasses(status: string): string {
  if (status === "likely_covered") {
    return "bg-emerald-50 text-emerald-700 border border-emerald-200";
  }
  if (status === "likely_not_covered") {
    return "bg-rose-50 text-rose-700 border border-rose-200";
  }
  return "bg-amber-50 text-amber-800 border border-amber-200";
}

export function categoryLabel(category: string): string {
  const map: Record<string, string> = {
    room_rent: "Room Rent",
    icu: "ICU Bed",
    professional_fee: "Doctor / OT Fee",
    medicines_diagnostics: "Medicines & Labs",
    implant: "Fixed-MRP Implant",
    device: "Medical Device",
    consumables: "Consumables / Admin",
    gst: "GST (Parent Ratio)",
    modern_treatment: "Modern / Robotic",
    unknown: "Unclassified",
  };
  return map[category] || category;
}
