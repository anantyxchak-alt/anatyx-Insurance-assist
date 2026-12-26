import Link from "next/link";
import { ArrowRight, FileText } from "lucide-react";

const ROWS = [
  {
    item: "Room rent (3 × ₹8,000)",
    billed: "₹24,000",
    covered: "₹15,000",
    cut: "₹9,000",
    clause: "CL-3.1 · Daily cap",
  },
  {
    item: "Surgeon fee",
    billed: "₹40,000",
    covered: "₹25,000",
    cut: "₹15,000",
    clause: "CL-3.2 · 5/8 ratio",
  },
  {
    item: "Consumables",
    billed: "₹6,000",
    covered: "₹0",
    cut: "₹6,000",
    clause: "CL-5.1 · Exclusion",
  },
];

export function WorkedExampleCard() {
  return (
    <div className="rounded-3xl bg-white border border-slate-200 shadow-xl shadow-slate-900/5 overflow-hidden">
      <div className="bg-[#0B1F3A] px-5 py-4 flex items-center justify-between">
        <div className="flex items-center gap-2.5 text-white">
          <FileText className="h-4 w-4 text-teal-400" />
          <span className="text-sm font-semibold">Live Example Breakdown</span>
        </div>
        <span className="text-[11px] font-medium px-2 py-0.5 rounded-full bg-teal-500/20 text-teal-300">
          Synthetic Sample
        </span>
      </div>

      <div className="p-5">
        {/* Stacked Bar */}
        <div className="flex items-center justify-between text-xs font-medium text-slate-600 mb-2">
          <span>Billed: ₹70,000</span>
          <span>57% Likely Covered · 43% Likely Cut</span>
        </div>
        <div className="h-3 w-full rounded-full overflow-hidden flex bg-slate-100 mb-5">
          <div className="bg-emerald-500 h-full" style={{ width: "57.1%" }} />
          <div className="bg-rose-500 h-full" style={{ width: "42.9%" }} />
        </div>

        {/* Summary pills */}
        <div className="grid grid-cols-3 gap-2.5 mb-5">
          <div className="rounded-xl bg-slate-50 border border-slate-200 p-3">
            <div className="text-[11px] text-slate-500">Total Billed</div>
            <div className="text-lg font-bold text-[#0B1F3A] font-numeric">
              ₹70,000
            </div>
          </div>
          <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-3">
            <div className="text-[11px] text-emerald-700">Likely Covered</div>
            <div className="text-lg font-bold text-emerald-700 font-numeric">
              ₹40,000
            </div>
          </div>
          <div className="rounded-xl bg-rose-50 border border-rose-200 p-3">
            <div className="text-[11px] text-rose-700">Likely Cut</div>
            <div className="text-lg font-bold text-rose-700 font-numeric">
              ₹30,000
            </div>
          </div>
        </div>

        {/* Table */}
        <div className="divide-y divide-slate-100 border border-slate-200 rounded-xl overflow-hidden">
          {ROWS.map((row) => (
            <div
              key={row.item}
              className="px-3.5 py-2.5 bg-white flex items-center justify-between gap-2 text-xs"
            >
              <div>
                <div className="font-semibold text-slate-900">{row.item}</div>
                <div className="font-mono text-[10px] text-teal-700 mt-0.5">
                  {row.clause}
                </div>
              </div>
              <div className="text-right font-numeric shrink-0">
                <div className="font-bold text-emerald-700">{row.covered}</div>
                <div className="text-[11px] text-rose-600">−{row.cut}</div>
              </div>
            </div>
          ))}
        </div>

        <Link
          href="/check"
          className="mt-4 w-full inline-flex items-center justify-center gap-2 rounded-xl bg-slate-900 px-4 py-2.5 text-xs font-semibold text-white hover:bg-[#0D9488] transition-colors"
        >
          Inspect Full Clause Math &amp; Draft Letter
          <ArrowRight className="h-3.5 w-3.5" />
        </Link>
      </div>
    </div>
  );
}
