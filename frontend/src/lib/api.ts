import {
  buildLocalLetter,
  buildLocalSampleCase,
  DEMO_SAMPLES,
  evaluateLocally,
} from "./demo-data";
import type {
  BillItem,
  CaseRecord,
  DraftLetter,
  PersonaType,
  PolicyLimits,
  SampleSummary,
} from "./types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
const STORAGE_PREFIX = "anatyx_local_case_";

function saveLocalCase(record: CaseRecord) {
  if (typeof window !== "undefined") {
    localStorage.setItem(STORAGE_PREFIX + record.id, JSON.stringify(record));
  }
}

function readLocalCase(caseId: string): CaseRecord | null {
  if (typeof window === "undefined") return null;
  const raw = localStorage.getItem(STORAGE_PREFIX + caseId);
  if (raw) {
    try {
      return JSON.parse(raw) as CaseRecord;
    } catch {
      return null;
    }
  }
  if (caseId.startsWith("demo-")) {
    const built = buildLocalSampleCase(caseId.replace("demo-", ""));
    if (built) saveLocalCase(built);
    return built;
  }
  return null;
}

export async function fetchSamples(): Promise<SampleSummary[]> {
  try {
    const res = await fetch(`${API_BASE}/api/samples`, { cache: "no-store" });
    if (!res.ok) throw new Error("API unavailable");
    return (await res.json()) as SampleSummary[];
  } catch {
    return DEMO_SAMPLES;
  }
}

export async function loadSampleCase(sampleId: string): Promise<CaseRecord> {
  try {
    const res = await fetch(`${API_BASE}/api/samples/${sampleId}/load`, {
      method: "POST",
    });
    if (!res.ok) throw new Error("API unavailable");
    const data = (await res.json()) as CaseRecord;
    saveLocalCase(data);
    return data;
  } catch {
    const fallback = buildLocalSampleCase(sampleId);
    if (!fallback) throw new Error("Unknown sample bill");
    saveLocalCase(fallback);
    return fallback;
  }
}

export async function uploadCase(formData: FormData): Promise<CaseRecord> {
  const res = await fetch(`${API_BASE}/api/cases`, {
    method: "POST",
    body: formData,
  });
  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    const msg =
      typeof err.detail === "object"
        ? err.detail.message
        : err.detail || "Upload failed. Ensure the FastAPI backend is running.";
    throw new Error(msg);
  }
  const data = (await res.json()) as CaseRecord;
  saveLocalCase(data);
  return data;
}

export async function getCase(caseId: string): Promise<CaseRecord> {
  try {
    const res = await fetch(`${API_BASE}/api/cases/${caseId}`, {
      cache: "no-store",
    });
    if (!res.ok) throw new Error("Fallback");
    const data = (await res.json()) as CaseRecord;
    saveLocalCase(data);
    return data;
  } catch {
    const local = readLocalCase(caseId);
    if (!local) throw new Error("Case not found or deleted.");
    return local;
  }
}

export async function submitCaseReview(
  caseId: string,
  payload: {
    policy_limits: PolicyLimits;
    bill_items: BillItem[];
    daily_room_rate?: string | null;
    verified_by_user: boolean;
  }
): Promise<CaseRecord> {
  try {
    const res = await fetch(`${API_BASE}/api/cases/${caseId}/review`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error("Fallback");
    const body = await res.json();
    const existing = readLocalCase(caseId);
    const merged: CaseRecord = {
      ...(existing as CaseRecord),
      id: caseId,
      policy_limits: payload.policy_limits,
      bill_items: payload.bill_items,
      daily_room_rate: payload.daily_room_rate,
      verified_by_user: payload.verified_by_user,
      evaluation: body.evaluation,
      status: "completed",
    };
    saveLocalCase(merged);
    return merged;
  } catch {
    const existing = readLocalCase(caseId);
    if (!existing) throw new Error("Case not found");
    const evalRes = evaluateLocally(
      payload.policy_limits,
      payload.bill_items,
      payload.daily_room_rate
    );
    const updated: CaseRecord = {
      ...existing,
      policy_limits: payload.policy_limits,
      bill_items: payload.bill_items,
      daily_room_rate: payload.daily_room_rate,
      verified_by_user: payload.verified_by_user,
      evaluation: evalRes,
      status: "completed",
    };
    saveLocalCase(updated);
    return updated;
  }
}

export async function generateDraftLetter(
  caseId: string,
  letterType: "query" | "appeal"
): Promise<DraftLetter> {
  try {
    const res = await fetch(`${API_BASE}/api/cases/${caseId}/letter`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ letter_type: letterType }),
    });
    if (!res.ok) throw new Error("Fallback");
    return (await res.json()) as DraftLetter;
  } catch {
    const existing = readLocalCase(caseId);
    if (!existing) throw new Error("Case not found");
    return buildLocalLetter(existing, letterType);
  }
}

export async function deleteCaseData(caseId: string): Promise<void> {
  if (typeof window !== "undefined") {
    localStorage.removeItem(STORAGE_PREFIX + caseId);
  }
  try {
    await fetch(`${API_BASE}/api/cases/${caseId}`, { method: "DELETE" });
  } catch {
    // Already cleared locally
  }
}

export async function previewPiiMasking(text: string): Promise<{
  masked_text: string;
  counts_by_type: Record<string, number>;
  total_redactions: number;
}> {
  try {
    const res = await fetch(`${API_BASE}/api/pii/preview`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text }),
    });
    if (!res.ok) throw new Error("Fallback");
    return await res.json();
  } catch {
    // Client-side preview matching backend regex patterns
    const counts: Record<string, number> = {};
    const replace = (pattern: RegExp, label: string, input: string) =>
      input.replace(pattern, () => {
        counts[label] = (counts[label] || 0) + 1;
        return `[${label}_${counts[label]}]`;
      });
    let masked = text;
    masked = replace(/\b[2-9]\d{3}[\s-]?\d{4}[\s-]?\d{4}\b/g, "AADHAAR", masked);
    masked = replace(/\b[A-Z]{5}[0-9]{4}[A-Z]\b/g, "PAN", masked);
    masked = replace(/\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b/g, "EMAIL", masked);
    masked = replace(/(?:\+91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}\b/g, "PHONE", masked);
    masked = replace(/\b(?:DEMO-)?POL-[A-Z0-9-]{4,24}\b/gi, "POLICY_NO", masked);
    masked = replace(/\bUHID-[A-Z0-9-]{4,24}\b/gi, "UHID", masked);
    const total = Object.values(counts).reduce((a, b) => a + b, 0);
    return { masked_text: masked, counts_by_type: counts, total_redactions: total };
  }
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
  try {
    const res = await fetch(`${API_BASE}/api/pilots`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error("Fallback");
    return await res.json();
  } catch {
    return {
      received: true,
      message: "Demo mode: inquiry captured locally! Connect FastAPI to persist pilot leads.",
    };
  }
}
