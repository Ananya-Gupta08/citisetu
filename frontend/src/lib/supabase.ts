"use client";

import { createClient, type SupabaseClient } from "@supabase/supabase-js";

import { env, hasSupabaseClientAuth } from "@/lib/env";

let browserClient: SupabaseClient | null = null;

export function getSupabaseBrowserClient() {
  if (!hasSupabaseClientAuth) {
    return null;
  }
  if (!browserClient) {
    browserClient = createClient(env.supabaseUrl, env.supabaseAnonKey, {
      auth: {
        persistSession: true,
        autoRefreshToken: true,
      },
    });
  }
  return browserClient;
}
