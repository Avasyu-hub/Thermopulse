import {
  CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from "recharts";
import { fmtC, hhmm } from "../format";
import type { Validation } from "../types";

interface Props {
  validation: Validation;
  rmse: number | null | undefined;
}

/** Measured vs predicted on held-out readings the model did not train on. */
export default function ValidationChart({ validation, rmse }: Props) {
  const rows = validation.ts.map((ts, i) => ({
    t: hhmm(ts),
    measured: validation.measured_c[i],
    predicted: validation.predicted_c[i],
  }));

  return (
    <div className="chart">
      <h4>Checked on readings the model didn't see · error {fmtC(rmse)} °C</h4>
      <ResponsiveContainer width="100%" height={180}>
        <LineChart data={rows} margin={{ top: 10, right: 12, bottom: 0, left: -18 }}>
          <CartesianGrid stroke="#eef0f3" vertical={false} />
          <XAxis dataKey="t" minTickGap={28} tick={{ fontSize: 11 }} />
          <YAxis tick={{ fontSize: 11 }} unit="°" domain={["dataMin - 0.5", "dataMax + 0.5"]} tickFormatter={(v: number) => fmtC(v)} />
          <Tooltip formatter={(v, name) => [`${fmtC(v as number)} °C`, name === "measured" ? "Measured" : "Model"]} />
          <Legend formatter={(v) => (v === "measured" ? "Measured" : "Model")} wrapperStyle={{ fontSize: 12 }} />
          <Line dataKey="measured" stroke="#1d2330" strokeWidth={2} dot={false} isAnimationActive={false} />
          <Line dataKey="predicted" stroke="#2f6fdb" strokeWidth={2} strokeDasharray="5 4" dot={false} isAnimationActive={false} />
        </LineChart>
      </ResponsiveContainer>
    </div>
  );
}
