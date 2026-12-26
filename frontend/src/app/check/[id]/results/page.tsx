"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import {
  ArrowLeft,
  BookOpen,
  CheckCircle2,
  FilePenLine,
  FileSpreadsheet,
  Globe2,
  Loader2,
  Trash2,
} from "lucide-react";
import { CitationDrawer } from "@/components/CitationDrawer";
import { DisclaimerBanner } from "@/components/DisclaimerBanner";
import { ApiError, deleteCaseData, fetchCaseResults, fetchLanguages } from "@/lib/api";
import {
  categoryLabel,
  formatINR,
  statusBadgeClasses,
  statusLabel,
} from "@/lib/format";
import type {
  ItemVerdict,
  LanguageOption,
  ResultsPayload,
  VerdictStatus,
} from "@/lib/types";

export default function ResultsPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const caseId = params.id;

  const [record, setRecord] = useState<ResultsPayload | null>(null);
  const [languages, setLanguages] = useState<LanguageOption[]>([
    { code: "en", name: "English", native_name: "English" },
    { code: "ta", name: "Tamil", native_name: "தமிழ்" },
    { code: "hi", name: "Hindi", native_name: "हिन्दी" },
  ]);
  const [lang, setLang] = useState("en");
  const [filter, setFilter] = useState<"all" | VerdictStatus>("all");
  const [activeVerdict, setActiveVerdict] = useState<ItemVerdict | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchLanguages().then(setLanguages).catch(() => {});
  }, []);

  useEffect(() => {
    setLoading(true);
    fetchCaseResults(caseId, lang)
      .then(setRecord)
      .catch((err) => {
        if (err instanceof ApiError && err.status === 401) {
          router.push("/login");
          return;
        }
        setError(err instanceof Error ? err.message : "Failed to load results.");
      })
      .finally(() => setLoading(false));
  }, [caseId, lang, router]);

  async function handleDelete() {
    if (!confirm("Permanently delete this bill analysis and all extracted data?")) {
      return;
    }
    setError(null);
    setDeleting(true);
    try {
      await deleteCaseData(caseId);
      router.push("/check");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to delete case.");
      setDeleting(false);
    }
  }

  if (loading) {
    return (
      <div className="min-h-[60vh] flex items-center justify-center text-slate-600 text-sm gap-2">
        <Loader2 className="h-4 w-4 animate-spin" />
        Loading coverage estimate...
      </div>
    );
  }

  if (error || !record || !record.evaluation) {
    return (
      <div className="max-w-xl mx-auto px-4 py-16 text-center space-y-4">
        <p className="text-slate-700 text-sm">
          {error || "Results not found or this case has already been deleted."}
        </p>
        <Link
          href="/check"
          className="inline-flex rounded-xl bg-[#0B1F3A] px-4 py-2 text-sm font-semibold text-white"
        >
          Start New Check
        </Link>
      </div>
    );
  }

  const { summary, verdicts, claim_adjustments } = record.evaluation;
  const billedNum = Number(summary.total_billed) || 1;
  const covPct = Math.round((Number(summary.total_likely_covered) / billedNum) * 100);
  const cutPct = Math.round((Number(summary.total_likely_cut) / billedNum) * 100);
  const checkPct = Math.max(0, 100 - covPct - cutPct);

  const visibleVerdicts =
    filter === "all" ? verdicts : verdicts.filter((v) => v.status === filter);

  return (
    <div className="bg-slate-50 py-10">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-8">
        {/* Top Header */}
        <div className="flex flex-col lg:flex-row lg:items-start justify-between gap-4">
          <div>
            <Link
              href={`/check/${caseId}/review`}
              className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-500 hover:text-[#0B1F3A] mb-2"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Back to Step 3 Review
            </Link>
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs font-semibold uppercase tracking-wider text-teal-700">
                Step 3 of 4 · Coverage Estimate &amp; Citations
              </span>
              {record.verified_by_user && (
                <span className="inline-flex items-center gap-1 text-[11px] font-semibold px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200">
                  <CheckCircle2 className="h-3 w-3" />
                  Verified by you
                </span>
              )}
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold text-[#0B1F3A] mt-1">
              {record.title}
            </h1>
            <p className="text-xs sm:text-sm text-slate-500 mt-1">
              {record.hospital_name} · Policy {record.policy_limits.policy_number}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            <div className="inline-flex items-center gap-1.5 rounded-xl bg-white border border-slate-300 px-3 py-2 text-xs font-semibold text-slate-700">
              <Globe2 className="h-3.5 w-3.5 text-teal-600" />
              <select
                value={lang}
                onChange={(e) => setLang(e.target.value)}
                className="bg-transparent outline-none"
                aria-label="Select language"
              >
                {languages.map((l) => (
                  <option key={l.code} value={l.code}>
                    {l.native_name}
                  </option>
                ))}
              </select>
            </div>
            <Link
              href={`/check/${caseId}/settlement`}
              className="inline-flex items-center gap-1.5 rounded-xl bg-white border border-slate-300 px-4 py-2.5 text-xs font-semibold text-[#0B1F3A] hover:bg-slate-50"
            >
              <FileSpreadsheet className="h-4 w-4 text-teal-600" />
              Compare Deduction Sheet
            </Link>
            <Link
              href={`/check/${caseId}/letter`}
              className="inline-flex items-center gap-2 rounded-xl bg-[#0D9488] px-5 py-2.5 text-sm font-semibold text-white hover:bg-teal-700 shadow-sm"
            >
              <FilePenLine className="h-4 w-4" />
              Draft Query / Appeal Letter
            </Link>
            <button
              type="button"
              onClick={handleDelete}
              disabled={deleting}
              className="inline-flex items-center gap-1.5 rounded-xl bg-white border border-rose-200 px-4 py-2.5 text-xs font-semibold text-rose-700 hover:bg-rose-50 disabled:opacity-60"
            >
              <Trash2 className="h-4 w-4" />
              {deleting ? "Deleting..." : "Delete My Data"}
            </button>
          </div>
        </div>

        <DisclaimerBanner compact />

        {record.clause_source_message && (
          <div
            className={`rounded-xl border px-4 py-3 text-xs sm:text-sm ${
              record.clause_source === "uploaded_policy"
                ? "bg-emerald-50 border-emerald-200 text-emerald-900"
                : "bg-sky-50 border-sky-200 text-sky-900"
            }`}
          >
            <strong>
              {record.clause_source === "uploaded_policy"
                ? "Uploaded Policy Clauses"
                : "Demo Policy Only"}
              :
            </strong>{" "}
            {record.clause_source_message}
          </div>
        )}

        {/* Summary KPI Cards */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
          <div className="rounded-2xl bg-white border border-slate-200 p-5 shadow-sm">
            <div className="text-xs font-medium text-slate-500">
              {record.evaluation.labels?.total_billed || "Total Billed"}
            </div>
            <div className="text-2xl font-extrabold text-[#0B1F3A] font-numeric mt-1">
              {formatINR(summary.total_billed)}
            </div>
          </div>
          <div className="rounded-2xl bg-emerald-50 border border-emerald-200 p-5 shadow-sm">
            <div className="text-xs font-semibold text-emerald-700">
              {record.evaluation.labels?.total_likely_covered || "Likely Covered"}
            </div>
            <div className="text-2xl font-extrabold text-emerald-800 font-numeric mt-1">
              {formatINR(summary.total_likely_covered)}
            </div>
            <div className="text-[11px] text-emerald-700 mt-1">{covPct}% of billed</div>
          </div>
          <div className="rounded-2xl bg-rose-50 border border-rose-200 p-5 shadow-sm">
            <div className="text-xs font-semibold text-rose-700">
              {record.evaluation.labels?.total_likely_cut || "Likely Cut"}
            </div>
            <div className="text-2xl font-extrabold text-rose-800 font-numeric mt-1">
              {formatINR(summary.total_likely_cut)}
            </div>
            <div className="text-[11px] text-rose-700 mt-1">
              {summary.room_proportion_applied
                ? "Includes room proportionate cut"
                : `${cutPct}% of billed`}
            </div>
          </div>
          <div className="rounded-2xl bg-amber-50 border border-amber-200 p-5 shadow-sm">
            <div className="text-xs font-semibold text-amber-800">
              {record.evaluation.labels?.total_needs_checking || "Needs Checking"}
            </div>
            <div className="text-2xl font-extrabold text-amber-900 font-numeric mt-1">
              {formatINR(summary.total_needs_checking)}
            </div>
            <div className="text-[11px] text-amber-800 mt-1">
              {verdicts.filter((v) => v.status === "needs_checking").length} item(s) uncertain
            </div>
          </div>
        </div>

        {/* Stacked Distribution Bar */}
        <div className="rounded-2xl bg-white border border-slate-200 p-5 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-2 text-xs font-medium text-slate-600 mb-2">
            <span>Estimated Breakdown Across Bill</span>
            <span>
              {covPct}% Covered · {cutPct}% Likely Cut · {checkPct}% Needs Checking
            </span>
          </div>
          <div className="h-3.5 w-full rounded-full overflow-hidden flex bg-slate-100">
            <div className="bg-emerald-500 h-full" style={{ width: `${covPct}%` }} />
            <div className="bg-rose-500 h-full" style={{ width: `${cutPct}%` }} />
            <div className="bg-amber-400 h-full" style={{ width: `${checkPct}%` }} />
          </div>
        </div>

        {/* Claim-Level Adjustments */}
        {claim_adjustments.length > 0 && (
          <div className="rounded-2xl bg-white border border-slate-200 p-5 shadow-sm space-y-2.5">
            <h2 className="text-sm font-bold text-[#0B1F3A]">
              Claim-Level Adjustments (Applied After Item Limits)
            </h2>
            <div className="grid sm:grid-cols-2 gap-3">
              {claim_adjustments.map((adj) => (
                <div
                  key={adj.label}
                  className="rounded-xl bg-slate-50 border border-slate-200 p-3.5 flex items-center justify-between gap-3 text-xs"
                >
                  <div>
                    <div className="font-semibold text-[#0B1F3A]">
                      {adj.label}{" "}
                      <span className="font-mono text-[10px] text-teal-700 ml-1">
                        {adj.clause_code}
                      </span>
                    </div>
                    <div className="text-slate-500 mt-0.5">{adj.note}</div>
                  </div>
                  <div className="font-bold text-rose-700 font-numeric text-sm shrink-0">
                    −{formatINR(adj.amount)}
                  </div>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Itemised Verdict Table */}
        <section className="rounded-2xl bg-white border border-slate-200 shadow-sm overflow-hidden">
          <div className="px-6 py-4 border-b border-slate-200 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div>
              <h2 className="text-base font-bold text-[#0B1F3A]">
                Item-by-Item Coverage Verdicts
              </h2>
              <p className="text-xs text-slate-500">
                Click any row to inspect the source clause, page, and Python math trace.
              </p>
            </div>
            <div className="flex flex-wrap gap-1.5 text-xs">
              {(
                [
                  ["all", "All"],
                  ["likely_covered", "Covered"],
                  ["likely_not_covered", "Likely Cut"],
                  ["needs_checking", "Needs Checking"],
                ] as const
              ).map(([key, label]) => (
                <button
                  key={key}
                  type="button"
                  onClick={() => setFilter(key)}
                  className={`px-3 py-1 rounded-full font-semibold transition-colors ${
                    filter === key
                      ? "bg-[#0B1F3A] text-white"
                      : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                  }`}
                >
                  {label}
                </button>
              ))}
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 uppercase tracking-wider">
                <tr>
                  <th className="px-5 py-3 font-semibold">Item &amp; Reason</th>
                  <th className="px-4 py-3 font-semibold">Status</th>
                  <th className="px-4 py-3 font-semibold">Clause</th>
                  <th className="px-4 py-3 font-semibold text-right">Billed</th>
                  <th className="px-4 py-3 font-semibold text-right">Covered</th>
                  <th className="px-4 py-3 font-semibold text-right">Cut / Check</th>
                  <th className="px-4 py-3" />
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {visibleVerdicts.map((v) => {
                  const topCite = v.citations[0];
                  return (
                    <tr
                      key={v.bill_item_id}
                      onClick={() => setActiveVerdict(v)}
                      className="cursor-pointer hover:bg-teal-50/40 transition-colors"
                    >
                      <td className="px-5 py-4 max-w-sm">
                        <div className="font-semibold text-[#0B1F3A] text-sm">
                          {v.description}
                        </div>
                        <div className="text-[11px] text-slate-500 mt-0.5">
                          {categoryLabel(v.category)} · {v.reason_plain}
                        </div>
                      </td>
                      <td className="px-4 py-4 whitespace-nowrap">
                        <span
                          className={`inline-flex px-2.5 py-0.5 rounded-full text-[11px] font-semibold ${statusBadgeClasses(
                            v.status
                          )}`}
                        >
                          {v.status_label || statusLabel(v.status)}
                        </span>
                      </td>
                      <td className="px-4 py-4 whitespace-nowrap font-mono text-[11px]">
                        {topCite ? (
                          <span className="text-teal-800 font-semibold">
                            {topCite.clause_code} (p.{topCite.page_number})
                          </span>
                        ) : (
                          <span className="text-amber-700">No match</span>
                        )}
                      </td>
                      <td className="px-4 py-4 text-right font-numeric font-medium text-slate-800">
                        {formatINR(v.billed_amount)}
                      </td>
                      <td className="px-4 py-4 text-right font-numeric font-semibold text-emerald-700">
                        {v.status === "needs_checking"
                          ? "TBD"
                          : formatINR(v.covered_amount)}
                      </td>
                      <td className="px-4 py-4 text-right font-numeric font-semibold text-rose-700">
                        {v.status === "needs_checking"
                          ? formatINR(v.needs_checking_amount)
                          : formatINR(v.cut_amount)}
                      </td>
                      <td className="px-4 py-4 text-right">
                        <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-teal-700">
                          <BookOpen className="h-3.5 w-3.5" />
                          Trace
                        </span>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>
      </div>

      <CitationDrawer
        verdict={activeVerdict}
        onClose={() => setActiveVerdict(null)}
      />
    </div>
  );
}
