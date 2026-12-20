import { useEffect, useMemo, useState } from "react";
import { getHome, getLatest, health, isMockMode, listHomes } from "./api";
import { hhmm } from "./format";
import type { DataLabel, Home, HomeSummary, RunResponse } from "./types";
import Scene from "./scene/Scene";
import SidePanel from "./components/SidePanel";
import SensorPanel from "./components/SensorPanel";
import WhyDrawer from "./components/WhyDrawer";
import RunNow from "./components/RunNow";
import About from "./components/About";
import SetupForm from "./components/SetupForm";

const LABELS: Record<DataLabel, string> = {
  real: "Real data",
  simulated: "Simulated data",
  mixed: "Mixed data",
};

type ThemeChoice = "auto" | "day" | "night";

function homeFromUrl(): string | null {
  return new URLSearchParams(window.location.search).get("home");
}

/** Night between 19:00 and 06:00 IST (the window the engine forecasts). */
function isNightIST(): boolean {
  const h = Number(
    new Intl.DateTimeFormat("en-GB", { hour: "2-digit", hourCycle: "h23", timeZone: "Asia/Kolkata" }).format(new Date()),
  );
  return h >= 19 || h < 6;
}

/** "2026-12-19T19:00:00+05:30" -> "19 Dec 2026" (string slicing, no timezone maths) */
function dateLabel(iso: string | undefined): string {
  if (!iso || iso.length < 10) return "";
  const m = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"][Number(iso.slice(5, 7)) - 1];
  return `${Number(iso.slice(8, 10))} ${m} ${iso.slice(0, 4)}`;
}

export default function App() {
  const [homes, setHomes] = useState<HomeSummary[]>([]);
  const [homeId, setHomeId] = useState<string | null>(null);
  const [home, setHome] = useState<Home | null>(null);
  const [decision, setDecision] = useState<RunResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [whyRoom, setWhyRoom] = useState<string | null>(null);
  const [selected, setSelected] = useState<string | null>(null);
  const [showSetup, setShowSetup] = useState(false);
  const [refresh, setRefresh] = useState(0);
  const [noRun, setNoRun] = useState<string | null>(null);
  const [api, setApi] = useState<{ ok: boolean; version?: string; error?: string } | null>(null);
  const [theme, setTheme] = useState<ThemeChoice>(() => {
    const q = new URLSearchParams(window.location.search).get("theme");
    return q === "day" || q === "night" ? q : "auto";
  });
  const [autoNight, setAutoNight] = useState(isNightIST());

  useEffect(() => {
    const id = window.setInterval(() => setAutoNight(isNightIST()), 60_000);
    return () => window.clearInterval(id);
  }, []);
  const night = theme === "night" || (theme === "auto" && autoNight);

  // 0. Is the backend reachable? (GET /health)
  useEffect(() => {
    health()
      .then((h) => setApi({ ok: !!h.ok, version: h.engine_version }))
      .catch((e: Error) => setApi({ ok: false, error: e.message }));
  }, []);

  // 1. Load the list of homes (again after a new home is added).
  useEffect(() => {
    listHomes()
      .then((list) => {
        const sorted = [...list].sort((a, b) =>
          (a.display_name ?? a.home_id).localeCompare(b.display_name ?? b.home_id),
        );
        setHomes(sorted);
        const fromUrl = homeFromUrl();
        const pick = sorted.find((h) => h.home_id === fromUrl) ?? sorted[0];
        setHomeId(pick ? pick.home_id : null);
        if (!pick) setLoading(false);
      })
      .catch((e: Error) => {
        setError(e.message);
        setLoading(false);
      });
  }, [refresh]);

  // 2. Load the selected home's config + latest Decision.
  useEffect(() => {
    if (!homeId) return;
    let cancelled = false;
    setLoading(true);
    setError(null);
    Promise.all([getHome(homeId), getLatest(homeId).catch((e: Error) => e)])
      .then(([h, d]) => {
        if (cancelled) return;
        setHome(h);
        setNoRun(null);
        if (d instanceof Error) {
          // A new home has no Decision yet (404 from /latest): show it and ask for a run.
          setDecision(null);
          setNoRun(d.message);
          return;
        }
        setDecision(d);
        // Open on the room the alert is about, else the first room.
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

  return (
    <div className={`app ${night ? "theme-night" : "theme-day"}`}>
      <header className="topbar">
        <div className="brand">
          <svg viewBox="0 0 24 24" width="26" height="26" aria-hidden>
            <path d="M10 3a2 2 0 0 1 4 0v10.3a4.5 4.5 0 1 1-4 0z" fill="none" stroke="currentColor" strokeWidth="1.8" />
            <circle cx="12" cy="17" r="2.2" fill="#e0483e" />
            <path d="M12 14.8V8" stroke="#e0483e" strokeWidth="1.8" strokeLinecap="round" />
          </svg>
          <h1>THERMOPULSE <span>– Cold-night alerts for caregivers</span></h1>
        </div>

        <select
          className="home-select"
          value={homeId ?? ""}
          onChange={(e) => selectHome(e.target.value)}
          disabled={homes.length === 0}
          aria-label="Home"
        >
          {homes.map((h) => (
            <option key={h.home_id} value={h.home_id}>
              {h.display_name}
            </option>
          ))}
        </select>
        {decision && (
          <span className={`badge badge-${decision.data_label}`}>
            {LABELS[decision.data_label] ?? decision.data_label}
          </span>
        )}
        {homeId && <RunNow key={homeId} homeId={homeId} onResult={(d) => { setDecision(d); setNoRun(null); setSelected(d.alert?.room_id ?? d.rooms[0]?.room_id ?? null); }} />}
        <button className="btn btn-ghost" onClick={() => setShowSetup(true)}>Add a home</button>

        <div className="topbar-right">
          <span
            className={`api ${isMockMode ? "api-mock" : api?.ok ? "api-ok" : api ? "api-down" : ""}`}
            title={api?.error ?? ""}
          >
            <i />
            {isMockMode ? "Mock mode" : api == null ? "Checking API…" : api.ok ? `API live · engine ${api.version ?? "?"}` : "API unreachable"}
          </span>
          <div className="theme-toggle" role="group" aria-label="Day or night view">
            {(["auto", "day", "night"] as ThemeChoice[]).map((t) => (
              <button key={t} className={theme === t ? "on" : ""} onClick={() => setTheme(t)}>
                {t === "auto" ? "Auto" : t === "day" ? "☀ Day" : "☾ Night"}
              </button>
            ))}
          </div>
        </div>
      </header>

      {error && <div className="error">Could not load: {error}</div>}
      {loading && !error && <div className="loading">Loading…</div>}
      {!loading && !error && !decision && noRun && home && (
        <div className="norun">
          <h2>{home.display_name}</h2>
          <p>No forecast yet for this home. {noRun}</p>
          <p>Upload readings below, then press <strong>Run now</strong>.</p>
          <SensorPanel key={home.home_id} home={home} night={night} onUploaded={() => undefined} />
        </div>
      )}

      {!loading && !error && decision && home && (
        <>
          <div className="title-row">
            <p className="eyebrow">
              Simulation &amp; Modeling · Tonight, {dateLabel(decision.run_ts)} · {home.display_name}
            </p>
            <h2>Thermal Forecast &amp; Flat Cutaway</h2>
          </div>

          {coWarning && (
            <div className="banner-co" role="alert">
              <strong>Carbon monoxide:</strong> {coWarning}
            </div>
          )}

          <main className="layout">
            <Scene
              home={home}
              decision={decision}
              selected={selectedRoom?.room_id ?? null}
              night={night}
              onSelect={setSelected}
              onWhy={setWhyRoom}
            />
            <SidePanel
              rooms={decision.rooms}
              home={home}
              selected={selectedRoom}
              night={night}
              onSelect={setSelected}
              onWhy={setWhyRoom}
            />
          </main>

          <SensorPanel key={home.home_id} home={home} night={night} onUploaded={() => undefined} />

          <footer className="statusbar">
            <span className="warn-co">⚠</span>
            <span>Last run {hhmm(decision.run_ts)} IST</span>·
            <span>Cannot detect carbon monoxide</span>·
            <span>Next scheduled run 19:00 IST</span>·
            <span className="muted-s">engine {decision.engine_version}</span>
          </footer>

          <About trace={decision.trace} />

          {whyRoom && (
            <WhyDrawer decision={decision} roomId={whyRoom} onClose={() => setWhyRoom(null)} />
          )}
        </>
      )}
      {showSetup && (
        <SetupForm
          onClose={() => setShowSetup(false)}
          onCreated={(id) => {
            setShowSetup(false);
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
