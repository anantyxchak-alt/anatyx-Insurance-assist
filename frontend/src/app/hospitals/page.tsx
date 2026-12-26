import Link from "next/link";
import {
  AlertCircle,
  ArrowRight,
  Clock,
  FileCheck2,
  ShieldCheck,
} from "lucide-react";
import { PersonaPilotForm } from "@/components/PersonaPilotForm";

export default function HospitalsPage() {
  return (
    <div className="bg-slate-50 py-12 lg:py-16">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-12">
        <div className="rounded-3xl bg-[#0B1F3A] text-white p-8 sm:p-12 grid lg:grid-cols-12 gap-8 items-center">
          <div className="lg:col-span-8 space-y-5">
            <span className="inline-flex items-center rounded-full bg-teal-500/20 text-teal-300 px-3 py-1 text-xs font-semibold">
              For Hospital Billing &amp; TPA Desks
            </span>
            <h1 className="text-3xl sm:text-5xl font-extrabold tracking-tight leading-tight">
              Catch disputed deductions before discharge — not after TPA queries.
            </h1>
            <p className="text-slate-300 text-base sm:text-lg max-w-2xl leading-relaxed">
              Give billing counsellors instant early warning on room-rent
              proportionate cuts, unattached riders, and non-payable consumables
              so families understand out-of-pocket costs upfront and discharge
              lines move faster.
            </p>
            <div className="flex flex-wrap gap-3 pt-1">
              <Link
                href="/check"
                className="inline-flex items-center gap-2 rounded-xl bg-[#0D9488] px-5 py-3 text-sm font-semibold text-white hover:bg-teal-600"
              >
                Test the Demo Flow
                <ArrowRight className="h-4 w-4" />
              </Link>
              <a
                href="#hospital-pilot"
                className="inline-flex items-center gap-2 rounded-xl bg-white/10 border border-white/20 px-5 py-3 text-sm font-semibold text-white hover:bg-white/15"
              >
                Join Hospital Pilot
              </a>
            </div>
          </div>
          <div className="lg:col-span-4 rounded-2xl bg-white/5 border border-white/10 p-6 space-y-4 text-sm">
            <div className="text-xs uppercase tracking-wider text-teal-300 font-semibold">
              Early-Warning Checks
            </div>
            {[
              "Room category vs. eligible policy cap",
              "Proportionate deduction flag on surgeon & OT fees",
              "Fixed-MRP implant exemption check (stents/lenses)",
              "Non-payable consumables & waiver rider detection",
              "Missing schedule / annexure alert before filing",
            ].map((line) => (
              <div key={line} className="flex items-start gap-2.5 text-slate-200">
                <FileCheck2 className="h-4 w-4 text-teal-400 shrink-0 mt-0.5" />
                <span>{line}</span>
              </div>
            ))}
          </div>
        </div>

        <div className="grid md:grid-cols-3 gap-6">
          {[
            {
              icon: AlertCircle,
              title: "Fewer Billing Disputes",
              desc: "Show families a transparent, clause-cited estimate before final bill printing so surprises don't turn into desk conflicts.",
            },
            {
              icon: Clock,
              title: "Faster Discharge Turnaround",
              desc: "Flag missing documents (fixed-MRP implant invoices, rider annexures) before TPA submission to reduce back-and-forth queries.",
            },
            {
              icon: ShieldCheck,
              title: "Audit-Ready Privacy Architecture",
              desc: "Mandatory PII redaction before AI extraction, encrypted storage, role-based access roadmap, and India-region hosting readiness.",
            },
          ].map((c) => {
            const Icon = c.icon;
            return (
              <div
                key={c.title}
                className="rounded-2xl bg-white border border-slate-200 p-6 shadow-sm"
              >
                <div className="h-10 w-10 rounded-xl bg-teal-50 text-teal-700 flex items-center justify-center mb-4">
                  <Icon className="h-5 w-5" />
                </div>
                <h3 className="text-base font-bold text-[#0B1F3A]">
                  {c.title}
                </h3>
                <p className="text-sm text-slate-600 mt-2 leading-relaxed">
                  {c.desc}
                </p>
              </div>
            );
          })}
        </div>

        <div id="hospital-pilot">
          <PersonaPilotForm
            persona="hospital"
            title="Book a Hospital Billing Desk Pilot"
            subtitle="Help shape our B2B pre-submission review tool. Zero real patient data needed for initial sandbox evaluation."
            volumeLabel="Cashless claims / month"
          />
        </div>
      </div>
    </div>
  );
}
