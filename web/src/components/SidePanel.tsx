import { fmtC } from "../format";
import type { Home, RoomResult } from "../types";
import { inr } from "../format";
import TonightChart from "./TonightChart";
import ValidationChart from "./ValidationChart";

interface Props {
  rooms: RoomResult[];
  home: Home;
  selected: RoomResult | undefined;
  night: boolean;
  onSelect: (id: string) => void;
  onWhy: (id: string) => void;
}

/** Right-hand panel: tonight's chart and the ranked fixes for the selected room, straight from the Decision. */
export default function SidePanel({ rooms, home, selected, night, onSelect, onWhy }: Props) {
  if (!selected) return null;
  const t = selected.tonight;
  return (
    <aside className="side">
      {rooms.length > 1 && (
        <div className="tabs" role="tablist">
          {rooms.map((r) => (
            <button key={r.room_id} role="tab" aria-selected={r.room_id === selected.room_id}
              className={r.room_id === selected.room_id ? "tab on" : "tab"} onClick={() => onSelect(r.room_id)}>
              {r.name}
            </button>
          ))}
        </div>
      )}

      {selected.state === "planning_permitted" && t ? (
        <>
          <h3>Tonight (model estimate)</h3>
          <p className="side-sub">Predicted indoor temperature, {selected.name.toLowerCase()} (IST)</p>
          <TonightChart tonight={t} alertLevel={home.alert_level_c} night={night} />
          {selected.validation && (
            <details className="accuracy">
              <summary>How accurate is this?</summary>
              <ValidationChart validation={selected.validation} rmse={selected.model?.rmse_test_c} />
            </details>
          )}
          <h4 className="fix-h">What could help tonight</h4>
          {selected.fixes && selected.fixes.length ? (
            <table className="fixtable">
              <tbody>
                {selected.fixes.map((f) => (
                  <tr key={f.fix_id} title={`Predicted minimum with this fix: ${fmtC(f.min_c)} °C. ${f.assumption}`}>
                    <td className="ft-label">{f.label}</td>
                    <td className="ft-cost">{inr(f.cost_inr)}</td>
                    <td className="ft-gain">+{fmtC(f.gain_c)} °C</td>
                    <td><span className={f.evidence === "measured" ? "ev ev-m" : "ev ev-a"}>{f.evidence === "measured" ? "Measured" : "Team estimate"}</span></td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <p className="muted">No fixes within budget improve tonight's minimum.</p>
          )}
        </>
      ) : (
        <>
          <h3>{selected.name}</h3>
          <p className="side-sub">No forecast for this room tonight.</p>
          <p>{selected.state_message}</p>
        </>
      )}
      <button className="why" onClick={() => onWhy(selected.room_id)}>Why? (engine trace)</button>
    </aside>
  );
}
