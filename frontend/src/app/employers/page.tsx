import Link from "next/link";
import { ArrowRight, BarChart3, HeartHandshake, Users } from "lucide-react";
import { PersonaPilotForm } from "@/components/PersonaPilotForm";

export default function EmployersPage() {
  return (
    <div className="bg-slate-50 py-12 lg:py-16">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 space-y-12">
        <div className="max-w-3xl space-y-5">
          <span className="inline-flex items-center gap-1.5 rounded-full bg-teal-50 border border-teal-200 px-3 py-1 text-xs font-semibold text-teal-800">
            <Users className="h-3.5 w-3.5" />
            For Corporate HR &amp; Group Health Benefits Teams
          </span>
          <h1 className="text-4xl font-extrabold tracking-tight text-[#0B1F3A] leading-tight">
            Help employees navigate group mediclaim limits without flooding HR.
          </h1>
          <p className="text-slate-600 text-base sm:text-lg leading-relaxed">
            Employees rarely read their company&apos;s Group Health Insurance
            policy until a family emergency hits. Give them a self-serve tool
            that explains co-pays, room caps, and exclusions — with privacy
            built in and zero personal health details shared with employers.
          </p>
          <div className="flex flex-wrap gap-3">
            <Link
              href="/check"
              className="inline-flex items-center gap-2 rounded-xl bg-[#0D9488] px-6 py-3 text-sm font-semibold text-white hover:bg-teal-700"
            >
              See Employee Demo Flow
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        </div>

        <div className="grid md:grid-cols-3 gap-6">
          {[
            {
              icon: HeartHandshake,
              title: "Support Employees When It Matters",
              desc: "Plain-language estimates and draft clarification letters save families hours during stressful hospital stays.",
            },
            {
              icon: BarChart3,
              title: "Reduce HR Benefits Tickets",
              desc: "Deflect repetitive sub-limit, parent co-pay, and consumable deduction questions with clause-cited self-service.",
            },
            {
              icon: Users,
              title: "Privacy-First Separation",
              desc: "Personal identifiers are masked before AI extraction, and HR never views individual employee bills or diagnoses.",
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

        <PersonaPilotForm
          persona="employer"
          title="Explore Anatyx for Your Group Health Plan"
          subtitle="Interested in piloting a privacy-first benefits assistant for your team? Share your approximate headcount below."
          volumeLabel="Company employee count"
        />
      </div>
    </div>
  );
}
