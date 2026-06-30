export type RoleCode =
  | "citizen"
  | "admin"
  | "department_officer"
  | "department_head";

export type LanguageCode = "en" | "hi";

export interface ApiMeta {
  requestId?: string | null;
  nextCursor?: string | null;
}

export interface ApiEnvelope<T> {
  data: T;
  meta: ApiMeta;
}

export interface ApiErrorEnvelope {
  error: {
    code: string;
    message: string;
    details?: Record<string, unknown>;
  };
  meta?: ApiMeta;
}

export interface CityRef {
  id: string;
  name: string;
}

export interface SocietyRef {
  id: string;
  name: string;
}

export interface AuthRoleAssignment {
  role: RoleCode;
  scopeType: string;
  scopeId?: string | null;
}

export interface DepartmentMembership {
  departmentId: string;
  departmentName: string;
  membershipRole: RoleCode;
  designation?: string | null;
}

export interface AuthMeData {
  id: string;
  fullName: string;
  email: string;
  phone?: string | null;
  city: CityRef;
  society?: SocietyRef | null;
  primaryRole: RoleCode;
  roles: AuthRoleAssignment[];
  departmentMemberships: DepartmentMembership[];
}

export interface DepartmentRef {
  id: string;
  name: string;
}

export interface ReporterRef {
  id: string;
  fullName: string;
}

export interface IssueListItem {
  id: string;
  publicId: string;
  title: string;
  status: string;
  communityState: string;
  severity?: string | null;
  priorityScore: number;
  verificationCount: number;
  supportCount: number;
  evidenceCount: number;
  isEmergency: boolean;
  department?: DepartmentRef | null;
  reporter: ReporterRef;
  createdAt: string;
}

export interface IssueDetail extends IssueListItem {
  description: string;
  aiConfidence?: number | null;
  aiSummary?: string | null;
  emergencyType?: string | null;
  addressText: string;
  location: {
    latitude: number;
    longitude: number;
  };
  currentAssignment?: {
    departmentId: string;
    departmentName: string;
    officerUserId?: string | null;
    officerName?: string | null;
    status: string;
    assignedAt: string;
  } | null;
  latestResolution?: {
    id: string;
    notes: string;
    submittedAt: string;
    submittedBy: {
      id: string;
      fullName: string;
    };
  } | null;
  media: Array<{
    id: string;
    contextType: string;
    contextId?: string | null;
    mediaType: string;
    url: string;
    thumbnailUrl?: string | null;
    mimeType: string;
    sizeBytes: number;
    createdAt: string;
  }>;
  updatedAt: string;
}

export interface TimelineEntry {
  id: string;
  createdAt: string;
  type: string;
  subtype: string;
  message: string;
  actorName: string;
}

export interface IssueComment {
  id: string;
  user: {
    id: string;
    fullName: string;
  };
  message: string;
  createdAt: string;
  parentCommentId?: string | null;
}

export interface NotificationItem {
  id: string;
  eventType: string;
  title: string;
  message: string;
  channel: string;
  status: string;
  deepLink?: string | null;
  payload: Record<string, unknown>;
  readAt?: string | null;
  createdAt: string;
}

export interface CategoryItem {
  id: string;
  slug: string;
  name: string;
  description?: string | null;
}

export interface IssueTypeItem {
  id: string;
  categoryId: string;
  slug: string;
  name: string;
  description?: string | null;
  isActive: boolean;
}

export interface LocalityItem {
  id: string;
  cityId: string;
  name: string;
}

export interface SocietyItem {
  id: string;
  cityId: string;
  localityId?: string | null;
  name: string;
  address?: string | null;
  latitude?: number | string | null;
  longitude?: number | string | null;
}

export interface DepartmentItem {
  id: string;
  cityId: string;
  code: string;
  name: string;
  description?: string | null;
}

export interface DuplicateCandidate {
  issueId: string;
  publicId: string;
  title: string;
  status: string;
  priorityScore: number;
  supportCount: number;
  verificationCount: number;
  distanceMeters: number;
  combinedScore: number;
  imageSimilarity?: number | null;
  recommendedAction: string;
  previewMedia: Array<{ url: string }>;
}

export interface DuplicateReviewData {
  sessionId: string;
  status: string;
  predictedCategory?: { id: string; name: string } | null;
  predictedDepartment?: { id: string; name: string } | null;
  predictedSeverity?: string | null;
  aiConfidence?: number | null;
  isEmergencyCandidate: boolean;
  emergencyType?: string | null;
  emergencyConfidence?: number | null;
  analysisSummary?: string | null;
  candidates: DuplicateCandidate[];
}

export interface DepartmentDashboardData {
  department: {
    id: string;
    name: string;
    cityId: string;
    cityName: string;
  };
  queueTotals: Record<string, number>;
  openEmergencies: number;
  sla: {
    warningCount: number;
    breachedCount: number;
  };
  avgAgeHours: number;
  highPriorityIssues: IssueListItem[];
  lastIssueUpdatedAt?: string | null;
}

export interface EmergencyContactItem {
  displayName: string;
  phoneNumber: string;
  emergencyType?: string | null;
  description?: string | null;
}

export interface AdminSummaryData {
  scope: {
    cityId?: string | null;
  };
  totals: {
    totalIssues: number;
    activeIssues: number;
    resolvedIssues: number;
    openEmergencies: number;
    pendingNotifications: number;
    openEscalations: number;
    avgPriorityScore: number;
    lastIssueUpdatedAt?: string | null;
  };
  statusBreakdown: Array<{ status: string; issueCount: number }>;
  severityBreakdown: Array<{ severity: string; issueCount: number }>;
  topDepartments: Array<{
    departmentId: string;
    departmentName: string;
    cityId: string;
    cityName: string;
    totalIssues: number;
    activeIssues: number;
    inProgressIssues: number;
    resolvedIssues: number;
    openEmergencyIssues: number;
    avgAgeHours: number;
    avgRating: number;
    lastIssueUpdatedAt?: string | null;
  }>;
}
