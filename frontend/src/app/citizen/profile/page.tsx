"use client";

import { useAuth } from "@/lib/auth-context";
import { AuthGuard } from "@/components/guards/auth-guard";
import { Panel } from "@/components/ui/panel";

export default function CitizenProfilePage() {
  const { profile, mode } = useAuth();

  return (
    <AuthGuard>
      <div className="space-y-6">
        <Panel>
          <p className="text-xs font-black uppercase tracking-[0.24em] text-civic-teal">Profile</p>
          <h1 className="mt-3 text-4xl font-semibold text-civic-ink">{profile?.fullName}</h1>
          <div className="mt-6 grid gap-4 sm:grid-cols-2">
            <div className="rounded-3xl bg-civic-sand/70 p-4 text-sm text-civic-slate">Email: {profile?.email}</div>
            <div className="rounded-3xl bg-civic-mist/50 p-4 text-sm text-civic-slate">Phone: {profile?.phone ?? "Not provided"}</div>
            <div className="rounded-3xl bg-white p-4 text-sm text-civic-slate">City: {profile?.city.name}</div>
            <div className="rounded-3xl bg-white p-4 text-sm text-civic-slate">Society: {profile?.society?.name ?? "Not linked"}</div>
            <div className="rounded-3xl bg-white p-4 text-sm text-civic-slate">Primary role: {profile?.primaryRole}</div>
            <div className="rounded-3xl bg-white p-4 text-sm text-civic-slate">Session mode: {mode}</div>
          </div>
        </Panel>
      </div>
    </AuthGuard>
  );
}
