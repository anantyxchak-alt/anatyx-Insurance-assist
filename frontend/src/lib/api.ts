import type {
  AuthResponse,
  AuthUser,
  BillItem,
  CaseRecord,
  DraftLetter,
  LanguageOption,
  ParsedClause,
  PersonaType,
  PolicyLimits,
  PreAdmissionResponse,
  ResultsPayload,
  SampleSummary,
  SettlementComparisonResponse,
} from "./types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
const TOKEN_STORAGE_KEY = "anatyx_access_token";

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export function getStoredToken(): string | null {
  if (typeof window === "undefined") return null;
  return sessionStorage.getItem(TOKEN_STORAGE_KEY);
}

export function setStoredToken(token: string | null): void {
  if (typeof window === "undefined") return;
  if (token) {
    sessionStorage.setItem(TOKEN_STORAGE_KEY, token);
  } else {
    sessionStorage.removeItem(TOKEN_STORAGE_KEY);
  }
}

function buildHeaders(extra?: Record<string, string>): Record<string, string> {
  const headers: Record<string, string> = { ...(extra || {}) };
  const token = getStoredToken();
  if (token) {
    headers["Authorization"] = `Bearer ${token}`;
  }
  return headers;
}

async function parseError(res: Response, fallbackMsg: string): Promise<ApiError> {
  const body = await res.json().catch(() => null);
  let msg = fallbackMsg;
  if (body?.detail) {
    if (typeof body.detail === "string") {
      msg = body.detail;
    } else if (Array.isArray(body.detail)) {
      msg = body.detail
        .map((e: { loc?: string[]; msg?: string }) =>
          e.loc ? `${e.loc.slice(1).join(".")}: ${e.msg}` : e.msg
        )
        .filter(Boolean)
        .join("; ");
    } else if (typeof body.detail === "object" && body.detail.message) {
      msg = String(body.detail.message);
    }
  }
  return new ApiError(res.status, msg);
}

async function apiFetch<T>(
  path: string,
  init: RequestInit = {},
  fallbackMsg = "Request failed. Please ensure the backend API is running."
): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${API_BASE}${path}`, {
      ...init,
      credentials: "include",
      headers: buildHeaders(init.headers as Record<string, string> | undefined),
    });
  } catch {
    throw new ApiError(
      0,
      `Could not reach the backend API at ${API_BASE}. Please start the FastAPI server and try again.`
    );
  }
  if (!res.ok) {
    throw await parseError(res, fallbackMsg);
  }
  return (await res.json()) as T;
}

// ----------------------------------------------------------------------
// Auth API
// ----------------------------------------------------------------------
export async function registerUser(payload: {
  email: string;
  password: string;
  name: string;
  role?: PersonaType;
}): Promise<AuthResponse> {
  const data = await apiFetch<AuthResponse>(
    "/api/auth/register",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    },
    "Registration failed."
  );
  setStoredToken(data.access_token);
  return data;
}

export async function loginUser(payload: {
  email: string;
  password: string;
}): Promise<AuthResponse> {
  const data = await apiFetch<AuthResponse>(
    "/api/auth/login",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    },
    "Invalid email or password."
  );
  setStoredToken(data.access_token);
  return data;
}

export async function logoutUser(): Promise<void> {
  try {
    await apiFetch<{ logged_out: boolean }>("/api/auth/logout", {
      method: "POST",
    });
  } finally {
    setStoredToken(null);
  }
}

export async function fetchMe(): Promise<AuthUser | null> {
  try {
    return await apiFetch<AuthUser>("/api/auth/me", { cache: "no-store" });
  } catch (err) {
    if (err instanceof ApiError && err.status === 401) {
      setStoredToken(null);
      return null;
    }
    throw err;
  }
}

// ----------------------------------------------------------------------
// Samples & Cases (all calculations happen strictly on the backend)
// ----------------------------------------------------------------------
export async function fetchSamples(): Promise<SampleSummary[]> {
  return apiFetch<SampleSummary[]>(
    "/api/samples",
    { cache: "no-store" },
    "Failed to load sample bills from the backend."
  );
}

export async function loadSampleCase(sampleId: string): Promise<CaseRecord> {
  return apiFetch<CaseRecord>(
    `/api/samples/${encodeURIComponent(sampleId)}/load`,
    { method: "POST" },
    "Failed to load sample bill."
  );
}

export async function listMyCases(): Promise<CaseRecord[]> {
  return apiFetch<CaseRecord[]>(
    "/api/cases",
    { cache: "no-store" },
    "Failed to fetch your saved cases."
  );
}

export async function uploadCase(formData: FormData): Promise<CaseRecord> {
  return apiFetch<CaseRecord>(
    "/api/cases",
    {
      method: "POST",
      body: formData,
    },
    "Upload failed."
  );
}

export async function getCase(caseId: string): Promise<CaseRecord> {
  return apiFetch<CaseRecord>(
    `/api/cases/${encodeURIComponent(caseId)}`,
    { cache: "no-store" },
    "Case not found or deleted."
  );
}

export async function submitCaseReview(
  caseId: string,
  payload: {
    policy_limits: PolicyLimits;
    bill_items: BillItem[];
    daily_room_rate?: string | null;
    printed_total?: string | null;
    diagnosis?: string | null;
    verified_by_user: boolean;
    clauses?: ParsedClause[];
    clauses_confirmed?: boolean;
  }
): Promise<CaseRecord> {
  const body = await apiFetch<{
    case_id: string;
  }>(
    `/api/cases/${encodeURIComponent(caseId)}/review`,
    {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    },
    "Failed to save review and compute verdicts."
  );
  return getCase(body.case_id);
}

export async function confirmCaseClauses(
  caseId: string,
  clauses: ParsedClause[]
): Promise<{ clauses_confirmed: boolean; parsed_clause_count: number; parsed_clauses: ParsedClause[] }> {
  return apiFetch(
    `/api/cases/${encodeURIComponent(caseId)}/clauses`,
    {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(clauses),
    },
    "Failed to confirm parsed clauses."
  );
}

export async function fetchLanguages(): Promise<LanguageOption[]> {
  return apiFetch<LanguageOption[]>(
    "/api/languages",
    { cache: "force-cache" },
    "Failed to fetch supported languages."
  );
}

export async function fetchCaseResults(
  caseId: string,
  lang = "en"
): Promise<ResultsPayload> {
  return apiFetch<ResultsPayload>(
    `/api/cases/${encodeURIComponent(caseId)}/results?lang=${encodeURIComponent(lang)}`,
    { cache: "no-store" },
    "Failed to fetch localized results."
  );
}

export async function runPreAdmissionEstimate(payload: {
  policy_limits: PolicyLimits;
  diagnosis?: string | null;
  stay_days: number;
  surgeon_fee: string;
  anaesthetist_fee: string;
  ot_charges: string;
  medicines_diagnostics: string;
  implant_cost: string;
  consumables_cost: string;
  language: string;
  room_options: { label: string; daily_rate: string }[];
}): Promise<PreAdmissionResponse> {
  return apiFetch<PreAdmissionResponse>(
    "/api/estimate/pre-admission",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    },
    "Failed to compute pre-admission estimate."
  );
}

export async function compareSettlementCsv(
  caseId: string,
  file: File
): Promise<SettlementComparisonResponse> {
  const fd = new FormData();
  fd.append("deduction_sheet", file);
  return apiFetch<SettlementComparisonResponse>(
    `/api/cases/${encodeURIComponent(caseId)}/settlement/upload`,
    {
      method: "POST",
      body: fd,
    },
    "Failed to compare deduction sheet CSV."
  );
}

export async function compareSettlementRows(
  caseId: string,
  rows: { description: string; billed_amount: string; insurer_deducted: string; insurer_reason?: string }[]
): Promise<SettlementComparisonResponse> {
  return apiFetch<SettlementComparisonResponse>(
    `/api/cases/${encodeURIComponent(caseId)}/settlement`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ rows }),
    },
    "Failed to compare deduction rows."
  );
}

export async function generateDraftLetter(
  caseId: string,
  letterType: "query" | "appeal"
): Promise<DraftLetter> {
  return apiFetch<DraftLetter>(
    `/api/cases/${encodeURIComponent(caseId)}/letter`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ letter_type: letterType }),
    },
    "Failed to generate draft letter."
  );
}

export async function deleteCaseData(caseId: string): Promise<void> {
  await apiFetch<{ deleted: boolean }>(
    `/api/cases/${encodeURIComponent(caseId)}`,
    { method: "DELETE" },
    "Failed to delete case data."
  );
}

export async function previewPiiMasking(text: string): Promise<{
  masked_text: string;
  counts_by_type: Record<string, number>;
  total_redactions: number;
}> {
  return apiFetch(
    "/api/pii/preview",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text }),
    },
    "Failed to preview PII masking."
  );
}

export async function submitPilotInquiry(payload: {
  persona: PersonaType;
  name: string;
  organization?: string;
  email: string;
  phone?: string;
  monthly_volume?: string;
  notes?: string;
}): Promise<{ received: boolean; message: string }> {
  return apiFetch(
    "/api/pilots",
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    },
    "Failed to submit pilot inquiry."
  );
}
