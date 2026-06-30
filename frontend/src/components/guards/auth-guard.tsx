"use client";

import Link from "next/link";

import { useAuth } from "@/lib/auth-context";
import { LoadingView } from "@/components/ui/loading-view";
import { Panel } from "@/components/ui/panel";

interface AuthGuardProps {
  children: React.ReactNode;
  allowDepartment?: boolean;
  allowAdmin?: boolean;
}

export function AuthGuard({
  children,
  allowDepartment = false,
  allowAdmin = false,
}: AuthGuardProps) {
  const { profile, loading, error } = useAuth();
  const isAdmin = profile?.primaryRole === "admin" || profile?.roles.some((role) => role.role === "admin");

  if (loading) {
    return <LoadingView label="Authenticating session..." />;
  }

  if (!profile) {
    return (
      <Panel className="mx-auto max-w-2xl text-center">
        <h2 className="text-2xl font-semibold text-civic-ink">Login required</h2>
        <p className="mt-3 text-sm text-civic-slate">
          This screen uses the live FastAPI backend and requires an authenticated CitiSetu session.
        </p>
        {error ? <p className="mt-3 text-sm text-rose-600">{error}</p> : null}
        <div className="mt-6 flex justify-center gap-3">
          <Link href="/login" className="rounded-full bg-civic-ink px-5 py-3 text-sm font-semibold text-white">
            Login
          </Link>
          <Link href="/signup" className="rounded-full border border-civic-slate/20 px-5 py-3 text-sm font-semibold text-civic-slate">
            Signup
          </Link>
        </div>
      </Panel>
    );
  }

  if (allowAdmin && !isAdmin) {
    return (
      <Panel className="text-center">
        <h2 className="text-xl font-semibold text-civic-ink">Admin access only</h2>
        <p className="mt-3 text-sm text-civic-slate">This dashboard is restricted to platform admins.</p>
      </Panel>
    );
  }

  if (allowDepartment && profile.departmentMemberships.length === 0 && !isAdmin) {
    return (
      <Panel className="text-center">
        <h2 className="text-xl font-semibold text-civic-ink">Department access only</h2>
        <p className="mt-3 text-sm text-civic-slate">Your authenticated profile does not belong to an active department membership.</p>
      </Panel>
    );
  }

  return <>{children}</>;
}
