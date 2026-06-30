"use client";

import Link from "next/link";
import { useMemo } from "react";

import { useAuth } from "@/lib/auth-context";
import { useApiResource } from "@/hooks/use-api-resource";
import type { IssueListItem } from "@/lib/types";
import { AuthGuard } from "@/components/guards/auth-guard";
import { IssueGrid } from "@/components/issues/issue-grid";
import { EmptyView } from "@/components/ui/empty-view";
import { LoadingView } from "@/components/ui/loading-view";
import { Panel } from "@/components/ui/panel";

const FALLBACK_DEPARTMENT_ID = "13000000-0000-0000-0000-000000000001";
const FALLBACK_DEPARTMENT_NAME = "Roads Department";

export default function DepartmentDashboardPage() {
  const { profile } = useAuth();
  const isAdmin = profile?.primaryRole === "admin" || profile?.roles.some((role) => role.role === "admin");
  const departmentId = profile?.departmentMemberships[0]?.departmentId ?? (isAdmin ? FALLBACK_DEPARTMENT_ID : "");
  const departmentName = profile?.departmentMemberships[0]?.departmentName ?? FALLBACK_DEPARTMENT_NAME;
  const { data, loading } = useApiResource<IssueListItem[]>(
    departmentId ? `/issues?departmentId=${departmentId}&limit=100` : null,
  );
  const { data: emergencyQueue, loading: loadingEmergencyQueue } = useApiResource<IssueListItem[]>(
    departmentId ? `/issues?departmentId=${departmentId}&isEmergency=true&limit=20` : null,
  );
  const issues = useMemo(() => data ?? [], [data]);
  const queueTotals = useMemo(() => {
    return issues.reduce<Record<string, number>>((accumulator, issue) => {
      accumulator[issue.status] = (accumulator[issue.status] ?? 0) + 1;
      return accumulator;
    }, {});
  }, [issues]);
  const highPriorityIssues = useMemo(
    () => [...issues].sort((left, right) => right.priorityScore - left.priorityScore).slice(0, 6),
    [issues],
  );
  const activeEmergencies = emergencyQueue?.length ?? 0;

  return (
    <AuthGuard allowDepartment>
      <div className="space-y-6">
        <Panel className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <p className="text-xs font-black uppercase tracking-[0.24em] text-civic-teal">Department dashboard</p>
            <h1 className="mt-3 text-4xl font-semibold text-civic-ink">Operational queue for {departmentName}.</h1>
          </div>
          <Link href="/department/issues" className="rounded-full bg-civic-ink px-5 py-3 text-sm font-semibold text-white">
            Open assigned issues
          </Link>
        </Panel>

        {loading ? (
          <LoadingView label="Loading department metrics..." />
        ) : (
          <>
            <div className="grid gap-4 lg:grid-cols-4">
              {Object.entries(queueTotals).map(([key, value]) => (
                <Panel key={key}>
                  <p className="text-xs uppercase tracking-[0.18em] text-civic-slate">{key}</p>
                  <p className="mt-3 text-3xl font-semibold text-civic-ink">{value}</p>
                </Panel>
              ))}
            </div>
            <Panel>
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div>
                  <p className="text-xs font-black uppercase tracking-[0.24em] text-civic-coral">Emergency queue</p>
                  <h2 className="mt-2 text-2xl font-semibold text-civic-ink">Issues skipping the normal queue</h2>
                </div>
                <p className="text-sm text-civic-slate">{activeEmergencies} active emergency issues</p>
              </div>
              <div className="mt-4">
                {loadingEmergencyQueue ? (
                  <LoadingView label="Loading emergency queue..." />
                ) : emergencyQueue?.length ? (
                  <div className="space-y-3">
                    {emergencyQueue.map((issue) => (
                      <div key={issue.id} className="rounded-3xl border border-rose-200 bg-rose-50 p-4">
                        <div className="flex flex-wrap items-start justify-between gap-3">
                          <div>
                            <p className="text-xs font-black uppercase tracking-[0.22em] text-rose-700">{issue.publicId}</p>
                            <h3 className="mt-2 text-lg font-semibold text-civic-ink">{issue.title}</h3>
                            <p className="mt-2 text-sm text-rose-800">
                              Emergency / {issue.status} / Priority {issue.priorityScore.toFixed(1)}
                            </p>
                          </div>
                          <Link
                            href={`/department/issues/${issue.id}`}
                            className="rounded-full bg-civic-coral px-4 py-2 text-sm font-semibold text-white"
                          >
                            Open issue
                          </Link>
                        </div>
                      </div>
                    ))}
                  </div>
                ) : (
                  <EmptyView title="No active emergencies" body="Critical incidents routed to this department will appear here." />
                )}
              </div>
            </Panel>
            <IssueGrid issues={highPriorityIssues} baseHref="/department/issues" />
          </>
        )}
      </div>
    </AuthGuard>
  );
}
