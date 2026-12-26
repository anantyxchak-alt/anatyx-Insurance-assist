import Link from "next/link";
import {
  ArrowRight,
  Building2,
  Briefcase,
  Calculator,
  CheckCircle2,
  EyeOff,
  FileSearch,
  Lock,
  ShieldAlert,
  Sparkles,
  UserCheck,
  Users,
} from "lucide-react";
import { DisclaimerBanner } from "@/components/DisclaimerBanner";
import { WorkedExampleCard } from "@/components/WorkedExampleCard";

const PERSONAS = [
  {
    href: "/patients",
    title: "Patients & Families",
    subtitle: "Plain-English answers before discharge",
    desc: "See what is likely covered, why deductions happen, and get a ready-to-review query or appeal letter citing exact policy clauses.",
    badge: "Live Demo Ready",
    icon: UserCheck,
    cta: "Explore for Patients",
  },
  {
    href: "/hospitals",
    title: "Hospital Billing Desks",
    subtitle: "Spot disputed items before TPA submission",
    desc: "Warn families early about room-rent proportionate cuts and non-payable consumables so discharge takes minutes instead of hours.",
    badge: "Pilot Open",
    icon: Building2,
    cta: "Explore for Hospitals",
  },
  {
    href: "/agents",
    title: "Insurance Agents & Advisors",
    subtitle: "Faster, clause-backed client answers",
    desc: "Verify sub-limits, co-pays, and exclusions in seconds during claim calls — and share clear itemised breakdowns clients trust.",
    badge: "Pilot Open",
    icon: Briefcase,
    cta: "Explore for Agents",
  },
  {
    href: "/employers",
    title: "Corporate HR & Benefits",
    subtitle: "Fewer group mediclaim surprise tickets",
    desc: "Help employees understand corporate policy caps and riders before hospitalisation, reducing escalations during stressful moments.",
    badge: "Early Access",
    icon: Users,
    cta: "Explore for Employers",
  },
];

const STEPS = [
  {
    num: "01",
    title: "Upload or Load Sample",
    desc: "Upload policy wording, schedule, and itemised bill — or try 5 realistic synthetic bills in 1 click with no login.",
  },
  {
    num: "02",
    title: "Mask PII & Confirm Extraction",
    desc: "Names, PAN, phone, and policy IDs are masked before Gemini reads structure. You verify every number before math runs.",
  },
  {
    num: "03",
    title: "Deterministic Verdicts & Letter",
    desc: "Hybrid clause search finds the source page; tested Python code computes rupees. Download a review-ready query or appeal letter.",
  },
];

const ROADMAP = [
  {
    phase: "Next",
    title: "Before Admission Check",
    desc: "Verify room category and caps before choosing a ward so surprise proportionate deductions never happen.",
  },
  {
    phase: "Next",
    title: "Claim Rejected Explainer",
    desc: "Translate insurer rejection letters into plain English with a checklist of documents that answer the objection.",
  },
  {
    phase: "Planned",
    title: "Escalation Prep",
    desc: "Prepare structured complaints for the Grievance Officer, Bima Bharosa, or Insurance Ombudsman (after verifying current rules & time limits).",
  },
];

export default function HomePage() {
  return (
    <div className="bg-slate-50">
      {/* Hero */}
      <section className="relative overflow-hidden bg-gradient-to-b from-white via-slate-50 to-slate-50 border-b border-slate-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 pt-12 pb-16 lg:pt-16 lg:pb-24">
          <div className="grid lg:grid-cols-12 gap-12 items-center">
            <div className="lg:col-span-7 space-y-6">
              <div className="inline-flex items-center gap-2 rounded-full bg-teal-50 border border-teal-200 px-3.5 py-1 text-xs font-semibold text-teal-800">
                <Sparkles className="h-3.5 w-3.5" />
                Startup Demo v1 · Zero Login Required
              </div>
              <h1 className="text-4xl sm:text-5xl lg:text-[54px] font-extrabold tracking-tight text-[#0B1F3A] leading-[1.08]">
                Understand your hospital bill{" "}
                <span className="text-[#0D9488]">before you pay the cut.</span>
              </h1>
              <p className="text-base sm:text-lg text-slate-600 leading-relaxed max-w-2xl">
                Upload a health insurance policy and itemised bill. Anatyx shows
                what is <strong>likely covered</strong>, what may be{" "}
                <strong>cut and why</strong>, cites the exact policy clause &amp;
                page, and drafts a query or appeal letter you control.
              </p>

              <div className="flex flex-wrap items-center gap-3 pt-2">
                <Link
                  href="/check"
                  className="inline-flex items-center gap-2 rounded-xl bg-[#0D9488] px-6 py-3.5 text-sm font-semibold text-white shadow-sm hover:bg-teal-700 transition-colors"
                >
                  Try Live Demo (5 Sample Bills)
                  <ArrowRight className="h-4 w-4" />
                </Link>
                <Link
                  href="/privacy"
                  className="inline-flex items-center gap-2 rounded-xl bg-white border border-slate-300 px-5 py-3.5 text-sm font-semibold text-[#0B1F3A] hover:bg-slate-50 transition-colors"
                >
                  <Lock className="h-4 w-4 text-teal-600" />
                  See How PII Is Masked
                </Link>
              </div>

              <div className="flex flex-wrap items-center gap-x-6 gap-y-2 pt-2 text-xs font-medium text-slate-600">
                <span className="flex items-center gap-1.5">
                  <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                  Deterministic Python math
                </span>
                <span className="flex items-center gap-1.5">
                  <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                  Source clause &amp; page cited
                </span>
                <span className="flex items-center gap-1.5">
                  <CheckCircle2 className="h-4 w-4 text-emerald-600" />
                  Says &ldquo;Needs checking&rdquo; — never guesses
                </span>
              </div>
            </div>

            <div className="lg:col-span-5">
              <WorkedExampleCard />
            </div>
          </div>

          <div className="mt-10">
            <DisclaimerBanner compact />
          </div>
        </div>
      </section>

      {/* Dedicated Persona Pages */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16 lg:py-20">
        <div className="max-w-2xl mb-10">
          <p className="text-xs font-semibold uppercase tracking-wider text-teal-700">
            Built For Every Role In A Claim
          </p>
          <h2 className="text-3xl font-bold text-[#0B1F3A] mt-2">
            One core engine. Dedicated experiences for each user.
          </h2>
          <p className="text-slate-600 mt-3 text-sm sm:text-base">
            Patients need clarity today — and hospitals, insurance advisors, and
            corporate HR teams hit the exact same clause confusion at scale.
            Explore the page built for your role.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-5">
          {PERSONAS.map((p) => {
            const Icon = p.icon;
            return (
              <Link
                key={p.href}
                href={p.href}
                className="group rounded-2xl bg-white border border-slate-200 p-6 shadow-sm hover:shadow-md hover:border-teal-300 transition-all flex flex-col"
              >
                <div className="flex items-center justify-between gap-2 mb-4">
                  <div className="h-10 w-10 rounded-xl bg-[#0B1F3A] text-teal-400 flex items-center justify-center group-hover:bg-[#0D9488] group-hover:text-white transition-colors">
                    <Icon className="h-5 w-5" />
                  </div>
                  <span className="text-[11px] font-semibold px-2.5 py-0.5 rounded-full bg-slate-100 text-slate-600">
                    {p.badge}
                  </span>
                </div>
                <h3 className="text-base font-bold text-[#0B1F3A]">{p.title}</h3>
                <p className="text-xs font-medium text-teal-700 mt-0.5">
                  {p.subtitle}
                </p>
                <p className="text-sm text-slate-600 mt-3 leading-relaxed flex-1">
                  {p.desc}
                </p>
                <div className="mt-5 inline-flex items-center gap-1.5 text-xs font-semibold text-[#0B1F3A] group-hover:text-teal-700">
                  {p.cta}
                  <ArrowRight className="h-3.5 w-3.5 group-hover:translate-x-0.5 transition-transform" />
                </div>
              </Link>
            );
          })}
        </div>
      </section>

      {/* Why Anatyx Is Trustworthy */}
      <section className="bg-white border-y border-slate-200 py-16 lg:py-20">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="text-center max-w-2xl mx-auto mb-12">
            <h2 className="text-3xl font-bold text-[#0B1F3A]">
              Why we never let AI do the math
            </h2>
            <p className="text-slate-600 mt-3 text-sm sm:text-base">
              Generic chatbots hallucinate rupee totals and skip policy pages.
              Anatyx separates reading from arithmetic by design.
            </p>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-4 gap-6">
            {[
              {
                icon: EyeOff,
                title: "PII Masked First",
                desc: "Indian PAN, Aadhaar, phones, policy IDs, and names are redacted locally before any text reaches Gemini.",
              },
              {
                icon: FileSearch,
                title: "Hybrid Clause Search",
                desc: "Postgres pgvector + full-text keyword search retrieves the exact clause ID and page for every item.",
              },
              {
                icon: Calculator,
                title: "Exact Decimal Rules",
                desc: "Room caps, proportionate deductions, deductibles, and co-pay run in unit-tested Python code.",
              },
              {
                icon: ShieldAlert,
                title: "Never Guesses",
                desc: "Missing riders, blurry scans, or ambiguous clauses are flagged clearly as Needs Checking.",
              },
            ].map((item) => {
              const Icon = item.icon;
              return (
                <div
                  key={item.title}
                  className="rounded-2xl bg-slate-50 border border-slate-200 p-5"
                >
                  <div className="h-9 w-9 rounded-lg bg-teal-100 text-teal-800 flex items-center justify-center mb-3">
                    <Icon className="h-5 w-5" />
                  </div>
                  <h3 className="font-bold text-[#0B1F3A] text-sm">
                    {item.title}
                  </h3>
                  <p className="text-xs text-slate-600 mt-2 leading-relaxed">
                    {item.desc}
                  </p>
                </div>
              );
            })}
          </div>
        </div>
      </section>

      {/* How It Works */}
      <section className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-16 lg:py-20">
        <div className="max-w-xl mb-10">
          <h2 className="text-3xl font-bold text-[#0B1F3A]">
            Three clear steps from bill to next action
          </h2>
        </div>
        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          {STEPS.map((s) => (
            <div
              key={s.num}
              className="rounded-2xl bg-white border border-slate-200 p-6 shadow-sm"
            >
              <span className="font-mono text-2xl font-bold text-teal-600">
                {s.num}
              </span>
              <h3 className="text-lg font-bold text-[#0B1F3A] mt-3">
                {s.title}
              </h3>
              <p className="text-sm text-slate-600 mt-2 leading-relaxed">
                {s.desc}
              </p>
            </div>
          ))}
        </div>
      </section>

      {/* Roadmap */}
      <section className="bg-[#0B1F3A] text-white py-16">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8">
          <div className="flex flex-col md:flex-row md:items-end justify-between gap-4 mb-10">
            <div>
              <span className="text-xs font-semibold uppercase tracking-wider text-teal-400">
                Roadmap After Demo v1
              </span>
              <h2 className="text-2xl sm:text-3xl font-bold mt-2">
                Where Anatyx goes next
              </h2>
            </div>
            <Link
              href="/check"
              className="inline-flex items-center gap-2 rounded-xl bg-[#0D9488] px-5 py-2.5 text-sm font-semibold text-white hover:bg-teal-600 transition-colors self-start"
            >
              Open Interactive Demo
              <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
            {ROADMAP.map((r) => (
              <div
                key={r.title}
                className="rounded-2xl bg-white/5 border border-white/10 p-6"
              >
                <span className="text-[11px] font-semibold uppercase px-2 py-0.5 rounded bg-teal-500/20 text-teal-300">
                  {r.phase}
                </span>
                <h3 className="text-base font-bold mt-3">{r.title}</h3>
                <p className="text-sm text-slate-300 mt-2 leading-relaxed">
                  {r.desc}
                </p>
              </div>
            ))}
          </div>
        </div>
      </section>
    </div>
  );
}
