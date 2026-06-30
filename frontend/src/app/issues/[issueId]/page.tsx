import { AuthGuard } from "@/components/guards/auth-guard";
import { IssueDetailClient } from "@/components/issues/issue-detail-client";

export default async function IssuePage({ params }: { params: Promise<{ issueId: string }> }) {
  const { issueId } = await params;
  return (
    <AuthGuard>
      <IssueDetailClient issueId={issueId} />
    </AuthGuard>
  );
}
