// The flat cutaway: one drawing for day and night (night = same drawing, darker lighting + lamps).
// Every number in the overlays comes from the Decision / Home JSON. The drawing itself shows no data
// except colour: each room is tinted by its state from the engine.

import type { ReactNode } from "react";
import { fmtC, hhmm, inr } from "../format";
import type { Decision, Fix, Home, HeaterType, RoomResult } from "../types";
import {
  ANCHORS, DIVIDER_H, DIVIDER_X, DOORWAY, VIEW_H, VIEW_W, WALL_H,
  boxFaces, iso, pct, pts, shade, type P3,
} from "./geom";

type Slot = "bedroom" | "inner";

interface Props {
  home: Home;
  decision: Decision;
  selected: string | null;
  night: boolean;
  onSelect: (roomId: string) => void;
  onWhy: (roomId: string) => void;
}

// ---------- tint: a display class picked from the engine's state, never a new number ----------

export type Tint = "cold" | "cool" | "warm" | "refused" | "blocked" | "check" | "none";

function tintOf(room: RoomResult | undefined, alertLevel: number, blocked: boolean): Tint {
  if (!room) return "none";
  switch (room.state) {
    case "planning_permitted":
      if (!room.tonight) return "none";
      if (room.tonight.below_alert_from || room.tonight.min_c < alertLevel) return "cold";
      if (room.tonight.below_18_from) return "cool";
      return "warm";
    case "planning_refused":
      return blocked ? "blocked" : "refused";
    case "inconsistent_readings":
    case "insufficient_readings":
    case "model_unavailable":
      return "check";
    default:
      return "none";
  }
}

// ---------- small drawing helpers ----------

function Box({ b, color, stroke = true }: { b: [number, number, number, number, number, number]; color: string; stroke?: boolean }) {
  const f = boxFaces(...b);
  const s = stroke ? shade(color, 0.62) : "none";
  return (
    <g strokeWidth={0.8} strokeLinejoin="round">
      <polygon points={f.left} fill={shade(color, 0.86)} stroke={s} />
      <polygon points={f.right} fill={shade(color, 0.7)} stroke={s} />
      <polygon points={f.top} fill={color} stroke={s} />
    </g>
  );
}

function Poly({ p, cls, fill, stroke, sw }: { p: P3[]; cls?: string; fill?: string; stroke?: string; sw?: number }) {
  return <polygon points={pts(p)} className={cls} fill={fill} stroke={stroke} strokeWidth={sw} />;
}

function Line3({ a, b, stroke, sw = 1, cls }: { a: P3; b: P3; stroke?: string; sw?: number; cls?: string }) {
  const [x1, y1] = iso(a);
  const [x2, y2] = iso(b);
  return <line x1={x1} y1={y1} x2={x2} y2={y2} stroke={stroke} strokeWidth={sw} className={cls} />;
}

function curve(a: P3, m: P3, b: P3): string {
  const [x1, y1] = iso(a), [mx, my] = iso(m), [x2, y2] = iso(b);
  return `M${x1},${y1} Q${mx},${my} ${x2},${y2}`;
}

// ---------- furniture ----------

function Heater({ type, at }: { type: HeaterType; at: [number, number] }) {
  const [x, y] = at;
  if (type === "none") return null;
  if (type === "electric") {
    // oil-filled radiator with fins
    return (
      <g>
        <Box b={[x, y, 0.12, x + 0.5, y + 0.7, 1.1]} color="#eef0f2" />
        {[0.12, 0.24, 0.36, 0.48, 0.6].map((d) => (
          <Line3 key={d} a={[x, y + d, 0.2]} b={[x, y + d, 1.0]} stroke="#b9c0c8" />
        ))}
      </g>
    );
  }
  if (type === "charcoal") {
    // angithi: metal bucket with glowing coals
    return (
      <g>
        <Box b={[x + 0.05, y + 0.05, 0, x + 0.5, y + 0.6, 0.7]} color="#4a4f57" />
        <Poly p={[[x + 0.1, y + 0.1, 0.71], [x + 0.45, y + 0.1, 0.71], [x + 0.45, y + 0.55, 0.71], [x + 0.1, y + 0.55, 0.71]]} fill="#ff6a2b" />
        <circle cx={iso([x + 0.28, y + 0.32, 0.72])[0]} cy={iso([x + 0.28, y + 0.32, 0.72])[1]} r={9} className="coal-glow" />
      </g>
    );
  }
  // gas / kerosene / wood / unknown: fuel heater with a flame panel
  return (
    <g>
      <Box b={[x, y, 0, x + 0.55, y + 0.7, 1.3]} color="#b9c0c8" />
      <Poly p={[[x + 0.08, y + 0.7, 0.25], [x + 0.47, y + 0.7, 0.25], [x + 0.47, y + 0.7, 0.75], [x + 0.08, y + 0.7, 0.75]]} fill="#ff8a3d" />
    </g>
  );
}

function Sensor({ at, warn }: { at: P3; warn: boolean }) {
  const [sx, sy] = iso(at);
  return (
    <g>
      <rect x={sx - 7} y={sy - 9} width={14} height={18} rx={3} fill="#ffffff" stroke="#9aa4b2" />
      <circle cx={sx} cy={sy - 3} r={2.2} fill={warn ? "#e0a100" : "#2fa35a"} />
      {warn && <circle cx={sx} cy={sy} r={14} className="sensor-ping" />}
    </g>
  );
}

function Room3D({ home }: { home: Home }) {
  const H = WALL_H;
  const heaterL = (home.rooms[0]?.heater?.type ?? "none") as HeaterType;
  const heaterR = (home.rooms[1]?.heater?.type ?? "none") as HeaterType;
  const floorLines = [1, 2, 3, 4, 5, 6, 7];

  return (
    <g>
      {/* floor slab + floor */}
      <Poly p={[[0, 8, 0], [10, 8, 0], [10, 8, -0.35], [0, 8, -0.35]]} cls="slab-l" />
      <Poly p={[[10, 0, 0], [10, 8, 0], [10, 8, -0.35], [10, 0, -0.35]]} cls="slab-r" />
      <Poly p={[[0, 0, 0], [10, 0, 0], [10, 8, 0], [0, 8, 0]]} cls="floor" />
      {floorLines.map((y) => (
        <Line3 key={y} a={[0, y, 0]} b={[10, y, 0]} cls="plank" />
      ))}

      {/* back walls */}
      <Poly p={[[0, 0, 0], [0, 8, 0], [0, 8, H], [0, 0, H]]} cls="wall-left" />
      <Poly p={[[0, 0, 0], [10, 0, 0], [10, 0, H], [0, 0, H]]} cls="wall-back" />
      <Poly p={[[0, 0, 0], [0, 8, 0], [0, 8, 0.25], [0, 0, 0.25]]} cls="skirting" />
      <Poly p={[[0, 0, 0], [10, 0, 0], [10, 0, 0.25], [0, 0, 0.25]]} cls="skirting" />
      {/* wall caps and cut ends */}
      <Poly p={[[-0.25, -0.25, H], [10, -0.25, H], [10, 0, H], [0, 0, H], [0, 8, H], [-0.25, 8, H]]} cls="wall-cap" />
      <Poly p={[[-0.25, 8, 0], [0, 8, 0], [0, 8, H], [-0.25, 8, H]]} cls="wall-cut" />
      <Poly p={[[10, -0.25, 0], [10, 0, 0], [10, 0, H], [10, -0.25, H]]} cls="wall-cut" />

      {/* ----- bedroom (left) ----- */}
      {/* window on the left wall */}
      <Poly p={[[0, 1.8, 1.5], [0, 3.6, 1.5], [0, 3.6, 3.5], [0, 1.8, 3.5]]} fill="#f7f7f5" stroke="#c9ced6" />
      <Poly p={[[0, 1.92, 1.62], [0, 3.48, 1.62], [0, 3.48, 3.38], [0, 1.92, 3.38]]} cls="sky" />
      <Line3 a={[0, 2.7, 1.62]} b={[0, 2.7, 3.38]} stroke="#f7f7f5" sw={3} />
      <Line3 a={[0, 1.92, 2.5]} b={[0, 3.48, 2.5]} stroke="#f7f7f5" sw={3} />
      <Poly p={[[0.04, 1.35, 1.2], [0.04, 1.85, 1.2], [0.04, 1.85, 3.8], [0.04, 1.35, 3.8]]} fill="#d6b27a" />
      <Poly p={[[0.04, 3.55, 1.2], [0.04, 4.05, 1.2], [0.04, 4.05, 3.8], [0.04, 3.55, 3.8]]} fill="#d6b27a" />
      <Line3 a={[0.06, 1.2, 3.85]} b={[0.06, 4.2, 3.85]} stroke="#8a6a44" sw={2.5} />

      {/* outside door on the back wall + gap under it */}
      <Poly p={[[4.2, 0, 0], [5.4, 0, 0], [5.4, 0, 3.3], [4.2, 0, 3.3]]} fill="#9a6b45" stroke="#6e4a2e" />
      <Poly p={[[4.35, 0, 1.8], [5.25, 0, 1.8], [5.25, 0, 3.1], [4.35, 0, 3.1]]} fill="none" stroke="#7b5536" />
      <Poly p={[[4.35, 0, 0.3], [5.25, 0, 0.3], [5.25, 0, 1.6], [4.35, 0, 1.6]]} fill="none" stroke="#7b5536" />
      <circle cx={iso([5.2, 0, 1.6])[0]} cy={iso([5.2, 0, 1.6])[1]} r={3} fill="#d8c07a" />
      <Poly p={[[4.2, 0, 0], [5.4, 0, 0], [5.4, 0, 0.07], [4.2, 0, 0.07]]} fill="#2b2f36" />

      {/* clock above the door, family photo above the bed */}
      <g>
        <circle cx={iso([4.8, 0, 3.9])[0]} cy={iso([4.8, 0, 3.9])[1]} r={14} fill="#fbfaf6" stroke="#6e4a2e" strokeWidth={2.5} />
        <line x1={iso([4.8, 0, 3.9])[0]} y1={iso([4.8, 0, 3.9])[1]} x2={iso([4.8, 0, 3.9])[0]} y2={iso([4.8, 0, 3.9])[1] - 9} stroke="#333" strokeWidth={1.8} />
        <line x1={iso([4.8, 0, 3.9])[0]} y1={iso([4.8, 0, 3.9])[1]} x2={iso([4.8, 0, 3.9])[0] + 6} y2={iso([4.8, 0, 3.9])[1] + 2} stroke="#333" strokeWidth={1.8} />
      </g>
      <Poly p={[[1.8, 0, 2.5], [2.8, 0, 2.5], [2.8, 0, 3.35], [1.8, 0, 3.35]]} fill="#6e4a2e" />
      <Poly p={[[1.9, 0, 2.6], [2.7, 0, 2.6], [2.7, 0, 3.25], [1.9, 0, 3.25]]} fill="#e9d9b8" />
      <circle cx={iso([2.15, 0, 2.95])[0]} cy={iso([2.15, 0, 2.95])[1]} r={4} fill="#a07650" />
      <circle cx={iso([2.45, 0, 2.95])[0]} cy={iso([2.45, 0, 2.95])[1]} r={4} fill="#7d5a3c" />

      <Heater type={heaterL} at={[0.15, 0.3]} />

      {/* bed: headboard, frame, mattress, pillow, quilt with Dadi asleep */}
      <Box b={[1.0, 0.0, 0, 3.6, 0.25, 2.0]} color="#9a6b45" />
      <Box b={[1.0, 0.25, 0, 3.6, 4.6, 0.6]} color="#9a6b45" />
      <Box b={[1.1, 0.3, 0.6, 3.5, 4.5, 0.95]} color="#f3efe8" />
      <Box b={[1.4, 0.45, 0.95, 3.2, 1.3, 1.22]} color="#ffffff" />
      <g>
        {(() => {
          const [hx, hy] = iso([2.3, 0.95, 1.45]);
          return (
            <>
              <ellipse cx={hx} cy={hy} rx={11} ry={12} fill="#d9a982" />
              <path d={`M${hx - 11},${hy - 2} Q${hx},${hy - 18} ${hx + 11},${hy - 2} Q${hx},${hy - 9} ${hx - 11},${hy - 2}`} fill="#c9c9cf" />
            </>
          );
        })()}
      </g>
      <Box b={[1.15, 1.35, 0.95, 3.45, 4.52, 1.12]} color="#e9a49c" />
      <Box b={[1.55, 1.4, 1.12, 3.05, 3.5, 1.3]} color="#eaa9a1" stroke={false} />
      {/* floral pattern dots on the quilt */}
      {[[1.5, 2.0], [2.2, 2.6], [2.9, 1.9], [1.8, 3.4], [2.6, 3.9], [3.2, 3.2], [1.4, 4.2], [2.9, 4.3]].map(([qx, qy], i) => {
        const [cx, cy] = iso([qx, qy, qx > 1.55 && qx < 3.05 && qy < 3.5 ? 1.31 : 1.13]);
        return <circle key={i} cx={cx} cy={cy} r={3.2} fill={i % 2 ? "#c75b6a" : "#7da36b"} opacity={0.85} />;
      })}

      {/* steel almirah against the left wall */}
      <Box b={[0.0, 4.9, 0, 1.0, 6.7, 3.6]} color="#8d9ea6" />
      <Line3 a={[0.5, 6.7, 0.15]} b={[0.5, 6.7, 3.45]} stroke="#5f6f77" />
      <Line3 a={[0.38, 6.7, 1.7]} b={[0.38, 6.7, 2.0]} stroke="#3f4b52" sw={2} />
      <Line3 a={[0.62, 6.7, 1.7]} b={[0.62, 6.7, 2.0]} stroke="#3f4b52" sw={2} />

      {/* floor mat beside the bed */}
      <Poly p={[[3.9, 2.6, 0.02], [5.0, 2.6, 0.02], [5.0, 3.5, 0.02], [3.9, 3.5, 0.02]]} fill="#b5874f" stroke="#8f6a3c" />

      {/* ----- divider wall, cut low, with a doorway ----- */}
      <Box b={[DIVIDER_X, 0, 0, DIVIDER_X + 0.25, DOORWAY[0], DIVIDER_H]} color="#dde3ea" />
      <Box b={[DIVIDER_X, DOORWAY[1], 0, DIVIDER_X + 0.25, 8, DIVIDER_H]} color="#dde3ea" />
      <Poly p={[[DIVIDER_X, 0, DIVIDER_H], [DIVIDER_X + 0.25, 0, DIVIDER_H], [DIVIDER_X + 0.25, DOORWAY[0], DIVIDER_H], [DIVIDER_X, DOORWAY[0], DIVIDER_H]]} cls="wall-cut" />
      <Poly p={[[DIVIDER_X, DOORWAY[1], DIVIDER_H], [DIVIDER_X + 0.25, DOORWAY[1], DIVIDER_H], [DIVIDER_X + 0.25, 8, DIVIDER_H], [DIVIDER_X, 8, DIVIDER_H]]} cls="wall-cut" />

      {/* ----- inner room (right): no window ----- */}
      {/* stool and small table with kettle and a lamp */}
      <Box b={[6.75, 0.45, 0.75, 7.25, 0.95, 0.85]} color="#9a6b45" />
      <Box b={[6.8, 0.5, 0, 6.88, 0.58, 0.75]} color="#7b5536" stroke={false} />
      <Box b={[7.12, 0.82, 0, 7.2, 0.9, 0.75]} color="#7b5536" stroke={false} />
      <Box b={[8.75, 0.82, 0, 8.85, 0.92, 1.15]} color="#7b5536" stroke={false} />
      <Box b={[9.7, 0.82, 0, 9.8, 0.92, 1.15]} color="#7b5536" stroke={false} />
      <Box b={[8.7, 0.15, 1.15, 9.85, 0.95, 1.25]} color="#9a6b45" />
      {(() => {
        const [kx, ky] = iso([9.05, 0.55, 1.25]);
        return (
          <g>
            <path d={`M${kx - 9},${ky} Q${kx - 10},${ky - 16} ${kx},${ky - 17} Q${kx + 10},${ky - 16} ${kx + 9},${ky} Z`} fill="#c9a24a" stroke="#8f7230" />
            <path d={`M${kx + 8},${ky - 10} L${kx + 16},${ky - 15}`} stroke="#8f7230" strokeWidth={2.2} />
          </g>
        );
      })()}
      {(() => {
        const [lx, ly] = iso([9.55, 0.45, 1.25]);
        return (
          <g>
            <rect x={lx - 1.5} y={ly - 16} width={3} height={16} fill="#6e4a2e" />
            <path d={`M${lx - 9},${ly - 14} L${lx + 9},${ly - 14} L${lx + 5},${ly - 26} L${lx - 5},${ly - 26} Z`} fill="#f2e3c2" stroke="#c9b58a" />
          </g>
        );
      })()}

      {/* bedding on the floor (where the "sleep here" fix points) */}
      <Box b={[7.0, 1.4, 0, 8.9, 4.2, 0.3]} color="#f1ede4" />
      <Box b={[7.2, 1.5, 0.3, 8.7, 2.1, 0.5]} color="#ffffff" />
      <Box b={[7.05, 2.4, 0.3, 8.85, 4.18, 0.42]} color="#86a5cc" />

      <Heater type={heaterR} at={[9.2, 3.1]} />
    </g>
  );
}

// ---------- overlays ----------

/** Which drawn object a fix points at (by the engine's fix_id). */
function anchorFor(fixId: string, slot: Slot): { at: P3; side: "left" | "right" } | null {
  const a = ANCHORS[slot] as Record<string, P3>;
  if (fixId.startsWith("move_to:")) return null; // drawn as the arrow
  if (["window_film", "heavy_curtain", "curtain_plus_strip"].includes(fixId))
    return a.window ? { at: [a.window[0], a.window[1], 1.0], side: "left" } : null;
  if (fixId === "door_draft_strip") return a.door ? { at: a.door, side: "right" } : null;
  if (fixId === "preheat_1h") return a.heater ? { at: a.heater, side: slot === "bedroom" ? "right" : "left" } : null;
  return null;
}

function FixTag({ fix, at, side }: { fix: Fix; at: P3; side: "left" | "right" }) {
  return (
    <>
    <i className="tagdot" style={pct(at)} />
    <div className={`fixtag fixtag-${side}`} style={pct(at)} title={fix.assumption}>
      <strong>{fix.label}</strong>
      <span>
        {inr(fix.cost_inr)} · +{fmtC(fix.gain_c)} °C
        <em className={fix.evidence === "measured" ? "ev-m" : "ev-a"}>
          {fix.evidence === "measured" ? "Measured" : "Team estimate"}
        </em>
      </span>
    </div>
    </>
  );
}

function RoomCardOverlay({
  room, home, decision, slot, onWhy, onSelect, selected,
}: {
  room: RoomResult; home: Home; decision: Decision; slot: Slot;
  onWhy: (id: string) => void; onSelect: (id: string) => void; selected: boolean;
}) {
  let body: ReactNode;
  const t = room.tonight;
  if (room.state === "planning_permitted" && t) {
    body = (
      <>
        <div className="big">
          {fmtC(t.min_c)} °C <small>by {hhmm(t.min_ts)}</small>
        </div>
        <div className="est">Model estimate</div>
        <div className="range">Range {fmtC(t.min_range_c[0])}–{fmtC(t.min_range_c[1])} °C</div>
        {t.below_alert_from ? (
          <span className="pill pill-red" title={`Your alert level: ${fmtC(home.alert_level_c)} °C`}>Below alert level from {hhmm(t.below_alert_from)}</span>
        ) : (
          <span className="pill pill-ok">Stays above your alert level ({fmtC(home.alert_level_c)} °C)</span>
        )}
      </>
    );
  } else if (room.state === "planning_refused") {
    const blocked = decision.safety.status === "blocked";
    const warnings = decision.safety.warnings.filter((w) => !/alarm/i.test(w));
    body = (
      <>
        <div className="big small-big">{blocked ? "One question before we can plan" : "We can't plan for this room"}</div>
        <div className="safety-text">{(warnings.length ? warnings : [room.state_message]).map((w, i) => <p key={i}>{w}</p>)}</div>
      </>
    );
  } else if (room.state === "inconsistent_readings" || room.state === "insufficient_readings") {
    body = (
      <>
        <div className="big small-big">{room.state === "inconsistent_readings" ? "Check the sensor" : "Not enough readings yet"}</div>
        {room.evidence_request ? (
          <>
            <p className="ev-what">{room.evidence_request.what}</p>
            <p className="ev-why">{room.evidence_request.why}</p>
          </>
        ) : <p className="ev-why">{room.state_message}</p>}
      </>
    );
  } else {
    body = (
      <>
        <div className="big small-big">Prediction unavailable</div>
        <p className="ev-why">{room.state_message}</p>
      </>
    );
  }

  const sleeper = room.sleeper === "none" ? null : room.sleeper[0].toUpperCase() + room.sleeper.slice(1);
  return (
    <div className={`roomcard roomcard-${slot} state-${room.state} ${selected ? "is-selected" : ""}`}>
      <div className="rc-head">
        <span className="rc-name">{room.name}</span>
        {sleeper && <span className="rc-sleeper">{sleeper}</span>}
      </div>
      {body}
      <div className="rc-actions">
        <button className="link" onClick={() => onWhy(room.room_id)}>Why?</button>
        <button className="link" onClick={() => onSelect(room.room_id)}>
          {selected ? "Shown on the right" : "Show details →"}
        </button>
      </div>
    </div>
  );
}

export default function Scene({ home, decision, selected, night, onSelect, onWhy }: Props) {
  const blocked = decision.safety.status === "blocked";
  const left = decision.rooms[0];
  const right = decision.rooms[1];
  const tL = tintOf(left, home.alert_level_c, blocked);
  const tR = tintOf(right, home.alert_level_c, blocked);

  const sel = decision.rooms.find((r) => r.room_id === selected) ?? left;
  const selSlot: Slot = sel === right ? "inner" : "bedroom";
  const selFixes = sel?.state === "planning_permitted" ? sel.fixes ?? [] : [];
  const move = selFixes.find((f) => f.fix_id.startsWith("move_to:"));
  // One tag per drawn object: the best-ranked fix for that object (the full ranked list is on the right).
  const tagged: { fix: Fix; at: P3; side: "left" | "right" }[] = [];
  const used = new Set<string>();
  for (const f of selFixes) {
    const a = anchorFor(f.fix_id, selSlot);
    if (!a) continue;
    const key = a.at.join(",");
    if (used.has(key)) continue;
    used.add(key);
    tagged.push({ fix: f, ...a });
  }

  const cold = (t: Tint) => t === "cold" || t === "cool";
  const [cbx, cby] = iso(ANCHORS.cardBedroom);
  const [cix, ciy] = iso(ANCHORS.cardInner);

  return (
    <div className={`scene ${night ? "is-night" : "is-day"}`}>
      <svg viewBox={`0 0 ${VIEW_W} ${VIEW_H}`} role="img" aria-label={`Cutaway of ${home.display_name}`}>
        <defs>
          <filter id="nightLight">
            <feColorMatrix type="matrix" values="0.42 0 0 0 0.02  0 0.47 0 0 0.03  0 0 0.62 0 0.08  0 0 0 1 0" />
          </filter>
          <radialGradient id="lampGlow">
            <stop offset="0%" stopColor="#ffd98a" stopOpacity="0.85" />
            <stop offset="100%" stopColor="#ffb84d" stopOpacity="0" />
          </radialGradient>
          <marker id="arrowHead" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse">
            <path d="M0,0 L10,5 L0,10 z" className="arrow-head" />
          </marker>
        </defs>

        {/* the same drawing in both themes; night only changes the light */}
        <g filter={night ? "url(#nightLight)" : undefined}>
          <Room3D home={home} />
        </g>

        {/* window sky: day haze or night sky with moon and stars */}
        {night && (
          <g>
            <Poly p={[[0, 1.92, 1.62], [0, 3.48, 1.62], [0, 3.48, 3.38], [0, 1.92, 3.38]]} fill="#0f1b33" />
            {([[0, 2.2, 3.1], [0, 3.1, 2.9], [0, 2.5, 2.2], [0, 3.3, 1.9]] as P3[]).map((p, i) => (
              <circle key={i} cx={iso(p)[0]} cy={iso(p)[1]} r={1.3} fill="#dfe8ff" />
            ))}
            <circle cx={iso([0, 2.3, 2.75])[0]} cy={iso([0, 2.3, 2.75])[1]} r={6} fill="#f4f1dc" />
            <Line3 a={[0, 2.7, 1.62]} b={[0, 2.7, 3.38]} stroke="#59647a" sw={3} />
            <Line3 a={[0, 1.92, 2.5]} b={[0, 3.48, 2.5]} stroke="#59647a" sw={3} />
            {/* table lamp in the inner room */}
            <circle cx={iso([9.55, 0.45, 1.7])[0]} cy={iso([9.55, 0.45, 1.7])[1]} r={70} fill="url(#lampGlow)" />
          </g>
        )}

        {/* room tints from the engine's state */}
        <g className="tints">
          <polygon className={`tint tint-${tL}`} points={pts([[0, 0, 0], [DIVIDER_X, 0, 0], [DIVIDER_X, 8, 0], [0, 8, 0]])} />
          <polygon className={`tint tint-${tL} tint-wall`} points={pts([[0, 0, 0], [0, 8, 0], [0, 8, WALL_H], [0, 0, WALL_H]])} />
          <polygon className={`tint tint-${tL} tint-wall`} points={pts([[0, 0, 0], [DIVIDER_X, 0, 0], [DIVIDER_X, 0, WALL_H], [0, 0, WALL_H]])} />
          <polygon className={`tint tint-${right ? tR : "none"}`} points={pts([[DIVIDER_X + 0.25, 0, 0], [10, 0, 0], [10, 8, 0], [DIVIDER_X + 0.25, 8, 0]])} />
          <polygon className={`tint tint-${right ? tR : "none"} tint-wall`} points={pts([[DIVIDER_X, 0, 0], [10, 0, 0], [10, 0, WALL_H], [DIVIDER_X, 0, WALL_H]])} />
        </g>

        {/* cold air: only where the engine says the room gets cold tonight */}
        {cold(tL) && (home.rooms[0]?.window_count ?? 0) > 0 && (
          <g className="gusts">
            <path d={curve([0.1, 2.3, 2.9], [1.2, 2.9, 2.6], [2.0, 3.2, 1.9])} />
            <path d={curve([0.1, 3.0, 2.2], [1.0, 3.6, 1.9], [1.7, 4.3, 1.4])} />
          </g>
        )}
        {cold(tL) && (
          <g className="gusts">
            <path d={curve([4.6, 0.05, 0.08], [4.7, 0.7, 0.06], [4.4, 1.5, 0.05])} />
            <path d={curve([5.1, 0.05, 0.08], [5.3, 0.8, 0.06], [5.1, 1.6, 0.05])} />
          </g>
        )}

        {/* "sleep in the other room" fix: arrow from the bed through the doorway */}
        {move && selSlot === "bedroom" && (
          <path className="move-arrow" d={curve([2.8, 4.4, 1.1], [6.1, 7.4, 0.8], [7.9, 3.2, 0.6])} markerEnd="url(#arrowHead)" />
        )}

        {/* sensors */}
        <Sensor at={ANCHORS.bedroom.sensor} warn={tL === "check"} />
        {right && <Sensor at={ANCHORS.inner.sensor} warn={tR === "check"} />}

        {/* leader lines from the room cards */}
        <line className="leader" x1={310} x2={cbx} y1={95} y2={cby + 40} />
        <circle className="leader-dot" cx={cbx} cy={cby + 40} r={3.5} />
        {right && (
          <>
            <line className="leader" x1={820} x2={cix} y1={230} y2={ciy + 40} />
            <circle className="leader-dot" cx={cix} cy={ciy + 40} r={3.5} />
          </>
        )}
      </svg>

      {/* HTML overlays positioned on the drawing */}
      <div className="overlays">
        {left && (
          <RoomCardOverlay room={left} home={home} decision={decision} slot="bedroom"
            onWhy={onWhy} onSelect={onSelect} selected={sel === left} />
        )}
        {right && (
          <RoomCardOverlay room={right} home={home} decision={decision} slot="inner"
            onWhy={onWhy} onSelect={onSelect} selected={sel === right} />
        )}
        {!right && <div className="room-off" style={pct([8.2, 3.4, 0.4])}>No sensor in this room</div>}

        {left && <div className="floor-label" style={pct(ANCHORS.bedroom.label)}>{left.name}</div>}
        {right && <div className="floor-label" style={pct(ANCHORS.inner.label)}>{right.name}</div>}

        {tagged.map(({ fix, at, side }) => (
          <FixTag key={fix.fix_id} fix={fix} at={at} side={side} />
        ))}
        {move && selSlot === "bedroom" && (
          <div className="fixtag fixtag-move" style={pct([6.4, 7.0, 0.3])} title={move.assumption}>
            <strong>{move.label}</strong>
            <span>
              {inr(move.cost_inr)} · +{fmtC(move.gain_c)} °C
              <em className={move.evidence === "measured" ? "ev-m" : "ev-a"}>
                {move.evidence === "measured" ? "Measured" : "Team estimate"}
              </em>
            </span>
          </div>
        )}
      </div>

      <div className="legend">
        <span><i className="sw sw-cold" />Below your alert level</span>
        <span><i className="sw sw-cool" />Below 18 °C</span>
        <span><i className="sw sw-warm" />Stays above 18 °C</span>
        <span><i className="sw sw-refused" />Safety stop</span>
        <span><i className="sw sw-check" />Needs data</span>
      </div>
    </div>
  );
}
