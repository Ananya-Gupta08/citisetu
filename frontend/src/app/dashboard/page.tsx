"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";

import { useAuth } from "@/lib/auth-context";
import { LoadingView } from "@/components/ui/loading-view";

export default function DashboardRouterPage() {
  const router = useRouter();
  const { profile, loading } = useAuth();
  const isAdmin = profile?.primaryRole === "admin" || profile?.roles.some((role) => role.role === "admin");

  useEffect(() => {
    if (loading) {
      return;
    }
    if (!profile) {
      router.replace("/login");
      return;
    }
    if (isAdmin) {
      router.replace("/admin");
      return;
    }
    if (profile.departmentMemberships.length) {
      router.replace("/department/dashboard");
      return;
    }
    router.replace("/citizen/dashboard");
  }, [isAdmin, loading, profile, router]);

  return <LoadingView label="Routing your dashboard..." />;
}
