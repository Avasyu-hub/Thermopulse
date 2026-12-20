// Talks to the THERMOPULSE API (docs/CONTRACT.md §6), or to /mock/*.json when VITE_USE_MOCK=1.
// Same function signatures in both modes, so switching is one env var.
//
// All 8 backend routes are used by the dashboard:
//   GET  /health                    -> health()        (connection badge in the top bar)
//   GET  /homes                     -> listHomes()     (home dropdown)
//   POST /homes                     -> createHome()    ("Add a home" form)
//   GET  /homes/{id}                -> getHome()       (alert level, rooms, heaters)
//   POST /readings                  -> uploadReadings() ("Upload readings" in the Sensor panel)
//   GET  /homes/{id}/readings       -> getReadings()   (Sensor panel: last reading, count, sparkline)
//   POST /homes/{id}/run            -> runNow()        ("Run now" + alert preview)
//   GET  /homes/{id}/latest         -> getLatest()     (the Decision behind everything on screen)

import type { Decision, Home, HomeSummary, Reading, ReadingSource, RunResponse } from "./types";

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

/** GET /health -> {ok, engine_version} */
export function health(): Promise<{ ok: boolean; engine_version?: string }> {
  return USE_MOCK
    ? Promise.resolve({ ok: true, engine_version: "mock" })
    : apiGet<{ ok: boolean; engine_version?: string }>("/health");
}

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

/** GET /homes/{id}/readings?room_id=…&since=… */
export async function getReadings(id: string, roomId: string, since?: string): Promise<Reading[]> {
  if (USE_MOCK) {
    // Mock mode: the mock EngineRequest holds the same readings the backend would return.
    const req = await mock<{ readings: Record<string, Reading[]> }>(`request_${id}.json`);
    return (req.readings[roomId] ?? []).map((r) => ({ ...r, source: "simulated" }));
  }
  const q = `room_id=${enc(roomId)}${since ? `&since=${enc(since)}` : ""}`;
  return apiGet<Reading[]>(`/homes/${enc(id)}/readings?${q}`);
}

/** POST /readings (max 2,000 per request; split here so any CSV size works) */
export async function uploadReadings(
  homeId: string,
  roomId: string,
  source: ReadingSource,
  readings: Reading[],
): Promise<{ stored: number }> {
  if (USE_MOCK) return { stored: readings.length };
  let stored = 0;
  for (let i = 0; i < readings.length; i += 2000) {
    const part = readings.slice(i, i + 2000);
    const r = await apiPost<{ stored: number }>("/readings", {
      home_id: homeId, room_id: roomId, source, readings: part,
    });
    stored += r.stored;
  }
  return { stored };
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
/** `alerts` (backend): "confirmation_email_sent" | "confirmation_pending" | "subscribed" | "no_valid_email" | … */
export function createHome(home: Home): Promise<{ home_id: string; alerts?: string }> {
  if (USE_MOCK) return Promise.resolve({ home_id: home.home_id });
  return apiPost<{ home_id: string; alerts?: string }>("/homes", home);
}
