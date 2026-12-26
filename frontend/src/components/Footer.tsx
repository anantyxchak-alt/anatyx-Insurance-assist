import Link from "next/link";
import { ShieldCheck } from "lucide-react";

export function Footer() {
  return (
    <footer className="bg-[#0B1F3A] text-slate-300 border-t border-slate-800">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-12">
        <div className="grid grid-cols-1 md:grid-cols-4 gap-8">
          <div className="md:col-span-2 space-y-4">
            <div className="flex items-center gap-2.5">
              <div className="h-8 w-8 rounded-lg bg-teal-500/20 text-teal-400 flex items-center justify-center">
                <ShieldCheck className="h-5 w-5" />
              </div>
              <span className="font-bold text-lg text-white">Anatyx</span>
            </div>
            <p className="text-sm text-slate-400 max-w-md leading-relaxed">
              Health insurance bill coverage assistant built with deterministic
              Python math, clause-cited answers, and mandatory PII masking.
            </p>
            <p className="text-xs text-slate-400 bg-slate-900/60 border border-slate-800 rounded-xl p-3 max-w-lg">
              <strong className="text-amber-300">Demo Notice:</strong> This
              prototype uses synthetic sample data only. Results are estimates —
              not an insurer claim decision, legal advice, or medical advice.
            </p>
          </div>

          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-3">
              Solutions
            </h3>
            <ul className="space-y-2.5 text-sm">
              <li>
                <Link href="/patients" className="hover:text-white transition-colors">
                  Patients &amp; Families
                </Link>
              </li>
              <li>
                <Link href="/hospitals" className="hover:text-white transition-colors">
                  Hospital Billing Desks
                </Link>
              </li>
              <li>
                <Link href="/agents" className="hover:text-white transition-colors">
                  Insurance Agents
                </Link>
              </li>
              <li>
                <Link href="/employers" className="hover:text-white transition-colors">
                  Corporate HR &amp; Benefits
                </Link>
              </li>
            </ul>
          </div>

          <div>
            <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400 mb-3">
              Product &amp; Trust
            </h3>
            <ul className="space-y-2.5 text-sm">
              <li>
                <Link href="/check" className="hover:text-white transition-colors">
                  Interactive Bill Checker
                </Link>
              </li>
              <li>
                <Link href="/privacy" className="hover:text-white transition-colors">
                  Privacy &amp; Live PII Masker
                </Link>
              </li>
            </ul>
          </div>
        </div>

        <div className="mt-10 pt-6 border-t border-slate-800 flex flex-col sm:flex-row justify-between items-center gap-3 text-xs text-slate-500">
          <span>© 2026 Anatyx (Draft Startup Prototype)</span>
          <span>Deterministic math · Zero PII sent to AI</span>
        </div>
      </div>
    </footer>
  );
}
