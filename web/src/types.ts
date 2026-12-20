// Mirrors docs/CONTRACT.md §2 (Home config) and §5 (Decision).
// Do not rename fields: they must match the backend JSON exactly.

export type DataLabel = "real" | "simulated" | "mixed";
export type Sleeper = "elderly" | "baby" | "adult" | "none";
export type HeaterType =
  | "none" | "electric" | "gas" | "kerosene" | "charcoal" | "wood" | "unknown";

// ---------- §2 Home config ----------

export interface Heater {
  type: HeaterType;
  vented: boolean | null; // null = unknown
  power_w: number | null;
  runs_until: string | null; // "HH:MM" local
}

export interface Room {
  room_id: string;
  name: string;
  sleeper: Sleeper;
  heater: Heater;
  window_count: number;
}

export interface Home {
  home_id: string;
  display_name: string;
  lat: number;
  lon: number;
  timezone: string;
  caregiver_email: string;
  alert_level_c: number;
  budget_inr: number;
  co_alarm_present: boolean;
  rooms: Room[];
  is_demo: boolean;
  data_label: DataLabel;
}

/** One item of GET /homes */
export interface HomeSummary {
  home_id: string;
  display_name: string;
  is_demo: boolean;
  data_label: DataLabel;
}

// ---------- §5 Decision ----------

export type SafetyStatus = "ok" | "refused" | "blocked";

export type RoomState =
  | "planning_permitted"
  | "insufficient_readings"
  | "inconsistent_readings"
  | "model_unavailable"
  | "planning_refused";

export interface RuleFired {
  rule: string;
  room_id: string | null;
}

export interface SafetyBlock {
  status: SafetyStatus;
  rules_fired: RuleFired[];
  warnings: string[];
  recommend_co_alarm: boolean;
}

export interface Model {
  k_per_h: number;
  k_range: [number, number];
  g_c_per_h: number | null;
  has_heater_term: boolean;
  n_train: number;
  n_test: number;
  rmse_test_c: number;
  fit_start: string;
  fit_end: string;
}

export interface Validation {
  ts: string[];
  measured_c: number[];
  predicted_c: number[];
}

export interface Tonight {
  ts: string[];
  predicted_c: number[];
  lower_c: number[];
  upper_c: number[];
  min_c: number;
  min_range_c: [number, number];
  min_ts: string;
  below_alert_from: string | null;
  below_18_from: string | null;
  hours_below_18: number | null;
}

export interface Fix {
  fix_id: string;
  label: string;
  cost_inr: number;
  min_c: number;
  gain_c: number;
  gain_per_100inr: number | null;
  evidence: "measured" | "assumed";
  assumption: string;
}

export interface EvidenceRequest {
  what: string;
  why: string;
}

export interface RoomResult {
  room_id: string;
  name: string;
  sleeper: Sleeper;
  state: RoomState;
  state_message: string;
  model: Model | null;
  validation: Validation | null;
  tonight: Tonight | null;
  fixes: Fix[] | null;
  evidence_request: EvidenceRequest | null;
}

export interface AlertFacts {
  room_name?: string;
  min_c?: number;
  min_range_c?: [number, number];
  min_time_local?: string;
  below_alert_from_local?: string | null;
  alert_level_c?: number;
  top_fix_label?: string | null;
  top_fix_min_c?: number | null;
  top_fix_cost_inr?: number | null;
}

export interface Alert {
  send: boolean;
  room_id: string | null;
  level: "none" | "warning" | "safety";
  facts: AlertFacts;
}

export interface RejectedFix {
  fix_id: string;
  reason: string;
  room_id?: string | null;
}

export interface Trace {
  readings_used: Record<string, number>;
  forecast_source: string;
  forecast_fetched_at: string;
  rules_fired: RuleFired[];
  fixes_considered: string[];
  fixes_rejected: RejectedFix[];
  thresholds: Record<string, number>;
  limitations: string[];
}

export interface Decision {
  engine_version: string;
  home_id: string;
  run_ts: string;
  data_label: DataLabel;
  safety: SafetyBlock;
  rooms: RoomResult[];
  alert: Alert;
  trace: Trace;
}

export interface AlertMessage {
  subject: string;
  body: string;
  generated_by?: "strands" | "template" | string;
}

/** POST /homes/{id}/run and GET /homes/{id}/latest */
export type RunResponse = Decision & { message?: AlertMessage };

// ---------- §1 Readings ----------

export type ReadingSource = "esp32" | "manual" | "csv_upload" | "simulated";

/** One row of GET /homes/{id}/readings, or of POST /readings */
export interface Reading {
  ts: string;
  temp_c: number;
  rh_pct?: number | null;
  heater_on?: number;
  source?: ReadingSource | string;
}
