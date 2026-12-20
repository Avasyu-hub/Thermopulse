import { fmtC, inr } from "../format";
import type { Home, RoomResult } from "../types";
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
    <aside className="side" aria-label="Tonight forecast and recommendations">
      {rooms.length > 1 && (
        <div className="tabs" role="tablist" aria-label="Select room">
          {rooms.map((r) => (
            <button
              key={r.room_id}
              role="tab"
              aria-selected={r.room_id === selected.room_id}
              className={r.room_id === selected.room_id ? "tab on" : "tab"}
              onClick={() => onSelect(r.room_id)}
            >
              <span>{r.name}</span>
              {r.tonight && <strong className="tab-temp">{fmtC(r.tonight.min_c)} °C</strong>}
            </button>
          ))}
        </div>
      )}

      {selected.state === "planning_permitted" && t ? (
        <>
          <div className="side-head">
            <h3>Tonight (model estimate)</h3>
            <p className="side-sub">
              Predicted indoor temperature · {selected.name} ({home.timezone === "Asia/Kolkata" ? "IST" : home.timezone})
            </p>
          </div>
          <TonightChart tonight={t} alertLevel={home.alert_level_c} night={night} />
          <div className="side-divider" />
          <div className="fix-header">
            <h4 className="fix-h">What could help tonight</h4>
            <span className="fix-budget">Budget {inr(home.budget_inr)}</span>
          </div>
          {selected.fixes && selected.fixes.length ? (
            <table className="fixtable">
              <thead>
                <tr>
                  <th>Action</th>
                  <th className="th-r">Cost</th>
                  <th className="th-r">Gain</th>
                  <th className="th-r">Basis</th>
                </tr>
              </thead>
              <tbody>
                {selected.fixes.map((f) => (
                  <tr
                    key={f.fix_id}
                    title={`Predicted minimum with this fix: ${fmtC(f.min_c)} °C. ${f.assumption}`}
                  >
                    <td className="ft-label">
                      <div>{f.label}</div>
                      <div className="ft-sub">Min about {fmtC(f.min_c)} °C</div>
                    </td>
                    <td className="ft-cost">{inr(f.cost_inr)}</td>
                    <td className="ft-gain">+{fmtC(f.gain_c)} °C</td>
                    <td className="ft-ev">
                      <span className={f.evidence === "measured" ? "ev ev-m" : "ev ev-a"}>
                        {f.evidence === "measured" ? "Measured" : "Team estimate"}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <p className="muted">No fixes within budget improve tonight's minimum.</p>
          )}
          <div className="side-foot">
            <button className="btn btn-ghost btn-sm" onClick={() => onWhy(selected.room_id)}>
              Full engine trace (Why?)
            </button>
          </div>
        </>
      ) : (
        <>
          <div className="side-head">
            <h3>{selected.name}</h3>
            <p className="side-sub">No forecast for this room tonight.</p>
          </div>
          <p className="side-msg">{selected.state_message}</p>
          {selected.evidence_request && (
            <div className="side-evidence">
              <strong>What to do next</strong>
              <p>{selected.evidence_request.what}</p>
              <p className="muted">{selected.evidence_request.why}</p>
            </div>
          )}
          {selected.validation && (
            <div className="side-val">
              <ValidationChart validation={selected.validation} rmse={selected.model?.rmse_test_c} night={night} />
            </div>
          )}
          <div className="side-foot">
            <button className="btn btn-ghost btn-sm" onClick={() => onWhy(selected.room_id)}>
              Full engine trace (Why?)
            </button>
          </div>
        </>
      )}
    </aside>
  );
}
