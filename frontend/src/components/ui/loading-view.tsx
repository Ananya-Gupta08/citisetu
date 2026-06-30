export function LoadingView({ label = "Loading..." }: { label?: string }) {
  return (
    <div className="rounded-4xl border border-dashed border-civic-slate/30 bg-white/55 px-6 py-12 text-center text-civic-slate">
      <div className="mx-auto mb-4 h-3 w-32 animate-pulse rounded-full bg-civic-teal/20" />
      <p className="text-sm font-medium">{label}</p>
    </div>
  );
}
