"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  AlertCircle,
  ArrowRight,
  CheckCircle2,
  FileUp,
  Loader2,
  Lock,
  Sparkles,
} from "lucide-react";
import { useAuth } from "@/components/AuthProvider";
import { DisclaimerBanner } from "@/components/DisclaimerBanner";
import { ApiError, fetchSamples, loadSampleCase, uploadCase } from "@/lib/api";
import { formatINR } from "@/lib/format";
import type { SampleSummary } from "@/lib/types";

export default function CheckPage() {
  const router = useRouter();
  const { user, loading: authLoading } = useAuth();
  const [samples, setSamples] = useState<SampleSummary[]>([]);
  const [samplesLoading, setSamplesLoading] = useState(true);
  const [loadingSampleId, setLoadingSampleId] = useState<string | null>(null);

  const [consent, setConsent] = useState(true);
  const [wordingFile, setWordingFile] = useState<File | null>(null);
  const [scheduleFile, setScheduleFile] = useState<File | null>(null);
  const [billFile, setBillFile] = useState<File | null>(null);
  const [simulateBlur, setSimulateBlur] = useState(false);
  const [allowUnmaskedImageOcr, setAllowUnmaskedImageOcr] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    fetchSamples()
      .then(setSamples)
      .catch((err) =>
        setErrorMsg(
          err instanceof Error
            ? err.message
            : "Could not load sample bills from the backend API."
        )
      )
      .finally(() => setSamplesLoading(false));
  }, []);

  async function handleStartSample(sampleId: string) {
    setErrorMsg(null);
    if (!user) {
      router.push("/login");
      return;
    }
    setLoadingSampleId(sampleId);
    try {
      const record = await loadSampleCase(sampleId);
      router.push(`/check/${record.id}/review`);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        router.push("/login");
        return;
      }
      setErrorMsg(err instanceof Error ? err.message : "Failed to load sample.");
    } finally {
      setLoadingSampleId(null);
    }
  }

  async function handleUpload(e: React.FormEvent) {
    e.preventDefault();
    setErrorMsg(null);
    if (!user) {
      router.push("/login");
      return;
    }
    if (!consent) {
      setErrorMsg("Please confirm data-use consent before continuing.");
      return;
    }
    if (!billFile) {
      setErrorMsg("Please select an itemised hospital bill PDF or image.");
      return;
    }
    setUploading(true);
    try {
      const fd = new FormData();
      fd.append("consent", "true");
      fd.append("simulate_blurry_scan", simulateBlur ? "true" : "false");
      fd.append("allow_unmasked_image_ocr", allowUnmaskedImageOcr ? "true" : "false");
      if (wordingFile) fd.append("policy_wording", wordingFile);
      if (scheduleFile) fd.append("policy_schedule", scheduleFile);
      fd.append("hospital_bill", billFile);
      const record = await uploadCase(fd);
      router.push(`/check/${record.id}/review`);
    } catch (err) {
      if (err instanceof ApiError && err.status === 401) {
        router.push("/login");
        return;
      }
      setErrorMsg(
        err instanceof Error
          ? err.message
          : "Upload requires the FastAPI backend running on localhost:8000."
      );
    } finally {
      setUploading(false);
    }
  }

  return (
    <div className="bg-slate-50 py-10 lg:py-14">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-10">
        {/* Header */}
        <div className="max-w-2xl">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-teal-50 border border-teal-200 px-3 py-1 text-xs font-semibold text-teal-800">
            <Sparkles className="h-3.5 w-3.5" />
            Step 1 of 4 · Upload or Synthetic Sample Bills
          </span>
          <h1 className="text-3xl sm:text-4xl font-extrabold text-[#0B1F3A] mt-3">
            Check a hospital bill against a policy
          </h1>
          <p className="text-slate-600 text-sm sm:text-base mt-2">
            All calculations run strictly on the backend database &amp; Python
            rules engine. Sign in to load any synthetic sample bill or upload
            your own policy &amp; hospital bill PDFs.
          </p>
        </div>

        <DisclaimerBanner compact />

        {!authLoading && !user && (
          <div className="rounded-xl bg-amber-50 border border-amber-200 px-4 py-3 text-sm text-amber-900 flex flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-2">
              <Lock className="h-4 w-4 shrink-0" />
              <span>Sign in to create, save, review, or delete bill analyses.</span>
            </div>
            <Link
              href="/login"
              className="inline-flex rounded-lg bg-[#0B1F3A] px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-slate-800"
            >
              Sign In / Register
            </Link>
          </div>
        )}

        {errorMsg && (
          <div className="rounded-xl bg-rose-50 border border-rose-200 px-4 py-3 text-sm text-rose-800 flex items-start gap-2.5">
            <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
            <span>{errorMsg}</span>
          </div>
        )}

        {/* Synthetic Sample Bills */}
        <section className="space-y-4">
          <div className="flex items-center justify-between">
            <h2 className="text-lg font-bold text-[#0B1F3A]">
              Try 5 Synthetic Hospital Bills (Backend-Backed)
            </h2>
            <span className="text-xs font-medium text-teal-700 bg-teal-50 border border-teal-200 px-2.5 py-0.5 rounded-full">
              Arogya Shield Demo Policy
            </span>
          </div>
          {samplesLoading && (
            <div className="flex items-center gap-2 text-xs text-slate-500 py-4">
              <Loader2 className="h-4 w-4 animate-spin" />
              Loading sample bills from API...
            </div>
          )}
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
            {samples.map((s) => {
              const isBusy = loadingSampleId === s.id;
              return (
                <button
                  key={s.id}
                  type="button"
                  onClick={() => handleStartSample(s.id)}
                  disabled={loadingSampleId !== null}
                  className="text-left rounded-2xl bg-white border border-slate-200 p-5 shadow-sm hover:border-teal-400 hover:shadow-md transition-all flex flex-col disabled:opacity-60"
                >
                  <div className="flex items-center justify-between gap-2 mb-3">
                    <span className="text-[11px] font-semibold px-2.5 py-0.5 rounded-full bg-slate-100 text-slate-700">
                      {s.badge}
                    </span>
                    <span className="text-[11px] font-medium text-slate-500">
                      {s.item_count} line items
                    </span>
                  </div>
                  <h3 className="font-bold text-[#0B1F3A] text-sm leading-snug">
                    {s.title}
                  </h3>
                  <p className="text-xs text-slate-600 mt-1.5 flex-1 leading-relaxed">
                    {s.subtitle}
                  </p>
                  <div className="mt-4 pt-3 border-t border-slate-100 grid grid-cols-3 gap-2 text-[11px] font-numeric">
                    <div>
                      <div className="text-slate-400">Billed</div>
                      <div className="font-bold text-slate-900">
                        {formatINR(s.total_billed)}
                      </div>
                    </div>
                    <div>
                      <div className="text-emerald-600">Covered</div>
                      <div className="font-bold text-emerald-700">
                        {formatINR(s.total_likely_covered)}
                      </div>
                    </div>
                    <div>
                      <div className="text-rose-600">
                        {Number(s.total_needs_checking) > 0 ? "Check" : "Cut"}
                      </div>
                      <div className="font-bold text-rose-700">
                        {Number(s.total_needs_checking) > 0
                          ? formatINR(s.total_needs_checking)
                          : formatINR(s.total_likely_cut)}
                      </div>
                    </div>
                  </div>
                  <div className="mt-4 inline-flex items-center gap-1.5 text-xs font-semibold text-[#0D9488]">
                    {isBusy ? (
                      <>
                        <Loader2 className="h-3.5 w-3.5 animate-spin" />
                        Loading bill &amp; masking PII...
                      </>
                    ) : (
                      <>
                        Load &amp; Review Bill
                        <ArrowRight className="h-3.5 w-3.5" />
                      </>
                    )}
                  </div>
                </button>
              );
            })}
          </div>
        </section>

        {/* Upload Your Own PDFs (Backend-powered) */}
        <section className="rounded-3xl bg-white border border-slate-200 shadow-sm p-6 sm:p-8">
          <div className="max-w-2xl mb-6">
            <h2 className="text-lg font-bold text-[#0B1F3A]">
              Or Upload Policy &amp; Bill PDFs (FastAPI + Gemini Mode)
            </h2>
            <p className="text-xs sm:text-sm text-slate-600 mt-1">
              Works with digital PDFs when the FastAPI backend and{" "}
              <code className="font-mono text-xs bg-slate-100 px-1 rounded">
                GEMINI_API_KEY
              </code>{" "}
              are running. Uploading a <strong>Policy Wording PDF</strong>{" "}
              parses its numbered clauses automatically; if omitted or
              unparseable, only the <strong>Arogya Shield demo policy</strong>{" "}
              clauses are supported as fallback.
            </p>
          </div>

          <form onSubmit={handleUpload} className="space-y-6">
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {[
                {
                  label: "1. Policy Wording PDF",
                  hint: "Clauses & exclusions",
                  file: wordingFile,
                  setter: setWordingFile,
                },
                {
                  label: "2. Policy Schedule PDF",
                  hint: "Room cap, co-pay & riders",
                  file: scheduleFile,
                  setter: setScheduleFile,
                },
                {
                  label: "3. Itemised Hospital Bill *",
                  hint: "PDF or clear photo",
                  file: billFile,
                  setter: setBillFile,
                },
              ].map((dz) => (
                <label
                  key={dz.label}
                  className="cursor-pointer rounded-2xl border-2 border-dashed border-slate-300 hover:border-teal-500 bg-slate-50/70 p-5 flex flex-col items-center text-center transition-colors"
                >
                  <FileUp className="h-6 w-6 text-teal-600 mb-2" />
                  <span className="text-sm font-semibold text-[#0B1F3A]">
                    {dz.label}
                  </span>
                  <span className="text-xs text-slate-500 mt-0.5">
                    {dz.file ? dz.file.name : dz.hint}
                  </span>
                  {dz.file && (
                    <span className="mt-2 inline-flex items-center gap-1 text-[11px] font-semibold text-emerald-700">
                      <CheckCircle2 className="h-3.5 w-3.5" />
                      Selected
                    </span>
                  )}
                  <input
                    type="file"
                    accept=".pdf,image/*"
                    className="hidden"
                    onChange={(e) => dz.setter(e.target.files?.[0] || null)}
                  />
                </label>
              ))}
            </div>

            <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 border-t border-slate-100 pt-5">
              <div className="space-y-2.5">
                <label className="flex items-start gap-2.5 text-xs text-slate-700 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={consent}
                    onChange={(e) => setConsent(e.target.checked)}
                    className="mt-0.5 rounded border-slate-300 text-teal-600 focus:ring-teal-500"
                  />
                  <span>
                    I understand this demo uses synthetic data, that personal
                    details are masked before AI extraction, and I can delete my
                    session anytime.
                  </span>
                </label>
                <label className="flex items-start gap-2.5 text-xs text-slate-600 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={allowUnmaskedImageOcr}
                    onChange={(e) => setAllowUnmaskedImageOcr(e.target.checked)}
                    className="mt-0.5 rounded border-slate-300 text-amber-600 focus:ring-amber-500"
                  />
                  <span>
                    Allow sending raw image / scanned PDF pages to Gemini Vision OCR only if local OCR (Tesseract) cannot read them.{" "}
                    <strong>Unmasked IDs on the image will be sent</strong> — use only for synthetic or non-sensitive documents.
                  </span>
                </label>
                <label className="flex items-center gap-2.5 text-xs text-slate-500 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={simulateBlur}
                    onChange={(e) => setSimulateBlur(e.target.checked)}
                    className="rounded border-slate-300 text-amber-600 focus:ring-amber-500"
                  />
                  <span>
                    Test blurry-scan rejection gate (intentionally blocks upload with a quality warning)
                  </span>
                </label>
              </div>
              <button
                type="submit"
                disabled={uploading}
                className="inline-flex items-center justify-center gap-2 rounded-xl bg-[#0B1F3A] px-6 py-3 text-sm font-semibold text-white hover:bg-slate-800 disabled:opacity-60 shrink-0"
              >
                {uploading ? (
                  <>
                    <Loader2 className="h-4 w-4 animate-spin" />
                    Scanning &amp; Masking...
                  </>
                ) : (
                  <>
                    Extract &amp; Review
                    <ArrowRight className="h-4 w-4" />
                  </>
                )}
              </button>
            </div>
          </form>
        </section>
      </div>
    </div>
  );
}
