import Link from "next/link";
import { ArrowRight, Briefcase, MessageSquareText, Scale, Sparkles } from "lucide-react";
import { PersonaPilotForm } from "@/components/PersonaPilotForm";

export default function AgentsPage() {
  return (
    <div className="bg-slate-50 py-12 lg:py-16">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-12">
        <div className="max-w-3xl space-y-5">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-teal-50 border border-teal-200 px-3 py-1 text-xs font-semibold text-teal-800">
            <Briefcase className="h-3.5 w-3.5" />
            For Insurance Agents, Advisors &amp; Brokers
          </span>
          <h1 className="text-4xl font-extrabold tracking-tight text-[#0B1F3A] leading-tight">
            Answer client claim questions in seconds — with exact clauses attached.
          </h1>
          <p className="text-slate-600 text-base sm:text-lg leading-relaxed">
            Stop manually flipping through 40-page PDF wordings while an anxious
            client waits on the phone. Anatyx maps every bill item to the exact
            clause, shows the deterministic math, and drafts a clean response
            you can review and share.
          </p>
          <div className="flex flex-wrap gap-3">
            <Link
              href="/check"
              className="inline-flex items-center gap-2 rounded-xl bg-[#0D9488] px-6 py-3 text-sm font-semibold text-white hover:bg-teal-700"
            >
              Try With Sample Policies
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        </div>

        <div className="grid md:grid-cols-3 gap-6">
          {[
            {
              icon: MessageSquareText,
              title: "Instant Client Explanations",
              desc: "Turn complex proportionate deduction math into crisp plain-English summaries you can send immediately.",
            },
            {
              icon: Scale,
              title: "Stronger Claim Escalations",
              desc: "Draft formal clarification or reconsideration letters citing clause numbers, pages, and exempt implant rules.",
            },
            {
              icon: Sparkles,
              title: "Renewal Advisory Edge",
              desc: "Show clients concretely why a room-rent cap or missing consumables rider costs them real money — driving better coverage decisions.",
            },
          ].map((c) => {
            const Icon = c.icon;
            return (
              <div
                key={c.title}
                className="rounded-2xl bg-white border border-slate-200 p-6 shadow-sm"
              >
                <div className="h-10 w-10 rounded-xl bg-[#0B1F3A] text-teal-400 flex items-center justify-center mb-4">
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

        <PersonaPilotForm
          persona="agent"
          title="Join the Advisor / Broker Early Access List"
          subtitle="We are validating whether advisors prefer per-case checks or a monthly client-support workspace."
          volumeLabel="Client claims handled / month"
        />
      </div>
    </div>
  );
}
