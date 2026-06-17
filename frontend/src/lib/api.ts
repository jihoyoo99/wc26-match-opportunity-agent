// Tiny REST client for the backend. URLs are relative: in development Vite
// proxies them to FastAPI on :8000 (see vite.config.ts); in production FastAPI
// serves this UI from the same origin, so the same paths just work.

import type {
  AppConfig,
  LatestSnapshot,
  Opportunity,
  Preferences,
  PreferencesInput,
} from "./types";

/** A failed HTTP call, carrying the status code so the UI can react to it. */
export class ApiError extends Error {
  constructor(
    message: string,
    public status: number,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let resp: Response;
  try {
    resp = await fetch(path, {
      headers: { "Content-Type": "application/json" },
      ...init,
    });
  } catch {
    // Network failure / server down — fetch rejects before we get a status.
    throw new ApiError(`Could not reach the server at ${path}`, 0);
  }
  if (!resp.ok) {
    throw new ApiError(`${init?.method ?? "GET"} ${path} failed`, resp.status);
  }
  return (await resp.json()) as T;
}

export function getConfig(): Promise<AppConfig> {
  return request<AppConfig>("/config");
}

export function getOpportunities(): Promise<LatestSnapshot> {
  return request<LatestSnapshot>("/opportunities");
}

export function getPreferences(): Promise<Preferences> {
  return request<Preferences>("/preferences");
}

export function putPreferences(body: PreferencesInput): Promise<Preferences> {
  return request<Preferences>("/preferences", {
    method: "PUT",
    body: JSON.stringify(body),
  });
}

export function postPreview(body: PreferencesInput): Promise<Opportunity[]> {
  return request<Opportunity[]>("/preview", {
    method: "POST",
    body: JSON.stringify(body),
  });
}
