import { CheckCircle2, Clock } from "lucide-react";
import type { CapabilityStatus } from "../api/health";

interface CapabilityCardProps {
  capability: CapabilityStatus;
}

export function CapabilityCard({ capability }: CapabilityCardProps) {
  const isAvailable = capability.status === "available";

  return (
    <div className="rounded-lg border border-slate-800 bg-slate-900/70 p-4">
      <div className="flex items-start justify-between gap-3">
        <div>
          <span className="text-xs font-medium uppercase tracking-wider text-slate-400">
            {capability.phase}
          </span>
          <h3 className="mt-1 text-sm font-semibold text-slate-100">
            {capability.name}
          </h3>
        </div>
        <span
          className={`inline-flex shrink-0 items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium ${
            isAvailable
              ? "bg-emerald-500/15 text-emerald-300 ring-1 ring-emerald-500/30"
              : "bg-slate-800 text-slate-300 ring-1 ring-slate-700"
          }`}
        >
          {isAvailable ? (
            <CheckCircle2 className="h-3.5 w-3.5" />
          ) : (
            <Clock className="h-3.5 w-3.5" />
          )}
          {isAvailable ? "Available" : "Planned (Unavailable)"}
        </span>
      </div>
      <p className="mt-2 text-xs leading-relaxed text-slate-400">
        {capability.description}
      </p>
    </div>
  );
}
