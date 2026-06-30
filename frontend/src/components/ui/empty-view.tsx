export function EmptyView({
  title,
  body,
}: {
  title: string;
  body: string;
}) {
  return (
    <div className="rounded-4xl border border-dashed border-civic-slate/20 bg-white/60 px-6 py-12 text-center">
      <h3 className="text-xl font-semibold text-civic-ink">{title}</h3>
      <p className="mt-3 text-sm text-civic-slate">{body}</p>
    </div>
  );
}
