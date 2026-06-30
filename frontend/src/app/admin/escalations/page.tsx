"use client";

import { useApiResource } from "@/hooks/use-api-resource";
import { AuthGuard } from "@/components/guards/auth-guard";
import { LoadingView } from "@/components/ui/loading-view";
import { Panel } from "@/components/ui/panel";
import { formatDateTime } from "@/lib/utils";

interface EscalationRow {
  id: string;
  issue: { id: string; publicId: string; title: string };
  city: { id: string; name: string };
  department?: { id: string; name: string } | null;
  fromRole: string;
  toRole: string;
  reason: string;
  status: string;
  createdAt: string;
}

export default function AdminEscalationsPage() {
  const { data, loading } = useApiResource<EscalationRow[]>("/admin/escalations");

  return (
    <AuthGuard allowAdmin>
      <div className="space-y-6">
        <Panel>
          <p className="text-xs font-black uppercase tracking-[0.24em] text-civic-teal">Escalations</p>
          <h1 className="mt-3 text-4xl font-semibold text-civic-ink">Watch where SLA pressure is pushing issues upward.</h1>
        </Panel>
        {loading || !data ? (
          <LoadingView label="Loading escalations..." />
        ) : (
          <div className="space-y-4">
            {data.map((item) => (
              <Panel key={item.id}>
                <p className="text-xs uppercase tracking-[0.18em] text-civic-slate">{item.issue.publicId}</p>
                <h2 className="mt-2 text-2xl font-semibold text-civic-ink">{item.issue.title}</h2>
                <p className="mt-3 text-sm text-civic-slate">
                  {item.fromRole} → {item.toRole} · {item.department?.name ?? "No department"} · {formatDateTime(item.createdAt)}
                </p>
                <p className="mt-2 text-sm text-civic-slate">{item.reason}</p>
              </Panel>
            ))}
          </div>
        )}
      </div>
    </AuthGuard>
  );
}
