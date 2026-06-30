"use client";

import { useAuth } from "@/lib/auth-context";
import { useApiResource } from "@/hooks/use-api-resource";
import type { IssueListItem } from "@/lib/types";
import { AuthGuard } from "@/components/guards/auth-guard";
import { IssueGrid } from "@/components/issues/issue-grid";
import { EmptyView } from "@/components/ui/empty-view";
import { LoadingView } from "@/components/ui/loading-view";
import { Panel } from "@/components/ui/panel";

export default function MyReportsPage() {
  const { profile } = useAuth();
  const { data: issues, loading } = useApiResource<IssueListItem[]>("/issues?limit=50");
  const myIssues = issues?.filter((issue) => issue.reporter.id === profile?.id) ?? [];

  return (
    <AuthGuard>
      <div className="space-y-6">
        <Panel>
          <p className="text-xs font-black uppercase tracking-[0.24em] text-civic-teal">My reports</p>
          <h1 className="mt-3 text-4xl font-semibold text-civic-ink">Everything you have reported and tracked.</h1>
        </Panel>
        {loading ? <LoadingView label="Loading your reports..." /> : myIssues.length ? <IssueGrid issues={myIssues} /> : <EmptyView title="No personal reports yet" body="Your citizen issue history will appear here once you submit a report." />}
      </div>
    </AuthGuard>
  );
}
