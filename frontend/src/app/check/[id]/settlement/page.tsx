"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useState } from "react";
import { AlertCircle, ArrowLeft, FileSpreadsheet, Loader2, Upload } from "lucide-react";
import { ApiError, compareSettlementCsv } from "@/lib/api";
import { formatINR } from "@/lib/format";
import type { SettlementComparisonResponse } from "@/lib/types";

const FLAG_STYLES: Record<string, string> = {
  aligned: "bg-emerald-50 text-emerald-700 border border-emerald-200",
  over_deducted: "bg-rose-50 text-rose-700 border border-rose-200",
  under_deducted: "bg-sky-50 text-sky-700 border border-sky-200",
  needs_checking: "bg-amber-50 text-amber-800 border border-amber-200",
  unmatched: "bg-slate-100 text-slate-700 border border-slate-200",
};

export default function SettlementPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const caseId = params.id;

  const [file, setFile] = useState<File | null>(null);
  const [result, setResult] = useState<SettlementComparisonResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  async function handleUpload(e: React.FormEvent) {
    e.preventDefault();
    if (!file) {
      setError("Please choose an insurer deduction sheet CSV.");
      return;
    }
    setError(null);
    setLoading(true);
    try {
      const res = await compareSettlementCsv(caseId, file);
      setResult(res);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        router.push("/login");
        return;
      }
      setError(err instanceof Error ? err.message : "Failed to compare deduction sheet.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="bg-slate-50 py-10">
      <div className="max-w-6xl mx-auto px-4 sm:px-6 lg:px-8 space-y-6">
        <div>
          <Link
            href={`/check/${caseId}/results`}
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-500 hover:text-[#0B1F3A] mb-2"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Results
          </Link>
          <h1 className="text-2xl sm:text-3xl font-extrabold text-[#0B1F3A]">
            Compare Insurer Deduction Sheet
          </h1>
          <p className="text-sm text-slate-600 mt-1">
            Upload a CSV deduction sheet with columns{" "}
            <code className="font-mono text-xs bg-slate-200/70 px-1 rounded">
              description,billed,deducted,reason
            </code>{" "}
            to flag deductions that exceed what your policy permits.
          </p>
        </div>

        <form
          onSubmit={handleUpload}
          className="rounded-2xl bg-white border border-slate-200 shadow-sm p-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4"
        >
          <label className="cursor-pointer flex items-center gap-3 text-sm text-slate-700">
            <FileSpreadsheet className="h-6 w-6 text-teal-600 shrink-0" />
            <span>{file ? file.name : "Select insurer deduction sheet (.csv)"}</span>
            <input
              type="file"
              accept=".csv,text/csv"
              className="hidden"
              onChange={(e) => setFile(e.target.files?.[0] || null)}
            />
          </label>
          <button
            type="submit"
            disabled={loading}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-[#0D9488] px-5 py-2.5 text-sm font-semibold text-white hover:bg-teal-700 disabled:opacity-60"
          >
            {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Upload className="h-4 w-4" />}
            Compare Deductions
          </button>
        </form>

        {error && (
          <div className="rounded-xl bg-rose-50 border border-rose-200 px-4 py-3 text-sm text-rose-800 flex items-start gap-2">
            <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}

        {result && (
          <div className="space-y-4">
            <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
              <div className="rounded-2xl bg-white border border-slate-200 p-4">
                <div className="text-xs text-slate-500">Insurer Deducted</div>
                <div className="text-xl font-extrabold font-numeric text-[#0B1F3A] mt-1">
                  {formatINR(result.summary.total_insurer_deducted)}
                </div>
              </div>
              <div className="rounded-2xl bg-white border border-slate-200 p-4">
                <div className="text-xs text-slate-500">Policy Expected Cut</div>
                <div className="text-xl font-extrabold font-numeric text-slate-700 mt-1">
                  {formatINR(result.summary.total_policy_expected_cut)}
                </div>
              </div>
              <div className="rounded-2xl bg-rose-50 border border-rose-200 p-4">
                <div className="text-xs text-rose-700 font-semibold">Over-Deducted (Dispute)</div>
                <div className="text-xl font-extrabold font-numeric text-rose-800 mt-1">
                  {formatINR(result.summary.potential_dispute_amount)}
                </div>
              </div>
              <div className="rounded-2xl bg-emerald-50 border border-emerald-200 p-4">
                <div className="text-xs text-emerald-700 font-semibold">Flagged Lines</div>
                <div className="text-xl font-extrabold font-numeric text-emerald-800 mt-1">
                  {result.summary.over_deducted_count} / {result.summary.total_lines}
                </div>
              </div>
            </div>

            <div className="rounded-2xl bg-white border border-slate-200 shadow-sm overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 uppercase tracking-wider">
                  <tr>
                    <th className="px-4 py-3">Line Item</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3 text-right">Insurer Cut</th>
                    <th className="px-4 py-3 text-right">Policy Cut</th>
                    <th className="px-4 py-3">Clause</th>
                    <th className="px-4 py-3">Explanation</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {result.comparisons.map((row, i) => (
                    <tr key={`${row.description}-${i}`}>
                      <td className="px-4 py-3 font-semibold text-[#0B1F3A]">{row.description}</td>
                      <td className="px-4 py-3 whitespace-nowrap">
                        <span className={`px-2 py-0.5 rounded-full text-[11px] font-semibold ${FLAG_STYLES[row.flag]}`}>
                          {row.flag.replace("_", " ")}
                        </span>
                      </td>
                      <td className="px-4 py-3 text-right font-numeric">{formatINR(row.insurer_deducted)}</td>
                      <td className="px-4 py-3 text-right font-numeric">
                        {row.expected_policy_cut !== null ? formatINR(row.expected_policy_cut) : "—"}
                      </td>
                      <td className="px-4 py-3 font-mono">{row.clause_code || "—"}</td>
                      <td className="px-4 py-3 text-slate-600 max-w-md">{row.explanation}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
