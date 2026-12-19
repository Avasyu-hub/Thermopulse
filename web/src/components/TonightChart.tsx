import {
  Area, CartesianGrid, ComposedChart, Line, ReferenceDot, ReferenceLine,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { fmtC, hhmm } from "../format";
import type { Tonight } from "../types";

interface Props {
  tonight: Tonight;
  alertLevel: number;
}

/** Tonight's predicted room temperature. Every value plotted comes straight from the Decision. */
export default function TonightChart({ tonight, alertLevel }: Props) {
  const rows = tonight.ts.map((ts, i) => ({
    t: hhmm(ts),
    predicted: tonight.predicted_c[i],
    band: [tonight.lower_c[i], tonight.upper_c[i]] as [number, number],
  }));

  return (
    <div className="chart">
      <h4>Tonight (model estimate)</h4>
      <ResponsiveContainer width="100%" height={220}>
        <ComposedChart data={rows} margin={{ top: 10, right: 12, bottom: 0, left: -18 }}>
          <CartesianGrid stroke="#eef0f3" vertical={false} />
          <XAxis dataKey="t" minTickGap={28} tick={{ fontSize: 11 }} />
          <YAxis
            tick={{ fontSize: 11 }}
            unit="°"
            domain={[(min: number) => Math.floor(Math.min(min, alertLevel) - 1), (max: number) => Math.ceil(Math.max(max, 18) + 1)]}
          />
          <Tooltip
            formatter={(v, name) =>
              Array.isArray(v)
                ? [`${fmtC(v[0] as number)}–${fmtC(v[1] as number)} °C`, "Range"]
                : [`${fmtC(v as number)} °C`, name === "predicted" ? "Model estimate" : String(name)]
            }
          />
          <Area dataKey="band" stroke="none" fill="#2f6fdb" fillOpacity={0.15} isAnimationActive={false} />
          <Line dataKey="predicted" stroke="#2f6fdb" strokeWidth={2} dot={false} isAnimationActive={false} />
          <ReferenceLine
            y={alertLevel}
            stroke="#c62828"
            strokeDasharray="6 4"
            label={{ value: "Your alert level", position: "insideTopLeft", fontSize: 10, fill: "#c62828" }}
          />
          <ReferenceLine
            y={18}
            stroke="#8a919e"
            strokeDasharray="2 3"
            label={{ value: "18 °C (WHO cold-home guideline)", position: "insideTopRight", fontSize: 10, fill: "#5d6675" }}
          />
          <ReferenceDot
            x={hhmm(tonight.min_ts)}
            y={tonight.min_c}
            r={5}
            fill="#1d2330"
            stroke="#fff"
            label={{ value: `min ${fmtC(tonight.min_c)} °C`, position: "top", fontSize: 11, fontWeight: 600, offset: 10 }}
          />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}
