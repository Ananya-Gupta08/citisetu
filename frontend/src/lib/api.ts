"use client";

import { env } from "@/lib/env";
import type { ApiEnvelope, ApiErrorEnvelope } from "@/lib/types";

export class ApiClientError extends Error {
  code: string;
  details: Record<string, unknown>;
  status: number;

  constructor(message: string, status: number, code = "request_failed", details: Record<string, unknown> = {}) {
    super(message);
    this.code = code;
    this.details = details;
    this.status = status;
  }
}

export interface SessionHeaders {
  token?: string | null;
  debugUserId?: string | null;
  debugEmail?: string | null;
  debugFullName?: string | null;
  debugPhone?: string | null;
  debugCityId?: string | null;
  debugSocietyId?: string | null;
  debugPrimaryRole?: string | null;
}

interface CachedGetOptions {
  force?: boolean;
  ttlMs?: number;
}

interface CachedGetEntry {
  expiresAt: number;
  payload: ApiEnvelope<unknown>;
}

const DEFAULT_GET_CACHE_TTL_MS = 30_000;
const getResponseCache = new Map<string, CachedGetEntry>();
const inflightGetRequests = new Map<string, Promise<ApiEnvelope<unknown>>>();

function buildHeaders(input?: HeadersInit, session?: SessionHeaders) {
  const headers = new Headers(input);
  headers.set("Accept", "application/json");
  if (!headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (session?.token) {
    headers.set("Authorization", `Bearer ${session.token}`);
  }
  if (session?.debugUserId) {
    headers.set("X-Debug-User-Id", session.debugUserId);
  }
  if (session?.debugEmail) {
    headers.set("X-Debug-User-Email", session.debugEmail);
  }
  if (session?.debugFullName) {
    headers.set("X-Debug-Full-Name", session.debugFullName);
  }
  if (session?.debugPhone) {
    headers.set("X-Debug-Phone", session.debugPhone);
  }
  if (session?.debugCityId) {
    headers.set("X-Debug-City-Id", session.debugCityId);
  }
  if (session?.debugSocietyId) {
    headers.set("X-Debug-Society-Id", session.debugSocietyId);
  }
  if (session?.debugPrimaryRole) {
    headers.set("X-Debug-Primary-Role", session.debugPrimaryRole);
  }
  return headers;
}

function joinUrl(path: string) {
  if (path.startsWith("http://") || path.startsWith("https://")) {
    return path;
  }
  return `${env.apiBaseUrl}${path.startsWith("/") ? path : `/${path}`}`;
}

export function getSessionCacheKey(session?: SessionHeaders) {
  if (session?.token) {
    return `token:${session.token}`;
  }
  if (session?.debugUserId) {
    return `debug:${session.debugUserId}`;
  }
  return "anon";
}

function buildGetRequestCacheKey(path: string, session?: SessionHeaders) {
  return `${getSessionCacheKey(session)}::${path}`;
}

export async function apiFetch<T>(
  path: string,
  init?: RequestInit,
  session?: SessionHeaders,
): Promise<ApiEnvelope<T>> {
  const response = await fetch(joinUrl(path), {
    ...init,
    headers: buildHeaders(init?.headers, session),
  });

  const payload = (await response.json().catch(() => null)) as ApiEnvelope<T> | ApiErrorEnvelope | null;
  if (!response.ok) {
    const errorPayload = payload as ApiErrorEnvelope | null;
    throw new ApiClientError(
      errorPayload?.error?.message ?? "Request failed.",
      response.status,
      errorPayload?.error?.code ?? "request_failed",
      errorPayload?.error?.details ?? {},
    );
  }
  return payload as ApiEnvelope<T>;
}

export async function apiGet<T>(path: string, session?: SessionHeaders) {
  return apiFetch<T>(path, { method: "GET" }, session);
}

export async function apiGetCached<T>(
  path: string,
  session?: SessionHeaders,
  options?: CachedGetOptions,
) {
  const ttlMs = options?.ttlMs ?? DEFAULT_GET_CACHE_TTL_MS;
  const cacheKey = buildGetRequestCacheKey(path, session);

  if (options?.force) {
    getResponseCache.delete(cacheKey);
  } else {
    const cached = getResponseCache.get(cacheKey);
    if (cached && cached.expiresAt > Date.now()) {
      return cached.payload as ApiEnvelope<T>;
    }
  }

  const inflight = inflightGetRequests.get(cacheKey);
  if (inflight) {
    return (await inflight) as ApiEnvelope<T>;
  }

  const request = apiGet<T>(path, session)
    .then((payload) => {
      getResponseCache.set(cacheKey, {
        expiresAt: Date.now() + ttlMs,
        payload: payload as ApiEnvelope<unknown>,
      });
      return payload;
    })
    .finally(() => {
      inflightGetRequests.delete(cacheKey);
    });

  inflightGetRequests.set(cacheKey, request as Promise<ApiEnvelope<unknown>>);
  return await request;
}

export function invalidateApiGetCache(path?: string, session?: SessionHeaders) {
  if (!path) {
    return;
  }
  getResponseCache.delete(buildGetRequestCacheKey(path, session));
  inflightGetRequests.delete(buildGetRequestCacheKey(path, session));
}

export async function apiPost<T, TBody>(
  path: string,
  body: TBody,
  session?: SessionHeaders,
) {
  return apiFetch<T>(path, { method: "POST", body: JSON.stringify(body) }, session);
}

export async function apiPatch<T, TBody>(
  path: string,
  body: TBody,
  session?: SessionHeaders,
) {
  return apiFetch<T>(path, { method: "PATCH", body: JSON.stringify(body) }, session);
}

export async function apiDelete<T>(path: string, session?: SessionHeaders) {
  return apiFetch<T>(path, { method: "DELETE" }, session);
}

export async function uploadFileToStorage(
  uploadUrl: string,
  file: File,
  session?: SessionHeaders,
  anonKey?: string,
) {
  const postHeaders = new Headers({
    "Content-Type": file.type || "application/octet-stream",
    "x-upsert": "true",
  });
  if (session?.token) {
    postHeaders.set("Authorization", `Bearer ${session.token}`);
  }
  if (anonKey) {
    postHeaders.set("apikey", anonKey);
  }

  let response = await fetch(uploadUrl, {
    method: "POST",
    headers: postHeaders,
    body: file,
  });

  if (!response.ok) {
    response = await fetch(uploadUrl, {
      method: "PUT",
      headers: postHeaders,
      body: file,
    });
  }

  if (!response.ok) {
    const errorText = await response.text().catch(() => "");
    throw new ApiClientError(
      errorText || "Storage upload failed.",
      response.status,
      "storage_upload_failed",
    );
  }
}
