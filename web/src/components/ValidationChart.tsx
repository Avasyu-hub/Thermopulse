import {
  CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { fmtC, hhmm } from "../format";
import type { Validation } from "../types";

interface Props {
  validation: Validation;
  rmse: number | null | undefined;
  night?: boolean;
}

/** Measured vs predicted on held-out readings the model did not train on. */
export default function ValidationChart({ validation, rmse, night = false }: Props) {
  const c = night
    ? { grid: "rgba(148, 174, 214, 0.14)", text: "#a9b9d4", measured: "#e8eefb", predicted: "#6ea8ff" }
    : { grid: "#e6edf4", text: "#526375", measured: "#182330", predicted: "#2b6ca8" };
  const rows = validation.ts.map((ts, i) => ({
    t: hhmm(ts),
    measured: validation.measured_c[i],
    predicted: validation.predicted_c[i],
  }));

  return (
    <div className="chart">
      <div className="val-head">
        <h4>Checked on readings the model didn't see · error {fmtC(rmse)} °C</h4>
        <div className="val-legend" aria-hidden>
          <span style={{ color: c.measured }}>
            <i className="val-sw" />
            Measured
          </span>
          <span style={{ color: c.predicted }}>
            <i className="val-sw is-dashed" />
            Model
          </span>
        </div>
      </div>
      <ResponsiveContainer width="100%" height={190} minWidth={0} debounce={50}>
        <LineChart data={rows} margin={{ top: 10, right: 16, bottom: 6, left: 4 }}>
          <CartesianGrid stroke={c.grid} vertical={false} />
          <XAxis
            dataKey="t"
            interval="preserveStartEnd"
            minTickGap={38}
            tick={{ fontSize: 11, fill: c.text }}
            axisLine={{ stroke: c.grid }}
            tickLine={false}
          />
          <YAxis
            width={40}
            tick={{ fontSize: 11, fill: c.text }}
            axisLine={false}
            tickLine={false}
            domain={["dataMin - 0.5", "dataMax + 0.5"]}
            tickFormatter={(v: number) => `${fmtC(v)}°`}
          />
          <Tooltip
            contentStyle={{
              background: night ? "#121f36" : "#ffffff",
              border: `1px solid ${night ? "#2d3f63" : "#dce4ee"}`,
              borderRadius: 10,
              color: night ? "#e8eefb" : "#1d2330",
              fontSize: 12,
              fontFamily: '"Times New Roman", Times, Georgia, serif',
            }}
            formatter={(v, name) => [`${fmtC(v as number)} °C`, name === "measured" ? "Measured" : "Model"]}
          />
          <Line dataKey="measured" stroke={c.measured} strokeWidth={2} dot={false} isAnimationActive={false} />
          <Line dataKey="predicted" stroke={c.predicted} strokeWidth={2} strokeDasharray="5 4" dot={false} isAnimationActive={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
