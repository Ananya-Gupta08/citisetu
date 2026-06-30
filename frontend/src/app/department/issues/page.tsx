"use client";

import { useAuth } from "@/lib/auth-context";
import { useApiResource } from "@/hooks/use-api-resource";
import type { IssueListItem } from "@/lib/types";
import { AuthGuard } from "@/components/guards/auth-guard";
import { IssueGrid } from "@/components/issues/issue-grid";
import { EmptyView } from "@/components/ui/empty-view";
import { LoadingView } from "@/components/ui/loading-view";
import { Panel } from "@/components/ui/panel";

const FALLBACK_DEPARTMENT_ID = "13000000-0000-0000-0000-000000000001";

export default function DepartmentIssuesPage() {
  const { profile } = useAuth();
  const isAdmin = profile?.primaryRole === "admin" || profile?.roles.some((role) => role.role === "admin");
  const departmentId = profile?.departmentMemberships[0]?.departmentId ?? (isAdmin ? FALLBACK_DEPARTMENT_ID : "");
  const { data, loading } = useApiResource<IssueListItem[]>(
    departmentId ? `/issues?departmentId=${departmentId}&limit=100` : null,
  );

  return (
    <AuthGuard allowDepartment>
      <div className="space-y-6">
        <Panel>
          <p className="text-xs font-black uppercase tracking-[0.24em] text-civic-teal">Assigned issues</p>
          <h1 className="mt-3 text-4xl font-semibold text-civic-ink">Live department queue</h1>
        </Panel>
        {loading ? <LoadingView label="Loading assigned issues..." /> : data?.length ? <IssueGrid issues={data} baseHref="/department/issues" /> : <EmptyView title="No issues assigned" body="The department queue is currently empty." />}
      </div>
    </AuthGuard>
  );
}
