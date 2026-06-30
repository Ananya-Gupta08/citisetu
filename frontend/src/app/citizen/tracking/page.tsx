"use client";

import { useAuth } from "@/lib/auth-context";
import { useApiResource } from "@/hooks/use-api-resource";
import type { IssueListItem } from "@/lib/types";
import { AuthGuard } from "@/components/guards/auth-guard";
import { IssueGrid } from "@/components/issues/issue-grid";
import { EmptyView } from "@/components/ui/empty-view";
import { LoadingView } from "@/components/ui/loading-view";
import { Panel } from "@/components/ui/panel";

export default function TrackingPage() {
  const { profile } = useAuth();
  const { data: issues, loading } = useApiResource<IssueListItem[]>("/issues?limit=50");
  const tracked = issues?.filter((issue) => issue.reporter.id === profile?.id || issue.supportCount > 0) ?? [];

  return (
    <AuthGuard>
      <div className="space-y-6">
        <Panel>
          <p className="text-xs font-black uppercase tracking-[0.24em] text-civic-teal">Issue tracking</p>
          <h1 className="mt-3 text-4xl font-semibold text-civic-ink">Track live progress across the queue.</h1>
        </Panel>
        {loading ? <LoadingView label="Loading tracked issues..." /> : tracked.length ? <IssueGrid issues={tracked} /> : <EmptyView title="Nothing tracked yet" body="Supported issues and your own reports will show up here." />}
      </div>
    </AuthGuard>
  );
}
