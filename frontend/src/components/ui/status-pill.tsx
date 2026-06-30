import { cn } from "@/lib/utils";

const toneMap: Record<string, string> = {
  submitted: "bg-slate-100 text-slate-800",
  triaged: "bg-cyan-100 text-cyan-800",
  assigned: "bg-blue-100 text-blue-800",
  in_progress: "bg-amber-100 text-amber-900",
  resolution_submitted: "bg-fuchsia-100 text-fuchsia-900",
  resolved: "bg-emerald-100 text-emerald-900",
  reopened: "bg-orange-100 text-orange-900",
  archived: "bg-stone-200 text-stone-700",
  cancelled: "bg-rose-100 text-rose-800",
  critical: "bg-rose-100 text-rose-800",
  high: "bg-orange-100 text-orange-800",
  medium: "bg-amber-100 text-amber-800",
  low: "bg-emerald-100 text-emerald-800",
};

export function StatusPill({ value }: { value?: string | null }) {
  const key = (value ?? "unknown").toLowerCase();
  return (
    <span
      className={cn(
        "inline-flex rounded-full px-3 py-1 text-xs font-semibold uppercase tracking-[0.18em]",
        toneMap[key] ?? "bg-slate-100 text-slate-800",
      )}
    >
      {(value ?? "unknown").replaceAll("_", " ")}
    </span>
  );
}
