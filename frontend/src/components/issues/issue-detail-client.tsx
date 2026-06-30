"use client";

import Image from "next/image";
import { useState } from "react";

import { apiGet, apiPost, ApiClientError } from "@/lib/api";
import { useApiResource } from "@/hooks/use-api-resource";
import { useAuth } from "@/lib/auth-context";
import type { DepartmentItem, IssueComment, IssueDetail, TimelineEntry } from "@/lib/types";
import { GoogleMapPanel } from "@/components/maps/google-map-panel";
import { EmptyView } from "@/components/ui/empty-view";
import { LoadingView } from "@/components/ui/loading-view";
import { Panel } from "@/components/ui/panel";
import { StatusPill } from "@/components/ui/status-pill";
import { formatDateTime, formatRelativePriority } from "@/lib/utils";

export function IssueDetailClient({
  issueId,
  departmentMode = false,
}: {
  issueId: string;
  departmentMode?: boolean;
}) {
  const { profile, sessionHeaders } = useAuth();
  const [error, setError] = useState<string | null>(null);
  const [message, setMessage] = useState<string | null>(null);
  const [comment, setComment] = useState("");
  const [transferDepartmentId, setTransferDepartmentId] = useState("");
  const [statusForm, setStatusForm] = useState({ status: "in_progress", message: "" });
  const [resolutionNotes, setResolutionNotes] = useState("");
  const [rating, setRating] = useState(5);
  const [ratingFeedback, setRatingFeedback] = useState("");
  const [confirmationFeedback, setConfirmationFeedback] = useState("");
  const issueResource = useApiResource<IssueDetail>(sessionHeaders ? `/issues/${issueId}` : null);
  const timelineResource = useApiResource<TimelineEntry[]>(sessionHeaders ? `/issues/${issueId}/timeline` : null);
  const commentsResource = useApiResource<IssueComment[]>(sessionHeaders ? `/issues/${issueId}/comments` : null);
  const departmentsResource = useApiResource<DepartmentItem[]>(
    profile?.city.id ? `/master/departments?cityId=${profile.city.id}` : null,
  );
  const issue = issueResource.data;
  const timeline = timelineResource.data ?? [];
  const comments = commentsResource.data ?? [];
  const departments = departmentsResource.data ?? [];
  const loading =
    issueResource.loading ||
    timelineResource.loading ||
    commentsResource.loading ||
    departmentsResource.loading;
  const resourceError =
    issueResource.error ||
    timelineResource.error ||
    commentsResource.error ||
    departmentsResource.error ||
    null;

  async function runAction(action: () => Promise<void>, successMessage: string) {
    setMessage(null);
    setError(null);
    try {
      await action();
      issueResource.reload();
      timelineResource.reload();
      commentsResource.reload();
      departmentsResource.reload();
      setMessage(successMessage);
    } catch (caught) {
      setError(caught instanceof ApiClientError ? caught.message : "Action failed.");
    }
  }

  if (loading) {
    return <LoadingView label="Loading issue detail..." />;
  }

  if (!issue) {
    return (
      <EmptyView
        title="Issue not found"
        body={resourceError ?? "The requested issue could not be loaded from the backend."}
      />
    );
  }

  const canConfirm = profile?.id === issue.reporter.id && issue.status === "resolution_submitted" && issue.latestResolution;
  const canRate = profile?.id === issue.reporter.id && issue.status === "resolved" && issue.latestResolution;

  return (
    <div className="space-y-6">
      <Panel>
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <p className="text-xs font-black uppercase tracking-[0.24em] text-civic-teal">{issue.publicId}</p>
            <h1 className="mt-3 text-3xl font-semibold text-civic-ink">{issue.title}</h1>
            <p className="mt-3 max-w-3xl text-sm text-civic-slate">{issue.description}</p>
          </div>
          <div className="space-y-3 text-right">
            <StatusPill value={issue.status} />
            <p className="text-sm text-civic-slate">{formatRelativePriority(issue.priorityScore)}</p>
          </div>
        </div>

        <div className="mt-6 grid gap-4 lg:grid-cols-3">
          <div className="rounded-3xl bg-civic-sand/70 p-4">
            <p className="text-xs uppercase tracking-[0.18em] text-civic-slate">Routing</p>
            <p className="mt-2 text-base font-semibold text-civic-ink">{issue.department?.name ?? "Pending assignment"}</p>
            <p className="mt-2 text-sm text-civic-slate">{issue.addressText}</p>
          </div>
          <div className="rounded-3xl bg-civic-mist/60 p-4">
            <p className="text-xs uppercase tracking-[0.18em] text-civic-slate">AI summary</p>
            <p className="mt-2 text-sm text-civic-slate">{issue.aiSummary ?? "No AI summary available."}</p>
            <p className="mt-3 text-sm font-semibold text-civic-ink">
              Confidence {issue.aiConfidence?.toFixed(1) ?? "N/A"}%
            </p>
          </div>
          <div className="rounded-3xl bg-white p-4">
            <p className="text-xs uppercase tracking-[0.18em] text-civic-slate">Community signal</p>
            <p className="mt-2 text-sm text-civic-slate">
              {issue.supportCount} supports / {issue.verificationCount} verifications / {issue.evidenceCount} evidence files
            </p>
            {issue.latestResolution ? (
              <p className="mt-3 text-sm text-civic-slate">
                Latest resolution by {issue.latestResolution.submittedBy.fullName} on{" "}
                {formatDateTime(issue.latestResolution.submittedAt)}
              </p>
            ) : null}
          </div>
        </div>
      </Panel>

      <div className="grid gap-6 xl:grid-cols-[1.2fr_0.8fr]">
        <div className="space-y-6">
          <Panel>
            <h2 className="text-xl font-semibold text-civic-ink">Location</h2>
            <div className="mt-4">
              <GoogleMapPanel
                center={{ lat: issue.location.latitude, lng: issue.location.longitude }}
                markers={[
                  {
                    id: issue.id,
                    title: issue.title,
                    lat: issue.location.latitude,
                    lng: issue.location.longitude,
                  },
                ]}
              />
            </div>
          </Panel>

          <Panel>
            <h2 className="text-xl font-semibold text-civic-ink">Evidence</h2>
            {issue.media.length ? (
              <div className="mt-4 grid gap-4 sm:grid-cols-2">
                {issue.media.map((item) => (
                  <div key={item.id} className="overflow-hidden rounded-3xl border border-civic-slate/10">
                    {item.mediaType === "image" ? (
                      <Image
                        src={item.url}
                        alt={item.mimeType}
                        width={640}
                        height={400}
                        className="h-48 w-full object-cover"
                      />
                    ) : (
                      <div className="flex h-48 items-center justify-center bg-civic-ink text-sm font-semibold text-white">
                        {item.mediaType.toUpperCase()}
                      </div>
                    )}
                    <div className="p-4 text-sm text-civic-slate">
                      <p>{item.contextType}</p>
                      <p className="mt-1">{item.mimeType}</p>
                    </div>
                  </div>
                ))}
              </div>
            ) : (
              <div className="mt-4">
                <EmptyView title="No evidence yet" body="This issue does not have registered evidence media." />
              </div>
            )}
          </Panel>

          <Panel>
            <h2 className="text-xl font-semibold text-civic-ink">Comments</h2>
            <div className="mt-4 space-y-4">
              {comments.map((entry) => (
                <div key={entry.id} className="rounded-3xl bg-civic-sand/60 p-4">
                  <div className="flex items-center justify-between">
                    <p className="font-semibold text-civic-ink">{entry.user.fullName}</p>
                    <p className="text-xs uppercase tracking-[0.18em] text-civic-slate">{formatDateTime(entry.createdAt)}</p>
                  </div>
                  <p className="mt-2 text-sm text-civic-slate">{entry.message}</p>
                </div>
              ))}
            </div>
            <div className="mt-4 space-y-3">
              <textarea
                value={comment}
                onChange={(event) => setComment(event.target.value)}
                rows={3}
                className="w-full rounded-3xl border border-civic-slate/20 bg-white px-4 py-3 outline-none"
                placeholder="Add a field update or clarification."
              />
              <button
                type="button"
                onClick={() =>
                  void runAction(
                    async () => {
                      await apiPost(`/issues/${issue.id}/comments`, { message: comment, parentCommentId: null }, sessionHeaders);
                      setComment("");
                    },
                    "Comment added.",
                  )
                }
                className="rounded-full bg-civic-ink px-4 py-2 text-sm font-semibold text-white"
              >
                Post comment
              </button>
            </div>
          </Panel>
        </div>

        <div className="space-y-6">
          {departmentMode ? (
            <Panel className="space-y-4">
              <h2 className="text-xl font-semibold text-civic-ink">Department actions</h2>
              <div className="space-y-3">
                <select
                  value={statusForm.status}
                  onChange={(event) => setStatusForm((current) => ({ ...current, status: event.target.value }))}
                  className="w-full rounded-2xl border border-civic-slate/20 bg-white px-4 py-3 outline-none"
                >
                  <option value="triaged">Triaged</option>
                  <option value="assigned">Assigned</option>
                  <option value="in_progress">In progress</option>
                  <option value="resolution_submitted">Resolution submitted</option>
                  <option value="archived">Archived</option>
                </select>
                <textarea
                  value={statusForm.message}
                  onChange={(event) => setStatusForm((current) => ({ ...current, message: event.target.value }))}
                  rows={3}
                  className="w-full rounded-3xl border border-civic-slate/20 bg-white px-4 py-3 outline-none"
                  placeholder="Add an operational note."
                />
                <button
                  type="button"
                  onClick={() =>
                    void runAction(
                      async () => {
                        await apiPost(`/issues/${issue.id}/status`, statusForm, sessionHeaders);
                      },
                      "Issue status updated.",
                    )
                  }
                  className="w-full rounded-full bg-civic-teal px-4 py-3 text-sm font-semibold text-white"
                >
                  Update status
                </button>
              </div>

              <div className="space-y-3 rounded-3xl bg-civic-mist/50 p-4">
                <p className="text-sm font-semibold text-civic-ink">Transfer issue</p>
                <select
                  value={transferDepartmentId}
                  onChange={(event) => setTransferDepartmentId(event.target.value)}
                  className="w-full rounded-2xl border border-civic-slate/20 bg-white px-4 py-3 outline-none"
                >
                  <option value="">Select department</option>
                  {departments.map((department) => (
                    <option key={department.id} value={department.id}>
                      {department.name}
                    </option>
                  ))}
                </select>
                <button
                  type="button"
                  onClick={() =>
                    void runAction(
                      async () => {
                        await apiPost(
                          `/issues/${issue.id}/transfers`,
                          {
                            toDepartmentId: transferDepartmentId,
                            reason: "Transferred from department control room.",
                          },
                          sessionHeaders,
                        );
                      },
                      "Issue transferred.",
                    )
                  }
                  className="w-full rounded-full border border-civic-slate/20 px-4 py-3 text-sm font-semibold text-civic-ink"
                >
                  Transfer
                </button>
              </div>

              <div className="space-y-3 rounded-3xl bg-civic-sand/60 p-4">
                <p className="text-sm font-semibold text-civic-ink">Upload resolution</p>
                <textarea
                  value={resolutionNotes}
                  onChange={(event) => setResolutionNotes(event.target.value)}
                  rows={3}
                  className="w-full rounded-3xl border border-civic-slate/20 bg-white px-4 py-3 outline-none"
                  placeholder="Describe the actual work completed on site."
                />
                <button
                  type="button"
                  onClick={() =>
                    void runAction(
                      async () => {
                        await apiPost(`/issues/${issue.id}/resolutions`, { notes: resolutionNotes }, sessionHeaders);
                        setResolutionNotes("");
                      },
                      "Resolution submitted for citizen confirmation.",
                    )
                  }
                  className="w-full rounded-full bg-civic-coral px-4 py-3 text-sm font-semibold text-white"
                >
                  Submit resolution
                </button>
              </div>
            </Panel>
          ) : (
            <Panel className="space-y-4">
              <h2 className="text-xl font-semibold text-civic-ink">Citizen actions</h2>
              <div className="grid gap-3">
                <button
                  type="button"
                  onClick={() =>
                    void runAction(
                      async () => {
                        await apiPost(`/issues/${issue.id}/supports`, {}, sessionHeaders);
                      },
                      "Support recorded.",
                    )
                  }
                  className="rounded-full bg-civic-ink px-4 py-3 text-sm font-semibold text-white"
                >
                  Support this issue
                </button>
                <button
                  type="button"
                  onClick={() =>
                    void runAction(
                      async () => {
                        await apiPost(
                          `/issues/${issue.id}/verifications`,
                          { decision: "verified", notes: "Verified from the citizen portal." },
                          sessionHeaders,
                        );
                      },
                      "Verification submitted.",
                    )
                  }
                  className="rounded-full border border-civic-slate/20 px-4 py-3 text-sm font-semibold text-civic-ink"
                >
                  Verify on ground
                </button>
                {issue.status === "resolved" ? (
                  <button
                    type="button"
                    onClick={() =>
                      void runAction(
                        async () => {
                          await apiPost(
                            `/issues/${issue.id}/reopen`,
                            { reason: "Problem still persists at the location." },
                            sessionHeaders,
                          );
                        },
                        "Issue reopened.",
                      )
                    }
                    className="rounded-full border border-civic-slate/20 px-4 py-3 text-sm font-semibold text-civic-ink"
                  >
                    Reopen issue
                  </button>
                ) : null}
              </div>

              {canConfirm ? (
                <div className="rounded-3xl bg-civic-mist/50 p-4">
                  <p className="text-sm font-semibold text-civic-ink">Resolution confirmation</p>
                  <textarea
                    value={confirmationFeedback}
                    onChange={(event) => setConfirmationFeedback(event.target.value)}
                    rows={3}
                    className="mt-3 w-full rounded-3xl border border-civic-slate/20 bg-white px-4 py-3 outline-none"
                    placeholder="Share what you saw on site."
                  />
                  <div className="mt-3 grid gap-2">
                    <button
                      type="button"
                      onClick={() =>
                        void runAction(
                          async () => {
                            await apiPost(
                              `/issues/${issue.id}/confirmations`,
                              {
                                resolutionId: issue.latestResolution!.id,
                                decision: "fixed",
                                feedback: confirmationFeedback,
                              },
                              sessionHeaders,
                            );
                          },
                          "Resolution confirmed.",
                        )
                      }
                      className="rounded-full bg-civic-teal px-4 py-3 text-sm font-semibold text-white"
                    >
                      Mark fixed
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        void runAction(
                          async () => {
                            await apiPost(
                              `/issues/${issue.id}/confirmations`,
                              {
                                resolutionId: issue.latestResolution!.id,
                                decision: "partially_fixed",
                                feedback: confirmationFeedback,
                              },
                              sessionHeaders,
                            );
                          },
                          "Issue marked partially fixed.",
                        )
                      }
                      className="rounded-full border border-civic-slate/20 px-4 py-3 text-sm font-semibold text-civic-ink"
                    >
                      Partially fixed
                    </button>
                    <button
                      type="button"
                      onClick={() =>
                        void runAction(
                          async () => {
                            await apiPost(
                              `/issues/${issue.id}/confirmations`,
                              {
                                resolutionId: issue.latestResolution!.id,
                                decision: "not_fixed",
                                feedback: confirmationFeedback,
                              },
                              sessionHeaders,
                            );
                          },
                          "Issue marked not fixed.",
                        )
                      }
                      className="rounded-full border border-civic-slate/20 px-4 py-3 text-sm font-semibold text-civic-ink"
                    >
                      Not fixed
                    </button>
                  </div>
                </div>
              ) : null}

              {canRate ? (
                <div className="rounded-3xl bg-civic-sand/60 p-4">
                  <p className="text-sm font-semibold text-civic-ink">Rate the final outcome</p>
                  <input
                    type="range"
                    min={1}
                    max={5}
                    value={rating}
                    onChange={(event) => setRating(Number(event.target.value))}
                    className="mt-3 w-full"
                  />
                  <textarea
                    value={ratingFeedback}
                    onChange={(event) => setRatingFeedback(event.target.value)}
                    rows={3}
                    className="mt-3 w-full rounded-3xl border border-civic-slate/20 bg-white px-4 py-3 outline-none"
                    placeholder="Tell the department what worked or did not."
                  />
                  <button
                    type="button"
                    onClick={() =>
                      void runAction(
                        async () => {
                          await apiPost(
                            `/issues/${issue.id}/ratings`,
                            {
                              resolutionId: issue.latestResolution!.id,
                              rating,
                              feedback: ratingFeedback,
                            },
                            sessionHeaders,
                          );
                        },
                        "Rating submitted.",
                      )
                    }
                    className="mt-3 w-full rounded-full bg-civic-coral px-4 py-3 text-sm font-semibold text-white"
                  >
                    Submit rating
                  </button>
                </div>
              ) : null}
            </Panel>
          )}

          <Panel>
            <h2 className="text-xl font-semibold text-civic-ink">Timeline</h2>
            <div className="mt-4 space-y-3">
              {timeline.map((entry) => (
                <div key={entry.id} className="rounded-3xl border border-civic-slate/10 bg-white p-4">
                  <div className="flex items-center justify-between gap-3">
                    <p className="text-sm font-semibold text-civic-ink">{entry.actorName}</p>
                    <p className="text-xs uppercase tracking-[0.18em] text-civic-slate">{formatDateTime(entry.createdAt)}</p>
                  </div>
                  <p className="mt-1 text-xs uppercase tracking-[0.18em] text-civic-teal">{entry.subtype}</p>
                  <p className="mt-2 text-sm text-civic-slate">{entry.message}</p>
                </div>
              ))}
            </div>
          </Panel>

          {error || resourceError ? (
            <Panel className="border-rose-200 bg-rose-50 text-sm text-rose-700">{error || resourceError}</Panel>
          ) : null}
          {message ? <Panel className="border-emerald-200 bg-emerald-50 text-sm text-emerald-800">{message}</Panel> : null}
        </div>
      </div>
    </div>
  );
}
