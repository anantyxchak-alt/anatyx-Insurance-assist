"use client";

import { useEffect, useState } from "react";
import { AlertCircle, BedDouble, CheckCircle2, Globe2, Loader2, ShieldAlert } from "lucide-react";
import { DisclaimerBanner } from "@/components/DisclaimerBanner";
import { fetchLanguages, runPreAdmissionEstimate } from "@/lib/api";
import { formatINR } from "@/lib/format";
import type { LanguageOption, PreAdmissionResponse } from "@/lib/types";

const DEFAULT_ROOMS = [
  { label: "Twin-Sharing Ward", daily_rate: "4500" },
  { label: "Standard Single Room", daily_rate: "5000" },
  { label: "Deluxe Private Room", daily_rate: "8000" },
  { label: "Executive Suite", daily_rate: "12000" },
];

export default function PreAdmissionEstimatePage() {
  const [languages, setLanguages] = useState<LanguageOption[]>([
    { code: "en", name: "English", native_name: "English" },
    { code: "ta", name: "Tamil", native_name: "தமிழ்" },
    { code: "hi", name: "Hindi", native_name: "हिन्दी" },
  ]);
  const [lang, setLang] = useState("en");
  const [roomCap, setRoomCap] = useState("5000");
  const [sumInsured, setSumInsured] = useState("500000");
  const [deductible, setDeductible] = useState("0");
  const [copayPct, setCopayPct] = useState("0");
  const [consumablesRider, setConsumablesRider] = useState(false);
  const [proportionate, setProportionate] = useState(true);

  const [stayDays, setStayDays] = useState(3);
  const [surgeonFee, setSurgeonFee] = useState("40000");
  const [anaesthetistFee, setAnaesthetistFee] = useState("10000");
  const [otCharges, setOtCharges] = useState("15000");
  const [medsCost, setMedsCost] = useState("12000");
  const [implantCost, setImplantCost] = useState("0");
  const [consumablesCost, setConsumablesCost] = useState("6000");
  const [diagnosis, setDiagnosis] = useState("");

  const [result, setResult] = useState<PreAdmissionResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    fetchLanguages()
      .then(setLanguages)
      .catch(() => {});
  }, []);

  async function calculate(selectedLang = lang) {
    setError(null);
    setLoading(true);
    try {
      const res = await runPreAdmissionEstimate({
        policy_limits: {
          policy_name: "Your Policy Limits",
          insurer_name: "Insurer",
          policy_number: "ESTIMATE",
          sum_insured: sumInsured || "500000",
          room_rent_daily_cap: roomCap || null,
          icu_daily_cap: "10000",
          proportionate_deduction_applies: proportionate,
          deductible_amount: deductible || "0",
          copay_pct: copayPct || "0",
          excluded_categories: ["consumables"],
          consumables_rider_active: consumablesRider,
          missing_fields: [],
        },
        diagnosis: diagnosis || null,
        stay_days: stayDays,
        surgeon_fee: surgeonFee || "0",
        anaesthetist_fee: anaesthetistFee || "0",
        ot_charges: otCharges || "0",
        medicines_diagnostics: medsCost || "0",
        implant_cost: implantCost || "0",
        consumables_cost: consumablesCost || "0",
        language: selectedLang,
        room_options: DEFAULT_ROOMS,
      });
      setResult(res);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to calculate estimate.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="bg-slate-50 py-10 lg:py-14">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-8">
        <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
          <div className="max-w-2xl">
            <span className="inline-flex items-center gap-1.5 rounded-full bg-teal-50 border border-teal-200 px-3 py-1 text-xs font-semibold text-teal-800">
              <BedDouble className="h-3.5 w-3.5" />
              Pre-Admission Room Comparison
            </span>
            <h1 className="text-3xl sm:text-4xl font-extrabold text-[#0B1F3A] mt-3">
              Compare room choices before admission
            </h1>
            <p className="text-slate-600 text-sm sm:text-base mt-2">
              See how choosing a room above your daily cap affects proportionate
              deductions and your likely out-of-pocket cost — calculated by our
              deterministic Python rules engine.
            </p>
          </div>

          <div className="flex items-center gap-2">
            <Globe2 className="h-4 w-4 text-slate-500" />
            <select
              value={lang}
              onChange={(e) => {
                const next = e.target.value;
                setLang(next);
                if (result) calculate(next);
              }}
              className="rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs font-semibold text-slate-700 outline-none focus:border-teal-600"
              aria-label="Language"
            >
              {languages.map((l) => (
                <option key={l.code} value={l.code}>
                  {l.native_name} ({l.name})
                </option>
              ))}
            </select>
          </div>
        </div>

        <DisclaimerBanner compact />

        {error && (
          <div className="rounded-xl bg-rose-50 border border-rose-200 px-4 py-3 text-sm text-rose-800 flex items-start gap-2">
            <AlertCircle className="h-4 w-4 shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}

        <div className="grid lg:grid-cols-12 gap-6">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              calculate();
            }}
            className="lg:col-span-5 rounded-2xl bg-white border border-slate-200 shadow-sm p-6 space-y-5"
          >
            <h2 className="text-base font-bold text-[#0B1F3A]">
              Policy &amp; Planned Stay Details
            </h2>

            <div className="grid grid-cols-2 gap-3 text-xs">
              <div>
                <label className="block font-semibold text-slate-600 mb-1">
                  Room Daily Cap (₹)
                </label>
                <input
                  type="number"
                  min={1}
                  value={roomCap}
                  onChange={(e) => setRoomCap(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 font-numeric"
                />
              </div>
              <div>
                <label className="block font-semibold text-slate-600 mb-1">
                  Sum Insured (₹)
                </label>
                <input
                  type="number"
                  min={1}
                  value={sumInsured}
                  onChange={(e) => setSumInsured(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 font-numeric"
                />
              </div>
              <div>
                <label className="block font-semibold text-slate-600 mb-1">
                  Deductible (₹)
                </label>
                <input
                  type="number"
                  min={0}
                  value={deductible}
                  onChange={(e) => setDeductible(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 font-numeric"
                />
              </div>
              <div>
                <label className="block font-semibold text-slate-600 mb-1">
                  Co-Pay (%)
                </label>
                <input
                  type="number"
                  min={0}
                  max={100}
                  value={copayPct}
                  onChange={(e) => setCopayPct(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 font-numeric"
                />
              </div>
              <div>
                <label className="block font-semibold text-slate-600 mb-1">
                  Expected Stay (days)
                </label>
                <input
                  type="number"
                  min={1}
                  max={90}
                  value={stayDays}
                  onChange={(e) => setStayDays(Number(e.target.value) || 1)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 font-numeric"
                />
              </div>
              <div>
                <label className="block font-semibold text-slate-600 mb-1">
                  Surgeon Fee (₹)
                </label>
                <input
                  type="number"
                  min={0}
                  value={surgeonFee}
                  onChange={(e) => setSurgeonFee(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 font-numeric"
                />
              </div>
              <div>
                <label className="block font-semibold text-slate-600 mb-1">
                  Anaesthetist Fee (₹)
                </label>
                <input
                  type="number"
                  min={0}
                  value={anaesthetistFee}
                  onChange={(e) => setAnaesthetistFee(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 font-numeric"
                />
              </div>
              <div>
                <label className="block font-semibold text-slate-600 mb-1">
                  OT Charges (₹)
                </label>
                <input
                  type="number"
                  min={0}
                  value={otCharges}
                  onChange={(e) => setOtCharges(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 font-numeric"
                />
              </div>
              <div>
                <label className="block font-semibold text-slate-600 mb-1">
                  Medicines &amp; Labs (₹)
                </label>
                <input
                  type="number"
                  min={0}
                  value={medsCost}
                  onChange={(e) => setMedsCost(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 font-numeric"
                />
              </div>
              <div>
                <label className="block font-semibold text-slate-600 mb-1">
                  Fixed-MRP Implant (₹)
                </label>
                <input
                  type="number"
                  min={0}
                  value={implantCost}
                  onChange={(e) => setImplantCost(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 font-numeric"
                />
              </div>
              <div>
                <label className="block font-semibold text-slate-600 mb-1">
                  Consumables (₹)
                </label>
                <input
                  type="number"
                  min={0}
                  value={consumablesCost}
                  onChange={(e) => setConsumablesCost(e.target.value)}
                  className="w-full rounded-lg border border-slate-300 px-3 py-2 font-numeric"
                />
              </div>
              <div>
                <label className="block font-semibold text-slate-600 mb-1">
                  Diagnosis (optional)
                </label>
                <input
                  value={diagnosis}
                  onChange={(e) => setDiagnosis(e.target.value)}
                  placeholder="e.g. Cataract"
                  className="w-full rounded-lg border border-slate-300 px-3 py-2"
                />
              </div>
            </div>

            <div className="space-y-2 text-xs text-slate-700">
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={proportionate}
                  onChange={(e) => setProportionate(e.target.checked)}
                />
                Proportionate deduction applies if room exceeds cap
              </label>
              <label className="flex items-center gap-2 cursor-pointer">
                <input
                  type="checkbox"
                  checked={consumablesRider}
                  onChange={(e) => setConsumablesRider(e.target.checked)}
                />
                Consumables waiver rider active
              </label>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full inline-flex items-center justify-center gap-2 rounded-xl bg-[#0D9488] px-5 py-3 text-sm font-semibold text-white hover:bg-teal-700 disabled:opacity-60"
            >
              {loading && <Loader2 className="h-4 w-4 animate-spin" />}
              Compare Room Categories
            </button>
          </form>

          <div className="lg:col-span-7 space-y-4">
            {!result ? (
              <div className="rounded-2xl bg-white border border-dashed border-slate-300 p-12 text-center text-sm text-slate-500">
                Enter your policy room cap and planned procedure costs to compare
                your out-of-pocket cost across room categories.
              </div>
            ) : (
              <>
                <div className="rounded-2xl bg-emerald-50 border border-emerald-200 p-4 flex items-center justify-between gap-3 text-sm">
                  <div className="flex items-center gap-2.5 text-emerald-900">
                    <CheckCircle2 className="h-5 w-5 text-emerald-600 shrink-0" />
                    <span>
                      Lowest estimated out-of-pocket:{" "}
                      <strong>{result.recommended_room}</strong> (
                      {formatINR(result.lowest_out_of_pocket)})
                    </span>
                  </div>
                </div>

                <div className="grid sm:grid-cols-2 gap-4">
                  {result.comparisons.map((c) => {
                    const isBest = c.room_label === result.recommended_room;
                    return (
                      <div
                        key={c.room_label}
                        className={`rounded-2xl bg-white border p-5 shadow-sm space-y-3 ${
                          isBest ? "border-emerald-400 ring-1 ring-emerald-200" : "border-slate-200"
                        }`}
                      >
                        <div className="flex items-start justify-between gap-2">
                          <div>
                            <h3 className="font-bold text-[#0B1F3A] text-sm">
                              {c.room_label}
                            </h3>
                            <p className="text-xs text-slate-500 font-numeric">
                              {formatINR(c.daily_rate)}/day × {c.stay_days} days
                            </p>
                          </div>
                          {isBest && (
                            <span className="text-[10px] font-bold uppercase px-2 py-0.5 rounded-full bg-emerald-100 text-emerald-800">
                              Lowest Cost
                            </span>
                          )}
                        </div>

                        <div className="grid grid-cols-3 gap-2 pt-2 border-t border-slate-100 text-xs font-numeric">
                          <div>
                            <div className="text-slate-400">Est. Bill</div>
                            <div className="font-bold text-slate-900">
                              {formatINR(c.total_billed)}
                            </div>
                          </div>
                          <div>
                            <div className="text-emerald-600">Covered</div>
                            <div className="font-bold text-emerald-700">
                              {formatINR(c.likely_covered)}
                            </div>
                          </div>
                          <div>
                            <div className="text-rose-600">You Pay</div>
                            <div className="font-bold text-rose-700">
                              {formatINR(c.out_of_pocket)}
                            </div>
                          </div>
                        </div>

                        {c.proportionate_cut_triggered && (
                          <div className="rounded-lg bg-rose-50 border border-rose-200 px-3 py-2 text-[11px] text-rose-800 flex items-start gap-1.5">
                            <ShieldAlert className="h-3.5 w-3.5 shrink-0 mt-0.5" />
                            <span>
                              Proportionate deduction triggered because room
                              tariff exceeds {formatINR(c.room_daily_cap)}/day cap.
                            </span>
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              </>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
