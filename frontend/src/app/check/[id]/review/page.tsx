"use client";

import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  EyeOff,
  Loader2,
  Plus,
  Trash2,
} from "lucide-react";
import { ApiError, getCase, submitCaseReview } from "@/lib/api";
import type {
  BillItem,
  CaseRecord,
  ClauseRuleType,
  ItemCategory,
  ParsedClause,
  PolicyLimits,
} from "@/lib/types";

const CLAUSE_TAGS: { value: ClauseRuleType; label: string }[] = [
  { value: "room_cap", label: "Cap (Room Rent)" },
  { value: "icu_cap", label: "Cap (ICU)" },
  { value: "proportionate", label: "Proportionate Deduction" },
  { value: "fixed_exempt", label: "Exempt Implant" },
  { value: "exclusion", label: "Exclusion" },
  { value: "sub_limit", label: "Sub-Limit" },
  { value: "waiting_period", label: "Waiting Period" },
  { value: "pre_existing", label: "Pre-Existing (PED)" },
  { value: "package_rate", label: "Package Rate" },
  { value: "deductible", label: "Deductible" },
  { value: "copay", label: "Co-Pay" },
  { value: "sum_insured", label: "Sum Insured Cap" },
  { value: "covered", label: "Covered" },
  { value: "needs_checking", label: "Needs Checking" },
];

const CATEGORIES: { value: ItemCategory; label: string }[] = [
  { value: "room_rent", label: "Room Rent" },
  { value: "icu", label: "ICU Bed" },
  { value: "professional_fee", label: "Doctor / Surgeon / OT" },
  { value: "medicines_diagnostics", label: "Medicines & Labs" },
  { value: "implant", label: "Fixed-MRP Implant" },
  { value: "device", label: "Medical Device" },
  { value: "consumables", label: "Consumables / Admin" },
  { value: "gst", label: "GST (Parent Ratio)" },
  { value: "modern_treatment", label: "Modern / Robotic" },
  { value: "unknown", label: "Unclassified / Check" },
];

export default function ReviewPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const caseId = params.id;

  const [record, setRecord] = useState<CaseRecord | null>(null);
  const [limits, setLimits] = useState<PolicyLimits | null>(null);
  const [items, setItems] = useState<BillItem[]>([]);
  const [clauses, setClauses] = useState<ParsedClause[]>([]);
  const [clausesConfirmed, setClausesConfirmed] = useState(true);
  const [dailyRoomRate, setDailyRoomRate] = useState<string>("");
  const [printedTotal, setPrintedTotal] = useState<string>("");
  const [diagnosis, setDiagnosis] = useState<string>("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [submitError, setSubmitError] = useState<string | null>(null);

  useEffect(() => {
    getCase(caseId)
      .then((data) => {
        setRecord(data);
        setLimits(data.policy_limits);
        setItems(data.bill_items);
        setClauses(data.parsed_clauses || []);
        setClausesConfirmed(
          (data.parsed_clauses || []).length === 0 ? true : Boolean(data.clauses_confirmed)
        );
        setDailyRoomRate(data.daily_room_rate || "");
        setPrintedTotal(data.printed_total || "");
        setDiagnosis(data.diagnosis || "");
      })
      .catch((e) => {
        if (e instanceof ApiError && e.status === 401) {
          router.push("/login");
          return;
        }
        setLoadError(e.message);
      })
      .finally(() => setLoading(false));
  }, [caseId, router]);

  function updateClauseTag(idx: number, rule_type: ClauseRuleType) {
    setClauses((prev) =>
      prev.map((c, i) => (i === idx ? { ...c, rule_type, tag: rule_type } : c))
    );
  }

  function updateItem(idx: number, patch: Partial<BillItem>) {
    setItems((prev) =>
      prev.map((item, i) => (i === idx ? { ...item, ...patch } : item))
    );
  }

  function addItem() {
    setItems((prev) => [
      ...prev,
      {
        id: `item-${prev.length + 1}-${Date.now()}`,
        source_page: 1,
        description: "New Bill Item",
        category: "unknown",
        quantity: "1",
        unit_price: "0",
        billed_amount: "0",
        room_linked: false,
        days: null,
        ocr_confidence: 1,
      },
    ]);
  }

  function removeItem(idx: number) {
    setItems((prev) => prev.filter((_, i) => i !== idx));
  }

  const itemsSum = items.reduce((acc, it) => acc + (Number(it.billed_amount) || 0), 0);
  const printedNum = printedTotal.trim() !== "" ? Number(printedTotal) : null;
  const totalMismatch = printedNum !== null && Math.abs(itemsSum - printedNum) > 0.01;
  const needsClauseConfirm = clauses.length > 0 && !clausesConfirmed;
  const lowConfCount = items.filter((i) => i.ocr_confidence < 0.8).length;
  const canSubmit = !totalMismatch && !needsClauseConfirm && items.length > 0;

  async function handleConfirmAndRun() {
    if (!limits) return;
    if (totalMismatch) {
      setSubmitError(
        `Extracted items sum to ₹${itemsSum.toLocaleString("en-IN")}, which does not match printed total ₹${(printedNum || 0).toLocaleString("en-IN")}. Fix the items or printed total first.`
      );
      return;
    }
    if (needsClauseConfirm) {
      setSubmitError("Please review and check 'I confirm these parsed clauses' above before calculating.");
      return;
    }
    setSubmitError(null);
    setSaving(true);
    try {
      await submitCaseReview(caseId, {
        policy_limits: limits,
        bill_items: items,
        daily_room_rate: dailyRoomRate || null,
        printed_total: printedTotal.trim() !== "" ? printedTotal : null,
        diagnosis: diagnosis.trim() !== "" ? diagnosis : null,
        verified_by_user: true,
        clauses: clauses.length > 0 ? clauses : undefined,
        clauses_confirmed: clausesConfirmed,
      });
      router.push(`/check/${caseId}/results`);
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) {
        router.push("/login");
        return;
      }
      setSubmitError(e instanceof Error ? e.message : "Failed to save review.");
    } finally {
      setSaving(false);
    }
  }

  if (loading) {
    return (
      <div className="min-h-[60vh] flex items-center justify-center text-slate-600 text-sm gap-2">
        <Loader2 className="h-4 w-4 animate-spin" />
        Loading extracted items...
      </div>
    );
  }

  if (loadError || !record || !limits) {
    return (
      <div className="max-w-xl mx-auto px-4 py-16 text-center space-y-4">
        <AlertTriangle className="h-8 w-8 text-amber-600 mx-auto" />
        <p className="text-slate-700 text-sm">{loadError || "Case not found."}</p>
        <Link
          href="/check"
          className="inline-flex rounded-xl bg-[#0B1F3A] px-4 py-2 text-sm font-semibold text-white"
        >
          Back to Upload / Samples
        </Link>
      </div>
    );
  }

  const piiCount = Object.values(record.pii_redactions || {}).reduce(
    (a, b) => a + b,
    0
  );

  return (
    <div className="bg-slate-50 py-10">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-8">
        {/* Step Header */}
        <div className="flex flex-col md:flex-row md:items-center justify-between gap-4">
          <div>
            <Link
              href="/check"
              className="inline-flex items-center gap-1.5 text-xs font-semibold text-slate-500 hover:text-[#0B1F3A] mb-2"
            >
              <ArrowLeft className="h-3.5 w-3.5" />
              All Sample Bills
            </Link>
            <div className="text-xs font-semibold uppercase tracking-wider text-teal-700">
              Step 2 of 4 · Human Verification (Confirm or Correct)
            </div>
            <h1 className="text-2xl sm:text-3xl font-extrabold text-[#0B1F3A] mt-1">
              {record.title}
            </h1>
            <p className="text-sm text-slate-600 mt-1">
              Review what was read before our Python rules engine calculates your
              estimate. Editing any cap or amount updates the final verdicts.
            </p>
          </div>
          <div className="flex items-center gap-2 rounded-xl bg-emerald-50 border border-emerald-200 px-3.5 py-2 text-xs font-semibold text-emerald-800 self-start">
            <EyeOff className="h-4 w-4 shrink-0" />
            <span>{piiCount} personal field(s) masked before AI</span>
          </div>
        </div>

        {/* Clause Source Notice */}
        {record.clause_source_message && (
          <div
            className={`rounded-xl border p-4 flex items-start gap-3 text-xs sm:text-sm ${
              record.clause_source === "uploaded_policy"
                ? "bg-emerald-50 border-emerald-200 text-emerald-900"
                : "bg-sky-50 border-sky-200 text-sky-900"
            }`}
          >
            <CheckCircle2 className="h-4 w-4 shrink-0 mt-0.5" />
            <div>
              <span className="font-semibold">
                {record.clause_source === "uploaded_policy"
                  ? "Using Uploaded Policy Clauses"
                  : "Demo Policy Only"}
                :{" "}
              </span>
              {record.clause_source_message}
            </div>
          </div>
        )}

        {/* Missing Fields Warning */}
        {limits.missing_fields?.length > 0 && (
          <div className="rounded-xl bg-amber-50 border border-amber-200 p-4 flex items-start gap-3 text-sm text-amber-950">
            <AlertTriangle className="h-5 w-5 text-amber-600 shrink-0 mt-0.5" />
            <div>
              <div className="font-semibold">
                Missing Schedule / Rider Annexure Detected
              </div>
              <p className="text-xs text-amber-800 mt-1">
                Items relying on{" "}
                <span className="font-mono font-semibold">
                  {limits.missing_fields.join(", ")}
                </span>{" "}
                cannot be checked automatically and will be safely marked{" "}
                <strong>Needs Checking</strong>.
              </p>
            </div>
          </div>
        )}

        {/* Policy Limits Editor */}
        <section className="rounded-2xl bg-white border border-slate-200 shadow-sm p-6">
          <h2 className="text-base font-bold text-[#0B1F3A] mb-4">
            Extracted Policy Limits ({limits.policy_name})
          </h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 text-sm">
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">
                Sum Insured (₹)
              </label>
              <input
                type="number"
                min={1}
                value={limits.sum_insured ?? ""}
                onChange={(e) => setLimits({ ...limits, sum_insured: e.target.value || null })}
                placeholder="Blank = Uncapped / Missing"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 font-numeric focus:border-teal-600 outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">
                Room Rent Daily Cap (₹)
              </label>
              <input
                type="number"
                value={limits.room_rent_daily_cap ?? ""}
                onChange={(e) =>
                  setLimits({
                    ...limits,
                    room_rent_daily_cap: e.target.value || null,
                  })
                }
                placeholder="Blank = Needs Checking"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 font-numeric focus:border-teal-600 outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">
                ICU Daily Cap (₹)
              </label>
              <input
                type="number"
                value={limits.icu_daily_cap ?? ""}
                onChange={(e) =>
                  setLimits({
                    ...limits,
                    icu_daily_cap: e.target.value || null,
                  })
                }
                className="w-full rounded-lg border border-slate-300 px-3 py-2 font-numeric focus:border-teal-600 outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">
                Actual Daily Room Tariff (₹)
              </label>
              <input
                type="number"
                value={dailyRoomRate}
                onChange={(e) => setDailyRoomRate(e.target.value)}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 font-numeric focus:border-teal-600 outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">
                Aggregate Deductible (₹)
              </label>
              <input
                type="number"
                value={limits.deductible_amount}
                onChange={(e) =>
                  setLimits({ ...limits, deductible_amount: e.target.value })
                }
                className="w-full rounded-lg border border-slate-300 px-3 py-2 font-numeric focus:border-teal-600 outline-none"
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">
                Co-Pay (%)
              </label>
              <input
                type="number"
                min={0}
                max={100}
                value={limits.copay_pct}
                onChange={(e) => setLimits({ ...limits, copay_pct: e.target.value })}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 font-numeric focus:border-teal-600 outline-none"
              />
            </div>
            <label className="flex items-center gap-2.5 text-xs font-medium text-slate-700 pt-5 cursor-pointer">
              <input
                type="checkbox"
                checked={limits.proportionate_deduction_applies}
                onChange={(e) =>
                  setLimits({
                    ...limits,
                    proportionate_deduction_applies: e.target.checked,
                  })
                }
                className="rounded border-slate-300 text-teal-600"
              />
              Proportionate deduction applies
            </label>
            <label className="flex items-center gap-2.5 text-xs font-medium text-slate-700 pt-5 cursor-pointer">
              <input
                type="checkbox"
                checked={limits.consumables_rider_active}
                onChange={(e) =>
                  setLimits({
                    ...limits,
                    consumables_rider_active: e.target.checked,
                  })
                }
                className="rounded border-slate-300 text-teal-600"
              />
              Consumables waiver rider active
            </label>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">
                Bill Printed Grand Total (₹)
              </label>
              <input
                type="number"
                min={0}
                step="0.01"
                value={printedTotal}
                onChange={(e) => setPrintedTotal(e.target.value)}
                placeholder="Cross-checks extracted sum"
                className={`w-full rounded-lg border px-3 py-2 font-numeric outline-none ${
                  totalMismatch
                    ? "border-rose-400 bg-rose-50"
                    : "border-slate-300 focus:border-teal-600"
                }`}
              />
            </div>
            <div>
              <label className="block text-xs font-semibold text-slate-600 mb-1">
                Diagnosis / Procedure (optional)
              </label>
              <input
                value={diagnosis}
                onChange={(e) => setDiagnosis(e.target.value)}
                placeholder="e.g. Cataract, Hernia"
                className="w-full rounded-lg border border-slate-300 px-3 py-2 focus:border-teal-600 outline-none"
              />
            </div>
          </div>
          {totalMismatch && (
            <div className="mt-4 rounded-xl bg-rose-50 border border-rose-200 px-4 py-2.5 text-xs text-rose-800 flex items-center gap-2">
              <AlertTriangle className="h-4 w-4 shrink-0" />
              <span>
                <strong>Total mismatch (blocked):</strong> line items sum to ₹
                {itemsSum.toLocaleString("en-IN")} vs printed total ₹
                {(printedNum || 0).toLocaleString("en-IN")}. Fix amounts before
                calculating.
              </span>
            </div>
          )}
        </section>

        {/* Parsed Policy Clauses Confirmation */}
        {clauses.length > 0 && (
          <section className="rounded-2xl bg-white border border-slate-200 shadow-sm overflow-hidden">
            <div className="px-6 py-4 border-b border-slate-200 flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 className="text-base font-bold text-[#0B1F3A]">
                  Parsed Policy Clauses ({clauses.length}) — Confirm Tags
                </h2>
                <p className="text-xs text-slate-500">
                  Review and adjust the auto-tag for each clause extracted from your policy wording.
                </p>
              </div>
              <label
                className={`flex items-center gap-2 text-xs font-semibold cursor-pointer rounded-lg px-3 py-1.5 border transition-colors ${
                  needsClauseConfirm
                    ? "bg-amber-50 border-amber-300 text-amber-900"
                    : "bg-emerald-50 border-emerald-200 text-emerald-800"
                }`}
              >
                <input
                  type="checkbox"
                  checked={clausesConfirmed}
                  onChange={(e) => {
                    setClausesConfirmed(e.target.checked);
                    if (e.target.checked) setSubmitError(null);
                  }}
                  className="rounded border-slate-300 text-teal-600"
                />
                I confirm these parsed clauses
              </label>
            </div>
            <div className="overflow-x-auto max-h-80">
              <table className="w-full text-left text-xs">
                <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 uppercase tracking-wider sticky top-0">
                  <tr>
                    <th className="px-4 py-2.5">Code</th>
                    <th className="px-4 py-2.5">Title &amp; Excerpt</th>
                    <th className="px-4 py-2.5">Tag</th>
                    <th className="px-4 py-2.5">Page</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {clauses.map((c, idx) => (
                    <tr key={`${c.clause_code}-${idx}`}>
                      <td className="px-4 py-2.5 font-mono font-semibold text-teal-800 whitespace-nowrap">
                        {c.clause_code}
                      </td>
                      <td className="px-4 py-2.5 max-w-lg">
                        <div className="font-semibold text-[#0B1F3A]">{c.title}</div>
                        <div className="text-[11px] text-slate-500 line-clamp-2">{c.text}</div>
                      </td>
                      <td className="px-4 py-2.5 whitespace-nowrap">
                        <select
                          value={c.rule_type}
                          onChange={(e) => updateClauseTag(idx, e.target.value as ClauseRuleType)}
                          className="rounded-lg border border-slate-200 px-2 py-1 text-xs bg-white"
                        >
                          {CLAUSE_TAGS.map((t) => (
                            <option key={t.value} value={t.value}>
                              {t.label}
                            </option>
                          ))}
                        </select>
                      </td>
                      <td className="px-4 py-2.5 text-slate-500">p.{c.page_number}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        )}

        {lowConfCount > 0 && (
          <div className="rounded-xl bg-amber-50 border border-amber-200 px-4 py-3 text-xs text-amber-900 flex items-center gap-2">
            <AlertTriangle className="h-4 w-4 text-amber-600 shrink-0" />
            <span>
              <strong>{lowConfCount} line item(s)</strong> had low OCR confidence (&lt; 80%) and are highlighted in amber below — please double-check them.
            </span>
          </div>
        )}

        {/* Bill Line Items Editor */}
        <section className="rounded-2xl bg-white border border-slate-200 shadow-sm overflow-hidden">
          <div className="px-6 py-4 border-b border-slate-200 flex items-center justify-between">
            <h2 className="text-base font-bold text-[#0B1F3A]">
              Extracted Bill Line Items ({items.length})
            </h2>
            <button
              type="button"
              onClick={addItem}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-300 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <Plus className="h-3.5 w-3.5" />
              Add Line Item
            </button>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 border-b border-slate-200 text-slate-600 uppercase tracking-wider">
                <tr>
                  <th className="px-4 py-3 font-semibold">Description</th>
                  <th className="px-4 py-3 font-semibold">Category</th>
                  <th className="px-4 py-3 font-semibold">Billed (₹)</th>
                  <th className="px-4 py-3 font-semibold">Room-Linked?</th>
                  <th className="px-4 py-3 font-semibold">Confidence</th>
                  <th className="px-4 py-3" />
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {items.map((item, idx) => (
                  <tr
                    key={item.id}
                    className={
                      item.ocr_confidence < 0.8
                        ? "bg-amber-50/70 hover:bg-amber-50"
                        : "hover:bg-slate-50/70"
                    }
                  >
                    <td className="px-4 py-3 min-w-[240px]">
                      <input
                        value={item.description}
                        onChange={(e) =>
                          updateItem(idx, { description: e.target.value })
                        }
                        className="w-full rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs focus:border-teal-600 outline-none"
                      />
                    </td>
                    <td className="px-4 py-3">
                      <select
                        value={item.category}
                        onChange={(e) =>
                          updateItem(idx, {
                            category: e.target.value as ItemCategory,
                          })
                        }
                        className="rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs bg-white focus:border-teal-600 outline-none"
                      >
                        {CATEGORIES.map((c) => (
                          <option key={c.value} value={c.value}>
                            {c.label}
                          </option>
                        ))}
                      </select>
                    </td>
                    <td className="px-4 py-3 w-32">
                      <input
                        type="number"
                        min={0}
                        step="0.01"
                        value={item.billed_amount}
                        onChange={(e) =>
                          updateItem(idx, { billed_amount: e.target.value })
                        }
                        className="w-full rounded-lg border border-slate-200 px-2.5 py-1.5 text-xs font-numeric focus:border-teal-600 outline-none"
                      />
                    </td>
                    <td className="px-4 py-3">
                      <input
                        type="checkbox"
                        checked={item.room_linked}
                        onChange={(e) =>
                          updateItem(idx, { room_linked: e.target.checked })
                        }
                        className="rounded border-slate-300 text-teal-600"
                      />
                    </td>
                    <td className="px-4 py-3">
                      <span
                        className={`inline-flex px-2 py-0.5 rounded-full text-[11px] font-semibold ${
                          item.ocr_confidence >= 0.9
                            ? "bg-emerald-50 text-emerald-700"
                            : "bg-amber-50 text-amber-800"
                        }`}
                      >
                        {Math.round(item.ocr_confidence * 100)}%
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button
                        type="button"
                        onClick={() => removeItem(idx)}
                        className="p-1.5 text-slate-400 hover:text-rose-600"
                        aria-label="Remove item"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        {/* Submit */}
        {submitError && (
          <div className="rounded-xl bg-rose-50 border border-rose-200 px-4 py-3 text-sm text-rose-800 flex items-start gap-2.5">
            <AlertTriangle className="h-4 w-4 shrink-0 mt-0.5" />
            <span>{submitError}</span>
          </div>
        )}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 rounded-2xl bg-[#0B1F3A] text-white p-6">
          <div className="flex items-start gap-3">
            <CheckCircle2 className="h-5 w-5 text-teal-400 shrink-0 mt-0.5" />
            <div className="text-sm">
              <div className="font-semibold">
                {needsClauseConfirm
                  ? "Confirm parsed policy clauses above to continue"
                  : totalMismatch
                    ? "Fix the printed-total mismatch above to continue"
                    : "Ready to match policy clauses & compute estimates"}
              </div>
              <div className="text-xs text-slate-300 mt-0.5">
                Calculations run deterministically in Python — never guessed by an AI.
              </div>
            </div>
          </div>
          <button
            type="button"
            onClick={handleConfirmAndRun}
            disabled={saving || !canSubmit}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-[#0D9488] px-6 py-3 text-sm font-semibold text-white hover:bg-teal-600 disabled:opacity-50 disabled:cursor-not-allowed shrink-0"
          >
            {saving ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                Calculating...
              </>
            ) : (
              <>
                Confirm &amp; See Coverage
                <ArrowRight className="h-4 w-4" />
              </>
            )}
          </button>
        </div>
      </div>
    </div>
  );
}
