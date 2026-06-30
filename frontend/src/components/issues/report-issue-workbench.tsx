"use client";

import { useEffect, useState } from "react";

import { apiGetCached, apiPost, ApiClientError, uploadFileToStorage } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { env } from "@/lib/env";
import { useLanguage } from "@/lib/language-context";
import type {
  CategoryItem,
  CityRef,
  DepartmentItem,
  DuplicateReviewData,
  EmergencyContactItem,
  IssueListItem,
  LocalityItem,
  SocietyItem,
} from "@/lib/types";
import { GoogleMapPanel } from "@/components/maps/google-map-panel";
import { MapPicker } from "@/components/maps/map-picker";
import { VoiceReporter } from "@/components/voice/voice-reporter";
import { LoadingView } from "@/components/ui/loading-view";
import { Panel } from "@/components/ui/panel";
import { StatusPill } from "@/components/ui/status-pill";

interface SessionCreateResponse {
  sessionId: string;
  status: string;
}

interface UploadUrlResponse {
  uploadUrl: string;
  storagePath: string;
  expiresAt: string;
}

interface CompleteMediaResponse {
  mediaId: string;
  storageBucket: string;
  storagePath: string;
  mediaType: string;
  idempotent: boolean;
}

interface AnalyzeResponse {
  sessionId: string;
  status: string;
  predictedDepartmentId?: string | null;
  predictedCategoryId?: string | null;
  predictedSeverity?: string | null;
  aiConfidence?: number | null;
  isEmergencyCandidate?: boolean;
  emergencyType?: string | null;
  aiSummary?: string | null;
}

interface FinalizeResponse {
  issueId: string;
  publicId: string;
  status: string;
  isEmergency: boolean;
}

interface NearbyIssue extends IssueListItem {
  distanceMeters?: number;
  location?: {
    latitude: number;
    longitude: number;
  };
}

export function ReportIssueWorkbench() {
  const { profile, sessionHeaders, accessToken } = useAuth();
  const { t } = useLanguage();
  const [cities, setCities] = useState<CityRef[]>([]);
  const [categories, setCategories] = useState<CategoryItem[]>([]);
  const [localities, setLocalities] = useState<LocalityItem[]>([]);
  const [societies, setSocieties] = useState<SocietyItem[]>([]);
  const [departments, setDepartments] = useState<DepartmentItem[]>([]);
  const [emergencyContacts, setEmergencyContacts] = useState<EmergencyContactItem[]>([]);
  const [loadingReferenceData, setLoadingReferenceData] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [resultMessage, setResultMessage] = useState<string | null>(null);
  const [sessionId, setSessionId] = useState<string | null>(null);
  const [issueId, setIssueId] = useState<string | null>(null);
  const [analyzeResult, setAnalyzeResult] = useState<AnalyzeResponse | null>(null);
  const [duplicateReview, setDuplicateReview] = useState<DuplicateReviewData | null>(null);
  const [selectedFiles, setSelectedFiles] = useState<File[]>([]);
  const [nearbyIssues, setNearbyIssues] = useState<NearbyIssue[]>([]);
  const [loadingNearbyIssues, setLoadingNearbyIssues] = useState(false);
  const [form, setForm] = useState({
    title: "",
    description: "",
    cityId: profile?.city.id ?? "",
    localityId: "",
    societyId: profile?.society?.id ?? "",
    addressText: "",
    latitude: 28.4595,
    longitude: 77.0266,
  });
  const effectiveCityId = form.cityId || profile?.city.id || "";
  const effectiveSocietyId =
    form.societyId || (effectiveCityId === profile?.city.id ? profile?.society?.id ?? "" : "");

  useEffect(() => {
    let cancelled = false;
    async function loadReferenceData() {
      setLoadingReferenceData(true);
      try {
        const [citiesResponse, categoriesResponse] = await Promise.all([
          apiGetCached<CityRef[]>("/master/cities", sessionHeaders, { ttlMs: 300_000 }),
          apiGetCached<CategoryItem[]>("/master/categories", sessionHeaders, { ttlMs: 300_000 }),
        ]);
        if (!cancelled) {
          setCities(citiesResponse.data);
          setCategories(categoriesResponse.data);
        }
      } catch (caught) {
        if (!cancelled) {
          setError(caught instanceof ApiClientError ? caught.message : "Unable to load master data.");
        }
      } finally {
        if (!cancelled) {
          setLoadingReferenceData(false);
        }
      }
    }
    void loadReferenceData();
    return () => {
      cancelled = true;
    };
  }, [sessionHeaders]);

  useEffect(() => {
    let cancelled = false;
    async function loadGeoData() {
      if (!effectiveCityId) {
        return;
      }
      try {
        const [localitiesResponse, societiesResponse, departmentsResponse, contactsResponse] = await Promise.all([
          apiGetCached<LocalityItem[]>(`/master/localities?cityId=${effectiveCityId}`, sessionHeaders, { ttlMs: 300_000 }),
          apiGetCached<SocietyItem[]>(`/master/societies?cityId=${effectiveCityId}`, sessionHeaders, { ttlMs: 300_000 }),
          apiGetCached<DepartmentItem[]>(`/master/departments?cityId=${effectiveCityId}`, sessionHeaders, { ttlMs: 300_000 }),
          apiGetCached<EmergencyContactItem[]>(`/cities/${effectiveCityId}/emergency-contacts`, sessionHeaders, { ttlMs: 300_000 }),
        ]);
        if (!cancelled) {
          setLocalities(localitiesResponse.data);
          setSocieties(societiesResponse.data);
          setDepartments(departmentsResponse.data);
          setEmergencyContacts(contactsResponse.data);
        }
      } catch (caught) {
        if (!cancelled) {
          setError(caught instanceof ApiClientError ? caught.message : "Unable to load location data.");
        }
      }
    }
    void loadGeoData();
    return () => {
      cancelled = true;
    };
  }, [effectiveCityId, sessionHeaders]);

  const predictedDepartmentName = (() => {
    const predictedDepartmentId = analyzeResult?.predictedDepartmentId ?? duplicateReview?.predictedDepartment?.id;
    if (!predictedDepartmentId) {
      return duplicateReview?.predictedDepartment?.name ?? null;
    }
    return departments.find((department) => department.id === predictedDepartmentId)?.name ?? duplicateReview?.predictedDepartment?.name ?? null;
  })();

  const predictedCategoryName = (() => {
    const predictedCategoryId = analyzeResult?.predictedCategoryId ?? duplicateReview?.predictedCategory?.id;
    if (!predictedCategoryId) {
      return duplicateReview?.predictedCategory?.name ?? null;
    }
    return categories.find((category) => category.id === predictedCategoryId)?.name ?? duplicateReview?.predictedCategory?.name ?? null;
  })();

  useEffect(() => {
    let cancelled = false;
    let timeoutId: ReturnType<typeof setTimeout> | undefined;

    async function loadNearbyIssues() {
      if (!sessionHeaders || !Number.isFinite(form.latitude) || !Number.isFinite(form.longitude)) {
        if (!cancelled) {
          setNearbyIssues([]);
          setLoadingNearbyIssues(false);
        }
        return;
      }

      setLoadingNearbyIssues(true);
      try {
        const response = await apiGetCached<NearbyIssue[]>(
          `/issues/nearby?latitude=${form.latitude}&longitude=${form.longitude}&radiusMeters=1000`,
          sessionHeaders,
          { ttlMs: 5_000 },
        );
        if (!cancelled) {
          setNearbyIssues(response.data);
        }
      } catch (caught) {
        if (!cancelled) {
          setNearbyIssues([]);
          setError((current) => current ?? (caught instanceof ApiClientError ? caught.message : "Unable to load nearby issues."));
        }
      } finally {
        if (!cancelled) {
          setLoadingNearbyIssues(false);
        }
      }
    }

    timeoutId = setTimeout(() => {
      void loadNearbyIssues();
    }, 250);
    return () => {
      cancelled = true;
      if (timeoutId) {
        clearTimeout(timeoutId);
      }
    };
  }, [form.latitude, form.longitude, sessionHeaders]);

  async function uploadEvidence(nextSessionId: string) {
    for (const file of selectedFiles) {
      const uploadUrlResponse = await apiPost<UploadUrlResponse, { fileName: string; mimeType: string; sizeBytes: number }>(
        `/report-sessions/${nextSessionId}/media/upload-url`,
        {
          fileName: file.name,
          mimeType: file.type,
          sizeBytes: file.size,
        },
        sessionHeaders,
      );
      await uploadFileToStorage(
        uploadUrlResponse.data.uploadUrl,
        file,
        accessToken ? { token: accessToken } : undefined,
        env.supabaseAnonKey || undefined,
      );
      const mediaType = file.type.startsWith("video/")
        ? "video"
        : file.type.startsWith("image/")
          ? "image"
          : "document";
      await apiPost<CompleteMediaResponse, Record<string, unknown>>(
        `/report-sessions/${nextSessionId}/media/complete`,
        {
          storageBucket: "issue-evidence",
          storagePath: uploadUrlResponse.data.storagePath,
          mediaType,
          mimeType: file.type || "application/octet-stream",
          sizeBytes: file.size,
        },
        sessionHeaders,
      );
    }
  }

  async function handleSubmit() {
    if (!sessionHeaders) {
      setError("Please login before reporting an issue.");
      return;
    }
    setSubmitting(true);
    setError(null);
    setResultMessage(null);
    setDuplicateReview(null);
    try {
      const createResponse = await apiPost<SessionCreateResponse, Record<string, unknown>>(
        "/report-sessions",
        {
          title: form.title,
          description: form.description,
          cityId: effectiveCityId,
          localityId: form.localityId || null,
          societyId: effectiveSocietyId || null,
          addressText: form.addressText,
          latitude: form.latitude,
          longitude: form.longitude,
        },
        sessionHeaders,
      );
      const nextSessionId = createResponse.data.sessionId;
      setSessionId(nextSessionId);

      if (selectedFiles.length) {
        await uploadEvidence(nextSessionId);
      }

      const analyzeResponse = await apiPost<AnalyzeResponse, Record<string, never>>(
        `/report-sessions/${nextSessionId}/analyze`,
        {},
        sessionHeaders,
      );
      setAnalyzeResult(analyzeResponse.data);

      const duplicateResponse = await apiGetCached<DuplicateReviewData>(
        `/report-sessions/${nextSessionId}/duplicate-candidates`,
        sessionHeaders,
        { ttlMs: 5_000, force: true },
      );
      setDuplicateReview(duplicateResponse.data);

      if (!duplicateResponse.data.candidates.length) {
        const finalizeResponse = await apiPost<FinalizeResponse, Record<string, never>>(
          `/report-sessions/${nextSessionId}/finalize`,
          {},
          sessionHeaders,
        );
        setIssueId(finalizeResponse.data.issueId);
        setResultMessage(`Issue ${finalizeResponse.data.publicId} created successfully.`);
      }
    } catch (caught) {
      setError(caught instanceof ApiClientError ? caught.message : "Issue submission failed.");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleDuplicateAction(action: string, targetIssueId: string) {
    if (!sessionHeaders || !sessionId) {
      return;
    }
    if (
      action === "continue_new_issue" &&
      typeof window !== "undefined" &&
      !window.confirm("A similar issue already exists nearby. Create a separate issue only if this is truly different?")
    ) {
      return;
    }
    setSubmitting(true);
    setError(null);
    try {
      await apiPost<{ result: string; targetIssueId: string }, Record<string, unknown>>(
        `/report-sessions/${sessionId}/merge-actions`,
        {
          targetIssueId,
          action,
          notes: form.description,
        },
        sessionHeaders,
      );

      if (action === "continue_new_issue") {
        const finalizeResponse = await apiPost<FinalizeResponse, Record<string, never>>(
          `/report-sessions/${sessionId}/finalize`,
          {},
          sessionHeaders,
        );
        setIssueId(finalizeResponse.data.issueId);
        setResultMessage(`Separate issue ${finalizeResponse.data.publicId} created.`);
      } else {
        setIssueId(targetIssueId);
        setResultMessage("Your support and evidence were merged into the existing issue.");
      }
    } catch (caught) {
      setError(caught instanceof ApiClientError ? caught.message : "Duplicate action failed.");
    } finally {
      setSubmitting(false);
    }
  }

  if (loadingReferenceData) {
    return <LoadingView label="Loading report workspace..." />;
  }

  return (
    <div className="grid gap-6 xl:grid-cols-[1.3fr_0.7fr]">
      <Panel className="space-y-6">
        <div>
          <p className="text-xs font-black uppercase tracking-[0.24em] text-civic-teal">Citizen intake</p>
          <h2 className="mt-3 text-3xl font-semibold text-civic-ink">Capture the issue once. Let the system route the rest.</h2>
          <p className="mt-3 max-w-3xl text-sm text-civic-slate">
            This flow uses the live report-session APIs, Redis-backed AI workflow, Supabase-backed storage, and Smart Duplicate Merge.
          </p>
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <label className="space-y-2 text-sm font-medium text-civic-ink">
            Title
            <input
              value={form.title}
              onChange={(event) => setForm((current) => ({ ...current, title: event.target.value }))}
              className="w-full rounded-2xl border border-civic-slate/20 bg-white px-4 py-3 outline-none"
              placeholder="Large pothole near Gate 2"
            />
          </label>
          <label className="space-y-2 text-sm font-medium text-civic-ink">
            Address
            <input
              value={form.addressText}
              onChange={(event) => setForm((current) => ({ ...current, addressText: event.target.value }))}
              className="w-full rounded-2xl border border-civic-slate/20 bg-white px-4 py-3 outline-none"
              placeholder="Gate 2, Palm Heights, Sector 56"
            />
          </label>
        </div>

        <label className="space-y-2 text-sm font-medium text-civic-ink">
          Description
          <textarea
            value={form.description}
            onChange={(event) => setForm((current) => ({ ...current, description: event.target.value }))}
            rows={5}
            className="w-full rounded-3xl border border-civic-slate/20 bg-white px-4 py-3 outline-none"
            placeholder="Describe what is happening, how urgent it is, and how people are affected."
          />
        </label>

        <VoiceReporter
          onTranscript={(transcript) =>
            setForm((current) => ({
              ...current,
              description: transcript || current.description,
            }))
          }
        />

        <div className="grid gap-4 sm:grid-cols-3">
          <label className="space-y-2 text-sm font-medium text-civic-ink">
            City
            <select
              value={effectiveCityId}
              onChange={(event) => setForm((current) => ({ ...current, cityId: event.target.value, localityId: "", societyId: "" }))}
              className="w-full rounded-2xl border border-civic-slate/20 bg-white px-4 py-3 outline-none"
            >
              <option value="">Select city</option>
              {cities.map((city) => (
                <option key={city.id} value={city.id}>
                  {city.name}
                </option>
              ))}
            </select>
          </label>
          <label className="space-y-2 text-sm font-medium text-civic-ink">
            Locality
            <select
              value={form.localityId}
              onChange={(event) => setForm((current) => ({ ...current, localityId: event.target.value }))}
              className="w-full rounded-2xl border border-civic-slate/20 bg-white px-4 py-3 outline-none"
            >
              <option value="">Select locality</option>
              {localities.map((locality) => (
                <option key={locality.id} value={locality.id}>
                  {locality.name}
                </option>
              ))}
            </select>
          </label>
          <label className="space-y-2 text-sm font-medium text-civic-ink">
            Society
            <select
              value={effectiveSocietyId}
              onChange={(event) => setForm((current) => ({ ...current, societyId: event.target.value }))}
              className="w-full rounded-2xl border border-civic-slate/20 bg-white px-4 py-3 outline-none"
            >
              <option value="">Select society</option>
              {societies.map((society) => (
                <option key={society.id} value={society.id}>
                  {society.name}
                </option>
              ))}
            </select>
          </label>
        </div>

        <label className="space-y-2 text-sm font-medium text-civic-ink">
          Upload evidence
          <input
            multiple
            type="file"
            accept="image/*,video/*,.pdf,.doc,.docx"
            onChange={(event) => setSelectedFiles(Array.from(event.target.files ?? []))}
            className="w-full rounded-2xl border border-dashed border-civic-slate/30 bg-white px-4 py-3"
          />
        </label>
        {selectedFiles.length ? (
          <div className="rounded-3xl bg-civic-sand/80 p-4 text-sm text-civic-slate">
            {selectedFiles.map((file) => (
              <div key={`${file.name}-${file.size}`} className="flex items-center justify-between border-b border-civic-slate/10 py-2 last:border-b-0">
                <span>{file.name}</span>
                <span>{Math.round(file.size / 1024)} KB</span>
              </div>
            ))}
          </div>
        ) : null}

        <MapPicker
          latitude={form.latitude}
          longitude={form.longitude}
          onChange={(coords) =>
            setForm((current) => ({
              ...current,
              latitude: coords.latitude,
              longitude: coords.longitude,
            }))
          }
        />

        <button
          type="button"
          onClick={() => void handleSubmit()}
          disabled={submitting}
          className="w-full rounded-full bg-civic-coral px-6 py-4 text-base font-semibold text-white disabled:cursor-not-allowed disabled:opacity-70"
        >
          {submitting ? "Processing live workflow..." : "Submit to FastAPI + Supabase + Gemini"}
        </button>
      </Panel>

      <div className="space-y-6">
        <Panel className="space-y-4">
          <p className="text-xs font-black uppercase tracking-[0.24em] text-civic-teal">AI triage</p>
          {analyzeResult ? (
            <>
              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <p className="text-xs uppercase tracking-[0.18em] text-civic-slate">Severity</p>
                  <StatusPill value={duplicateReview?.predictedSeverity ?? analyzeResult.predictedSeverity ?? "pending"} />
                </div>
                <div>
                  <p className="text-xs uppercase tracking-[0.18em] text-civic-slate">Confidence</p>
                  <p className="mt-2 text-lg font-semibold text-civic-ink">{(duplicateReview?.aiConfidence ?? analyzeResult.aiConfidence ?? 0).toFixed(1)}%</p>
                </div>
                <div>
                  <p className="text-xs uppercase tracking-[0.18em] text-civic-slate">Category</p>
                  <p className="mt-2 text-base font-semibold text-civic-ink">{predictedCategoryName ?? "Detected via backend"}</p>
                </div>
                <div>
                  <p className="text-xs uppercase tracking-[0.18em] text-civic-slate">Department</p>
                  <p className="mt-2 text-base font-semibold text-civic-ink">{predictedDepartmentName ?? "Routing pending"}</p>
                </div>
              </div>
              <div className="rounded-3xl bg-civic-mist/60 p-4 text-sm text-civic-slate">
                {duplicateReview?.analysisSummary ?? analyzeResult.aiSummary ?? "Analysis completed."}
              </div>
              {duplicateReview?.isEmergencyCandidate ? (
                <div className="rounded-3xl border border-rose-200 bg-rose-50 p-4">
                  <p className="text-sm font-semibold text-rose-800">Emergency workflow triggered</p>
                  <p className="mt-2 text-sm text-rose-700">
                    Hazard type: {duplicateReview.emergencyType ?? analyzeResult.emergencyType ?? "critical public safety"}
                  </p>
                  {emergencyContacts.length ? (
                    <ul className="mt-3 space-y-2 text-sm text-rose-700">
                      {emergencyContacts.map((contact) => (
                        <li key={`${contact.displayName}-${contact.phoneNumber}`}>
                          {contact.displayName}: {contact.phoneNumber}
                        </li>
                      ))}
                    </ul>
                  ) : null}
                </div>
              ) : null}
            </>
          ) : (
            <p className="text-sm text-civic-slate">{submitting ? t("analyzing") : "Upload evidence and submit the report to see live AI classification."}</p>
          )}
        </Panel>

        <Panel className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div>
              <p className="text-xs font-black uppercase tracking-[0.24em] text-civic-teal">Nearby issues</p>
              <p className="mt-2 text-sm text-civic-slate">
                The live nearby-issues API helps citizens see related reports before creating another one.
              </p>
            </div>
            <p className="text-sm text-civic-slate">{loadingNearbyIssues ? "Refreshing..." : `${nearbyIssues.length} found within 1 km`}</p>
          </div>
          {env.googleMapsApiKey ? (
            <GoogleMapPanel
              center={{ lat: form.latitude, lng: form.longitude }}
              markers={[
                { id: "selected-location", title: "Selected location", lat: form.latitude, lng: form.longitude },
                ...nearbyIssues
                  .filter((issue) => issue.location)
                  .map((issue) => ({
                    id: issue.id,
                    title: issue.title,
                    lat: issue.location!.latitude,
                    lng: issue.location!.longitude,
                  })),
              ]}
            />
          ) : (
            <p className="rounded-3xl border border-dashed border-civic-slate/20 bg-white/60 p-4 text-sm text-civic-slate">
              Add `NEXT_PUBLIC_GOOGLE_MAPS_API_KEY` to display nearby issue markers on the map.
            </p>
          )}
          {nearbyIssues.length ? (
            <div className="space-y-3">
              {nearbyIssues.slice(0, 4).map((issue) => (
                <div key={issue.id} className="rounded-3xl bg-civic-sand/70 p-4">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <p className="text-xs font-black uppercase tracking-[0.22em] text-civic-teal">{issue.publicId}</p>
                      <p className="mt-1 text-base font-semibold text-civic-ink">{issue.title}</p>
                    </div>
                    <StatusPill value={issue.status} />
                  </div>
                  <p className="mt-2 text-sm text-civic-slate">
                    {issue.distanceMeters ? `${issue.distanceMeters.toFixed(0)}m away` : "Nearby"} / Supports {issue.supportCount} / Verifications {issue.verificationCount}
                  </p>
                </div>
              ))}
            </div>
          ) : (
            <p className="text-sm text-civic-slate">No nearby issues found for the selected location.</p>
          )}
        </Panel>

        {duplicateReview?.candidates.length ? (
          <Panel className="space-y-4">
            <p className="text-xs font-black uppercase tracking-[0.24em] text-civic-coral">Smart Duplicate Merge</p>
            <p className="text-sm text-civic-slate">
              This issue already exists nearby. Choose how to strengthen the existing case before creating a separate report.
            </p>
            <div className="space-y-4">
              {duplicateReview.candidates.map((candidate) => (
                <div key={candidate.issueId} className="rounded-3xl border border-civic-slate/10 bg-civic-sand/70 p-4">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <p className="text-xs uppercase tracking-[0.18em] text-civic-slate">{candidate.publicId}</p>
                      <h3 className="mt-1 text-lg font-semibold text-civic-ink">{candidate.title}</h3>
                    </div>
                    <StatusPill value={candidate.status} />
                  </div>
                  <p className="mt-3 text-sm text-civic-slate">
                    Score {candidate.combinedScore.toFixed(1)} / {candidate.distanceMeters.toFixed(0)}m away / Supports {candidate.supportCount}
                  </p>
                  <div className="mt-4 grid gap-2 sm:grid-cols-2">
                    <button type="button" onClick={() => void handleDuplicateAction("support_existing", candidate.issueId)} className="rounded-full bg-civic-ink px-4 py-3 text-sm font-semibold text-white">
                      {t("supportExisting")}
                    </button>
                    <button type="button" onClick={() => void handleDuplicateAction("add_photos", candidate.issueId)} className="rounded-full border border-civic-slate/20 px-4 py-3 text-sm font-semibold text-civic-ink">
                      {t("addMorePhotos")}
                    </button>
                    <button type="button" onClick={() => void handleDuplicateAction("add_camera_angle", candidate.issueId)} className="rounded-full border border-civic-slate/20 px-4 py-3 text-sm font-semibold text-civic-ink">
                      {t("addCameraAngle")}
                    </button>
                    <button type="button" onClick={() => void handleDuplicateAction("add_evidence", candidate.issueId)} className="rounded-full border border-civic-slate/20 px-4 py-3 text-sm font-semibold text-civic-ink">
                      {t("addAdditionalEvidence")}
                    </button>
                    <button type="button" onClick={() => void handleDuplicateAction("continue_new_issue", candidate.issueId)} className="rounded-full bg-civic-coral px-4 py-3 text-sm font-semibold text-white">
                      {t("createSeparateReport")}
                    </button>
                  </div>
                </div>
              ))}
            </div>
          </Panel>
        ) : null}

        {error ? <Panel className="border-rose-200 bg-rose-50 text-sm text-rose-700">{error}</Panel> : null}
        {resultMessage ? <Panel className="border-emerald-200 bg-emerald-50 text-sm text-emerald-800">{resultMessage}</Panel> : null}
        {issueId ? (
          <Panel>
            <a href={`/issues/${issueId}`} className="text-sm font-semibold text-civic-teal underline">
              Open the created issue detail
            </a>
          </Panel>
        ) : null}
      </div>
    </div>
  );
}
