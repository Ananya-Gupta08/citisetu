import { AuthGuard } from "@/components/guards/auth-guard";
import { IssueDetailClient } from "@/components/issues/issue-detail-client";

export default async function DepartmentIssuePage({ params }: { params: Promise<{ issueId: string }> }) {
  const { issueId } = await params;
  return (
    <AuthGuard allowDepartment>
      <IssueDetailClient issueId={issueId} departmentMode />
    </AuthGuard>
  );
}
