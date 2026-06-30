import { AuthGuard } from "@/components/guards/auth-guard";
import { ReportIssueWorkbench } from "@/components/issues/report-issue-workbench";

export default function CitizenReportPage() {
  return (
    <AuthGuard>
      <ReportIssueWorkbench />
    </AuthGuard>
  );
}
