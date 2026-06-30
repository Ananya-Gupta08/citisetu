const requiredApiBaseUrl =
  process.env.NEXT_PUBLIC_API_BASE_URL?.replace(/\/$/, "") ?? "http://127.0.0.1:8000/api/v1";

export const env = {
  apiBaseUrl: requiredApiBaseUrl,
  supabaseUrl: process.env.NEXT_PUBLIC_SUPABASE_URL ?? "",
  supabaseAnonKey: process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY ?? "",
  googleMapsApiKey: process.env.NEXT_PUBLIC_GOOGLE_MAPS_API_KEY ?? "",
  enableDebugAuth: (process.env.NEXT_PUBLIC_ENABLE_DEBUG_AUTH ?? "true").toLowerCase() === "true",
  defaultDebugUserId: process.env.NEXT_PUBLIC_DEMO_DEBUG_USER_ID ?? "",
};

export const hasSupabaseClientAuth = Boolean(env.supabaseUrl && env.supabaseAnonKey);
export const hasMaps = Boolean(env.googleMapsApiKey);
