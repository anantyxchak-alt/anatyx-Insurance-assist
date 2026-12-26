"use client";

import Link from "next/link";
import { useState } from "react";
import {
  Building2,
  Briefcase,
  ChevronDown,
  LogOut,
  Menu,
  ShieldCheck,
  UserCheck,
  Users,
  X,
} from "lucide-react";
import { useAuth } from "@/components/AuthProvider";

const SOLUTIONS = [
  {
    href: "/patients",
    label: "Patients & Families",
    desc: "Plain-English bill breakdown & appeal letters",
    icon: UserCheck,
  },
  {
    href: "/hospitals",
    label: "Hospital Billing Desks",
    desc: "Flag disputed items before claim submission",
    icon: Building2,
  },
  {
    href: "/agents",
    label: "Insurance Agents & Advisors",
    desc: "Clause-backed answers for client queries",
    icon: Briefcase,
  },
  {
    href: "/employers",
    label: "Corporate HR & Benefits",
    desc: "Reduce group mediclaim surprise tickets",
    icon: Users,
  },
];

export function Navbar() {
  const { user, signOut } = useAuth();
  const [dropdownOpen, setDropdownOpen] = useState(false);
  const [mobileOpen, setMobileOpen] = useState(false);

  return (
    <header className="sticky top-0 z-40 bg-white/90 backdrop-blur-md border-b border-slate-200/80">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
        {/* Brand */}
        <Link href="/" className="flex items-center gap-2.5 group">
          <div className="h-9 w-9 rounded-xl bg-[#0B1F3A] text-teal-400 flex items-center justify-center shadow-sm group-hover:bg-[#0D9488] group-hover:text-white transition-colors">
            <ShieldCheck className="h-5 w-5" />
          </div>
          <div className="flex flex-col leading-none">
            <span className="font-bold text-lg tracking-tight text-[#0B1F3A]">
              Anatyx
            </span>
            <span className="text-[10px] font-medium text-teal-700 tracking-wider uppercase">
              Bill Coverage AI
            </span>
          </div>
        </Link>

        {/* Desktop Nav */}
        <nav className="hidden md:flex items-center gap-7 text-sm font-medium text-slate-600">
          <div
            className="relative"
            onMouseEnter={() => setDropdownOpen(true)}
            onMouseLeave={() => setDropdownOpen(false)}
          >
            <button
              type="button"
              onClick={() => setDropdownOpen((v) => !v)}
              className="flex items-center gap-1 py-2 hover:text-[#0B1F3A] transition-colors"
            >
              Solutions
              <ChevronDown className="h-4 w-4" />
            </button>
            {dropdownOpen && (
              <div className="absolute left-0 top-full pt-2 w-80">
                <div className="rounded-2xl bg-white border border-slate-200 shadow-xl p-2 grid gap-1">
                  {SOLUTIONS.map((item) => {
                    const Icon = item.icon;
                    return (
                      <Link
                        key={item.href}
                        href={item.href}
                        onClick={() => setDropdownOpen(false)}
                        className="flex items-start gap-3 p-3 rounded-xl hover:bg-slate-50 transition-colors"
                      >
                        <div className="mt-0.5 h-8 w-8 rounded-lg bg-teal-50 text-teal-700 flex items-center justify-center shrink-0">
                          <Icon className="h-4 w-4" />
                        </div>
                        <div>
                          <div className="text-sm font-semibold text-[#0B1F3A]">
                            {item.label}
                          </div>
                          <div className="text-xs text-slate-500 mt-0.5">
                            {item.desc}
                          </div>
                        </div>
                      </Link>
                    );
                  })}
                </div>
              </div>
            )}
          </div>

          <Link href="/estimate" className="hover:text-[#0B1F3A] transition-colors">
            Room Estimator
          </Link>
          <Link href="/patients" className="hover:text-[#0B1F3A] transition-colors">
            Patients
          </Link>
          <Link href="/hospitals" className="hover:text-[#0B1F3A] transition-colors">
            Hospitals
          </Link>
          <Link href="/agents" className="hover:text-[#0B1F3A] transition-colors">
            Agents
          </Link>
          <Link href="/privacy" className="hover:text-[#0B1F3A] transition-colors">
            Privacy &amp; PII
          </Link>
        </nav>

        {/* Actions */}
        <div className="hidden md:flex items-center gap-3">
          {user ? (
            <>
              <span className="text-xs font-medium text-slate-600 truncate max-w-[160px]">
                {user.email}
              </span>
              <button
                type="button"
                onClick={() => signOut()}
                className="inline-flex items-center gap-1 rounded-xl border border-slate-200 px-3 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
              >
                <LogOut className="h-3.5 w-3.5" />
                Sign Out
              </button>
            </>
          ) : (
            <Link
              href="/login"
              className="text-sm font-semibold text-[#0B1F3A] hover:text-teal-700"
            >
              Sign In
            </Link>
          )}
          <Link
            href="/check"
            className="inline-flex items-center justify-center rounded-xl bg-[#0D9488] px-4 py-2 text-sm font-semibold text-white shadow-sm hover:bg-teal-700 transition-colors"
          >
            Check a Bill
          </Link>
        </div>

        {/* Mobile menu button */}
        <button
          type="button"
          className="md:hidden p-2 rounded-lg text-slate-600 hover:bg-slate-100"
          onClick={() => setMobileOpen((v) => !v)}
          aria-label="Toggle Menu"
        >
          {mobileOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
        </button>
      </div>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="md:hidden border-t border-slate-200 bg-white px-4 py-4 space-y-2">
          {SOLUTIONS.map((item) => (
            <Link
              key={item.href}
              href={item.href}
              onClick={() => setMobileOpen(false)}
              className="block px-3 py-2 rounded-lg text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              {item.label}
            </Link>
          ))}
          <Link
            href="/estimate"
            onClick={() => setMobileOpen(false)}
            className="block px-3 py-2 rounded-lg text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            Room Estimator
          </Link>
          <Link
            href="/privacy"
            onClick={() => setMobileOpen(false)}
            className="block px-3 py-2 rounded-lg text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            Privacy &amp; PII Masking
          </Link>
          {user ? (
            <button
              type="button"
              onClick={() => {
                signOut();
                setMobileOpen(false);
              }}
              className="block w-full text-left px-3 py-2 rounded-lg text-sm font-medium text-rose-700 hover:bg-rose-50"
            >
              Sign Out ({user.email})
            </button>
          ) : (
            <Link
              href="/login"
              onClick={() => setMobileOpen(false)}
              className="block px-3 py-2 rounded-lg text-sm font-semibold text-[#0B1F3A] hover:bg-slate-50"
            >
              Sign In / Register
            </Link>
          )}
          <Link
            href="/check"
            onClick={() => setMobileOpen(false)}
            className="block mt-2 text-center rounded-xl bg-[#0D9488] px-4 py-2.5 text-sm font-semibold text-white"
          >
            Check a Bill
          </Link>
        </div>
      )}
    </header>
  );
}
