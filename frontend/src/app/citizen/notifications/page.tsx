"use client";

import { apiPost } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { useApiResource } from "@/hooks/use-api-resource";
import type { NotificationItem } from "@/lib/types";
import { AuthGuard } from "@/components/guards/auth-guard";
import { EmptyView } from "@/components/ui/empty-view";
import { LoadingView } from "@/components/ui/loading-view";
import { Panel } from "@/components/ui/panel";
import { formatDateTime } from "@/lib/utils";

export default function CitizenNotificationsPage() {
  const { sessionHeaders } = useAuth();
  const { data: notifications, loading, setData } = useApiResource<NotificationItem[]>("/notifications?limit=50");

  async function markAllRead() {
    if (!sessionHeaders) {
      return;
    }
    await apiPost("/notifications/read-all", {}, sessionHeaders);
    setData((notifications ?? []).map((entry) => ({ ...entry, readAt: new Date().toISOString(), status: "read" })));
  }

  return (
    <AuthGuard>
      <div className="space-y-6">
        <Panel className="flex items-center justify-between gap-4">
          <div>
            <p className="text-xs font-black uppercase tracking-[0.24em] text-civic-teal">Notifications</p>
            <h1 className="mt-3 text-4xl font-semibold text-civic-ink">Every routing and resolution update in one place.</h1>
          </div>
          <button type="button" onClick={() => void markAllRead()} className="rounded-full bg-civic-ink px-5 py-3 text-sm font-semibold text-white">
            Mark all read
          </button>
        </Panel>
        {loading ? (
          <LoadingView label="Loading notifications..." />
        ) : notifications?.length ? (
          <div className="space-y-4">
            {notifications.map((notification) => (
              <Panel key={notification.id} className={notification.readAt ? "opacity-80" : "border-civic-teal/30"}>
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h2 className="text-xl font-semibold text-civic-ink">{notification.title}</h2>
                    <p className="mt-2 text-sm text-civic-slate">{notification.message}</p>
                  </div>
                  <p className="text-xs uppercase tracking-[0.18em] text-civic-slate">{formatDateTime(notification.createdAt)}</p>
                </div>
              </Panel>
            ))}
          </div>
        ) : (
          <EmptyView title="No notifications" body="Your live system notifications will appear here." />
        )}
      </div>
    </AuthGuard>
  );
}
