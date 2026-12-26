import type {
  BillItem,
  CaseRecord,
  DraftLetter,
  EvaluationResult,
  PolicyClauseCitation,
  PolicyLimits,
  SampleSummary,
} from "./types";

const BASE_LIMITS: PolicyLimits = {
  policy_name: "Arogya Shield Retail Health Plan (Synthetic)",
  insurer_name: "SampleCare General Insurance Co. Ltd.",
  policy_number: "DEMO-POL-2026-004192",
  sum_insured: "500000",
  room_rent_daily_cap: "5000",
  icu_daily_cap: "10000",
  proportionate_deduction_applies: true,
  deductible_amount: "0",
  copay_pct: "0",
  excluded_categories: ["consumables"],
  consumables_rider_active: false,
  missing_fields: [],
};

const CLAUSES: Record<string, PolicyClauseCitation> = {
  "CL-2.1": {
    clause_code: "CL-2.1",
    title: "In-Patient Medical Practitioner & Surgical Fees",
    category: "professional_fee",
    rule_type: "covered",
    page_number: 2,
    text: "We cover fees charged by qualified Medical Practitioners, Surgeons, Anaesthetists, Consultants, and Operation Theatre charges directly linked to an admissible in-patient procedure. Where the Insured occupies a room above the eligible Room Rent limit, associated charges are subject to Clause CL-3.2.",
    match_type: "hybrid",
  },
  "CL-2.2": {
    clause_code: "CL-2.2",
    title: "In-Patient Medicines, Diagnostics & Nursing",
    category: "medicines_diagnostics",
    rule_type: "covered",
    page_number: 2,
    text: "Reasonable expenses for prescribed in-patient medicines, pharmacy drugs, diagnostic tests, pathology, blood tests, imaging, and routine nursing care are covered up to remaining Sum Insured, excluding Non-Payable Consumables (Clause CL-5.1).",
    match_type: "hybrid",
  },
  "CL-3.1": {
    clause_code: "CL-3.1",
    title: "Room Rent Daily Cap",
    category: "room_rent",
    rule_type: "room_cap",
    page_number: 3,
    text: "Room Rent (including boarding and routine room nursing charges) is capped at the daily limit specified in the Policy Schedule (Rs.5,000 per day under the Base Plan). Any room tariff above this cap shall be borne by the Insured Person.",
    match_type: "hybrid",
  },
  "CL-3.2": {
    clause_code: "CL-3.2",
    title: "Proportionate Deduction for Higher Room Category",
    category: "proportionate_deduction",
    rule_type: "proportionate",
    page_number: 3,
    text: "If the Insured occupies a room whose daily tariff exceeds the eligible Room Rent limit in Clause CL-3.1, all associated medical expenses billed at room-category differential rates (Surgeon, Anaesthetist, Specialist, OT) are payable strictly in the ratio (Eligible Room Rent Limit / Actual Daily Room Rent Billed).",
    match_type: "hybrid",
  },
  "CL-3.3": {
    clause_code: "CL-3.3",
    title: "Items Exempt from Proportionate Deduction",
    category: "implant",
    rule_type: "fixed_exempt",
    page_number: 3,
    text: "No proportionate deduction under Clause CL-3.2 shall be applied to fixed-MRP medical implants (such as cardiac stents, intraocular lenses, and orthopaedic prostheses), pharmacy medicines, or diagnostics billed at uniform non-room-linked rates.",
    match_type: "hybrid",
  },
  "CL-3.4": {
    clause_code: "CL-3.4",
    title: "Intensive Care Unit (ICU) Daily Limit",
    category: "icu",
    rule_type: "icu_cap",
    page_number: 4,
    text: "Intensive Care Unit (ICU) or ICCU bed charges are capped at Rs.10,000 per day as specified in the Policy Schedule. Charges exceeding this daily limit shall be deducted from the admissible claim amount.",
    match_type: "hybrid",
  },
  "CL-5.1": {
    clause_code: "CL-5.1",
    title: "Exclusion: Non-Payable Consumables & Disposables",
    category: "consumables",
    rule_type: "exclusion",
    page_number: 5,
    text: "Non-payable administrative items and single-use consumables (PPE kits, gloves, syringes, cotton, gauze, hygiene kits) are excluded from base coverage unless an explicit Consumables Waiver Rider is active on the Policy Schedule.",
    match_type: "hybrid",
  },
  "CL-7.1": {
    clause_code: "CL-7.1",
    title: "Modern & Robotic-Assisted Treatments (Subject to Rider)",
    category: "modern_treatment",
    rule_type: "needs_checking",
    page_number: 6,
    text: "Robotic-assisted surgeries and specified modern treatments are admissible only up to the sub-limit listed in the optional Modern Treatment Rider or Policy Schedule annexure. If not provided, coverage cannot be confirmed automatically.",
    match_type: "fts",
  },
};

export const DEMO_SAMPLES: SampleSummary[] = [
  {
    id: "bill_01_worked_example",
    title: "Worked Example: Room Cap + Proportionate Cut",
    subtitle: "3 days in ₹8,000 Deluxe Room (₹5,000 cap) + Surgeon + Consumables",
    badge: "Classic Case",
    hospital_name: "Apex Care Multispeciality Hospital (Synthetic)",
    item_count: 3,
    total_billed: "70000",
    total_likely_covered: "40000",
    total_likely_cut: "30000",
    total_needs_checking: "0",
  },
  {
    id: "bill_02_clean_covered",
    title: "Clean Stay: Fully Within Policy Limits",
    subtitle: "2 days in ₹4,500 Twin-Sharing Room — zero unexpected deductions",
    badge: "All Covered",
    hospital_name: "CityLife General Hospital (Synthetic)",
    item_count: 5,
    total_billed: "55000",
    total_likely_covered: "55000",
    total_likely_cut: "0",
    total_needs_checking: "0",
  },
  {
    id: "bill_03_copay_deductible",
    title: "Deductible + 10% Co-Pay Scenario",
    subtitle: "₹10,000 aggregate deductible + 10% co-pay + excluded consumables",
    badge: "Cost Sharing",
    hospital_name: "Sunrise Care Hospital (Synthetic)",
    item_count: 4,
    total_billed: "80000",
    total_likely_covered: "58500",
    total_likely_cut: "21500",
    total_needs_checking: "0",
  },
  {
    id: "bill_04_needs_checking",
    title: "Ambiguous Bill: Missing Rider & Unclear Clause",
    subtitle: "Demonstrates 'Needs Checking' safety — never guesses when uncertain",
    badge: "Needs Checking",
    hospital_name: "Metro Horizon Medical Centre (Synthetic)",
    item_count: 4,
    total_billed: "115000",
    total_likely_covered: "12000",
    total_likely_cut: "0",
    total_needs_checking: "103000",
  },
  {
    id: "bill_05_mixed_icu_proportionate",
    title: "Complex Stay: ICU + Ward + Exempt Implant",
    subtitle: "Room & ICU caps + 5/10 proportionate cut + fixed-cost stent kept safe",
    badge: "Complex Case",
    hospital_name: "HeartLine Institute (Synthetic)",
    item_count: 6,
    total_billed: "170000",
    total_likely_covered: "105000",
    total_likely_cut: "65000",
    total_needs_checking: "0",
  },
];

const SCENARIO_ITEMS: Record<
  string,
  { limits: PolicyLimits; items: BillItem[]; roomRate: string; patient: string; uhid: string }
> = {
  bill_01_worked_example: {
    patient: "Rahul Sharma",
    uhid: "UHID-2026-88412",
    roomRate: "8000",
    limits: { ...BASE_LIMITS },
    items: [
      { id: "item-1", source_page: 1, description: "Deluxe Private Room Rent (3 days x ₹8,000)", category: "room_rent", quantity: "3", unit_price: "8000", billed_amount: "24000", room_linked: false, days: 3, ocr_confidence: 0.98 },
      { id: "item-2", source_page: 1, description: "Surgeon Fee (Laparoscopic Procedure)", category: "professional_fee", quantity: "1", unit_price: "40000", billed_amount: "40000", room_linked: true, days: null, ocr_confidence: 0.96 },
      { id: "item-3", source_page: 1, description: "Hospital Consumables & Disposables", category: "consumables", quantity: "1", unit_price: "6000", billed_amount: "6000", room_linked: false, days: null, ocr_confidence: 0.95 },
    ],
  },
  bill_02_clean_covered: {
    patient: "Ananya Nair",
    uhid: "UHID-2026-44109",
    roomRate: "4500",
    limits: { ...BASE_LIMITS },
    items: [
      { id: "item-1", source_page: 1, description: "Twin-Sharing Room Rent (2 days x ₹4,500)", category: "room_rent", quantity: "2", unit_price: "4500", billed_amount: "9000", room_linked: false, days: 2, ocr_confidence: 0.99 },
      { id: "item-2", source_page: 1, description: "Surgeon Fee", category: "professional_fee", quantity: "1", unit_price: "30000", billed_amount: "30000", room_linked: true, days: null, ocr_confidence: 0.97 },
      { id: "item-3", source_page: 1, description: "Anaesthetist Fee", category: "professional_fee", quantity: "1", unit_price: "8000", billed_amount: "8000", room_linked: true, days: null, ocr_confidence: 0.96 },
      { id: "item-4", source_page: 1, description: "In-Patient Medicines & Pharmacy", category: "medicines_diagnostics", quantity: "1", unit_price: "5000", billed_amount: "5000", room_linked: false, days: null, ocr_confidence: 0.96 },
      { id: "item-5", source_page: 1, description: "Diagnostic Blood Panel & Imaging", category: "medicines_diagnostics", quantity: "1", unit_price: "3000", billed_amount: "3000", room_linked: false, days: null, ocr_confidence: 0.95 },
    ],
  },
  bill_03_copay_deductible: {
    patient: "Suresh Menon",
    uhid: "UHID-2026-30918",
    roomRate: "5000",
    limits: { ...BASE_LIMITS, policy_name: "Arogya Shield Senior Care Variant (Synthetic)", deductible_amount: "10000", copay_pct: "10" },
    items: [
      { id: "item-1", source_page: 1, description: "Standard Private Room (2 days x ₹5,000)", category: "room_rent", quantity: "2", unit_price: "5000", billed_amount: "10000", room_linked: false, days: 2, ocr_confidence: 0.96 },
      { id: "item-2", source_page: 1, description: "Orthopaedic Surgeon Fee", category: "professional_fee", quantity: "1", unit_price: "50000", billed_amount: "50000", room_linked: true, days: null, ocr_confidence: 0.95 },
      { id: "item-3", source_page: 1, description: "In-Patient Medicines & IV Fluids", category: "medicines_diagnostics", quantity: "1", unit_price: "15000", billed_amount: "15000", room_linked: false, days: null, ocr_confidence: 0.94 },
      { id: "item-4", source_page: 1, description: "Non-Payable Consumables & Hygiene Kit", category: "consumables", quantity: "1", unit_price: "5000", billed_amount: "5000", room_linked: false, days: null, ocr_confidence: 0.93 },
    ],
  },
  bill_04_needs_checking: {
    patient: "Priya Verma",
    uhid: "UHID-2026-55201",
    roomRate: "4000",
    limits: { ...BASE_LIMITS, missing_fields: ["modern_treatment_rider_annexure", "genomic_assay_endorsement"] },
    items: [
      { id: "item-1", source_page: 1, description: "Twin-Sharing Room (2 days x ₹4,000)", category: "room_rent", quantity: "2", unit_price: "4000", billed_amount: "8000", room_linked: false, days: 2, ocr_confidence: 0.96 },
      { id: "item-2", source_page: 1, description: "Specialist Consultation Fee", category: "professional_fee", quantity: "1", unit_price: "4000", billed_amount: "4000", room_linked: true, days: null, ocr_confidence: 0.95 },
      { id: "item-3", source_page: 1, description: "Robotic-Assisted Procedure Add-on", category: "modern_treatment", quantity: "1", unit_price: "85000", billed_amount: "85000", room_linked: false, days: null, ocr_confidence: 0.89 },
      { id: "item-4", source_page: 1, description: "Experimental Gene Expression Assay", category: "unknown", quantity: "1", unit_price: "18000", billed_amount: "18000", room_linked: false, days: null, ocr_confidence: 0.84 },
    ],
  },
  bill_05_mixed_icu_proportionate: {
    patient: "Vikram Rao",
    uhid: "UHID-2026-77310",
    roomRate: "10000",
    limits: { ...BASE_LIMITS },
    items: [
      { id: "item-1", source_page: 1, description: "Single Private Room (3 days x ₹10,000)", category: "room_rent", quantity: "3", unit_price: "10000", billed_amount: "30000", room_linked: false, days: 3, ocr_confidence: 0.95 },
      { id: "item-2", source_page: 1, description: "ICU Bed Charges (1 day x ₹12,000)", category: "icu", quantity: "1", unit_price: "12000", billed_amount: "12000", room_linked: false, days: 1, ocr_confidence: 0.94 },
      { id: "item-3", source_page: 1, description: "Cardiothoracic Surgeon Fee", category: "professional_fee", quantity: "1", unit_price: "60000", billed_amount: "60000", room_linked: true, days: null, ocr_confidence: 0.95 },
      { id: "item-4", source_page: 1, description: "Operation Theatre Charges", category: "professional_fee", quantity: "1", unit_price: "20000", billed_amount: "20000", room_linked: true, days: null, ocr_confidence: 0.93 },
      { id: "item-5", source_page: 1, description: "Cardiac Stent Implant (Fixed MRP)", category: "implant", quantity: "1", unit_price: "40000", billed_amount: "40000", room_linked: false, days: null, ocr_confidence: 0.96 },
      { id: "item-6", source_page: 1, description: "PPE Kit, Gloves & Disposable Syringes", category: "consumables", quantity: "1", unit_price: "8000", billed_amount: "8000", room_linked: false, days: null, ocr_confidence: 0.9 },
    ],
  },
};

export function evaluateLocally(
  limits: PolicyLimits,
  items: BillItem[],
  dailyRoomRate?: string | null
): EvaluationResult {
  const sumInsured = Number(limits.sum_insured || 500000);
  const roomCap = limits.room_rent_daily_cap ? Number(limits.room_rent_daily_cap) : null;
  const icuCap = limits.icu_daily_cap ? Number(limits.icu_daily_cap) : null;
  const deductible = Number(limits.deductible_amount || 0);
  const copayPct = Number(limits.copay_pct || 0);
  const excluded = new Set(limits.consumables_rider_active ? [] : limits.excluded_categories);

  const inferredRoom = dailyRoomRate
    ? Number(dailyRoomRate)
    : Number(items.find((i) => i.category === "room_rent")?.unit_price || 0) || null;
  const roomExceeded =
    limits.proportionate_deduction_applies &&
    roomCap !== null &&
    roomCap > 0 &&
    inferredRoom !== null &&
    inferredRoom > roomCap;
  const ratio = roomExceeded && roomCap && inferredRoom ? roomCap / inferredRoom : 1;

  let totalBilled = 0;
  let eligible = 0;
  let totalCutPre = 0;
  let totalNeeds = 0;

  const verdicts = items.map((item) => {
    const billed = Number(item.billed_amount || 0);
    const days = Number(item.days || item.quantity || 1);
    totalBilled += billed;

    if (item.category === "unknown") {
      totalNeeds += billed;
      return {
        bill_item_id: item.id,
        description: item.description,
        category: item.category,
        billed_amount: String(billed),
        covered_amount: "0",
        cut_amount: "0",
        needs_checking_amount: String(billed),
        status: "needs_checking" as const,
        rule_applied: "no_matching_clause",
        reason_plain:
          "No conclusive matching policy clause was found. Rather than guessing, please confirm this item with your insurer or TPA.",
        uncertainty_note: "Ambiguous or missing clause — human verification required.",
        confidence: "low",
        calculation_trace: [`Billed: ₹${billed.toLocaleString("en-IN")}`, "Marked Needs Checking (no matching clause)."],
        citations: [],
      };
    }

    if (item.category === "modern_treatment") {
      totalNeeds += billed;
      return {
        bill_item_id: item.id,
        description: item.description,
        category: item.category,
        billed_amount: String(billed),
        covered_amount: "0",
        cut_amount: "0",
        needs_checking_amount: String(billed),
        status: "needs_checking" as const,
        rule_applied: "rider_or_sublimit_missing",
        reason_plain: "Depends on optional Modern Treatment Rider annexure (CL-7.1). Cannot verify without the rider.",
        uncertainty_note: "Upload the rider annexure to calculate this item.",
        confidence: "low",
        calculation_trace: [`Billed: ₹${billed.toLocaleString("en-IN")}`, "Clause CL-7.1 requires rider annexure."],
        citations: [CLAUSES["CL-7.1"]],
      };
    }

    if (excluded.has(item.category)) {
      totalCutPre += billed;
      return {
        bill_item_id: item.id,
        description: item.description,
        category: item.category,
        billed_amount: String(billed),
        covered_amount: "0",
        cut_amount: String(billed),
        needs_checking_amount: "0",
        status: "likely_not_covered" as const,
        rule_applied: "exclusion",
        reason_plain: "Excluded under Clause CL-5.1 (non-payable consumables unless waiver rider is active).",
        uncertainty_note: null,
        confidence: "high",
        calculation_trace: [`Billed: ₹${billed.toLocaleString("en-IN")}`, "Excluded under CL-5.1 (p.5).", "Covered: ₹0"],
        citations: [CLAUSES["CL-5.1"]],
      };
    }

    if (item.category === "room_rent" && roomCap !== null) {
      const maxRoom = roomCap * days;
      const covered = Math.min(billed, maxRoom);
      const cut = billed - covered;
      eligible += covered;
      totalCutPre += cut;
      return {
        bill_item_id: item.id,
        description: item.description,
        category: item.category,
        billed_amount: String(billed),
        covered_amount: String(covered),
        cut_amount: String(cut),
        needs_checking_amount: "0",
        status: cut > 0 ? ("likely_not_covered" as const) : ("likely_covered" as const),
        rule_applied: "daily_room_cap",
        reason_plain:
          cut > 0
            ? `Room rent capped at ₹${roomCap.toLocaleString("en-IN")}/day under CL-3.1 (${days} day(s) = ₹${maxRoom.toLocaleString("en-IN")}).`
            : `Room tariff is within the ₹${roomCap.toLocaleString("en-IN")}/day cap.`,
        uncertainty_note: null,
        confidence: "high",
        calculation_trace: [
          `Billed: ₹${billed.toLocaleString("en-IN")}`,
          `Cap: ₹${roomCap.toLocaleString("en-IN")} × ${days} = ₹${maxRoom.toLocaleString("en-IN")}`,
          `Likely cut: ₹${cut.toLocaleString("en-IN")}`,
        ],
        citations: [CLAUSES["CL-3.1"]],
      };
    }

    if (item.category === "icu" && icuCap !== null) {
      const maxIcu = icuCap * days;
      const covered = Math.min(billed, maxIcu);
      const cut = billed - covered;
      eligible += covered;
      totalCutPre += cut;
      return {
        bill_item_id: item.id,
        description: item.description,
        category: item.category,
        billed_amount: String(billed),
        covered_amount: String(covered),
        cut_amount: String(cut),
        needs_checking_amount: "0",
        status: cut > 0 ? ("likely_not_covered" as const) : ("likely_covered" as const),
        rule_applied: "daily_icu_cap",
        reason_plain:
          cut > 0
            ? `ICU bed capped at ₹${icuCap.toLocaleString("en-IN")}/day under CL-3.4. Excess ₹${cut.toLocaleString("en-IN")} likely cut.`
            : "ICU charge is within policy daily cap.",
        uncertainty_note: null,
        confidence: "high",
        calculation_trace: [`Billed: ₹${billed.toLocaleString("en-IN")}`, `ICU Cap: ₹${maxIcu.toLocaleString("en-IN")}`, `Cut: ₹${cut.toLocaleString("en-IN")}`],
        citations: [CLAUSES["CL-3.4"]],
      };
    }

    if (item.category === "implant") {
      eligible += billed;
      return {
        bill_item_id: item.id,
        description: item.description,
        category: item.category,
        billed_amount: String(billed),
        covered_amount: String(billed),
        cut_amount: "0",
        needs_checking_amount: "0",
        status: "likely_covered" as const,
        rule_applied: "fixed_cost_exempt",
        reason_plain: "Fixed-MRP medical implant is exempt from proportionate deduction under Clause CL-3.3.",
        uncertainty_note: null,
        confidence: "high",
        calculation_trace: [`Billed: ₹${billed.toLocaleString("en-IN")}`, "Exempt from proportionate deduction (CL-3.3).", "Cut: ₹0"],
        citations: [CLAUSES["CL-3.3"]],
      };
    }

    if (roomExceeded && item.room_linked && item.category === "professional_fee") {
      const covered = Math.round(billed * ratio * 100) / 100;
      const cut = Math.round((billed - covered) * 100) / 100;
      eligible += covered;
      totalCutPre += cut;
      const num = roomCap && roomCap % 1000 === 0 ? roomCap / 1000 : roomCap;
      const den = inferredRoom && inferredRoom % 1000 === 0 ? inferredRoom / 1000 : inferredRoom;
      return {
        bill_item_id: item.id,
        description: item.description,
        category: item.category,
        billed_amount: String(billed),
        covered_amount: String(covered),
        cut_amount: String(cut),
        needs_checking_amount: "0",
        status: "likely_not_covered" as const,
        rule_applied: "proportionate_deduction",
        reason_plain: `Proportionate deduction (${num}/${den} paid) triggered because room rent exceeded daily cap (CL-3.2).`,
        uncertainty_note: null,
        confidence: "high",
        calculation_trace: [
          `Billed: ₹${billed.toLocaleString("en-IN")}`,
          `Ratio: ${num}/${den} (${roomCap} ÷ ${inferredRoom})`,
          `Covered: ₹${covered.toLocaleString("en-IN")} | Cut: ₹${cut.toLocaleString("en-IN")}`,
        ],
        citations: [CLAUSES["CL-3.2"]],
      };
    }

    eligible += billed;
    const cite = item.category === "medicines_diagnostics" ? CLAUSES["CL-2.2"] : CLAUSES["CL-2.1"];
    return {
      bill_item_id: item.id,
      description: item.description,
      category: item.category,
      billed_amount: String(billed),
      covered_amount: String(billed),
      cut_amount: "0",
      needs_checking_amount: "0",
      status: "likely_covered" as const,
      rule_applied: "standard_covered",
      reason_plain: `Appears covered under Clause ${cite.clause_code}, subject to any deductible, co-pay, and sum insured.`,
      uncertainty_note: null,
      confidence: "high",
      calculation_trace: [`Billed: ₹${billed.toLocaleString("en-IN")}`, `Admissible under ${cite.clause_code} (p.${cite.page_number}).`],
      citations: [cite],
    };
  });

  let running = eligible;
  const dedApplied = Math.min(deductible, running);
  running -= dedApplied;
  const copayApplied = Math.round(running * (copayPct / 100) * 100) / 100;
  running -= copayApplied;
  const siCut = Math.max(0, running - sumInsured);
  running -= siCut;

  const adjustments = [];
  if (dedApplied > 0) {
    adjustments.push({ label: "Annual Aggregate Deductible", clause_code: "CL-4.1", amount: String(dedApplied), note: `Subtracted from eligible subtotal ₹${eligible.toLocaleString("en-IN")}.` });
  }
  if (copayApplied > 0) {
    adjustments.push({ label: `Co-Payment (${copayPct}%)`, clause_code: "CL-4.2", amount: String(copayApplied), note: `${copayPct}% applied after deductible.` });
  }

  return {
    verdicts,
    claim_adjustments: adjustments,
    summary: {
      total_billed: String(totalBilled),
      eligible_subtotal: String(eligible),
      deductible_applied: String(dedApplied),
      copay_applied: String(copayApplied),
      sum_insured_cut: String(siCut),
      total_likely_covered: String(running),
      total_likely_cut: String(totalCutPre + dedApplied + copayApplied + siCut),
      total_needs_checking: String(totalNeeds),
      room_proportion_applied: Boolean(roomExceeded),
      room_daily_cap: roomCap !== null ? String(roomCap) : null,
      actual_daily_room_rate: inferredRoom !== null ? String(inferredRoom) : null,
      missing_fields: limits.missing_fields || [],
    },
    disclaimer:
      "Estimated analysis for informational purposes only. This is NOT an insurer claim decision, legal advice, or medical advice. Always verify final coverage with your insurer or TPA.",
  };
}

export function buildLocalSampleCase(sampleId: string): CaseRecord | null {
  const summary = DEMO_SAMPLES.find((s) => s.id === sampleId);
  const scenario = SCENARIO_ITEMS[sampleId];
  if (!summary || !scenario) return null;
  const evalRes = evaluateLocally(scenario.limits, scenario.items, scenario.roomRate);
  return {
    id: `demo-${sampleId}`,
    status: "review",
    is_sample: true,
    sample_id: sampleId,
    title: summary.title,
    hospital_name: summary.hospital_name,
    patient_name: scenario.patient,
    uhid: scenario.uhid,
    daily_room_rate: scenario.roomRate,
    policy_limits: { ...scenario.limits },
    bill_items: scenario.items.map((i) => ({ ...i })),
    verified_by_user: false,
    pii_redactions: { PATIENT_NAME: 1, PHONE: 1, PAN: 1, UHID: 1, POLICY_NO: 1 },
    masked_sample_preview:
      "Patient Name: [PATIENT_NAME_1] | Phone: [PHONE_1] | PAN: [PAN_1] | UHID: [UHID_1] | Policy No: [POLICY_NO_1]",
    quality_gate: {
      readable: true,
      quality_score: 0.96,
      message: "Synthetic demo bill verified and ready for review.",
    },
    evaluation: evalRes,
  };
}

export function buildLocalLetter(record: CaseRecord, letterType: "query" | "appeal"): DraftLetter {
  const ev = record.evaluation || evaluateLocally(record.policy_limits, record.bill_items, record.daily_room_rate);
  const disputed = ev.verdicts.filter((v) => v.status !== "likely_covered");
  const lines = disputed.map((v) => {
    const cite = v.citations[0] ? `${v.citations[0].clause_code} (p.${v.citations[0].page_number})` : "No conclusive clause";
    return `- **${v.description}** — Billed: ₹${Number(v.billed_amount).toLocaleString("en-IN")} | ${v.status === "likely_not_covered" ? `Cut: ₹${Number(v.cut_amount).toLocaleString("en-IN")}` : `Needs Check: ₹${Number(v.needs_checking_amount).toLocaleString("en-IN")}`} | Ref: ${cite}\n  _${v.reason_plain}_`;
  });
  const subject =
    letterType === "appeal"
      ? `Request for Reconsideration of Claim Deductions — Policy ${record.policy_limits.policy_number}`
      : `Clarification Query on Bill Coverage & Deductions — Policy ${record.policy_limits.policy_number}`;
  const checklist = [
    "Copy of Policy Schedule and relevant rider annexures (if any)",
    "Final itemised hospital bill with unit rates and room-day breakup",
    "Discharge summary and surgeon / operation theatre notes",
    "Insurer/TPA settlement or deduction sheet (for final appeals)",
    "Fixed-MRP invoices for implants/stents (if exempt from proportionate deduction)",
  ];
  return {
    letter_type: letterType,
    subject,
    supporting_checklist: checklist,
    disputed_item_count: disputed.length,
    content_md: `To,\n${letterType === "appeal" ? "The Grievance Redressal Officer" : "The Claims Helpdesk / TPA Coordinator"},\n${record.policy_limits.insurer_name}\n\n**Subject:** ${subject}\n\nDear Sir/Madam,\n\nI am writing regarding the itemised hospitalisation bill (UHID: ${record.uhid || "[UHID]"}) at ${record.hospital_name} under Policy No. ${record.policy_limits.policy_number}.\n\n### Summary of Estimate Reviewed\n- Total Billed: ₹${Number(ev.summary.total_billed).toLocaleString("en-IN")}\n- Likely Covered (Estimate): ₹${Number(ev.summary.total_likely_covered).toLocaleString("en-IN")}\n- Likely Cut (Estimate): ₹${Number(ev.summary.total_likely_cut).toLocaleString("en-IN")}\n- Needs Checking: ₹${Number(ev.summary.total_needs_checking).toLocaleString("en-IN")}\n\n### Items Requiring Review\n${lines.length ? lines.join("\n") : "- No disputed items flagged."}\n\nPlease share a written, item-wise response citing the exact clause and page number for each deduction.\n\nSincerely,\n**${record.patient_name}**\n\n---\n*Draft prepared with Anatyx for review. Figures are estimates — not a claim decision, legal advice, or medical advice.*`,
  };
}
