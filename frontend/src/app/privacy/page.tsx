"use client";

import { useState } from "react";
import { CheckCircle2, EyeOff, Lock, ShieldCheck, Trash2 } from "lucide-react";
import { previewPiiMasking } from "@/lib/api";

const DEFAULT_TEXT = `Patient Name: Rahul Sharma
Phone: +91 98765 43210
PAN: ABCDE1234F
Aadhaar: 2345 6789 0123
Email: rahul.sharma@example.com
Policy No: DEMO-POL-2026-004192
UHID: UHID-2026-88412
Bill Line Item: Deluxe Private Room (3 days x Rs.8,000) = Rs.24,000
Surgeon Fee = Rs.40,000`;

export default function PrivacyPage() {
  const [input, setInput] = useState(DEFAULT_TEXT);
  const [masked, setMasked] = useState<string>("");
  const [counts, setCounts] = useState<Record<string, number>>({});
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function runPreview() {
    setLoading(true);
    setError(null);
    try {
      const res = await previewPiiMasking(input);
      setMasked(res.masked_text);
      setCounts(res.counts_by_type);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Could not run PII preview. Please start the backend API."
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="bg-slate-50 py-12 lg:py-16">
      <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 space-y-10">
        <div className="max-w-2xl space-y-3">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-teal-50 border border-teal-200 px-3 py-1 text-xs font-semibold text-teal-800">
            <Lock className="h-3.5 w-3.5" />
            Privacy &amp; Data Protection
          </span>
          <h1 className="text-3xl sm:text-4xl font-extrabold text-[#0B1F3A]">
            See exactly what Gemini receives — zero raw personal IDs.
          </h1>
          <p className="text-slate-600 text-sm sm:text-base">
            Before any extracted document text is sent to Gemini API, our local
            middleware redacts names, PAN, Aadhaar, phone numbers, emails, UHID,
            and policy numbers. Test it live below with fake data.
          </p>
        </div>

        {/* Live PII Masker Tester */}
        <div className="rounded-2xl bg-white border border-slate-200 shadow-sm p-6 grid md:grid-cols-2 gap-6">
          <div className="space-y-3">
            <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600">
              1. Input Document Text (Synthetic Only)
            </label>
            <textarea
              rows={9}
              value={input}
              onChange={(e) => setInput(e.target.value)}
              className="w-full rounded-xl border border-slate-300 p-3.5 font-mono text-xs leading-relaxed focus:border-teal-600 focus:ring-2 focus:ring-teal-100 outline-none"
            />
            <button
              type="button"
              onClick={runPreview}
              disabled={loading}
              className="inline-flex items-center gap-2 rounded-xl bg-[#0D9488] px-4 py-2.5 text-sm font-semibold text-white hover:bg-teal-700 disabled:opacity-60"
            >
              <EyeOff className="h-4 w-4" />
              {loading ? "Masking..." : "Run PII Redaction Preview"}
            </button>
            {error && (
              <p className="text-xs text-rose-700 bg-rose-50 border border-rose-200 rounded-lg px-3 py-2">
                {error}
              </p>
            )}
          </div>

          <div className="space-y-3">
            <label className="block text-xs font-semibold uppercase tracking-wider text-slate-600">
              2. Masked Payload Allowed To Leave Server
            </label>
            <pre className="w-full min-h-[214px] rounded-xl bg-[#0B1F3A] text-teal-200 p-3.5 font-mono text-xs leading-relaxed whitespace-pre-wrap overflow-x-auto">
              {masked || "Click 'Run PII Redaction Preview' to see the masked text..."}
            </pre>
            {Object.keys(counts).length > 0 && (
              <div className="flex flex-wrap gap-2">
                {Object.entries(counts).map(([k, v]) => (
                  <span
                    key={k}
                    className="inline-flex items-center gap-1 rounded-full bg-emerald-50 border border-emerald-200 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-800"
                  >
                    <CheckCircle2 className="h-3 w-3" />
                    {k}: {v} masked
                  </span>
                ))}
              </div>
            )}
          </div>
        </div>

        {/* Security & DPDP Checklist */}
        <div className="grid md:grid-cols-3 gap-5">
          {[
            {
              icon: Lock,
              title: "Demo v1 Safeguards",
              points: [
                "Explicit consent checkbox before processing",
                "Local PII masking prior to Gemini calls",
                "Deterministic math isolated from LLM",
                "Synthetic-only data banner everywhere",
              ],
            },
            {
              icon: Trash2,
              title: "User Data Controls",
              points: [
                "One-click 'Delete My Data' on every report",
                "Cascading DB deletes (schema_pgvector.sql)",
                "Zero raw PII in audit logs",
                "No auto-sending of drafted letters",
              ],
            },
            {
              icon: ShieldCheck,
              title: "Before Real Patient Data",
              points: [
                "DPDP Act 2023 legal & notice review",
                "Zero-retention enterprise Gemini/OCR terms",
                "India-region hosting (e.g. Mumbai ap-south-1)",
                "Verify current Bima Bharosa / Ombudsman rules",
              ],
            },
          ].map((box) => {
            const Icon = box.icon;
            return (
              <div
                key={box.title}
                className="rounded-2xl bg-white border border-slate-200 p-6 shadow-sm"
              >
                <div className="h-9 w-9 rounded-lg bg-teal-50 text-teal-700 flex items-center justify-center mb-3">
                  <Icon className="h-5 w-5" />
                </div>
                <h3 className="font-bold text-[#0B1F3A] text-sm mb-3">
                  {box.title}
                </h3>
                <ul className="space-y-2 text-xs text-slate-600">
                  {box.points.map((pt) => (
                    <li key={pt} className="flex items-start gap-2">
                      <CheckCircle2 className="h-3.5 w-3.5 text-teal-600 shrink-0 mt-0.5" />
                      <span>{pt}</span>
                    </li>
                  ))}
                </ul>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
