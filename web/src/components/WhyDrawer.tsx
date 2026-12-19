import { useEffect } from "react";
import { fmtC, hhmm } from "../format";
import type { Decision } from "../types";

interface Props {
  decision: Decision;
  roomId: string;
  onClose: () => void;
}

/** "Why?" — shows the engine's own trace for one room. Nothing here is computed in the browser. */
export default function WhyDrawer({ decision, roomId, onClose }: Props) {
  const room = decision.rooms.find((r) => r.room_id === roomId);
  const { trace, safety } = decision;

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  if (!room) return null;
  const m = room.model;
  const rules = trace.rules_fired.filter((r) => r.room_id === null || r.room_id === roomId);
  // The engine tags each rejected fix with its room; show only this room's (untagged ones are shown everywhere).
  const rejected = trace.fixes_rejected.filter((f) => {
    const rid = (f as { room_id?: string | null }).room_id;
    return !rid || rid === roomId;
  });

  return (
    <div className="drawer-backdrop" onClick={onClose}>
      <aside className="drawer" onClick={(e) => e.stopPropagation()} aria-label={`Why: ${room.name}`}>
        <div className="drawer-head">
          <h3>Why? · {room.name}</h3>
          <button className="close" onClick={onClose} aria-label="Close">×</button>
        </div>

        <section>
          <h4>Result</h4>
          <p>{room.state_message}</p>
        </section>

        <section>
          <h4>Readings used</h4>
          <p className="mono">{trace.readings_used[roomId] ?? "—"} readings</p>
        </section>

        {m && (
          <section>
            <h4>Room model (learned from this room's readings)</h4>
            <ul className="kv">
              <li><span>Cooling rate k</span><span className="mono">{m.k_per_h} /h (range {m.k_range[0]}–{m.k_range[1]})</span></li>
              {m.has_heater_term && <li><span>Heater effect g</span><span className="mono">{m.g_c_per_h} °C/h</span></li>}
              <li><span>Error on unseen readings</span><span className="mono">{fmtC(m.rmse_test_c)} °C</span></li>
              <li><span>Readings to fit / to check</span><span className="mono">{m.n_train} / {m.n_test}</span></li>
              <li><span>Fit window</span><span className="mono">{hhmm(m.fit_start)}–{hhmm(m.fit_end)}</span></li>
            </ul>
          </section>
        )}

        <section>
          <h4>Forecast</h4>
          <p className="mono">{trace.forecast_source}, fetched {hhmm(trace.forecast_fetched_at)}</p>
        </section>

        <section>
          <h4>Thresholds</h4>
          <ul className="kv">
            {Object.entries(trace.thresholds).map(([k, v]) => (
              <li key={k}><span>{k}</span><span className="mono">{v}</span></li>
            ))}
          </ul>
        </section>

        <section>
          <h4>Safety rules fired</h4>
          {rules.length === 0 ? (
            <p className="muted">None</p>
          ) : (
            <ul>{rules.map((r, i) => <li key={i} className="mono">{r.rule}{r.room_id ? ` · ${r.room_id}` : " · whole home"}</li>)}</ul>
          )}
          {safety.warnings.map((w, i) => <p key={i} className="warn">{w}</p>)}
        </section>

        <section>
          <h4>Fixes considered</h4>
          <p className="mono">{trace.fixes_considered.join(", ") || "—"}</p>
          {rejected.length > 0 && (
            <>
              <h4>Fixes rejected</h4>
              <ul>{rejected.map((f, i) => <li key={`${f.fix_id}-${i}`}><span className="mono">{f.fix_id}</span>: {f.reason}</li>)}</ul>
            </>
          )}
        </section>

        <section>
          <h4>Limitations</h4>
          <ul>{trace.limitations.map((l, i) => <li key={i}>{l}</li>)}</ul>
        </section>
      </aside>
    </div>
  );
}