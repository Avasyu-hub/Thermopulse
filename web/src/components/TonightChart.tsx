import {
  Area, CartesianGrid, ComposedChart, Line, ReferenceDot, ReferenceLine,
  ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { fmtC, hhmm } from "../format";
import type { Tonight } from "../types";

interface Props {
  tonight: Tonight;
  alertLevel: number;
  night?: boolean;
}

/** Tonight's predicted room temperature. Every value plotted comes straight from the Decision. */
export default function TonightChart({ tonight, alertLevel, night = false }: Props) {
  const c = night
    ? { grid: "#2a3550", line: "#8fb4ff", band: "#8fb4ff", alert: "#ff7b7b", who: "#9aa6bd", text: "#c9d3e6", dot: "#ffffff", dotStroke: "#0f1729" }
    : { grid: "#eef0f3", line: "#2f6fdb", band: "#2f6fdb", alert: "#c62828", who: "#8a919e", text: "#5d6675", dot: "#1d2330", dotStroke: "#ffffff" };
  const rows = tonight.ts.map((ts, i) => ({
    t: hhmm(ts),
    predicted: tonight.predicted_c[i],
    band: [tonight.lower_c[i], tonight.upper_c[i]] as [number, number],
  }));

  return (
    <div className="chart">
            <ResponsiveContainer width="100%" height={250}>
        <ComposedChart data={rows} margin={{ top: 10, right: 12, bottom: 0, left: -18 }}>
          <CartesianGrid stroke={c.grid} vertical={false} />
          <XAxis dataKey="t" minTickGap={28} tick={{ fontSize: 11, fill: c.text }} />
          <YAxis
            tick={{ fontSize: 11, fill: c.text }}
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
          <Area dataKey="band" stroke="none" fill={c.band} fillOpacity={night ? 0.22 : 0.15} isAnimationActive={false} />
          <Line dataKey="predicted" stroke={c.line} strokeWidth={2.2} dot={false} isAnimationActive={false} />
          <ReferenceLine
            y={alertLevel}
            stroke={c.alert}
            strokeDasharray="6 4"
            label={{ value: `Your alert level ${fmtC(alertLevel)} °C`, position: "insideBottomRight", offset: -12, fontSize: 10, fill: c.alert }}
          />
          <ReferenceLine
            y={18}
            stroke={c.who}
            strokeDasharray="2 3"
            label={{ value: "18 °C WHO guideline", position: "insideTopRight", fontSize: 10, fill: c.text }}
          />
          <ReferenceDot
            x={hhmm(tonight.min_ts)}
            y={tonight.min_c}
            r={5}
            fill={c.dot}
            stroke={c.dotStroke}
            label={{ value: `min ${fmtC(tonight.min_c)} °C`, position: "top", fontSize: 11, fontWeight: 600, offset: 10, fill: c.text }}
          />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}
