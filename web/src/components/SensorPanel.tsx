// Sensor panel: what the backend has stored for each room (GET /homes/{id}/readings),
// and a CSV upload that sends new readings to the backend (POST /readings).
// Shows measured values only; nothing here is predicted.

import { useEffect, useRef, useState } from "react";
import { Line, LineChart, ResponsiveContainer, Tooltip, YAxis } from "recharts";
import { getReadings, uploadReadings } from "../api";
import { fmtC, hhmm } from "../format";
import type { Home, Reading } from "../types";

interface Props {
  home: Home;
  night: boolean;
  onUploaded: () => void;
}

type ByRoom = Record<string, { rows: Reading[] | null; error: string | null }>;

/** Parse a contract CSV (ts,room_id,temp_c,rh_pct,heater_on). Returns rows grouped by room_id. */
function parseCsv(text: string): { byRoom: Record<string, Reading[]>; bad: number } {
  const lines = text.split(/\r?\n/).filter((l) => l.trim());
  if (!lines.length) return { byRoom: {}, bad: 0 };
  const head = lines[0].split(",").map((h) => h.trim().toLowerCase());
  const col = (n: string) => head.indexOf(n);
  const iTs = col("ts"), iRoom = col("room_id"), iT = col("temp_c"), iRh = col("rh_pct"), iH = col("heater_on");
  if (iTs < 0 || iT < 0) throw new Error("CSV needs at least the columns ts and temp_c");
  const byRoom: Record<string, Reading[]> = {};
  let bad = 0;
  for (const line of lines.slice(1)) {
    const c = line.split(",").map((v) => v.trim());
    const temp = Number(c[iT]);
    if (!c[iTs] || Number.isNaN(temp)) { bad++; continue; }
    const room = iRoom >= 0 ? c[iRoom] : "";
    const r: Reading = { ts: c[iTs], temp_c: temp };
    if (iRh >= 0 && c[iRh] !== "" && !Number.isNaN(Number(c[iRh]))) r.rh_pct = Number(c[iRh]);
    if (iH >= 0 && c[iH] !== "") r.heater_on = Number(c[iH]) ? 1 : 0;
    (byRoom[room] ??= []).push(r);
  }
  return { byRoom, bad };
}

export default function SensorPanel({ home, night, onUploaded }: Props) {
  const [data, setData] = useState<ByRoom>({});
  const [reload, setReload] = useState(0);
  const [targetRoom, setTargetRoom] = useState(home.rooms[0]?.room_id ?? "");
  const [status, setStatus] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const fileRef = useRef<HTMLInputElement>(null);

  useEffect(() => {
    let cancelled = false;
    // Last 48 h, the same window the engine learns from.
    const since = new Date(Date.now() - 48 * 3600 * 1000).toISOString();
    Promise.all(
      home.rooms.map((r) =>
        getReadings(home.home_id, r.room_id, since)
          .then((rows) => [r.room_id, { rows, error: null }] as const)
          .catch((e: Error) => [r.room_id, { rows: null, error: e.message }] as const),
      ),
    ).then((pairs) => {
      if (!cancelled) setData(Object.fromEntries(pairs));
    });
    return () => { cancelled = true; };
  }, [home, reload]);

  async function onFile(file: File) {
    setBusy(true);
    setStatus(null);
    try {
      const { byRoom, bad } = parseCsv(await file.text());
      const known = new Set(home.rooms.map((r) => r.room_id));
      let stored = 0;
      const skipped: string[] = [];
      for (const [roomKey, rows] of Object.entries(byRoom)) {
        const room = roomKey === "" ? targetRoom : roomKey; // CSV without room_id -> the room picked here
        if (!known.has(room)) { skipped.push(roomKey); continue; }
        stored += (await uploadReadings(home.home_id, room, "csv_upload", rows)).stored;
      }
      setStatus(
        `Stored ${stored} readings.` +
          (bad ? ` ${bad} rows skipped (bad ts or temp_c).` : "") +
          (skipped.length ? ` Rooms not in this home: ${skipped.join(", ")}.` : "") +
          " Press Run now to use them.",
      );
      setReload((n) => n + 1);
      onUploaded();
    } catch (e) {
      setStatus(`Upload failed: ${(e as Error).message}`);
    } finally {
      setBusy(false);
      if (fileRef.current) fileRef.current.value = "";
    }
  }

  const stroke = night ? "#8fb4ff" : "#2f6fdb";

  return (
    <section className="sensors">
      <div className="sensors-head">
        <h3>Sensor readings (measured)</h3>
        <div className="upload">
          <select value={targetRoom} onChange={(e) => setTargetRoom(e.target.value)} aria-label="Room for CSV without room_id">
            {home.rooms.map((r) => <option key={r.room_id} value={r.room_id}>{r.name}</option>)}
          </select>
          <input ref={fileRef} type="file" accept=".csv,text/csv" hidden
            onChange={(e) => e.target.files?.[0] && onFile(e.target.files[0])} />
          <button className="btn btn-ghost" disabled={busy} onClick={() => fileRef.current?.click()}>
            {busy ? "Uploading…" : "Upload CSV"}
          </button>
        </div>
      </div>
      {status && <p className="upload-status">{status}</p>}
      <div className="sensor-grid">
        {home.rooms.map((r) => {
          const d = data[r.room_id];
          const rows = d?.rows ?? null;
          const last = rows && rows.length ? rows[rows.length - 1] : null;
          return (
            <div key={r.room_id} className="sensor-card">
              <div className="sc-head">
                <strong>{r.name}</strong>
                {last && <span className="muted">{last.source ?? ""}</span>}
              </div>
              {!d && <p className="muted">Loading…</p>}
              {d?.error && <p className="error small">{d.error}</p>}
              {rows && rows.length === 0 && <p className="muted">No readings stored in the last 48 h.</p>}
              {last && (
                <>
                  <p className="sc-last">
                    Last reading <b>{fmtC(last.temp_c)} °C</b> at {hhmm(last.ts)} · {rows!.length} readings in 48 h
                  </p>
                  <ResponsiveContainer width="100%" height={64} minWidth={0} debounce={50}>
                    <LineChart data={rows!} margin={{ top: 6, right: 8, bottom: 6, left: 8 }}>
                      <YAxis hide domain={["dataMin - 0.5", "dataMax + 0.5"]} />
                      <Tooltip
                        contentStyle={{
                          background: night ? "#121f36" : "#ffffff",
                          border: `1px solid ${night ? "#2d4064" : "#d8e2ed"}`,
                          borderRadius: 10,
                          color: night ? "#e8eefb" : "#1d2330",
                          fontSize: 12,
                        }}
                        formatter={(v) => [`${fmtC(v as number)} °C`, "Measured"]}
                        labelFormatter={(_, p) => hhmm((p?.[0]?.payload as Reading | undefined)?.ts)}
                      />
                      <Line dataKey="temp_c" stroke={stroke} dot={false} strokeWidth={1.6} isAnimationActive={false} />
                    </LineChart>
                  </ResponsiveContainer>
                </>
              )}
            </div>
          );
        })}
      </div>
    </section>
  );
}
