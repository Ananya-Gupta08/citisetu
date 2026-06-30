"use client";

import { env } from "@/lib/env";

let googleMapsPromise: Promise<void> | null = null;

export function loadGoogleMapsScript() {
  if (!env.googleMapsApiKey) {
    return Promise.reject(new Error("Google Maps API key is not configured."));
  }
  if (typeof window === "undefined") {
    return Promise.reject(new Error("Google Maps can only load in the browser."));
  }
  if ((window as Window & { google?: unknown }).google) {
    return Promise.resolve();
  }
  if (!googleMapsPromise) {
    googleMapsPromise = new Promise<void>((resolve, reject) => {
      const script = document.createElement("script");
      script.src = `https://maps.googleapis.com/maps/api/js?key=${env.googleMapsApiKey}&libraries=visualization`;
      script.async = true;
      script.defer = true;
      script.onload = () => resolve();
      script.onerror = () => reject(new Error("Failed to load Google Maps."));
      document.head.appendChild(script);
    });
  }
  return googleMapsPromise;
}
