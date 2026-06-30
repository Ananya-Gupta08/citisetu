"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { useAuth } from "@/lib/auth-context";
import { useLanguage } from "@/lib/language-context";
import { cn } from "@/lib/utils";

const publicLinks = [
  { href: "/", label: "Home" },
  { href: "/about", label: "About" },
  { href: "/faq", label: "FAQ" },
];

const citizenLinks = [
  { href: "/citizen/dashboard", label: "Citizen" },
  { href: "/citizen/report", label: "Report" },
  { href: "/citizen/my-reports", label: "My Reports" },
  { href: "/citizen/notifications", label: "Notifications" },
];

const departmentLinks = [
  { href: "/department/dashboard", label: "Department" },
  { href: "/department/issues", label: "Assigned Issues" },
];

const adminLinks = [
  { href: "/admin", label: "Admin" },
  { href: "/admin/heatmap", label: "Heatmap" },
  { href: "/admin/funnel", label: "Funnel" },
];

export function SiteNav() {
  const pathname = usePathname();
  const { profile, logout } = useAuth();
  const { language, setLanguage } = useLanguage();
  const isAdmin = profile?.primaryRole === "admin" || profile?.roles.some((role) => role.role === "admin");

  const links = [
    ...publicLinks,
    ...(profile ? citizenLinks : []),
    ...(profile?.departmentMemberships.length ? departmentLinks : []),
    ...(isAdmin ? adminLinks : []),
  ];

  return (
    <header className="sticky top-0 z-40 border-b border-white/70 bg-white/80 backdrop-blur-xl">
      <div className="mx-auto flex max-w-7xl items-center justify-between gap-6 px-4 py-4 sm:px-6 lg:px-8">
        <Link href="/" className="flex items-center gap-3">
          <span className="flex h-12 w-12 items-center justify-center rounded-3xl bg-civic-ink text-lg font-black text-white">
            CS
          </span>
          <div>
            <div className="text-lg font-black tracking-[0.18em] text-civic-ink">CITISETU</div>
            <div className="text-xs uppercase tracking-[0.24em] text-civic-slate">Civic action in motion</div>
          </div>
        </Link>

        <nav className="hidden items-center gap-2 lg:flex">
          {links.map((link) => (
            <Link
              key={link.href}
              href={link.href}
              className={cn(
                "rounded-full px-4 py-2 text-sm font-semibold transition",
                pathname === link.href
                  ? "bg-civic-ink text-white"
                  : "text-civic-slate hover:bg-civic-mist hover:text-civic-ink",
              )}
            >
              {link.label}
            </Link>
          ))}
        </nav>

        <div className="flex items-center gap-3">
          <button
            type="button"
            onClick={() => setLanguage(language === "en" ? "hi" : "en")}
            className="rounded-full border border-civic-slate/20 px-3 py-2 text-xs font-semibold uppercase tracking-[0.18em] text-civic-slate"
          >
            {language === "en" ? "Hindi" : "EN"}
          </button>
          {profile ? (
            <>
              <Link
                href="/dashboard"
                className="rounded-full bg-civic-teal px-4 py-2 text-sm font-semibold text-white"
              >
                {profile.fullName.split(" ")[0]}
              </Link>
              <button
                type="button"
                onClick={() => void logout()}
                className="rounded-full border border-civic-slate/20 px-4 py-2 text-sm font-semibold text-civic-slate"
              >
                Logout
              </button>
            </>
          ) : (
            <div className="flex items-center gap-2">
              <Link
                href="/login"
                className="rounded-full border border-civic-slate/20 px-4 py-2 text-sm font-semibold text-civic-slate"
              >
                Login
              </Link>
              <Link
                href="/signup"
                className="rounded-full bg-civic-coral px-4 py-2 text-sm font-semibold text-white"
              >
                Signup
              </Link>
            </div>
          )}
        </div>
      </div>
    </header>
  );
}
