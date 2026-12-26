"use client";

import { BookOpen, Calculator, CheckCircle2, HelpCircle, X } from "lucide-react";
import { formatINR, statusBadgeClasses, statusLabel } from "@/lib/format";
import type { ItemVerdict } from "@/lib/types";

export function CitationDrawer({
  verdict,
  onClose,
}: {
  verdict: ItemVerdict | null;
  onClose: () => void;
}) {
  if (!verdict) return null;

  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-slate-950/40 backdrop-blur-[2px]">
      <div
        className="absolute inset-0"
        onClick={onClose}
        aria-hidden="true"
      />
      <aside className="relative z-10 w-full max-w-lg bg-white h-full shadow-2xl border-l border-slate-200 flex flex-col">
        <div className="px-6 py-5 border-b border-slate-200 flex items-start justify-between gap-4">
          <div>
            <span
              className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold ${statusBadgeClasses(
                verdict.status
              )}`}
            >
              {statusLabel(verdict.status)}
            </span>
            <h2 className="text-lg font-bold text-[#0B1F3A] mt-2 leading-snug">
              {verdict.description}
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="p-2 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100"
            aria-label="Close citation drawer"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto px-6 py-6 space-y-6">
          {/* Amount Summary */}
          <div className="grid grid-cols-3 gap-3">
            <div className="rounded-xl bg-slate-50 border border-slate-200 p-3">
              <div className="text-[11px] font-medium uppercase text-slate-500">
                Billed
              </div>
              <div className="text-base font-bold text-slate-900 font-numeric mt-0.5">
                {formatINR(verdict.billed_amount)}
              </div>
            </div>
            <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-3">
              <div className="text-[11px] font-medium uppercase text-emerald-700">
                Covered
              </div>
              <div className="text-base font-bold text-emerald-800 font-numeric mt-0.5">
                {verdict.status === "needs_checking"
                  ? "TBD"
                  : formatINR(verdict.covered_amount)}
              </div>
            </div>
            <div className="rounded-xl bg-rose-50 border border-rose-200 p-3">
              <div className="text-[11px] font-medium uppercase text-rose-700">
                {verdict.status === "needs_checking" ? "To Check" : "Likely Cut"}
              </div>
              <div className="text-base font-bold text-rose-800 font-numeric mt-0.5">
                {verdict.status === "needs_checking"
                  ? formatINR(verdict.needs_checking_amount)
                  : formatINR(verdict.cut_amount)}
              </div>
            </div>
          </div>

          {/* Plain English Reason */}
          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2">
              Plain-English Explanation
            </h3>
            <p className="text-sm text-slate-700 leading-relaxed bg-slate-50 border border-slate-200 rounded-xl p-4">
              {verdict.reason_plain}
            </p>
            {verdict.uncertainty_note && (
              <div className="mt-2.5 flex items-start gap-2 text-xs text-amber-800 bg-amber-50 border border-amber-200 rounded-lg p-3">
                <HelpCircle className="h-4 w-4 shrink-0 mt-0.5" />
                <span>{verdict.uncertainty_note}</span>
              </div>
            )}
          </div>

          {/* Deterministic Calculation Trace */}
          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2 flex items-center gap-1.5">
              <Calculator className="h-3.5 w-3.5 text-teal-600" />
              Deterministic Calculation Trace
            </h3>
            <div className="rounded-xl bg-[#0B1F3A] text-slate-100 p-4 font-mono text-xs space-y-2">
              {verdict.calculation_trace.map((line, i) => (
                <div key={i} className="flex items-start gap-2">
                  <span className="text-teal-400 shrink-0">{i + 1}.</span>
                  <span>{line}</span>
                </div>
              ))}
            </div>
            <p className="text-[11px] text-slate-500 mt-2">
              Computed in tested Python rules using exact Decimal arithmetic —
              never estimated by an LLM.
            </p>
          </div>

          {/* Source Clause Citations */}
          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500 mb-2 flex items-center gap-1.5">
              <BookOpen className="h-3.5 w-3.5 text-teal-600" />
              Source Policy Clause &amp; Page
            </h3>
            {verdict.citations.length > 0 ? (
              <div className="space-y-3">
                {verdict.citations.map((c) => (
                  <div
                    key={c.clause_code}
                    className="rounded-xl border border-teal-200 bg-teal-50/40 p-4"
                  >
                    <div className="flex items-center justify-between gap-2 mb-1.5">
                      <span className="font-mono text-xs font-bold px-2 py-0.5 rounded bg-[#0B1F3A] text-white">
                        {c.clause_code}
                      </span>
                      <span className="text-xs font-medium text-teal-800">
                        Page {c.page_number}
                        {c.match_type ? ` · ${c.match_type.toUpperCase()} match` : ""}
                      </span>
                    </div>
                    <div className="text-sm font-semibold text-[#0B1F3A] mb-1.5">
                      {c.title}
                    </div>
                    <blockquote className="text-xs text-slate-700 leading-relaxed border-l-2 border-teal-500 pl-3 italic">
                      &ldquo;{c.text}&rdquo;
                    </blockquote>
                  </div>
                ))}
              </div>
            ) : (
              <div className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-xs text-amber-900">
                No conclusive policy clause matched this line item. Anatyx marks
                unmatched items as <strong>Needs Checking</strong> rather than
                guessing.
              </div>
            )}
          </div>
        </div>

        <div className="px-6 py-4 border-t border-slate-200 bg-slate-50 flex items-center justify-between">
          <span className="flex items-center gap-1.5 text-xs text-slate-600">
            <CheckCircle2 className="h-4 w-4 text-teal-600" />
            Source-verified rule trace
          </span>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg bg-[#0B1F3A] px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800"
          >
            Done
          </button>
        </div>
      </aside>
    </div>
  );
}
