import { useEffect, useState } from "react";
import { getHome, getLatest, isMockMode, listHomes } from "./api";
import { hhmm } from "./format";
import type { DataLabel, Home, HomeSummary, RunResponse } from "./types";
import RoomCard from "./components/RoomCard";
import WhyDrawer from "./components/WhyDrawer";
import RunNow from "./components/RunNow";
import About from "./components/About";
import SetupForm from "./components/SetupForm";

const LABELS: Record<DataLabel, string> = {
  real: "Real data",
  simulated: "Simulated data",
  mixed: "Mixed data",
};

function homeFromUrl(): string | null {
  return new URLSearchParams(window.location.search).get("home");
}

export default function App() {
  const [homes, setHomes] = useState<HomeSummary[]>([]);
  const [homeId, setHomeId] = useState<string | null>(null);
  const [home, setHome] = useState<Home | null>(null);
  const [decision, setDecision] = useState<RunResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [whyRoom, setWhyRoom] = useState<string | null>(null);
  const [showSetup, setShowSetup] = useState(false);
  const [refresh, setRefresh] = useState(0);

  // 1. Load the list of homes (again after a new home is added).
  useEffect(() => {
    listHomes()
      .then((list) => {
        // Alphabetical, so the list order is stable (DynamoDB returns homes in no particular order).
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
    Promise.all([getHome(homeId), getLatest(homeId)])
      .then(([h, d]) => {
        if (cancelled) return;
        setHome(h);
        setDecision(d);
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

  return (
    <div className="app">
      <header className="header">
        <div>
          <h1>THERMOPULSE</h1>
          <p className="subtitle">Cold-night alerts for caregivers</p>
        </div>
        {isMockMode && <span className="badge badge-grey">Mock mode</span>}
      </header>

      <section className="toolbar">
        <label className="switcher">
          <span>Home</span>
          <select
            value={homeId ?? ""}
            onChange={(e) => selectHome(e.target.value)}
            disabled={homes.length === 0}
          >
            {homes.map((h) => (
              <option key={h.home_id} value={h.home_id}>
                {h.display_name}
              </option>
            ))}
          </select>
        </label>
        {decision && (
          <span className={`badge badge-${decision.data_label}`}>
            {LABELS[decision.data_label] ?? decision.data_label}
          </span>
        )}
        {homeId && <RunNow key={homeId} homeId={homeId} onResult={setDecision} />}
        <button className="btn btn-ghost" onClick={() => setShowSetup(true)}>Add a home</button>
      </section>

      {error && <div className="error">Could not load: {error}</div>}
      {loading && !error && <div className="loading">Loading…</div>}

      {!loading && !error && decision && home && (
        <>
          {coWarning && (
            <div className="banner-co" role="alert">
              <strong>Carbon monoxide:</strong> {coWarning}
            </div>
          )}

          <main className="grid">
            {decision.rooms.map((room) => (
              <RoomCard
                key={room.room_id}
                room={room}
                home={home}
                safety={decision.safety}
                onWhy={setWhyRoom}
              />
            ))}
          </main>

          <footer className="footer">
            Last run {hhmm(decision.run_ts)} · engine {decision.engine_version}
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