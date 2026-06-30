import Link from "next/link";

import { Panel } from "@/components/ui/panel";

const features = [
  "AI-powered civic issue reporting with intelligent image, video, and voice analysis",
  "Smart Duplicate Merge that combines similar complaints instead of creating duplicates",
  "Real-time issue tracking with emergency prioritization and instant notifications",
  "Unified dashboards for Citizens, Government Departments, and City Administrators",
];

export default function HomePage() {
  return (
    <div className="space-y-10">
      <section className="grid gap-6 lg:grid-cols-[1.1fr_0.9fr]">
        <Panel className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-slate-900 via-slate-800 to-slate-900 p-12 text-white shadow-2xl">

  {/* Background glow */}
  <div className="absolute -top-20 -right-20 h-72 w-72 rounded-full bg-civic-coral/20 blur-3xl" />
  <div className="absolute -bottom-24 -left-20 h-72 w-72 rounded-full bg-cyan-500/10 blur-3xl" />

  <div className="relative z-10">
    

    <h1 className="mt-6 max-w-xl font-[family-name:var(--font-display)] text-5xl font-bold leading-tight text-white">
      A smarter civic reporting loop for citizens, officers and city administrators.
    </h1>

    <p className="mt-6 max-w-2xl text-lg leading-8 text-slate-300">
      Report civic issues with photos, videos and voice. Gemini AI automatically
      categorizes complaints, detects duplicates, prioritizes emergencies and
      routes them to the correct department in real time.
    </p>

    <div className="mt-10 flex flex-wrap gap-4">
      <Link
        href="/citizen/report"
        className="rounded-full bg-civic-coral px-7 py-4 text-base font-semibold text-white transition hover:scale-105 hover:shadow-lg"
      >
        🚨 Report an Issue
      </Link>

      <Link
        href="/dashboard"
        className="rounded-full border border-slate-600 bg-slate-800/60 px-7 py-4 text-base font-semibold text-white transition hover:bg-slate-700"
      >
        Open Dashboard
      </Link>
    </div>
  </div>

</Panel>

        <div className="grid gap-6">
          {features.map((feature) => (
            <Panel key={feature} className="p-6">
              <p className="text-sm font-semibold uppercase tracking-[0.18em] text-civic-teal">Why it matters</p>
              <h2 className="mt-3 text-2xl font-semibold text-civic-ink">{feature}</h2>
            </Panel>
          ))}
        </div>
      </section>

      <section className="grid gap-8 lg:grid-cols-3">

  <Panel className="group relative overflow-hidden rounded-3xl border border-civic-border bg-white p-8 shadow-sm transition-all duration-300 hover:-translate-y-2 hover:shadow-2xl">
    <div className="mb-6 flex h-16 w-16 items-center justify-center rounded-2xl bg-civic-coral/10 text-3xl transition-all duration-300 group-hover:scale-110">
      📱
    </div>

    <h2 className="text-3xl font-bold text-civic-ink">
      Citizen Portal
    </h2>

    <p className="mt-4 leading-7 text-civic-slate">
      Report civic issues using photos, videos, voice, or live location.
      Track every complaint in real time, receive AI-powered updates,
      support existing issues, and stay informed until resolution.
    </p>

    <ul className="mt-6 space-y-3 text-sm text-civic-slate">
      <li>✓ AI Image & Voice Reporting</li>
      <li>✓ Smart Duplicate Merge</li>
      <li>✓ Live Issue Tracking</li>
      <li>✓ Emergency SOS</li>
      <li>✓ Community Support</li>
    </ul>
  </Panel>

  <Panel className="group relative overflow-hidden rounded-3xl border border-civic-border bg-white p-8 shadow-sm transition-all duration-300 hover:-translate-y-2 hover:shadow-2xl">
    <div className="mb-6 flex h-16 w-16 items-center justify-center rounded-2xl bg-civic-teal/10 text-3xl transition-all duration-300 group-hover:scale-110">
      🏛️
    </div>

    <h2 className="text-3xl font-bold text-civic-ink">
      Department Dashboard
    </h2>

    <p className="mt-4 leading-7 text-civic-slate">
      Departments receive AI-prioritized complaints, emergency alerts,
      duplicate-free reports, and real-time updates to resolve issues
      efficiently.
    </p>

    <ul className="mt-6 space-y-3 text-sm text-civic-slate">
      <li>✓ AI Priority Queue</li>
      <li>✓ Officer Assignment</li>
      <li>✓ Resolution Evidence</li>
      <li>✓ Emergency Queue</li>
      <li>✓ Timeline Updates</li>
    </ul>
  </Panel>

  <Panel className="group relative overflow-hidden rounded-3xl border border-civic-border bg-white p-8 shadow-sm transition-all duration-300 hover:-translate-y-2 hover:shadow-2xl">
    <div className="mb-6 flex h-16 w-16 items-center justify-center rounded-2xl bg-amber-100 text-3xl transition-all duration-300 group-hover:scale-110">
      📊
    </div>

    <h2 className="text-3xl font-bold text-civic-ink">
      Admin Control Center
    </h2>

    <p className="mt-4 leading-7 text-civic-slate">
      Monitor city-wide operations with live analytics, department
      performance, heatmaps, audit trails, and predictive insights for
      smarter governance.
    </p>

    <ul className="mt-6 space-y-3 text-sm text-civic-slate">
      <li>✓ City Analytics</li>
      <li>✓ Heatmaps & Risk Zones</li>
      <li>✓ Department Performance</li>
      <li>✓ Audit Logs</li>
      <li>✓ Predictive Insights</li>
    </ul>
  </Panel>

</section>
    </div>
  );
}
