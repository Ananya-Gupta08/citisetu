"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";

import { apiGetCached, ApiClientError } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import { hasSupabaseClientAuth } from "@/lib/env";
import type { CityRef, SocietyItem } from "@/lib/types";
import { Panel } from "@/components/ui/panel";

export default function SignupPage() {
  const router = useRouter();
  const { signupWithPassword, loading } = useAuth();
  const [cities, setCities] = useState<CityRef[]>([]);
  const [societies, setSocieties] = useState<SocietyItem[]>([]);
  const [masterDataError, setMasterDataError] = useState<string | null>(null);
  const [form, setForm] = useState({
    fullName: "",
    email: "",
    password: "",
    phone: "",
    cityId: "",
    societyId: "",
    primaryLocale: "en" as "en" | "hi",
  });
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    void (async () => {
      try {
        const citiesResponse = await apiGetCached<CityRef[]>("/master/cities", undefined, {
          ttlMs: 300_000,
        });
        setCities(citiesResponse.data);
        setMasterDataError(null);
        if (citiesResponse.data.length === 1) {
          setForm((current) => (current.cityId ? current : { ...current, cityId: citiesResponse.data[0]!.id }));
        }
      } catch (caught) {
        setCities([]);
        const message =
          caught instanceof ApiClientError ? caught.message : "Unable to load cities from the backend.";
        setMasterDataError(message);
      }
    })();
  }, []);

  useEffect(() => {
    if (!form.cityId) {
      return;
    }
    void (async () => {
      try {
        const societiesResponse = await apiGetCached<SocietyItem[]>(
          `/master/societies?cityId=${form.cityId}`,
          undefined,
          { ttlMs: 300_000 },
        );
        setSocieties(societiesResponse.data);
        setMasterDataError(null);
      } catch (caught) {
        setSocieties([]);
        const message =
          caught instanceof ApiClientError ? caught.message : "Unable to load societies for the selected city.";
        setMasterDataError(message);
      }
    })();
  }, [form.cityId]);

  async function handleSubmit(event: FormEvent) {
    event.preventDefault();
    setError(null);
    try {
      await signupWithPassword(form);
      router.push("/dashboard");
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Signup failed.");
    }
  }

  return (
    <div className="mx-auto max-w-2xl">
      <Panel>
        <p className="text-xs font-black uppercase tracking-[0.24em] text-civic-teal">Signup</p>
        <h1 className="mt-3 text-4xl font-semibold text-civic-ink">Create a citizen account</h1>
        {hasSupabaseClientAuth ? (
          <form onSubmit={handleSubmit} className="mt-6 grid gap-4 sm:grid-cols-2">
            <input value={form.fullName} onChange={(event) => setForm((current) => ({ ...current, fullName: event.target.value }))} placeholder="Full name" className="rounded-2xl border border-civic-slate/20 bg-white px-4 py-3 outline-none sm:col-span-2" />
            <input value={form.email} onChange={(event) => setForm((current) => ({ ...current, email: event.target.value }))} type="email" placeholder="Email" className="rounded-2xl border border-civic-slate/20 bg-white px-4 py-3 outline-none" />
            <input value={form.password} onChange={(event) => setForm((current) => ({ ...current, password: event.target.value }))} type="password" placeholder="Password" className="rounded-2xl border border-civic-slate/20 bg-white px-4 py-3 outline-none" />
            <input value={form.phone} onChange={(event) => setForm((current) => ({ ...current, phone: event.target.value }))} placeholder="Phone number" className="rounded-2xl border border-civic-slate/20 bg-white px-4 py-3 outline-none" />
            <select value={form.primaryLocale} onChange={(event) => setForm((current) => ({ ...current, primaryLocale: event.target.value as "en" | "hi" }))} className="rounded-2xl border border-civic-slate/20 bg-white px-4 py-3 outline-none">
              <option value="en">English</option>
              <option value="hi">Hindi</option>
            </select>
            <select value={form.cityId} onChange={(event) => {
              setSocieties([]);
              setForm((current) => ({ ...current, cityId: event.target.value, societyId: "" }));
            }} className="rounded-2xl border border-civic-slate/20 bg-white px-4 py-3 outline-none">
              <option value="">Select city</option>
              {cities.map((city) => (
                <option key={city.id} value={city.id}>{city.name}</option>
              ))}
            </select>
            <select value={form.societyId} onChange={(event) => setForm((current) => ({ ...current, societyId: event.target.value }))} disabled={!form.cityId || !societies.length} className="rounded-2xl border border-civic-slate/20 bg-white px-4 py-3 outline-none disabled:cursor-not-allowed disabled:bg-slate-100 sm:col-span-2">
              <option value="">Select society</option>
              {societies.map((society) => (
                <option key={society.id} value={society.id}>{society.name}</option>
              ))}
            </select>
            {masterDataError ? <p className="text-sm text-rose-600 sm:col-span-2">{masterDataError}</p> : null}
            {error ? <p className="text-sm text-rose-600 sm:col-span-2">{error}</p> : null}
            <button type="submit" disabled={loading} className="rounded-full bg-civic-coral px-5 py-3 text-sm font-semibold text-white sm:col-span-2">
              {loading ? "Creating account..." : "Signup"}
            </button>
          </form>
        ) : (
          <div className="mt-6 rounded-3xl bg-civic-sand/70 p-5 text-sm text-civic-slate">
            Supabase client auth is not configured in this environment. Configure `NEXT_PUBLIC_SUPABASE_URL` and
            `NEXT_PUBLIC_SUPABASE_ANON_KEY` to enable live signup against the current backend.
          </div>
        )}
        <p className="mt-4 text-sm text-civic-slate">
          Already have access? <Link href="/login" className="font-semibold text-civic-teal">Login</Link>
        </p>
      </Panel>
    </div>
  );
}
