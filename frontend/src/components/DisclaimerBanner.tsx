import { AlertTriangle } from "lucide-react";

export function DisclaimerBanner({ compact = false }: { compact?: boolean }) {
  return (
    <div
      className={`rounded-xl border border-amber-200 bg-amber-50/90 text-amber-950 flex items-start gap-3 ${
        compact ? "px-3.5 py-2.5 text-xs" : "px-4 py-3 text-sm"
      }`}
    >
      <AlertTriangle className="h-4 w-4 text-amber-600 shrink-0 mt-0.5" />
      <p className="leading-relaxed">
        <strong>Estimate only — not a claim decision:</strong> Results are
        informational estimates based on extracted/confirmed policy terms, not
        legal or medical advice. Always verify final settlement with your
        insurer or TPA.{" "}
        <span className="text-amber-800">
          Demo uses synthetic data only; do not upload real patient documents.
        </span>
      </p>
    </div>
  );
}
