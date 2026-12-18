// Talks to the THERMOPULSE API (docs/CONTRACT.md §6), or to /mock/*.json when VITE_USE_MOCK=1.
// Same function signatures in both modes, so switching is one env var.

import type { Decision, Home, HomeSummary, RunResponse } from "./types";

const USE_MOCK = import.meta.env.VITE_USE_MOCK === "1";
const API_URL = (import.meta.env.VITE_API_URL ?? "").replace(/\/+$/, "");
const TOKEN = import.meta.env.VITE_TP_TOKEN ?? "";

export const isMockMode = USE_MOCK;

async function readJson<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let message = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body && typeof body.error === "string") message = body.error;
    } catch {
      /* body was not JSON; keep the status message */
    }
    throw new Error(message);
  }
  return res.json() as Promise<T>;
}

function mock<T>(file: string): Promise<T> {
  return fetch(`/mock/${file}`).then((r) => readJson<T>(r));
}

function apiGet<T>(path: string): Promise<T> {
  if (!API_URL) return Promise.reject(new Error("VITE_API_URL is not set"));
  return fetch(`${API_URL}${path}`).then((r) => readJson<T>(r));
}

function apiPost<T>(path: string, body: unknown): Promise<T> {
  if (!API_URL) return Promise.reject(new Error("VITE_API_URL is not set"));
  return fetch(`${API_URL}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json", "x-tp-token": TOKEN },
    body: JSON.stringify(body),
  }).then((r) => readJson<T>(r));
}

const enc = encodeURIComponent;

/** GET /homes */
export function listHomes(): Promise<HomeSummary[]> {
  return USE_MOCK ? mock<HomeSummary[]>("homes.json") : apiGet<HomeSummary[]>("/homes");
}

/** GET /homes/{id} — the home config (has alert_level_c, rooms, etc.) */
export function getHome(id: string): Promise<Home> {
  return USE_MOCK ? mock<Home>(`home_${id}.json`) : apiGet<Home>(`/homes/${enc(id)}`);
}

/** GET /homes/{id}/latest — latest Decision (+ message) */
export function getLatest(id: string): Promise<RunResponse> {
  return USE_MOCK
    ? mock<Decision>(`decision_${id}.json`)
    : apiGet<RunResponse>(`/homes/${enc(id)}/latest`);
}

/** POST /homes/{id}/run with explain=true, send_alert=false */
export async function runNow(id: string): Promise<RunResponse> {
  if (USE_MOCK) {
    const d = await mock<Decision>(`decision_${id}.json`);
    return {
      ...d,
      message: {
        subject: "Mock mode: no message generated",
        body: "Mock mode: no message generated. Switch VITE_USE_MOCK to 0 to call the real API.",
        generated_by: "template",
      },
    };
  }
  return apiPost<RunResponse>(`/homes/${enc(id)}/run`, { explain: true, send_alert: false });
}

/** POST /homes */
export function createHome(home: Home): Promise<{ home_id: string }> {
  if (USE_MOCK) return Promise.resolve({ home_id: home.home_id });
  return apiPost<{ home_id: string }>("/homes", home);
}
