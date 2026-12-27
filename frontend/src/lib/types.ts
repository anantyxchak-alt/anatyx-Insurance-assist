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
  | "device"
  | "consumables"
  | "gst"
  | "modern_treatment"
  | "unknown";

export type PersonaType = "patient" | "hospital" | "agent" | "employer";

export type ClauseRuleType =
  | "room_cap"
  | "icu_cap"
  | "exclusion"
  | "copay"
  | "deductible"
  | "sub_limit"
  | "waiting_period"
  | "pre_existing"
  | "package_rate"
  | "proportionate"
  | "fixed_exempt"
  | "needs_checking"
  | "sum_insured"
  | "covered";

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

export interface LanguageOption {
  code: string;
  name: string;
  native_name: string;
}

export interface ParsedClause {
  clause_code: string;
  title: string;
  category: string;
  rule_type: ClauseRuleType;
  tag?: string;
  page_number: number;
  text: string;
  keywords: string[];
  confirmed_by_user?: boolean;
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
  remaining_sum_insured?: string | null;
  room_rent_daily_cap: string | null;
  icu_daily_cap: string | null;
  proportionate_deduction_applies: boolean;
  deductible_amount: string;
  copay_pct: string;
  excluded_categories: string[];
  consumables_rider_active: boolean;
  policy_tenure_months?: number | null;
  ped_waiting_months?: number | null;
  pre_existing_conditions?: string[];
  waiting_periods?: { condition: string; months_required: number; months_elapsed?: number | null }[];
  disease_sublimits?: { condition: string; limit: string; clause_code?: string | null }[];
  package_rates?: { procedure: string; max_amount: string; clause_code?: string | null }[];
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
  status_label?: string;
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

export interface TotalCheckResult {
  checked: boolean;
  matched: boolean;
  items_sum: string;
  printed_total: string | null;
  difference: string;
  message: string;
}

export interface EvaluationSummary {
  total_billed: string;
  eligible_subtotal: string;
  package_rate_cut?: string;
  disease_sublimit_cut?: string;
  deductible_applied: string;
  copay_applied: string;
  sum_insured_cut: string;
  total_likely_covered: string;
  total_likely_cut: string;
  total_needs_checking: string;
  room_proportion_applied: boolean;
  room_daily_cap: string | null;
  actual_daily_room_rate: string | null;
  remaining_sum_insured?: string | null;
  missing_fields: string[];
}

export interface EvaluationResult {
  language?: string;
  labels?: {
    total_billed: string;
    total_likely_covered: string;
    total_likely_cut: string;
    total_needs_checking: string;
  };
  total_check?: TotalCheckResult;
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
  printed_total?: string | null;
  diagnosis?: string | null;
  policy_limits: PolicyLimits;
  bill_items: BillItem[];
  verified_by_user: boolean;
  clauses_confirmed?: boolean;
  clause_source?: "uploaded_policy" | "demo_policy_only";
  clause_source_message?: string | null;
  parsed_clause_count?: number;
  parsed_clauses?: ParsedClause[];
  pii_redactions: Record<string, number>;
  masked_sample_preview?: string;
  quality_gate?: {
    readable: boolean;
    quality_score: number;
    message: string;
    low_confidence_item_ids?: string[];
    total_check?: TotalCheckResult;
  };
  evaluation: EvaluationResult | null;
  expires_at?: string | null;
}

export interface ResultsPayload {
  case_id: string;
  title: string;
  hospital_name: string;
  is_sample: boolean;
  verified_by_user: boolean;
  clause_source?: "uploaded_policy" | "demo_policy_only";
  clause_source_message?: string | null;
  language: string;
  pii_redactions: Record<string, number>;
  policy_limits: PolicyLimits;
  evaluation: EvaluationResult;
}

export interface PreAdmissionComparison {
  room_label: string;
  daily_rate: string;
  stay_days: number;
  total_billed: string;
  likely_covered: string;
  out_of_pocket: string;
  needs_checking: string;
  proportionate_cut_triggered: boolean;
  room_daily_cap: string | null;
  claim_adjustments: ClaimAdjustment[];
  verdicts: ItemVerdict[];
  disclaimer: string;
}

export interface PreAdmissionResponse {
  language: string;
  recommended_room: string | null;
  lowest_out_of_pocket: string;
  comparisons: PreAdmissionComparison[];
}

export interface SettlementComparisonRow {
  description: string;
  insurer_billed: string;
  insurer_deducted: string;
  insurer_reason: string;
  matched_item: string | null;
  expected_policy_cut: string | null;
  discrepancy: string | null;
  clause_code: string | null;
  flag: "aligned" | "over_deducted" | "under_deducted" | "unmatched" | "needs_checking";
  explanation: string;
}

export interface SettlementComparisonResponse {
  comparisons: SettlementComparisonRow[];
  summary: {
    total_lines: number;
    over_deducted_count: number;
    aligned_count: number;
    unmatched_count: number;
    total_insurer_deducted: string;
    total_policy_expected_cut: string;
    potential_dispute_amount: string;
  };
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
