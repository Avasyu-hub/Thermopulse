import { fmtC, hhmm } from "../format";
import type { Home, RoomResult, SafetyBlock, Sleeper } from "../types";
import FixList from "./FixList";
import SafetyPanel from "./SafetyPanel";
import TonightChart from "./TonightChart";
import ValidationChart from "./ValidationChart";

interface Props {
  room: RoomResult;
  home: Home;
  safety: SafetyBlock;
  onWhy?: (roomId: string) => void;
}

const SLEEPER: Record<Sleeper, string | null> = {
  elderly: "Elderly",
  baby: "Baby",
  adult: "Adult",
  none: null,
};

export default function RoomCard({ room, home, safety, onWhy }: Props) {
  const sleeper = SLEEPER[room.sleeper];

  return (
    <article className={`card card-${room.state}`}>
      {sleeper && <span className="tag tag-sleeper">{sleeper}</span>}
      <CardBody room={room} home={home} safety={safety} />
      <button className="why" onClick={() => onWhy?.(room.room_id)}>
        Why?
      </button>
    </article>
  );
}

function CardBody({ room, home, safety }: Props) {
  switch (room.state) {
    case "planning_permitted": {
      const t = room.tonight;
      if (!t) return <h3>{room.name}: prediction unavailable</h3>;
      return (
        <>
          <h3>
            {room.name}: about {fmtC(t.min_c)} °C by {hhmm(t.min_ts)}
          </h3>
          <p className="estimate">Model estimate</p>
          <p>
            Range {fmtC(t.min_range_c[0])}–{fmtC(t.min_range_c[1])} °C.
          </p>
          {t.below_alert_from ? (
            <span className="badge badge-red">
              Below your alert level ({fmtC(home.alert_level_c)} °C) from {hhmm(t.below_alert_from)}
            </span>
          ) : (
            <span className="badge badge-neutral">Stays above your alert level</span>
          )}
          {t.below_18_from && (
            <p className="muted">
              Below 18 °C from {hhmm(t.below_18_from)}
              {t.hours_below_18 !== null && <> · about {fmtC(t.hours_below_18)} h</>}
            </p>
          )}
          <TonightChart tonight={t} alertLevel={home.alert_level_c} />
          {room.validation && (
            <details className="accuracy">
              <summary>How accurate is this?</summary>
              <ValidationChart validation={room.validation} rmse={room.model?.rmse_test_c} />
            </details>
          )}
          <FixList fixes={room.fixes} />
        </>
      );
    }

    case "insufficient_readings":
      return (
        <>
          <h3>{room.name}: not enough readings yet</h3>
          <Evidence room={room} />
        </>
      );

    case "inconsistent_readings":
      return (
        <>
          <h3>{room.name}: check the sensor</h3>
          <Evidence room={room} />
        </>
      );

    case "model_unavailable":
      return (
        <>
          <h3>{room.name}: prediction unavailable</h3>
          <p>{room.state_message}</p>
          {room.validation && (
            <ValidationChart validation={room.validation} rmse={room.model?.rmse_test_c} />
          )}
        </>
      );

    case "planning_refused": {
      const blocked = safety.status === "blocked";
      // The CO-alarm warning is already in the banner at the top; show the rest here.
      const roomWarnings = safety.warnings.filter((w) => !/alarm/i.test(w));
      return (
        <>
          <h3>
            {blocked
              ? `${room.name}: one question before we can plan`
              : `${room.name}: we can't plan for this room`}
          </h3>
          <SafetyPanel warnings={roomWarnings.length ? roomWarnings : [room.state_message]} />
        </>
      );
    }

    default:
      return (
        <>
          <h3>{room.name}</h3>
          <p>{room.state_message}</p>
        </>
      );
  }
}

function Evidence({ room }: { room: RoomResult }) {
  if (!room.evidence_request) return <p>{room.state_message}</p>;
  return (
    <div className="evidence">
      <p>
        <strong>{room.evidence_request.what}</strong>
      </p>
      <p className="muted">{room.evidence_request.why}</p>
    </div>
  );
}
