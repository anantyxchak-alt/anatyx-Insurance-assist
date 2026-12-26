import Link from "next/link";
import {
  ArrowRight,
  BookOpen,
  FilePenLine,
  ShieldCheck,
  Trash2,
} from "lucide-react";
import { DisclaimerBanner } from "@/components/DisclaimerBanner";
import { WorkedExampleCard } from "@/components/WorkedExampleCard";
import { PersonaPilotForm } from "@/components/PersonaPilotForm";

export default function PatientsPage() {
  return (
    <div className="bg-slate-50 py-12 lg:py-16">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-14">
        <div className="grid lg:grid-cols-12 gap-10 items-center">
          <div className="lg:col-span-7 space-y-5">
            <span className="inline-flex items-center rounded-full bg-teal-50 border border-teal-200 px-3 py-1 text-xs font-semibold text-teal-800">
              For Patients &amp; Families
            </span>
            <h1 className="text-4xl font-extrabold tracking-tight text-[#0B1F3A] leading-tight">
              Plain-English answers on what your insurance will actually cover.
            </h1>
            <p className="text-slate-600 text-base sm:text-lg leading-relaxed">
              Most families discover room-rent caps, proportionate cuts, and
              consumable exclusions only at the discharge counter. Anatyx shows
              you the clause, the math, and the exact question to ask next.
            </p>
            <div className="flex flex-wrap gap-3">
              <Link
                href="/check"
                className="inline-flex items-center gap-2 rounded-xl bg-[#0D9488] px-6 py-3 text-sm font-semibold text-white hover:bg-teal-700"
              >
                Check a Sample Bill Free
                <ArrowRight className="h-4 w-4" />
              </Link>
              <Link
                href="/privacy"
                className="inline-flex items-center gap-2 rounded-xl bg-white border border-slate-300 px-5 py-3 text-sm font-semibold text-[#0B1F3A] hover:bg-slate-50"
              >
                How We Protect Your Data
              </Link>
            </div>
          </div>
          <div className="lg:col-span-5">
            <WorkedExampleCard />
          </div>
        </div>

        <DisclaimerBanner compact />

        <div className="grid md:grid-cols-4 gap-5">
          {[
            {
              icon: BookOpen,
              title: "No Jargon",
              desc: "Turns 30-page policy clauses into one-line explanations anyone in the family can read.",
            },
            {
              icon: ShieldCheck,
              title: "Honest Uncertainty",
              desc: "If a rider is missing or a clause is unclear, we mark it Needs Checking instead of guessing.",
            },
            {
              icon: FilePenLine,
              title: "Ready Draft Letters",
              desc: "Generates a polite, clause-cited query or appeal letter you review and edit before sending.",
            },
            {
              icon: Trash2,
              title: "Delete Anytime",
              desc: "One-click purge deletes your documents, extracted items, verdicts, and draft letters.",
            },
          ].map((f) => {
            const Icon = f.icon;
            return (
              <div
                key={f.title}
                className="rounded-2xl bg-white border border-slate-200 p-5 shadow-sm"
              >
                <div className="h-9 w-9 rounded-lg bg-teal-50 text-teal-700 flex items-center justify-center mb-3">
                  <Icon className="h-5 w-5" />
                </div>
                <h3 className="font-bold text-[#0B1F3A] text-sm">{f.title}</h3>
                <p className="text-xs text-slate-600 mt-1.5 leading-relaxed">
                  {f.desc}
                </p>
              </div>
            );
          })}
        </div>

        <PersonaPilotForm
          persona="patient"
          title="Help us validate Anatyx for families"
          subtitle="Would you use or pay for a bill check before discharge? Leave a note for early access interviews."
          volumeLabel="How often does your family claim?"
        />
      </div>
    </div>
  );
}
