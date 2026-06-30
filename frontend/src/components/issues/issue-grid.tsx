import Link from "next/link";

import type { IssueListItem } from "@/lib/types";
import { formatDateTime, formatRelativePriority } from "@/lib/utils";
import { Panel } from "@/components/ui/panel";
import { StatusPill } from "@/components/ui/status-pill";

export function IssueGrid({
  issues,
  baseHref = "/issues",
}: {
  issues: IssueListItem[];
  baseHref?: string;
}) {
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      {issues.map((issue) => (
        <Panel key={issue.id} className="p-5">
          <div className="flex flex-wrap items-start justify-between gap-3">
            <div>
              <p className="text-xs font-bold uppercase tracking-[0.22em] text-civic-teal">{issue.publicId}</p>
              <h3 className="mt-2 text-xl font-semibold text-civic-ink">{issue.title}</h3>
            </div>
            <StatusPill value={issue.status} />
          </div>
          <div className="mt-4 grid gap-3 text-sm text-civic-slate sm:grid-cols-2">
            <div>Priority: {formatRelativePriority(issue.priorityScore)}</div>
            <div>Severity: {issue.severity ?? "Pending"}</div>
            <div>Supports: {issue.supportCount}</div>
            <div>Verifications: {issue.verificationCount}</div>
            <div>Evidence: {issue.evidenceCount}</div>
            <div>Created: {formatDateTime(issue.createdAt)}</div>
          </div>
          <div className="mt-5 flex items-center justify-between">
            <p className="text-sm text-civic-slate">{issue.department?.name ?? "Department pending"}</p>
            <Link href={`${baseHref}/${issue.id}`} className="rounded-full bg-civic-ink px-4 py-2 text-sm font-semibold text-white">
              Open Issue
            </Link>
          </div>
        </Panel>
      ))}
    </div>
  );
}
