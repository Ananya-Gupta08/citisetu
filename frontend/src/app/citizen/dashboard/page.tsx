"use client";

import Link from "next/link";

import { useApiResource } from "@/hooks/use-api-resource";
import type { IssueListItem, NotificationItem } from "@/lib/types";
import { AuthGuard } from "@/components/guards/auth-guard";
import { IssueGrid } from "@/components/issues/issue-grid";
import { EmptyView } from "@/components/ui/empty-view";
import { LoadingView } from "@/components/ui/loading-view";
import { Panel } from "@/components/ui/panel";

export default function CitizenDashboardPage() {
  const { data: issues, loading: loadingIssues } = useApiResource<IssueListItem[]>("/issues?limit=8");
  const { data: notifications, loading: loadingNotifications } = useApiResource<NotificationItem[]>("/notifications?limit=5");

  return (
    <AuthGuard>
      <div className="space-y-6">
        <Panel className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <p className="text-xs font-black uppercase tracking-[0.24em] text-civic-teal">Citizen dashboard</p>
            <h1 className="mt-3 text-4xl font-semibold text-civic-ink">Watch your city pulse in real time.</h1>
          </div>
          <Link href="/citizen/report" className="rounded-full bg-civic-coral px-5 py-3 text-sm font-semibold text-white">
            New report
          </Link>
        </Panel>

        {loadingIssues ? <LoadingView label="Loading issue feed..." /> : issues?.length ? <IssueGrid issues={issues} /> : <EmptyView title="No issues yet" body="Create the first report to activate the citizen workflow." />}

        <Panel>
          <h2 className="text-2xl font-semibold text-civic-ink">Recent notifications</h2>
          {loadingNotifications ? (
            <div className="mt-4"><LoadingView label="Loading notifications..." /></div>
          ) : notifications?.length ? (
            <div className="mt-4 space-y-3">
              {notifications.map((item) => (
                <div key={item.id} className="rounded-3xl bg-civic-mist/40 p-4">
                  <p className="font-semibold text-civic-ink">{item.title}</p>
                  <p className="mt-2 text-sm text-civic-slate">{item.message}</p>
                </div>
              ))}
            </div>
          ) : (
            <div className="mt-4"><EmptyView title="No notifications" body="Action updates from departments will appear here." /></div>
          )}
        </Panel>
      </div>
    </AuthGuard>
  );
}
