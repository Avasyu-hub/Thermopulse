import { fmtC, inr } from "../format";
import type { Fix } from "../types";

interface Props {
  fixes: Fix[] | null;
}

/** Fixes in the order the engine sent them (already ranked). Never re-sort. */
export default function FixList({ fixes }: Props) {
  if (!fixes || fixes.length === 0) {
    return <p className="muted">No fixes within budget improve tonight's minimum.</p>;
  }
  return (
    <div className="fixes">
      <h4>What could help tonight</h4>
      <ul>
        {fixes.map((f) => (
          <li key={f.fix_id} title={f.assumption}>
            <span className="fix-label">{f.label}</span>
            <span className="fix-meta">
              <span className="fix-cost">{inr(f.cost_inr)}</span>
              <span>
                about {fmtC(f.min_c)} °C (+{fmtC(f.gain_c)})
              </span>
              <span className={`tag ${f.evidence === "measured" ? "tag-measured" : "tag-estimate"}`}>
                {f.evidence === "measured" ? "Measured" : "Team estimate"}
              </span>
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}
