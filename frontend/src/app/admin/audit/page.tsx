"use client";

import { useApiResource } from "@/hooks/use-api-resource";
import { AuthGuard } from "@/components/guards/auth-guard";
import { LoadingView } from "@/components/ui/loading-view";
import { Panel } from "@/components/ui/panel";
import { formatDateTime } from "@/lib/utils";

interface AuditRow {
  id: string;
  actor?: {
    userId: string;
    fullName: string;
  } | null;
  entityType: string;
  entityId: string;
  action: string;
  createdAt: string;
}

export default function AdminAuditPage() {
  const { data, loading } = useApiResource<AuditRow[]>("/admin/audit?limit=100");

  return (
    <AuthGuard allowAdmin>
      <div className="space-y-6">
        <Panel>
          <p className="text-xs font-black uppercase tracking-[0.24em] text-civic-teal">Audit logs</p>
          <h1 className="mt-3 text-4xl font-semibold text-civic-ink">Every important workflow mutation, preserved.</h1>
        </Panel>
        {loading || !data ? (
          <LoadingView label="Loading audit logs..." />
        ) : (
          <div className="space-y-4">
            {data.map((row) => (
              <Panel key={row.id}>
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <p className="text-xs uppercase tracking-[0.18em] text-civic-slate">{row.entityType}</p>
                    <h2 className="mt-2 text-xl font-semibold text-civic-ink">{row.action}</h2>
                    <p className="mt-2 text-sm text-civic-slate">Entity {row.entityId}</p>
                  </div>
                  <div className="text-right text-sm text-civic-slate">
                    <p>{row.actor?.fullName ?? "System"}</p>
                    <p>{formatDateTime(row.createdAt)}</p>
                  </div>
                </div>
              </Panel>
            ))}
          </div>
        )}
      </div>
    </AuthGuard>
  );
}
