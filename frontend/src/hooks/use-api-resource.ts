"use client";

import { useEffect, useState } from "react";

import { apiGetCached, ApiClientError, invalidateApiGetCache } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

interface UseApiResourceOptions {
  requireSession?: boolean;
  ttlMs?: number;
}

export function useApiResource<T>(path: string | null, options?: UseApiResourceOptions) {
  const { sessionHeaders, loading: authLoading } = useAuth();
  const requireSession = options?.requireSession ?? true;
  const ttlMs = options?.ttlMs;
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(Boolean(path));
  const [error, setError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let cancelled = false;

    async function run() {
      if (!path) {
        setLoading(false);
        setError(null);
        return;
      }
      if (authLoading) {
        setLoading(true);
        return;
      }
      if (requireSession && !sessionHeaders) {
        setLoading(false);
        setError(null);
        return;
      }
      setLoading(true);
      setError(null);
      try {
        const response = await apiGetCached<T>(path, sessionHeaders, {
          force: reloadKey > 0,
          ttlMs,
        });
        if (!cancelled) {
          setData(response.data);
        }
      } catch (caught) {
        if (!cancelled) {
          setError(caught instanceof ApiClientError ? caught.message : "Unable to load data.");
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    void run();
    return () => {
      cancelled = true;
    };
  }, [authLoading, path, reloadKey, requireSession, sessionHeaders, ttlMs]);

  return {
    data,
    loading,
    error,
    setData,
    reload: () => {
      if (path) {
        invalidateApiGetCache(path, sessionHeaders);
      }
      setReloadKey((current) => current + 1);
    },
  };
}
