"use client";

import { useApiResource } from "@/hooks/use-api-resource";
import { GoogleMapPanel } from "@/components/maps/google-map-panel";
import { AuthGuard } from "@/components/guards/auth-guard";
import { LoadingView } from "@/components/ui/loading-view";
import { Panel } from "@/components/ui/panel";

interface HeatmapPoint {
  activityDate: string;
  isEmergency: boolean;
  latitudeBucket: number;
  longitudeBucket: number;
  issueCount: number;
}

export default function AdminHeatmapPage() {
  const { data, loading } = useApiResource<HeatmapPoint[]>("/admin/heatmap?limit=200");
  const first = data?.[0];

  return (
    <AuthGuard allowAdmin>
      <div className="space-y-6">
        <Panel>
          <p className="text-xs font-black uppercase tracking-[0.24em] text-civic-teal">Heatmap</p>
          <h1 className="mt-3 text-4xl font-semibold text-civic-ink">Spatial density of civic issue creation</h1>
        </Panel>
        {loading || !first ? (
          <LoadingView label="Loading heatmap..." />
        ) : (
          <Panel>
            <GoogleMapPanel
              center={{ lat: first.latitudeBucket, lng: first.longitudeBucket }}
              heatPoints={data.map((point, index) => ({
                id: `${point.activityDate}-${index}`,
                lat: point.latitudeBucket,
                lng: point.longitudeBucket,
                weight: point.issueCount,
              }))}
            />
          </Panel>
        )}
      </div>
    </AuthGuard>
  );
}
