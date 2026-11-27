import type { Place, PlanResult } from "./types";

const BASE = import.meta.env.VITE_API_URL ?? "";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${BASE}/api${path}`, init);
  } catch {
    throw new Error("Cannot reach the server. Check your connection and try again.");
  }
  const body = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(body.error ?? `Request failed (${res.status})`);
  return body as T;
}

export const searchPlaces = (q: string) =>
  request<Place[]>(`/geocode?q=${encodeURIComponent(q)}`);

export interface PlanRequest {
  origin: Place;
  destination: Place;
  departure: string;
  load_lbs: number;
  interval_miles: number;
}

export const planTrip = (body: PlanRequest) =>
  request<PlanResult>("/plan", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
