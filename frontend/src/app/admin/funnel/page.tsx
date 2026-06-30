"use client";

import { useApiResource } from "@/hooks/use-api-resource";
import { AuthGuard } from "@/components/guards/auth-guard";
import { LoadingView } from "@/components/ui/loading-view";
import { Panel } from "@/components/ui/panel";

interface FunnelItem {
  city: { id: string; name: string };
  status: string;
  issueCount: number;
}

export default function AdminFunnelPage() {
  const { data, loading } = useApiResource<FunnelItem[]>("/admin/funnel");

  return (
    <AuthGuard allowAdmin>
      <div className="space-y-6">
        <Panel>
          <p className="text-xs font-black uppercase tracking-[0.24em] text-civic-teal">Resolution funnel</p>
          <h1 className="mt-3 text-4xl font-semibold text-civic-ink">See where issues stall before closure.</h1>
        </Panel>
        {loading || !data ? (
          <LoadingView label="Loading funnel..." />
        ) : (
          <div className="grid gap-4 lg:grid-cols-3">
            {data.map((item) => (
              <Panel key={`${item.city.id}-${item.status}`}>
                <p className="text-xs uppercase tracking-[0.18em] text-civic-slate">{item.city.name}</p>
                <h2 className="mt-3 text-2xl font-semibold text-civic-ink">{item.status}</h2>
                <p className="mt-3 text-4xl font-semibold text-civic-teal">{item.issueCount}</p>
              </Panel>
            ))}
          </div>
        )}
      </div>
    </AuthGuard>
  );
}
