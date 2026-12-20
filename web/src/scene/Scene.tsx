// The illustrated flat cutaway: matched pixel-aligned day & night artwork with live engine overlays.
// Every number, time, pill, cost and recommendation comes strictly from Decision / Home JSON.
// Never computes, invents, or hard-codes a temperature or fix effect.

import type { ReactNode } from "react";
import { fmtC, hhmm, inr } from "../format";
import type { Decision, Fix, Home, HeaterType, RoomResult } from "../types";

type Slot = "bedroom" | "inner";

interface Props {
  home: Home;
  decision: Decision;
  selected: string | null;
  night: boolean;
  onSelect: (roomId: string) => void;
  onWhy: (roomId: string) => void;
}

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

// ViewBox matches the 1344x756 (16:9) aligned day/night artwork directly (x: 0..1000, y: 0..562.5)
const VW = 1000;
const VH = 562.5;
const px = (xPct: number) => (xPct / 100) * VW;
const py = (yPct: number) => (yPct / 100) * VH;

// Exact anchor coordinates aligned on cutaway-day.jpg / cutaway-night.jpg
const P = {
  // Room card leader target dots on walls
  bedWallDot: [37.2, 27.5] as [number, number],
  innerWallDot: [73.5, 35.5] as [number, number],
  // Fix tag anchor targets
  windowTagRight: [17.8, 43.2] as [number, number],
  windowDot: [29.4, 43.2] as [number, number],
  doorTagTop: [73.5, 79.0] as [number, number],
  doorDot: [52.8, 57.2] as [number, number],
  // Heater & sensor markers
  heaterDot: [31.0, 58.0] as [number, number],
  sensorDot: [50.8, 33.0] as [number, number],
  innerSensorDot: [69.0, 38.0] as [number, number],
  // Room floor polygons for safety/missing-data tints
  bedroomFloor: "200,382 396,482 544,385 450,295 256,374",
  innerFloor: "574,364 676,412 808,334 694,282 574,344",
};

function HeaterHazardOverlay({ type }: { type: HeaterType }) {
  if (type === "none" || type === "electric") return null;
  const cx = px(P.heaterDot[0]);
  const cy = py(P.heaterDot[1]);
  const isCharcoal = type === "charcoal";
  return (
    <g pointerEvents="none" className="hazard-overlay">
      <circle
        cx={cx}
        cy={cy}
        r={24}
        fill={isCharcoal ? "rgba(232, 64, 52, 0.34)" : "rgba(234, 160, 28, 0.30)"}
        className="hazard-pulse"
      />
      <circle
        cx={cx}
        cy={cy}
        r={14}
        fill={isCharcoal ? "#d93b32" : "#d98c16"}
        stroke="#fff"
        strokeWidth={2}
      />
      <path d={`M${cx} ${cy - 7} L${cx + 6.5} ${cy + 5} L${cx - 6.5} ${cy + 5} Z`} fill="#fff" />
      <rect
        x={cx - 0.9}
        y={cy - 2.5}
        width={1.8}
        height={4.2}
        rx={0.9}
        fill={isCharcoal ? "#d93b32" : "#d98c16"}
      />
      <circle cx={cx} cy={cy + 3.4} r={1} fill={isCharcoal ? "#d93b32" : "#d98c16"} />
    </g>
  );
}

function SensorPing({ at }: { at: [number, number] }) {
  const cx = px(at[0]);
  const cy = py(at[1]);
  return (
    <g pointerEvents="none">
      <circle cx={cx} cy={cy} r={16} className="sensor-ping" />
      <rect
        x={cx - 6.5}
        y={cy - 8.5}
        width={13}
        height={17}
        rx={3}
        fill="#fff"
        stroke="#d99416"
        strokeWidth={1.6}
      />
      <circle cx={cx} cy={cy - 2.5} r={2.2} fill="#e09a16" />
    </g>
  );
}

interface FixTagProps {
  fix: Fix;
  style: React.CSSProperties;
  anchor: "left" | "top" | "center";
  highlight?: boolean;
}

function FixTag({ fix, style, anchor, highlight = false }: FixTagProps) {
  return (
    <div
      className={`fixtag fixtag-anchor-${anchor} ${highlight ? "fixtag-move" : ""}`}
      style={style}
      title={`${fix.label} — predicted min ${fmtC(fix.min_c)} °C. ${fix.assumption}`}
    >
      {highlight ? (
        <span className="ft-inline">
          <strong>{fix.label}</strong>
          <span className="ft-sep">·</span>
          <span>{inr(fix.cost_inr)}</span>
          <span className="ft-sep">·</span>
          <span className="ft-plus">+{fmtC(fix.gain_c)} °C</span>
        </span>
      ) : (
        <>
          <strong>{fix.label}</strong>
          <span className="ft-meta">
            <span>{inr(fix.cost_inr)}</span>
            <span className="ft-sep">·</span>
            <span className="ft-plus">+{fmtC(fix.gain_c)} °C</span>
          </span>
        </>
      )}
    </div>
  );
}

function RoomCardOverlay({
  room,
  home,
  decision,
  slot,
  warmerGainC,
  onWhy,
  onSelect,
  selected,
}: {
  room: RoomResult;
  home: Home;
  decision: Decision;
  slot: Slot;
  warmerGainC: number | null;
  onWhy: (id: string) => void;
  onSelect: (id: string) => void;
  selected: boolean;
}) {
  let body: ReactNode;
  const t = room.tonight;

  if (room.state === "planning_permitted" && t) {
    body = (
      <>
        <div className="big">
          <span className="big-val">{fmtC(t.min_c)} °C</span>{" "}
          <small>by {hhmm(t.min_ts)}</small>
        </div>
        <div className="est">Model estimate</div>
        {slot === "inner" && warmerGainC !== null && warmerGainC > 0 ? (
          <div className="rc-subline">{fmtC(warmerGainC)} °C warmer than {decision.rooms[0]?.name}</div>
        ) : (
          <div className="rc-range">
            Range {fmtC(t.min_range_c[0])}–{fmtC(t.min_range_c[1])} °C
          </div>
        )}
        {slot === "bedroom" && (
          t.below_alert_from ? (
            <span className="pill pill-red" title={`Your alert level: ${fmtC(home.alert_level_c)} °C`}>
              Below alert from {hhmm(t.below_alert_from)}
            </span>
          ) : (
            <span className="pill pill-ok">
              Above {fmtC(home.alert_level_c)} °C alert
            </span>
          )
        )}
      </>
    );
  } else if (room.state === "planning_refused") {
    const blocked = decision.safety.status === "blocked";
    const warnings = decision.safety.warnings.filter((w) => !/alarm/i.test(w));
    body = (
      <>
        <div className="big small-big">
          {blocked ? "Question before planning" : "Cannot plan this room"}
        </div>
        <div className="safety-text">
          {(warnings.length ? warnings : [room.state_message]).map((w, i) => (
            <p key={i}>{w}</p>
          ))}
        </div>
      </>
    );
  } else if (room.state === "inconsistent_readings" || room.state === "insufficient_readings") {
    body = (
      <>
        <div className="big small-big">
          {room.state === "inconsistent_readings" ? "Check the sensor" : "Not enough readings"}
        </div>
        {room.evidence_request ? (
          <>
            <p className="ev-what">{room.evidence_request.what}</p>
            <p className="ev-why">{room.evidence_request.why}</p>
          </>
        ) : (
          <p className="ev-why">{room.state_message}</p>
        )}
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

  return (
    <div
      className={`roomcard roomcard-${slot} state-${room.state} ${selected ? "is-selected" : ""}`}
      onClick={() => onSelect(room.room_id)}
      role="button"
      tabIndex={0}
      onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && onSelect(room.room_id)}
      aria-pressed={selected}
      title={`Click to view ${room.name} chart and fixes on the right`}
    >
      <div className="rc-head">
        <span className="rc-name">{room.name}</span>
        {room.sleeper !== "none" && (
          <span className="rc-sleeper">
            {room.sleeper[0].toUpperCase() + room.sleeper.slice(1)}
          </span>
        )}
      </div>
      {body}
      <div className="rc-actions">
        <button
          className="rc-why-link"
          onClick={(e) => {
            e.stopPropagation();
            onWhy(room.room_id);
          }}
        >
          Why?
        </button>
        <span className="rc-hint">{selected ? "Viewing on right" : "View chart →"}</span>
      </div>
    </div>
  );
}

/** Concise label for cutaway callout chips; full engine label stays in tooltip and right table. */
function compactCalloutLabel(fix: Fix): string {
  if (fix.fix_id === "window_film") return "Plastic sheet";
  if (fix.fix_id === "door_draft_strip") return "Draft strip";
  if (fix.fix_id === "heavy_curtain") return "Heavy curtain";
  if (fix.fix_id === "curtain_plus_strip") return "Curtain + strip";
  if (fix.fix_id === "preheat_1h") return "Preheat 1 h";
  if (fix.fix_id.startsWith("move_to:")) return "Sleep here tonight";
  return fix.label;
}

export default function Scene({ home, decision, selected, night, onSelect, onWhy }: Props) {
  const blocked = decision.safety.status === "blocked";
  const left = decision.rooms[0];
  const right = decision.rooms[1];
  const tL = tintOf(left, home.alert_level_c, blocked);
  const tR = tintOf(right, home.alert_level_c, blocked);

  const sel = decision.rooms.find((r) => r.room_id === selected) ?? left;
  const selFixes = sel?.state === "planning_permitted" ? sel.fixes ?? [] : [];
  const leftFixes = left?.state === "planning_permitted" ? left.fixes ?? [] : [];

  // Engine-computed move-to fix (gain_c comes straight from Decision JSON)
  const moveToRight = right
    ? leftFixes.find((f) => f.fix_id === `move_to:${right.room_id}`)
    : undefined;
  const activeMove = selFixes.find((f) => f.fix_id.startsWith("move_to:")) ?? moveToRight;

  const windowFix = leftFixes.find((f) =>
    ["window_film", "heavy_curtain", "curtain_plus_strip"].includes(f.fix_id),
  );
  const doorFix = leftFixes.find((f) => f.fix_id === "door_draft_strip");

  const coldL = tL === "cold" || tL === "cool";
  const showDrafts = coldL && (home.rooms[0]?.window_count ?? 0) > 0;
  const showDoorDraft = coldL;
  const showTintL = tL === "refused" || tL === "blocked" || tL === "check";
  const showTintR = !!right && (tR === "refused" || tR === "blocked" || tR === "check");

  const heaterL = (home.rooms[0]?.heater?.type ?? "none") as HeaterType;

  return (
    <div className={`scene ${night ? "is-night" : "is-day"}`}>
      <div className="scene-stage">
        <img
          src="/cutaway-day.jpg"
          alt=""
          aria-hidden
          className={`cutaway-img ${night ? "is-hidden" : "is-shown"}`}
          draggable={false}
        />
        <img
          src="/cutaway-night.jpg"
          alt=""
          aria-hidden
          className={`cutaway-img ${night ? "is-shown" : "is-hidden"}`}
          draggable={false}
        />

        {/* Dynamic SVG overlay: exact % coordinates matched to HTML overlay anchors */}
        <svg
          viewBox={`0 0 ${VW} ${VH}`}
          className="scene-svg"
          role="img"
          aria-label={`Thermal cutaway of ${home.display_name}`}
        >
          <defs>
            <marker
              id="tpMoveArrow"
              viewBox="0 0 10 10"
              refX="7"
              refY="5"
              markerWidth="6.5"
              markerHeight="6.5"
              orient="auto-start-reverse"
            >
              <path d="M0,1 L9,5 L0,9 z" className="arrow-head" />
            </marker>
            <filter id="arcGlow" x="-20%" y="-20%" width="140%" height="140%">
              <feGaussianBlur stdDeviation="2.5" result="blur" />
              <feMerge>
                <feMergeNode in="blur" />
                <feMergeNode in="SourceGraphic" />
              </feMerge>
            </filter>
          </defs>

          {showTintL && <polygon points={P.bedroomFloor} className={`tint tint-${tL}`} />}
          {showTintR && <polygon points={P.innerFloor} className={`tint tint-${tR}`} />}

          {/* Cold air draft curves from the window */}
          {showDrafts && (
            <g className="gusts" pointerEvents="none">
              <path d="M292,232 Q324,254 364,274" />
              <path d="M298,250 Q334,276 356,304" />
              <path d="M276,260 Q306,288 326,318" opacity="0.65" />
            </g>
          )}

          {/* Cold air draft seeping under the exterior door gap */}
          {showDoorDraft && (
            <g className="gusts gusts-door" pointerEvents="none">
              <path d="M524,322 Q514,344 494,358" />
              <path d="M538,325 Q532,348 518,366" />
            </g>
          )}

          <HeaterHazardOverlay type={heaterL} />

          {tL === "check" && <SensorPing at={P.sensorDot} />}
          {right && tR === "check" && <SensorPing at={P.innerSensorDot} />}

          {/* Leader line: Left bedroom card right edge (x=25.5%, y=18.5%) -> bed wall dot */}
          {left && (
            <g className="leader-group" pointerEvents="none">
              <polyline
                points={`${px(24.0)},${py(17.5)} ${px(32.5)},${py(17.5)} ${px(32.5)},${py(P.bedWallDot[1])} ${px(P.bedWallDot[0])},${py(P.bedWallDot[1])}`}
                fill="none"
                className="leader"
              />
              <circle
                cx={px(P.bedWallDot[0])}
                cy={py(P.bedWallDot[1])}
                r={4}
                className="leader-dot"
              />
            </g>
          )}

          {/* Leader line: Emerges seamlessly from beneath the right inner room card -> warm wall dot */}
          {right && (
            <g className="leader-group" pointerEvents="none">
              <line
                x1={px(84.5)}
                y1={py(19.0)}
                x2={px(P.innerWallDot[0])}
                y2={py(P.innerWallDot[1])}
                className="leader"
              />
              <circle
                cx={px(P.innerWallDot[0])}
                cy={py(P.innerWallDot[1])}
                r={4}
                className="leader-dot"
              />
            </g>
          )}

          {/* Leader line: Exact right-center of window fix tag -> window glass dot */}
          {windowFix && (
            <g className="leader-group" pointerEvents="none">
              <line
                x1={px(P.windowTagRight[0])}
                y1={py(P.windowTagRight[1])}
                x2={px(P.windowDot[0])}
                y2={py(P.windowDot[1])}
                className="leader"
              />
              <circle
                cx={px(P.windowDot[0])}
                cy={py(P.windowDot[1])}
                r={3.6}
                className="leader-dot"
              />
            </g>
          )}

          {/* Leader line: Exact top-center of door fix tag -> door threshold gap dot */}
          {doorFix && (
            <g className="leader-group" pointerEvents="none">
              <line
                x1={px(P.doorTagTop[0])}
                y1={py(P.doorTagTop[1])}
                x2={px(P.doorDot[0])}
                y2={py(P.doorDot[1])}
                className="leader"
              />
              <circle
                cx={px(P.doorDot[0])}
                cy={py(P.doorDot[1])}
                r={3.6}
                className="leader-dot"
              />
            </g>
          )}

          {/* Curved dashed arrow emerging cleanly from top of move pill to Dadi's bed */}
          {activeMove && right && (
            <g className="leader-group" pointerEvents="none">
              <path
                d={`M${px(49.5)},${py(91.5)} Q${px(42.5)},${py(82.0)} ${px(44.2)},${py(64.8)}`}
                className="move-arrow"
                filter={night ? "url(#arcGlow)" : undefined}
                markerEnd="url(#tpMoveArrow)"
              />
            </g>
          )}
        </svg>

        {/* HTML overlay layer: every anchor matches P coordinates directly */}
        <div className="overlays">
          {left && (
            <RoomCardOverlay
              room={left}
              home={home}
              decision={decision}
              slot="bedroom"
              warmerGainC={null}
              onWhy={onWhy}
              onSelect={onSelect}
              selected={sel === left}
            />
          )}

          {right && (
            <RoomCardOverlay
              room={right}
              home={home}
              decision={decision}
              slot="inner"
              warmerGainC={moveToRight ? moveToRight.gain_c : null}
              onWhy={onWhy}
              onSelect={onSelect}
              selected={sel === right}
            />
          )}

          {windowFix && (
            <FixTag
              fix={{ ...windowFix, label: compactCalloutLabel(windowFix) }}
              anchor="left"
              style={{ left: `${P.windowTagRight[0]}%`, top: `${P.windowTagRight[1]}%` }}
            />
          )}

          {doorFix && (
            <FixTag
              fix={{ ...doorFix, label: compactCalloutLabel(doorFix) }}
              anchor="top"
              style={{ left: `${P.doorTagTop[0]}%`, top: `${P.doorTagTop[1]}%` }}
            />
          )}

          {activeMove && right && (
            <FixTag
              fix={{ ...activeMove, label: compactCalloutLabel(activeMove) }}
              anchor="center"
              highlight
              style={{ left: "58.0%", top: "91.5%" }}
            />
          )}
        </div>
      </div>

      {/* Clear, always-visible scene legend */}
      <div className="scene-legend">
        <span><i className="lg-line lg-gust" />Cold air draft</span>
        <span><i className="lg-line lg-move" />Recommended move</span>
        {tL === "refused" || tR === "refused" ? (
          <span className="lg-alert">Safety stop active · planning refused</span>
        ) : tL === "blocked" || tR === "blocked" ? (
          <span className="lg-warn">Venting info needed before planning</span>
        ) : tL === "check" || tR === "check" ? (
          <span className="lg-warn">Check sensor placement or add readings</span>
        ) : (
          <span className="lg-tip">Click either room card to compare its forecast on the right</span>
        )}
      </div>
    </div>
  );
}
