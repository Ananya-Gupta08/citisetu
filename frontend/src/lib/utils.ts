import { clsx } from "clsx";

export function cn(...values: Array<string | false | null | undefined>) {
  return clsx(values);
}

export function formatDateTime(value?: string | null) {
  if (!value) {
    return "N/A";
  }
  return new Intl.DateTimeFormat("en-IN", {
    dateStyle: "medium",
    timeStyle: "short",
  }).format(new Date(value));
}

export function formatRelativePriority(score?: number | null) {
  if (score == null) {
    return "Unscored";
  }
  if (score >= 85) {
    return `Critical ${score.toFixed(1)}`;
  }
  if (score >= 65) {
    return `High ${score.toFixed(1)}`;
  }
  if (score >= 40) {
    return `Medium ${score.toFixed(1)}`;
  }
  return `Low ${score.toFixed(1)}`;
}

export function tryParseJson<T>(value: string | null, fallback: T): T {
  if (!value) {
    return fallback;
  }
  try {
    return JSON.parse(value) as T;
  } catch {
    return fallback;
  }
}
