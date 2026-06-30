"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useState } from "react";

import { useAuth } from "@/lib/auth-context";
import { env, hasSupabaseClientAuth } from "@/lib/env";
import { Panel } from "@/components/ui/panel";

const DEMO_USERS = [
  { label: "Citizen Demo", userId: "77777777-7777-7777-7777-777777777777" },
  { label: "Department Demo", userId: "44444444-4444-4444-4444-444444444444" },
  { label: "Admin Demo", userId: "33333333-3333-3333-3333-333333333333" },
];

export default function LoginPage() {
  const router = useRouter();
  const { loginWithDebugUser, loginWithPassword, loading, error } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [debugUserId, setDebugUserId] = useState(env.defaultDebugUserId);
  const [localError, setLocalError] = useState<string | null>(null);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setLocalError(null);
    try {
      if (hasSupabaseClientAuth) {
        await loginWithPassword(email, password);
      } else {
        await loginWithDebugUser(debugUserId);
      }
      router.push("/dashboard");
    } catch (caught) {
      setLocalError(caught instanceof Error ? caught.message : "Login failed.");
    }
  }

  async function handleDebugLogin() {
    setLocalError(null);
    try {
      await loginWithDebugUser(debugUserId);
      router.push("/dashboard");
    } catch (caught) {
      setLocalError(caught instanceof Error ? caught.message : "Debug login failed.");
    }
  }

  return (
    <div className="mx-auto max-w-xl">
      <Panel>
        <p className="text-xs font-black uppercase tracking-[0.24em] text-civic-teal">Authentication</p>
        <h1 className="mt-3 text-4xl font-semibold text-civic-ink">Login to the live CitiSetu stack</h1>
        <form onSubmit={handleSubmit} className="mt-6 space-y-4">
          {hasSupabaseClientAuth ? (
            <>
              <input
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                type="email"
                placeholder="Email"
                className="w-full rounded-2xl border border-civic-slate/20 bg-white px-4 py-3 outline-none"
              />
              <input
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                type="password"
                placeholder="Password"
                className="w-full rounded-2xl border border-civic-slate/20 bg-white px-4 py-3 outline-none"
              />
              {env.enableDebugAuth ? (
                <div className="rounded-3xl border border-dashed border-civic-slate/20 bg-civic-sand/60 p-4">
                  <p className="text-sm font-semibold text-civic-ink">Backend debug access</p>
                  <p className="mt-2 text-sm text-civic-slate">
                    Use this only for seeded admin or department demo accounts when Supabase credentials are not available.
                  </p>
                  <input
                    value={debugUserId}
                    onChange={(event) => setDebugUserId(event.target.value)}
                    placeholder="Backend debug user UUID"
                    className="mt-3 w-full rounded-2xl border border-civic-slate/20 bg-white px-4 py-3 outline-none"
                  />
                  <div className="mt-3 grid gap-2 sm:grid-cols-3">
                    {DEMO_USERS.map((user) => (
                      <button
                        key={user.userId}
                        type="button"
                        onClick={() => setDebugUserId(user.userId)}
                        className="rounded-full border border-civic-slate/20 px-3 py-2 text-xs font-semibold text-civic-ink"
                      >
                        {user.label}
                      </button>
                    ))}
                  </div>
                  <button
                    type="button"
                    onClick={() => void handleDebugLogin()}
                    disabled={loading || !debugUserId.trim()}
                    className="mt-3 w-full rounded-full border border-civic-slate/20 px-5 py-3 text-sm font-semibold text-civic-ink disabled:cursor-not-allowed disabled:opacity-60"
                  >
                    Login with debug user
                  </button>
                </div>
              ) : null}
            </>
          ) : (
            <>
              <input
                value={debugUserId}
                onChange={(event) => setDebugUserId(event.target.value)}
                placeholder="Backend debug user UUID"
                className="w-full rounded-2xl border border-civic-slate/20 bg-white px-4 py-3 outline-none"
              />
              <p className="text-sm text-civic-slate">
                Supabase browser auth is not configured, so this demo login uses the backend debug-header session path.
              </p>
            </>
          )}
          {(localError || error) ? <p className="text-sm text-rose-600">{localError || error}</p> : null}
              <button
                type="submit"
                disabled={loading}
                className="w-full rounded-full bg-civic-ink px-5 py-3 text-sm font-semibold text-white"
              >
            {loading ? "Signing in..." : "Login"}
          </button>
        </form>
        <p className="mt-4 text-sm text-civic-slate">
          Need a new account? <Link href="/signup" className="font-semibold text-civic-teal">Signup</Link>
        </p>
      </Panel>
    </div>
  );
}
