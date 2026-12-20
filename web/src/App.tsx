import { useEffect, useMemo, useState } from "react";
import { createPortal } from "react-dom";
import { getHome, getLatest, health, isMockMode, listHomes } from "./api";
import { fmtC, hhmm, inr, shortHomeName } from "./format";
import type { DataLabel, Home, HomeSummary, RunResponse } from "./types";
import Scene from "./scene/Scene";
import SidePanel from "./components/SidePanel";
import SensorPanel from "./components/SensorPanel";
import ValidationChart from "./components/ValidationChart";
import WhyDrawer from "./components/WhyDrawer";
import RunNow from "./components/RunNow";
import About from "./components/About";
import SetupForm from "./components/SetupForm";

const LABELS: Record<DataLabel, string> = {
  real: "Real data",
  simulated: "Simulated data",
  mixed: "Mixed data",
};

type ThemeChoice = "day" | "night" | "auto";

function homeFromUrl(): string | null {
  return new URLSearchParams(window.location.search).get("home");
}

function initialTheme(): ThemeChoice {
  const q = new URLSearchParams(window.location.search).get("theme");
  if (q === "day" || q === "night" || q === "auto") return q;
  try {
    const saved = window.localStorage.getItem("tp_theme");
    if (saved === "day" || saved === "night" || saved === "auto") return saved;
  } catch {
    /* ignore storage errors */
  }
  return "day";
}

/** Night between 19:00 and 06:00 IST (the window the engine forecasts). */
function isNightIST(): boolean {
  const h = Number(
    new Intl.DateTimeFormat("en-GB", {
      hour: "2-digit",
      hourCycle: "h23",
      timeZone: "Asia/Kolkata",
    }).format(new Date()),
  );
  return h >= 19 || h < 6;
}

/** "2026-12-19T19:00:00+05:30" -> "19 Dec 2026" */
function dateLabel(iso: string | undefined): string {
  if (!iso || iso.length < 10) return "";
  const months = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
  const m = months[Number(iso.slice(5, 7)) - 1];
  return `${Number(iso.slice(8, 10))} ${m} ${iso.slice(0, 4)}`;
}

export default function App() {
  const [homes, setHomes] = useState<HomeSummary[]>([]);
  const [homeId, setHomeId] = useState<string | null>(null);
  const [home, setHome] = useState<Home | null>(null);
  const [decision, setDecision] = useState<RunResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [runError, setRunError] = useState<string | null>(null);
  const [alertMessage, setAlertMessage] = useState<RunResponse["message"] | null>(null);
  const [showAlertPanel, setShowAlertPanel] = useState(false);
  const [whyRoom, setWhyRoom] = useState<string | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [showSetup, setShowSetup] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const [noRun, setNoRun] = useState<string | null>(null);
  const [alertNote, setAlertNote] = useState<string | null>(null);
  const [api, setApi] = useState<{ ok: boolean; version?: string; error?: string } | null>(null);
  const [theme, setTheme] = useState<ThemeChoice>(initialTheme);
  const [autoNight, setAutoNight] = useState(isNightIST());

  useEffect(() => {
    const id = window.setInterval(() => setAutoNight(isNightIST()), 60_000);
    return () => window.clearInterval(id);
  }, []);

  useEffect(() => {
    try {
      window.localStorage.setItem("tp_theme", theme);
    } catch {
      /* ignore */
    }
  }, [theme]);

  const night = theme === "night" || (theme === "auto" && autoNight);

  useEffect(() => {
    document.body.style.background = night ? "#0c1524" : "#eaf2f5";
  }, [night]);

  // 0. Backend health check (GET /health)
  useEffect(() => {
    health()
      .then((h) => setApi({ ok: !!h.ok, version: h.engine_version }))
      .catch((e: Error) => setApi({ ok: false, error: e.message }));
  }, []);

  // 1. Load homes list (GET /homes)
  useEffect(() => {
    listHomes()
      .then((list) => {
        const sorted = [...list].sort((a, b) =>
          (a.display_name ?? a.home_id).localeCompare(b.display_name ?? b.home_id),
        );
        setHomes(sorted);
        const fromUrl = homeFromUrl();
        const pick =
          sorted.find((h) => h.home_id === fromUrl) ??
          sorted.find((h) => h.home_id === "home_demo_delhi") ??
          sorted[0];
        setHomeId(pick ? pick.home_id : null);
        if (!pick) setLoading(false);
      })
      .catch((e: Error) => {
        setError(e.message);
        setLoading(false);
      });
  }, [refresh]);

  // 2. Load selected home config (GET /homes/{id}) + latest decision (GET /homes/{id}/latest)
  useEffect(() => {
    if (!homeId) return;
    let cancelled = false;
    Promise.all([getHome(homeId), getLatest(homeId).catch((e: Error) => e)])
      .then(([h, d]) => {
        if (cancelled) return;
        setHome(h);
        setError(null);
        setRunError(null);
        setShowAlertPanel(false);
        setNoRun(null);
        if (d instanceof Error) {
          setDecision(null);
          setAlertMessage(null);
          setNoRun(d.message);
          return;
        }
        setDecision(d);
        setAlertMessage(d.message ?? null);
        setSelected(d.alert?.room_id ?? d.rooms[0]?.room_id ?? null);
      })
      .catch((e: Error) => {
        if (!cancelled) setError(e.message);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [homeId]);

  function selectHome(id: string) {
    setWhyRoom(null);
    setLoading(true);
    setError(null);
    setRunError(null);
    setAlertMessage(null);
    setShowAlertPanel(false);
    setHomeId(id);
    const url = new URL(window.location.href);
    url.searchParams.set("home", id);
    window.history.replaceState(null, "", url);
  }

  const coWarning = decision?.safety.recommend_co_alarm
    ? decision.safety.warnings.find((w) => /alarm/i.test(w))
    : undefined;
  const selectedRoom = useMemo(
    () => decision?.rooms.find((r) => r.room_id === selected) ?? decision?.rooms[0],
    [decision, selected],
  );
  const hasAlertDot = !!decision?.alert?.send;
  const apiText = isMockMode
    ? "Mock mode"
    : api == null
      ? "Checking API…"
      : api.ok
        ? `API live · ${api.version ?? "?"}`
        : "API offline";
  const selectedRules = decision
    ? decision.trace.rules_fired.filter(
        (r) => r.room_id === null || r.room_id === selectedRoom?.room_id,
      )
    : [];
  const selectedRejected = decision
    ? decision.trace.fixes_rejected.filter((f) => !f.room_id || f.room_id === selectedRoom?.room_id)
    : [];

  return (
    <div className={`app ${night ? "theme-night" : "theme-day"}`}>
      {/* Single, crisp, everything-visible top bar (no hidden gear menu!) */}
      <header className="topbar">
        <div className="topbar-inner">
          <div className="brand">
            <svg viewBox="0 0 28 28" width="26" height="26" aria-hidden className="brand-icon">
              <path
                d="M11 4.5a2.5 2.5 0 0 1 5 0v11.1a5 5 0 1 1-5 0z"
                fill="none"
                stroke="#d9534f"
                strokeWidth="1.9"
                strokeLinejoin="round"
              />
              <circle cx="13.5" cy="19.5" r="2.3" fill="#e0483e" />
              <path d="M13.5 17.2V9.5" stroke="#e0483e" strokeWidth="1.9" strokeLinecap="round" />
              <path
                d="M17.8 11.5h2.1l1.2-2.8 1.7 5.2 1.1-2.4H26"
                fill="none"
                stroke={night ? "#7fa8d8" : "#3a5a80"}
                strokeWidth="1.6"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
            <h1>
              THERMOPULSE <span>– Cold-night alerts</span>
            </h1>
          </div>

          <div className="topbar-controls">
            <select
              className="home-select"
              value={homeId ?? ""}
              onChange={(e) => selectHome(e.target.value)}
              disabled={homes.length === 0}
              aria-label="Select home"
              title={home?.display_name ?? ""}
            >
              {homes.map((h) => (
                <option key={h.home_id} value={h.home_id} title={h.display_name}>
                  {shortHomeName(h.display_name)}
                </option>
              ))}
            </select>

            {decision && (
              <span
                className={`pill-data badge-${decision.data_label}`}
                title={`Data label: ${decision.data_label}`}
              >
                {LABELS[decision.data_label] ?? decision.data_label}
              </span>
            )}

            {homeId && (
              <RunNow
                key={homeId}
                homeId={homeId}
                onResult={(d) => {
                  setDecision(d);
                  setNoRun(null);
                  setSelected(d.alert?.room_id ?? d.rooms[0]?.room_id ?? null);
                }}
                onMessage={(m) => {
                  setAlertMessage(m);
                  if (m) setShowAlertPanel(true);
                }}
                onError={setRunError}
              />
            )}

            <button className="btn btn-ghost btn-add" onClick={() => setShowSetup(true)}>
              + Add home
            </button>
          </div>

          <div className="topbar-right">
            <span
              className={`api-pill ${isMockMode ? "is-mock" : api?.ok ? "is-ok" : api ? "is-down" : ""}`}
              title={api?.error ?? (api?.version ? `Engine ${api.version}` : "Checking /health")}
            >
              <i aria-hidden />
              <span>{apiText}</span>
            </span>

            <div className="theme-toggle" role="group" aria-label="Appearance theme">
              {(["day", "night", "auto"] as ThemeChoice[]).map((t) => (
                <button
                  key={t}
                  className={theme === t ? "on" : ""}
                  onClick={() => setTheme(t)}
                  aria-pressed={theme === t}
                >
                  {t === "day" ? "☀ Light" : t === "night" ? "☾ Dark" : "Auto"}
                </button>
              ))}
            </div>

            <button
              className="icon-btn bell-btn"
              onClick={() => setShowAlertPanel((v) => !v)}
              aria-label="Alert message preview"
              title="Open alert preview"
            >
              <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden>
                <path
                  d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9M13.7 21a2 2 0 0 1-3.4 0"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="1.8"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
              {hasAlertDot && <i className="bell-dot" aria-hidden />}
            </button>
          </div>
        </div>
      </header>

      <div className="shell">
        {runError && (
          <div className="error banner-space" role="alert">
            Run failed: {runError}
          </div>
        )}
        {error && <div className="error banner-space">Could not load: {error}</div>}
        {loading && !error && <div className="loading">Loading…</div>}

        {!loading && !error && !decision && noRun && home && (
          <div className="norun">
            <h2>{home.display_name}</h2>
            <p>No forecast yet for this home. {noRun}</p>
            {alertNote && <p className="alert-note">{alertNote}</p>}
            <p>Upload readings below, then press <strong>Run now</strong>.</p>
            <SensorPanel key={home.home_id} home={home} night={night} onUploaded={() => undefined} />
          </div>
        )}

        {!loading && !error && decision && home && (
          <>
            {/* Immediate plain-language takeaway strip so users don't have to click to understand */}
            {decision.alert.send && decision.alert.level === "warning" && (
              <div className="alert-strip is-warning" role="status">
                <strong>Tonight's alert:</strong>{" "}
                <span>
                  {decision.alert.facts.room_name ?? "Room"} may drop to{" "}
                  <b>{fmtC(decision.alert.facts.min_c)} °C</b> by{" "}
                  <b>{decision.alert.facts.min_time_local ?? "—"}</b>
                  {decision.alert.facts.below_alert_from_local
                    ? ` (below your ${fmtC(decision.alert.facts.alert_level_c)} °C alert from ${decision.alert.facts.below_alert_from_local})`
                    : ""}
                  .
                  {decision.alert.facts.top_fix_label
                    ? ` Best step: ${decision.alert.facts.top_fix_label} (${inr(decision.alert.facts.top_fix_cost_inr)} → about ${fmtC(decision.alert.facts.top_fix_min_c)} °C).`
                    : ""}
                </span>
              </div>
            )}
            {decision.alert.send && decision.alert.level === "safety" && (
              <div className="alert-strip is-safety" role="alert">
                <strong>Safety stop:</strong>{" "}
                <span>
                  Planning is refused for {decision.alert.facts.room_name ?? "this room"} due to its
                  heating setup. Read the warning below.
                </span>
              </div>
            )}
            {coWarning && (
              <div className="banner-co" role="alert">
                <strong>Carbon monoxide:</strong> {coWarning}
              </div>
            )}

            {/* Balanced equal-height main grid: both panels share exact top & bottom edges */}
            <main className="layout">
              <section className="stage-card" aria-label="Thermal forecast and flat cutaway">
                <div className="stage-head">
                  <div>
                    <p className="eyebrow">
                      Simulation &amp; Modeling · {dateLabel(decision.run_ts)} ·{" "}
                      {home.display_name}
                    </p>
                    <h2>Thermal Forecast &amp; Flat Cutaway</h2>
                  </div>
                  <div className="stage-badges">
                    <span className="meta-chip">
                      Alert level <b>{fmtC(home.alert_level_c)} °C</b>
                    </span>
                    <span className="meta-chip">
                      Budget <b>{inr(home.budget_inr)}</b>
                    </span>
                  </div>
                </div>

                <Scene
                  home={home}
                  decision={decision}
                  selected={selectedRoom?.room_id ?? null}
                  night={night}
                  onSelect={setSelected}
                  onWhy={setWhyRoom}
                />
              </section>

              <SidePanel
                rooms={decision.rooms}
                home={home}
                selected={selectedRoom}
                night={night}
                onSelect={setSelected}
                onWhy={setWhyRoom}
              />
            </main>

            {/* Always-visible Model Accuracy, Details & Trace row (nothing unnecessarily hidden) */}
            {selectedRoom && (
              <section className="insights-grid" aria-label="Model accuracy and engine trace">
                <div className="insight-card">
                  <div className="ic-head">
                    <h3>Model Accuracy · {selectedRoom.name}</h3>
                    {selectedRoom.model && (
                      <span className="meta-chip">
                        Error <b>{fmtC(selectedRoom.model.rmse_test_c)} °C</b>
                      </span>
                    )}
                  </div>
                  {selectedRoom.validation ? (
                    <ValidationChart
                      validation={selectedRoom.validation}
                      rmse={selectedRoom.model?.rmse_test_c}
                      night={night}
                    />
                  ) : (
                    <p className="muted">
                      No validation plot available for this room ({selectedRoom.state_message}).
                    </p>
                  )}
                </div>

                <div className="insight-card">
                  <div className="ic-head">
                    <h3>How the engine decided</h3>
                    <button
                      className="btn btn-ghost btn-sm"
                      onClick={() => setWhyRoom(selectedRoom.room_id)}
                    >
                      Open full trace
                    </button>
                  </div>
                  <dl className="kv-grid">
                    <div>
                      <dt>Readings used</dt>
                      <dd className="mono">{decision.trace.readings_used[selectedRoom.room_id] ?? "—"}</dd>
                    </div>
                    <div>
                      <dt>Forecast source</dt>
                      <dd className="mono">{decision.trace.forecast_source}</dd>
                    </div>
                    <div>
                      <dt>Cooling rate k</dt>
                      <dd className="mono">
                        {selectedRoom.model
                          ? `${selectedRoom.model.k_per_h} /h (${selectedRoom.model.k_range[0]}–${selectedRoom.model.k_range[1]})`
                          : "—"}
                      </dd>
                    </div>
                    <div>
                      <dt>Train / test split</dt>
                      <dd className="mono">
                        {selectedRoom.model
                          ? `${selectedRoom.model.n_train} / ${selectedRoom.model.n_test}`
                          : "—"}
                      </dd>
                    </div>
                    <div>
                      <dt>Fit window</dt>
                      <dd className="mono">
                        {selectedRoom.model
                          ? `${hhmm(selectedRoom.model.fit_start)}–${hhmm(selectedRoom.model.fit_end)}`
                          : "—"}
                      </dd>
                    </div>
                    <div>
                      <dt>Engine version</dt>
                      <dd className="mono">{decision.engine_version}</dd>
                    </div>
                  </dl>
                  <div className="trace-summary">
                    <span>
                      <b>Rules fired:</b>{" "}
                      {selectedRules.length
                        ? selectedRules.map((r) => r.rule).join(", ")
                        : "None"}
                    </span>
                    {selectedRejected.length > 0 && (
                      <span>
                        <b>Rejected fixes:</b> {selectedRejected.map((f) => f.fix_id).join(", ")}
                      </span>
                    )}
                  </div>
                </div>
              </section>
            )}

            <div className="below-fold">
              <SensorPanel key={home.home_id} home={home} night={night} onUploaded={() => undefined} />
              <About trace={decision.trace} />
            </div>

            {whyRoom && (
              <WhyDrawer decision={decision} roomId={whyRoom} onClose={() => setWhyRoom(null)} />
            )}
          </>
        )}
      </div>

      {!loading && !error && decision && (
        <footer className="statusbar">
          <span className="warn-tri" aria-hidden>
            <svg viewBox="0 0 24 24" width="15" height="15">
              <path
                d="M12 3.5L21 20H3L12 3.5z"
                fill="none"
                stroke="#d96b5f"
                strokeWidth="1.9"
                strokeLinejoin="round"
              />
              <path d="M12 10v4.5" stroke="#d96b5f" strokeWidth="1.9" strokeLinecap="round" />
              <circle cx="12" cy="17.2" r="1" fill="#d96b5f" />
            </svg>
          </span>
          <span>Last run {hhmm(decision.run_ts)} IST</span>
          <span className="sb-dot">·</span>
          <span>Cannot detect carbon monoxide</span>
          <span className="sb-dot">·</span>
          <span>Next scheduled run 19:00 IST</span>
          <span className="sb-dot">·</span>
          <span>engine {decision.engine_version}</span>
        </footer>
      )}

      {showAlertPanel && decision && createPortal(
        <div className={`preview ${night ? "theme-night" : "theme-day"}`} role="dialog" aria-label="Alert preview">
          <div className="preview-head">
            <strong>{alertMessage ? "Alert preview" : "Latest alert summary"}</strong>
            {alertMessage?.generated_by && (
              <span className="tag tag-estimate">{alertMessage.generated_by}</span>
            )}
            <button
              className="close"
              onClick={() => setShowAlertPanel(false)}
              aria-label="Close"
            >
              ×
            </button>
          </div>
          {alertMessage ? (
            <>
              <p className="preview-subject">{alertMessage.subject}</p>
              <p className="preview-body">{alertMessage.body}</p>
            </>
          ) : decision.alert.send && decision.alert.level === "warning" ? (
            <>
              <p className="preview-subject">
                {decision.alert.facts.room_name ?? "Room"} · {fmtC(decision.alert.facts.min_c)} °C by{" "}
                {decision.alert.facts.min_time_local ?? "—"}
              </p>
              <p className="preview-body">
                Below your alert level ({fmtC(decision.alert.facts.alert_level_c)} °C) from{" "}
                {decision.alert.facts.below_alert_from_local ?? "—"}.
                {decision.alert.facts.top_fix_label
                  ? ` Top fix: ${decision.alert.facts.top_fix_label} (${inr(decision.alert.facts.top_fix_cost_inr)}).`
                  : ""}
              </p>
            </>
          ) : decision.alert.send && decision.alert.level === "safety" ? (
            <p className="preview-body">
              Safety warning active for {decision.alert.facts.room_name ?? "this home"}. Read the
              room card for details.
            </p>
          ) : (
            <p className="preview-body">No active cold-night alert for the latest run.</p>
          )}
        </div>,
        document.querySelector(".app") ?? document.body,
      )}

      {showSetup && (
        <SetupForm
          onClose={() => setShowSetup(false)}
          onCreated={(id, alerts, email) => {
            setShowSetup(false);
            // Tell the caregiver what the backend did with their email (SNS needs a one-time confirmation).
            setAlertNote(
              alerts === "confirmation_email_sent" || alerts === "confirmation_pending"
                ? `Alerts: AWS has sent a "Confirm subscription" email to ${email}. Click the link in it, or no alerts will arrive.`
                : alerts === "subscribed"
                  ? `Alerts for this home will go to ${email}.`
                  : alerts === "no_valid_email"
                    ? "No valid caregiver email was given, so this home will not send email alerts."
                    : alerts
                      ? "Email alerts could not be set up for this home right now."
                      : null,
            );
            const url = new URL(window.location.href);
            url.searchParams.set("home", id);
            window.history.replaceState(null, "", url);
            setRefresh((n) => n + 1);
          }}
        />
      )}
    </div>
  );
}
