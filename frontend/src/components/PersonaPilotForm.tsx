"use client";

import { useState } from "react";
import { CheckCircle2, Send } from "lucide-react";
import { submitPilotInquiry } from "@/lib/api";
import type { PersonaType } from "@/lib/types";

export function PersonaPilotForm({
  persona,
  title,
  subtitle,
  volumeLabel = "Estimated monthly bills / claims",
}: {
  persona: PersonaType;
  title: string;
  subtitle: string;
  volumeLabel?: string;
}) {
  const [name, setName] = useState("");
  const [organization, setOrganization] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [volume, setVolume] = useState("50–250 / month");
  const [notes, setNotes] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [doneMsg, setDoneMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    setErrorMsg(null);
    try {
      const res = await submitPilotInquiry({
        persona,
        name,
        organization,
        email,
        phone,
        monthly_volume: volume,
        notes,
      });
      setDoneMsg(res.message);
      setName("");
      setOrganization("");
      setEmail("");
      setPhone("");
      setNotes("");
    } catch (err) {
      setErrorMsg(
        err instanceof Error
          ? err.message
          : "Could not submit inquiry. Please try again."
      );
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="rounded-2xl bg-white border border-slate-200 shadow-sm p-6 sm:p-8">
      <h3 className="text-xl font-bold text-[#0B1F3A]">{title}</h3>
      <p className="text-sm text-slate-600 mt-1 mb-6">{subtitle}</p>

      {doneMsg ? (
        <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-5 flex items-start gap-3">
          <CheckCircle2 className="h-5 w-5 text-emerald-600 shrink-0 mt-0.5" />
          <div>
            <div className="font-semibold text-emerald-900 text-sm">
              Pilot Request Received
            </div>
            <p className="text-sm text-emerald-800 mt-1">{doneMsg}</p>
            <button
              type="button"
              onClick={() => setDoneMsg(null)}
              className="mt-3 text-xs font-semibold text-emerald-700 underline"
            >
              Submit another inquiry
            </button>
          </div>
        </div>
      ) : (
        <form onSubmit={handleSubmit} className="grid grid-cols-1 sm:grid-cols-2 gap-4">
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Full Name *
            </label>
            <input
              required
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder="e.g. Dr. Meera Iyer"
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-teal-600 focus:ring-2 focus:ring-teal-100 outline-none"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Organization / Practice
            </label>
            <input
              value={organization}
              onChange={(e) => setOrganization(e.target.value)}
              placeholder="Hospital, agency, or company name"
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-teal-600 focus:ring-2 focus:ring-teal-100 outline-none"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Work Email *
            </label>
            <input
              required
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@company.com"
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-teal-600 focus:ring-2 focus:ring-teal-100 outline-none"
            />
          </div>
          <div>
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              {volumeLabel}
            </label>
            <select
              value={volume}
              onChange={(e) => setVolume(e.target.value)}
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm bg-white focus:border-teal-600 focus:ring-2 focus:ring-teal-100 outline-none"
            >
              <option>Under 50 / month</option>
              <option>50–250 / month</option>
              <option>250–1,000 / month</option>
              <option>1,000+ / month</option>
            </select>
          </div>
          <div className="sm:col-span-2">
            <label className="block text-xs font-semibold text-slate-700 mb-1">
              Biggest pain point you want solved first
            </label>
            <textarea
              rows={3}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Tell us about your current claim deductions, TPA queries, or client questions..."
              className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:border-teal-600 focus:ring-2 focus:ring-teal-100 outline-none"
            />
          </div>
          <div className="sm:col-span-2 flex flex-col sm:flex-row sm:items-center justify-between gap-3 pt-1">
            {errorMsg ? (
              <span className="text-xs text-rose-700">{errorMsg}</span>
            ) : (
              <span className="text-xs text-slate-500">
                Early-stage pilot — no commitment required.
              </span>
            )}
            <button
              type="submit"
              disabled={submitting}
              className="inline-flex items-center justify-center gap-2 rounded-xl bg-[#0B1F3A] px-5 py-2.5 text-sm font-semibold text-white hover:bg-slate-800 transition-colors disabled:opacity-60"
            >
              <Send className="h-4 w-4" />
              {submitting ? "Sending..." : "Request Early Pilot"}
            </button>
          </div>
        </form>
      )}
    </div>
  );
}
