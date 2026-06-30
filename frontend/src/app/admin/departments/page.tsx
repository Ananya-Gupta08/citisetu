"use client";

import { useApiResource } from "@/hooks/use-api-resource";
import { AuthGuard } from "@/components/guards/auth-guard";
import { LoadingView } from "@/components/ui/loading-view";
import { Panel } from "@/components/ui/panel";

interface DepartmentPerformanceRow {
  departmentId: string;
  departmentName: string;
  city: { id: string; name: string };
  totalIssues: number;
  activeIssues: number;
  inProgressIssues: number;
  resolvedIssues: number;
  openEmergencyIssues: number;
  avgAgeHours: number;
  avgRating: number;
}

export default function AdminDepartmentsPage() {
  const { data, loading } = useApiResource<DepartmentPerformanceRow[]>("/admin/departments/performance");

  return (
    <AuthGuard allowAdmin>
      <div className="space-y-6">
        <Panel>
          <p className="text-xs font-black uppercase tracking-[0.24em] text-civic-teal">Department performance</p>
          <h1 className="mt-3 text-4xl font-semibold text-civic-ink">Compare operational throughput by department.</h1>
        </Panel>
        {loading || !data ? (
          <LoadingView label="Loading department performance..." />
        ) : (
          <div className="grid gap-4">
            {data.map((item) => (
              <Panel key={item.departmentId}>
                <div className="flex flex-wrap items-center justify-between gap-4">
                  <div>
                    <h2 className="text-2xl font-semibold text-civic-ink">{item.departmentName}</h2>
                    <p className="mt-2 text-sm text-civic-slate">{item.city.name}</p>
                  </div>
                  <div className="grid gap-3 text-sm text-civic-slate sm:grid-cols-3">
                    <div>Total: {item.totalIssues}</div>
                    <div>Active: {item.activeIssues}</div>
                    <div>Resolved: {item.resolvedIssues}</div>
                    <div>In progress: {item.inProgressIssues}</div>
                    <div>Emergencies: {item.openEmergencyIssues}</div>
                    <div>Avg age: {item.avgAgeHours.toFixed(1)}h</div>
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
