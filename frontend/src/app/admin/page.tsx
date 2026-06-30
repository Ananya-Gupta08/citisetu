"use client";

import { useApiResource } from "@/hooks/use-api-resource";
import type { AdminSummaryData, IssueListItem } from "@/lib/types";
import { AuthGuard } from "@/components/guards/auth-guard";
import { IssueGrid } from "@/components/issues/issue-grid";
import { LoadingView } from "@/components/ui/loading-view";
import { Panel } from "@/components/ui/panel";

export default function AdminDashboardPage() {
  const { data, loading } = useApiResource<AdminSummaryData>("/admin/summary");
  const { data: emergencyQueue } = useApiResource<IssueListItem[]>("/admin/emergency-queue");

  return (
    <AuthGuard allowAdmin>
      <div className="space-y-6">
        <Panel>
          <p className="text-xs font-black uppercase tracking-[0.24em] text-civic-teal">Admin analytics</p>
          <h1 className="mt-3 text-4xl font-semibold text-civic-ink">Citywide command view</h1>
        </Panel>
        {loading || !data ? (
          <LoadingView label="Loading admin summary..." />
        ) : (
          <>
            <div className="grid gap-4 lg:grid-cols-4">
              <Panel><p className="text-xs uppercase tracking-[0.18em] text-civic-slate">Total issues</p><p className="mt-3 text-3xl font-semibold text-civic-ink">{data.totals.totalIssues}</p></Panel>
              <Panel><p className="text-xs uppercase tracking-[0.18em] text-civic-slate">Active issues</p><p className="mt-3 text-3xl font-semibold text-civic-ink">{data.totals.activeIssues}</p></Panel>
              <Panel><p className="text-xs uppercase tracking-[0.18em] text-civic-slate">Open emergencies</p><p className="mt-3 text-3xl font-semibold text-civic-ink">{data.totals.openEmergencies}</p></Panel>
              <Panel><p className="text-xs uppercase tracking-[0.18em] text-civic-slate">Escalations</p><p className="mt-3 text-3xl font-semibold text-civic-ink">{data.totals.openEscalations}</p></Panel>
            </div>
            {emergencyQueue?.length ? <IssueGrid issues={emergencyQueue} /> : null}
          </>
        )}
      </div>
    </AuthGuard>
  );
}
