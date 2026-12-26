"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import {
  ArrowLeft,
  Check,
  CheckSquare,
  Copy,
  Download,
  Loader2,
  Printer,
} from "lucide-react";
import { DisclaimerBanner } from "@/components/DisclaimerBanner";
import { ApiError, generateDraftLetter } from "@/lib/api";
import type { DraftLetter } from "@/lib/types";

export default function LetterPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const caseId = params.id;

  const [letterType, setLetterType] = useState<"query" | "appeal">("query");
  const [letter, setLetter] = useState<DraftLetter | null>(null);
  const [editedText, setEditedText] = useState("");
  const [checkedItems, setCheckedItems] = useState<Record<number, boolean>>({});
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    setLoading(true);
    setError(null);
    generateDraftLetter(caseId, letterType)
      .then((res) => {
        setLetter(res);
        setEditedText(res.content_md);
      })
      .catch((err) => {
        if (err instanceof ApiError && err.status === 401) {
          router.push("/login");
          return;
        }
        setError(err instanceof Error ? err.message : "Failed to draft letter.");
      })
      .finally(() => setLoading(false));
  }, [caseId, letterType, router]);

  async function handleCopy() {
    await navigator.clipboard.writeText(editedText);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  }

  function handleDownload() {
    const blob = new Blob([editedText], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `anatyx-${letterType}-letter.md`;
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <div className="bg-slate-50 py-10">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-6">
        <div className="no-print flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <Link
              href={`/check/${caseId}/results`}
              className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-500 hover:text-[#0B1F3A] mb-2"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              Back to Results &amp; Citations
            </Link>
            <div className="text-xs font-semibold uppercase tracking-wider text-teal-700">
              Step 4 of 4 · Draft Letter Studio (Review Before Sending)
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold text-[#0B1F3A] mt-1">
              Review &amp; customize your letter
            </h1>
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              onClick={() => setLetterType("query")}
              className={`rounded-xl px-4 py-2 text-xs font-semibold border transition-colors ${
                letterType === "query"
                  ? "bg-[#0B1F3A] text-white border-[#0B1F3A]"
                  : "bg-white text-slate-700 border-slate-300 hover:bg-slate-50"
              }`}
            >
              Billing Clarification Query
            </button>
            <button
              type="button"
              onClick={() => setLetterType("appeal")}
              className={`rounded-xl px-4 py-2 text-xs font-semibold border transition-colors ${
                letterType === "appeal"
                  ? "bg-[#0B1F3A] text-white border-[#0B1F3A]"
                  : "bg-white text-slate-700 border-slate-300 hover:bg-slate-50"
              }`}
            >
              Deduction Appeal Letter
            </button>
          </div>
        </div>

        <div className="no-print">
          <DisclaimerBanner compact />
        </div>

        {loading ? (
          <div className="min-h-[40vh] flex items-center justify-center text-slate-600 text-sm gap-2">
            <Loader2 className="h-4 w-4 animate-spin" />
            Drafting letter with exact figures &amp; clauses...
          </div>
        ) : error ? (
          <div className="rounded-xl bg-rose-50 border border-rose-200 p-5 text-sm text-rose-800">
            {error}
          </div>
        ) : (
          <div className="grid lg:grid-cols-12 gap-6">
            {/* Editable Letter */}
            <div className="lg:col-span-8 rounded-2xl bg-white border border-slate-200 shadow-sm overflow-hidden flex flex-col">
              <div className="no-print px-5 py-3.5 border-b border-slate-200 bg-slate-50 flex flex-wrap items-center justify-between gap-2">
                <span className="text-xs font-semibold text-slate-600">
                  Editable Draft — You always review &amp; send yourself
                </span>
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={handleCopy}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                  >
                    {copied ? (
                      <>
                        <Check className="h-3.5 w-3.5 text-emerald-600" />
                        Copied
                      </>
                    ) : (
                      <>
                        <Copy className="h-3.5 w-3.5" />
                        Copy
                      </>
                    )}
                  </button>
                  <button
                    type="button"
                    onClick={handleDownload}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
                  >
                    <Download className="h-3.5 w-3.5" />
                    Download .md
                  </button>
                  <button
                    type="button"
                    onClick={() => window.print()}
                    className="inline-flex items-center gap-1.5 rounded-lg bg-[#0B1F3A] px-3 py-1.5 text-xs font-semibold text-white hover:bg-slate-800"
                  >
                    <Printer className="h-3.5 w-3.5" />
                    Print / PDF
                  </button>
                </div>
              </div>
              <textarea
                rows={26}
                value={editedText}
                onChange={(e) => setEditedText(e.target.value)}
                className="w-full p-6 font-mono text-xs sm:text-[13px] leading-relaxed text-slate-800 outline-none resize-y flex-1"
              />
            </div>

            {/* Supporting Checklist */}
            <aside className="no-print lg:col-span-4 space-y-4">
              <div className="rounded-2xl bg-white border border-slate-200 shadow-sm p-5 space-y-3">
                <div className="flex items-center gap-2 text-sm font-bold text-[#0B1F3A]">
                  <CheckSquare className="h-4 w-4 text-teal-600" />
                  Supporting Evidence Checklist
                </div>
                <p className="text-xs text-slate-500">
                  Attach these before emailing your insurer, TPA, or hospital
                  billing desk:
                </p>
                <div className="space-y-2.5 pt-1">
                  {(letter?.supporting_checklist || []).map((item, idx) => (
                    <label
                      key={item}
                      className="flex items-start gap-2.5 text-xs text-slate-700 cursor-pointer"
                    >
                      <input
                        type="checkbox"
                        checked={Boolean(checkedItems[idx])}
                        onChange={(e) =>
                          setCheckedItems((prev) => ({
                            ...prev,
                            [idx]: e.target.checked,
                          }))
                        }
                        className="mt-0.5 rounded border-slate-300 text-teal-600"
                      />
                      <span
                        className={
                          checkedItems[idx] ? "line-through text-slate-400" : ""
                        }
                      >
                        {item}
                      </span>
                    </label>
                  ))}
                </div>
              </div>

              <div className="rounded-2xl bg-[#0B1F3A] text-white p-5 text-xs space-y-2">
                <div className="font-semibold text-teal-300">
                  Note on Escalation (Roadmap)
                </div>
                <p className="text-slate-300 leading-relaxed">
                  If an insurer rejects a valid written appeal, you may escalate
                  via the insurer&apos;s Grievance Officer and later Bima Bharosa or
                  the Insurance Ombudsman where eligible. Check current IRDAI
                  rules and filing time limits before escalating.
                </p>
              </div>
            </aside>
          </div>
        )}
      </div>
    </div>
  );
}
