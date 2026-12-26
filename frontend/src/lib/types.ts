export type VerdictStatus =
  | "likely_covered"
  | "likely_not_covered"
  | "needs_checking";

export type ItemCategory =
  | "room_rent"
  | "icu"
  | "professional_fee"
  | "medicines_diagnostics"
  | "implant"
  | "consumables"
  | "modern_treatment"
  | "unknown";

export type PersonaType = "patient" | "hospital" | "agent" | "employer";

export interface AuthUser {
  id: string;
  email: string;
  name: string;
  role: PersonaType;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: AuthUser;
}

export interface PolicyClauseCitation {
  clause_code: string;
  title: string;
  category: string;
  rule_type: string;
  page_number: number;
  text: string;
  match_type?: "fts" | "vector" | "hybrid";
  relevance_score?: number;
}

export interface PolicyLimits {
  policy_name: string;
  insurer_name: string;
  policy_number: string;
  sum_insured: string | null;
  room_rent_daily_cap: string | null;
  icu_daily_cap: string | null;
  proportionate_deduction_applies: boolean;
  deductible_amount: string;
  copay_pct: string;
  excluded_categories: string[];
  consumables_rider_active: boolean;
  missing_fields: string[];
}

export interface BillItem {
  id: string;
  source_page: number;
  description: string;
  category: ItemCategory;
  quantity: string;
  unit_price: string;
  billed_amount: string;
  room_linked: boolean;
  days: number | null;
  ocr_confidence: number;
}

export interface ItemVerdict {
  bill_item_id: string;
  description: string;
  category: string;
  billed_amount: string;
  covered_amount: string;
  cut_amount: string;
  needs_checking_amount: string;
  status: VerdictStatus;
  rule_applied: string;
  reason_plain: string;
  uncertainty_note: string | null;
  confidence: string;
  calculation_trace: string[];
  citations: PolicyClauseCitation[];
}

export interface ClaimAdjustment {
  label: string;
  clause_code: string;
  amount: string;
  note: string;
}

export interface EvaluationSummary {
  total_billed: string;
  eligible_subtotal: string;
  deductible_applied: string;
  copay_applied: string;
  sum_insured_cut: string;
  total_likely_covered: string;
  total_likely_cut: string;
  total_needs_checking: string;
  room_proportion_applied: boolean;
  room_daily_cap: string | null;
  actual_daily_room_rate: string | null;
  missing_fields: string[];
}

export interface EvaluationResult {
  verdicts: ItemVerdict[];
  claim_adjustments: ClaimAdjustment[];
  summary: EvaluationSummary;
  disclaimer: string;
}

export interface CaseRecord {
  id: string;
  status: string;
  is_sample: boolean;
  sample_id?: string | null;
  title: string;
  hospital_name: string;
  patient_name: string;
  uhid?: string;
  daily_room_rate?: string | null;
  policy_limits: PolicyLimits;
  bill_items: BillItem[];
  verified_by_user: boolean;
  clause_source?: "uploaded_policy" | "demo_policy_only";
  clause_source_message?: string | null;
  parsed_clause_count?: number;
  pii_redactions: Record<string, number>;
  masked_sample_preview?: string;
  quality_gate?: {
    readable: boolean;
    quality_score: number;
    message: string;
  };
  evaluation: EvaluationResult | null;
}

export interface SampleSummary {
  id: string;
  title: string;
  subtitle: string;
  badge: string;
  hospital_name: string;
  item_count: number;
  total_billed: string;
  total_likely_covered: string;
  total_likely_cut: string;
  total_needs_checking: string;
}

export interface DraftLetter {
  letter_type: "query" | "appeal";
  subject: string;
  content_md: string;
  supporting_checklist: string[];
  disputed_item_count: number;
}
