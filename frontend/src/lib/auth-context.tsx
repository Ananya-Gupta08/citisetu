"use client";

import {
  useCallback,
  createContext,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";

import { apiGet, ApiClientError, type SessionHeaders } from "@/lib/api";
import { env, hasSupabaseClientAuth } from "@/lib/env";
import { getSupabaseBrowserClient } from "@/lib/supabase";
import type { AuthMeData } from "@/lib/types";

const DEBUG_USER_KEY = "citysetu-debug-user-id";
const DEBUG_PROFILE_KEY = "citysetu-debug-profile";

type AuthMode = "debug" | "supabase" | "none";

interface DebugProfile {
  userId: string;
  email: string;
  fullName: string;
  phone?: string | null;
  cityId: string;
  societyId?: string | null;
  primaryRole: string;
}

interface AuthContextValue {
  profile: AuthMeData | null;
  accessToken: string | null;
  debugUserId: string | null;
  mode: AuthMode;
  loading: boolean;
  error: string | null;
  sessionHeaders: SessionHeaders | undefined;
  loginWithPassword: (email: string, password: string) => Promise<void>;
  signupWithPassword: (payload: SignupPayload) => Promise<void>;
  loginWithDebugUser: (userId: string) => Promise<void>;
  logout: () => Promise<void>;
  refreshProfile: () => Promise<void>;
}

interface SignupPayload {
  email: string;
  password: string;
  fullName: string;
  phone?: string;
  cityId: string;
  societyId?: string;
  primaryLocale: "en" | "hi";
}

const AuthContext = createContext<AuthContextValue | null>(null);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [profile, setProfile] = useState<AuthMeData | null>(null);
  const [accessToken, setAccessToken] = useState<string | null>(null);
  const [debugProfile, setDebugProfile] = useState<DebugProfile | null>(() => readStoredDebugProfile());
  const [debugUserId, setDebugUserId] = useState<string | null>(() => getStoredDebugUserId());
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const lastResolvedSessionKeyRef = useRef<string | null>(null);

  const sessionHeaders = useMemo(
    () =>
      accessToken
        ? { token: accessToken }
        : debugUserId
          ? {
              debugUserId,
              debugEmail: debugProfile?.email ?? null,
              debugFullName: debugProfile?.fullName ?? null,
              debugPhone: debugProfile?.phone ?? null,
              debugCityId: debugProfile?.cityId ?? null,
              debugSocietyId: debugProfile?.societyId ?? null,
              debugPrimaryRole: debugProfile?.primaryRole ?? "citizen",
            }
          : undefined,
    [
      accessToken,
      debugProfile?.cityId,
      debugProfile?.email,
      debugProfile?.fullName,
      debugProfile?.phone,
      debugProfile?.primaryRole,
      debugProfile?.societyId,
      debugUserId,
    ],
  );

  const loadBackendProfile = useCallback(async (session?: SessionHeaders) => {
    if (!session?.token && !session?.debugUserId) {
      setProfile(null);
      return null;
    }
    const response = await apiGet<AuthMeData>("/auth/me", session);
    setProfile(response.data);
    return response.data;
  }, []);

  const resolveAuthState = useCallback(async (token: string | null, force = false) => {
    const nextDebugUserId = token || !env.enableDebugAuth ? null : getStoredDebugUserId();
    const nextDebugProfile = token || !env.enableDebugAuth ? null : readStoredDebugProfile();
    const nextSessionHeaders = token
      ? ({ token } satisfies SessionHeaders)
      : nextDebugUserId
        ? buildDebugHeaders(nextDebugUserId, nextDebugProfile)
        : undefined;
    const nextSessionKey = getSessionKey(nextSessionHeaders);

    if (!force && nextSessionKey === lastResolvedSessionKeyRef.current) {
      return;
    }

    lastResolvedSessionKeyRef.current = nextSessionKey;

    if (token) {
      clearStoredDebugSession();
      setAccessToken(token);
      setDebugUserId(null);
      setDebugProfile(null);
      await loadBackendProfile({ token });
      return;
    }

    setAccessToken(null);

    if (nextDebugUserId) {
      setDebugUserId(nextDebugUserId);
      setDebugProfile(nextDebugProfile);
      await loadBackendProfile(buildDebugHeaders(nextDebugUserId, nextDebugProfile));
      return;
    }

    setDebugUserId(null);
    setDebugProfile(null);
    setProfile(null);
  }, [loadBackendProfile]);

  useEffect(() => {
    let cancelled = false;
    let authUnsubscribe: (() => void) | undefined;

    async function initialize() {
      setLoading(true);
      setError(null);
      try {
        if (hasSupabaseClientAuth) {
          const client = getSupabaseBrowserClient();
          const { data } = await client!.auth.getSession();
          if (cancelled) {
            return;
          }
          await resolveAuthState(data.session?.access_token ?? null, true);
          if (cancelled) {
            return;
          }
          const authListener = client!.auth.onAuthStateChange((_event, session) => {
            if (cancelled) {
              return;
            }
            void (async () => {
              try {
                await resolveAuthState(session?.access_token ?? null);
              } catch (caught) {
                lastResolvedSessionKeyRef.current = null;
                if (!cancelled) {
                  const message =
                    caught instanceof Error ? caught.message : "Unable to refresh authentication state.";
                  setError(message);
                }
              }
            })();
          });
          authUnsubscribe = () => authListener.data.subscription.unsubscribe();
        } else {
          await resolveAuthState(null, true);
        }
      } catch (caught) {
        lastResolvedSessionKeyRef.current = null;
        if (!cancelled) {
          const message = caught instanceof Error ? caught.message : "Unable to initialize authentication.";
          setProfile(null);
          setError(message);
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    void initialize();
    return () => {
      cancelled = true;
      authUnsubscribe?.();
    };
  }, [resolveAuthState]);

  async function loginWithPassword(email: string, password: string) {
    if (!hasSupabaseClientAuth) {
      throw new Error("Supabase client auth is not configured.");
    }
    setLoading(true);
    setError(null);
    try {
      const client = getSupabaseBrowserClient();
      const { data, error: signInError } = await client!.auth.signInWithPassword({ email, password });
      if (signInError) {
        throw signInError;
      }

      const immediateToken = data.session?.access_token ?? null;
      if (immediateToken) {
        await resolveAuthState(immediateToken, true);
        return;
      }

      const { data: sessionData } = await client!.auth.getSession();
      const token = sessionData.session?.access_token ?? null;
      if (!token) {
        throw new Error("Login succeeded but no active session was created.");
      }
      await resolveAuthState(token, true);
    } finally {
      setLoading(false);
    }
  }

  async function signupWithPassword(payload: SignupPayload) {
    if (!hasSupabaseClientAuth) {
      throw new Error("Supabase client auth is not configured.");
    }
    setLoading(true);
    setError(null);
    try {
      const client = getSupabaseBrowserClient();
      const { data: signUpData, error: signUpError } = await client!.auth.signUp({
        email: payload.email,
        password: payload.password,
        options: {
          data: {
            full_name: payload.fullName,
            phone: payload.phone ?? null,
            city_id: payload.cityId,
            society_id: payload.societyId ?? null,
            primary_locale: payload.primaryLocale,
          },
        },
      });

      if (signUpError) {
        if (isSupabaseEmailRateLimitError(signUpError)) {
          try {
            await loginWithPassword(payload.email, payload.password);
            return;
          } catch {
            if (env.enableDebugAuth) {
              persistDebugProfile(buildDebugProfile(payload));
              await resolveAuthState(null, true);
              return;
            }
          }
        }
        throw signUpError;
      }

      const immediateToken = signUpData.session?.access_token ?? null;
      if (immediateToken) {
        await resolveAuthState(immediateToken, true);
        return;
      }

      const { data } = await client!.auth.getSession();
      const token = data.session?.access_token ?? null;
      if (token) {
        await resolveAuthState(token, true);
        return;
      }

      const createdUserId = signUpData.user?.id ?? null;
      if (env.enableDebugAuth && createdUserId) {
        persistDebugProfile(buildDebugProfile(payload, createdUserId));
        await resolveAuthState(null, true);
        return;
      }

      throw new Error("Signup succeeded but no active session was created. Please login to continue.");
    } finally {
      setLoading(false);
    }
  }

  async function loginWithDebugUser(userId: string) {
    if (!env.enableDebugAuth) {
      throw new Error("Debug auth is disabled.");
    }
    setLoading(true);
    setError(null);
    try {
      window.localStorage.setItem(DEBUG_USER_KEY, userId);
      const storedProfile = readStoredDebugProfile();
      if (storedProfile && storedProfile.userId !== userId) {
        window.localStorage.removeItem(DEBUG_PROFILE_KEY);
      }
      await resolveAuthState(null, true);
    } finally {
      setLoading(false);
    }
  }

  async function logout() {
    setLoading(true);
    setError(null);
    try {
      if (hasSupabaseClientAuth) {
        const client = getSupabaseBrowserClient();
        await client!.auth.signOut();
      }
    } finally {
      lastResolvedSessionKeyRef.current = null;
      clearStoredDebugSession();
      setProfile(null);
      setAccessToken(null);
      setDebugUserId(null);
      setDebugProfile(null);
      setLoading(false);
    }
  }

  async function refreshProfile() {
    if (!sessionHeaders) {
      return;
    }
    setError(null);
    try {
      await loadBackendProfile(sessionHeaders);
    } catch (caught) {
      const nextError =
        caught instanceof ApiClientError
          ? caught.message
          : caught instanceof Error
            ? caught.message
            : "Refresh failed.";
      setError(nextError);
      throw caught;
    }
  }

  const mode: AuthMode = accessToken ? "supabase" : debugUserId ? "debug" : "none";

  return (
    <AuthContext.Provider
      value={{
        profile,
        accessToken,
        debugUserId,
        mode,
        loading,
        error,
        sessionHeaders,
        loginWithPassword,
        signupWithPassword,
        loginWithDebugUser,
        logout,
        refreshProfile,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

function buildDebugHeaders(userId: string, profile: DebugProfile | null): SessionHeaders {
  return {
    debugUserId: userId,
    debugEmail: profile?.email ?? null,
    debugFullName: profile?.fullName ?? null,
    debugPhone: profile?.phone ?? null,
    debugCityId: profile?.cityId ?? null,
    debugSocietyId: profile?.societyId ?? null,
    debugPrimaryRole: profile?.primaryRole ?? "citizen",
  };
}

function buildDebugProfile(payload: SignupPayload, preferredUserId?: string | null): DebugProfile {
  return {
    userId: preferredUserId || crypto.randomUUID(),
    email: payload.email,
    fullName: payload.fullName,
    phone: payload.phone ?? null,
    cityId: payload.cityId,
    societyId: payload.societyId ?? null,
    primaryRole: "citizen",
  };
}

function getSessionKey(session?: SessionHeaders) {
  if (session?.token) {
    return `token:${session.token}`;
  }
  if (session?.debugUserId) {
    return `debug:${session.debugUserId}`;
  }
  return "anon";
}

function getStoredDebugUserId() {
  if (!env.enableDebugAuth) {
    return null;
  }
  if (typeof window === "undefined") {
    return env.defaultDebugUserId || null;
  }
  return window.localStorage.getItem(DEBUG_USER_KEY) || env.defaultDebugUserId || null;
}

function persistDebugProfile(profile: DebugProfile) {
  if (typeof window === "undefined") {
    return;
  }
  window.localStorage.setItem(DEBUG_USER_KEY, profile.userId);
  window.localStorage.setItem(DEBUG_PROFILE_KEY, JSON.stringify(profile));
}

function clearStoredDebugSession() {
  if (typeof window === "undefined") {
    return;
  }
  window.localStorage.removeItem(DEBUG_USER_KEY);
  window.localStorage.removeItem(DEBUG_PROFILE_KEY);
}

function readStoredDebugProfile(): DebugProfile | null {
  if (typeof window === "undefined") {
    return null;
  }
  const raw = window.localStorage.getItem(DEBUG_PROFILE_KEY);
  if (!raw) {
    return null;
  }
  try {
    const parsed = JSON.parse(raw) as Partial<DebugProfile>;
    if (!parsed.userId || !parsed.email || !parsed.fullName || !parsed.cityId) {
      return null;
    }
    return {
      userId: parsed.userId,
      email: parsed.email,
      fullName: parsed.fullName,
      phone: parsed.phone ?? null,
      cityId: parsed.cityId,
      societyId: parsed.societyId ?? null,
      primaryRole: parsed.primaryRole ?? "citizen",
    };
  } catch {
    return null;
  }
}

function isSupabaseEmailRateLimitError(caught: unknown): boolean {
  if (!(caught instanceof Error)) {
    return false;
  }
  const message = caught.message.toLowerCase();
  return (
    message.includes("email rate limit") ||
    message.includes("over email send rate limit") ||
    message.includes("rate limit exceeded")
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within AuthProvider");
  }
  return context;
}
