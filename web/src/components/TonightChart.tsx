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

/** Custom SVG label for the highlighted minimum point with clean halo for readability. */
function MinLabel(props: {
  viewBox?: { x?: number; y?: number };
  tempText: string;
  timeText: string;
  fill: string;
  subFill: string;
  halo: string;
  placeBelow: boolean;
}) {
  const x = props.viewBox?.x ?? 0;
  const y = props.viewBox?.y ?? 0;
  const dy = props.placeBelow ? 18 : -24;
  return (
    <g pointerEvents="none">
      <text
        x={x}
        y={y + dy}
        textAnchor="middle"
        fill={props.fill}
        stroke={props.halo}
        strokeWidth={4}
        paintOrder="stroke"
        fontSize={13.5}
        fontWeight={700}
      >
        {props.tempText}
      </text>
      <text
        x={x}
        y={y + dy + 14}
        textAnchor="middle"
        fill={props.subFill}
        stroke={props.halo}
        strokeWidth={3.5}
        paintOrder="stroke"
        fontSize={11}
        fontWeight={500}
      >
        {props.timeText}
      </text>
    </g>
  );
}

/** Tonight's predicted room temperature. Every value plotted comes straight from the Decision. */
export default function TonightChart({ tonight, alertLevel, night = false }: Props) {
  const c = night
    ? {
        grid: "rgba(148, 174, 214, 0.14)",
        line: "#5b9be8",
        band: "#4c88d8",
        bandOpacity: 0.22,
        alert: "#ff827d",
        who: "#c2d0e6",
        whoLine: "rgba(180, 198, 228, 0.48)",
        text: "#a9b9d4",
        dot: "#7ab3f5",
        dotHalo: "rgba(91, 155, 232, 0.28)",
        dotText: "#97c9ff",
        halo: "#121d30",
        tooltipBg: "#121f36",
        tooltipBorder: "#2d4064",
        tooltipText: "#e8eefb",
      }
    : {
        grid: "#e6edf4",
        line: "#2b6ca8",
        band: "#7baad9",
        bandOpacity: 0.24,
        alert: "#c93d34",
        who: "#3e4e60",
        whoLine: "#8fa2b8",
        text: "#526375",
        dot: "#2b6ca8",
        dotHalo: "rgba(43, 108, 168, 0.20)",
        dotText: "#1f588d",
        halo: "#ffffff",
        tooltipBg: "#ffffff",
        tooltipBorder: "#d5e0eb",
        tooltipText: "#182330",
      };

  const rows = tonight.ts.map((ts, i) => ({
    t: hhmm(ts),
    predicted: tonight.predicted_c[i],
    band: [tonight.lower_c[i], tonight.upper_c[i]] as [number, number],
  }));

  const minTime = hhmm(tonight.min_ts);
  const allVals = [...tonight.lower_c, ...tonight.upper_c, alertLevel, 18];
  const minVal = Math.min(...allVals);
  const maxVal = Math.max(...allVals);
  const yMin = Math.floor(minVal - 2);
  const yMax = Math.ceil(maxVal + 2.5);
  const placeBelow = tonight.min_c > (yMin + yMax) / 2;

  // Collision-safe vertical offsets for right-gutter labels when 18 °C and alertLevel are close
  const closeThresholds = Math.abs(18 - alertLevel) <= 2.6;
  const whoAbove = 18 >= alertLevel;
  const whoOffset = closeThresholds ? (whoAbove ? -8 : 10) : 0;
  const alertOffset = closeThresholds ? (whoAbove ? 10 : -8) : 0;

  // Evenly spaced X ticks (~5-6 labels) so timestamps never crowd
  const tickSet = new Set<string>();
  const targetStep = Math.max(1, Math.round(rows.length / 5));
  rows.forEach((r, i) => {
    if (i === 0 || i === rows.length - 1 || i % targetStep === 0) {
      tickSet.add(r.t);
    }
  });
  const ticks = Array.from(tickSet);

  return (
    <div className="chart">
      <ResponsiveContainer width="100%" height={270} minWidth={0} debounce={50}>
        <ComposedChart data={rows} margin={{ top: 22, right: 98, bottom: 8, left: 0 }}>
          <CartesianGrid stroke={c.grid} vertical={true} horizontal={true} />
          <XAxis
            dataKey="t"
            ticks={ticks}
            interval="preserveStartEnd"
            minTickGap={34}
            tick={{ fontSize: 11, fill: c.text }}
            axisLine={{ stroke: c.grid }}
            tickLine={false}
          />
          <YAxis
            width={34}
            domain={[yMin, yMax]}
            tick={{ fontSize: 11, fill: c.text }}
            axisLine={false}
            tickLine={false}
            tickFormatter={(v: number) => `${v}°`}
          />
          <Tooltip
            contentStyle={{
              background: c.tooltipBg,
              border: `1px solid ${c.tooltipBorder}`,
              borderRadius: 10,
              color: c.tooltipText,
              fontSize: 12,
              fontFamily: '"Times New Roman", Times, Georgia, serif',
              boxShadow: "0 8px 24px rgba(0,0,0,0.16)",
            }}
            formatter={(v, name) =>
              Array.isArray(v)
                ? [`${fmtC(v[0] as number)}–${fmtC(v[1] as number)} °C`, "Model range"]
                : [`${fmtC(v as number)} °C`, name === "predicted" ? "Model estimate" : String(name)]
            }
          />
          <Area
            dataKey="band"
            stroke="none"
            fill={c.band}
            fillOpacity={c.bandOpacity}
            isAnimationActive={false}
          />
          <Line
            dataKey="predicted"
            type="monotone"
            stroke={c.line}
            strokeWidth={2.4}
            dot={false}
            activeDot={{ r: 4, fill: c.dot, stroke: c.tooltipBg, strokeWidth: 2 }}
            isAnimationActive={false}
          />

          {/* WHO 18 °C guideline — label placed strictly in right gutter */}
          <ReferenceLine
            y={18}
            stroke={c.whoLine}
            strokeWidth={1.3}
            strokeDasharray="2 3"
            label={(lp) => {
              const y = ((lp.viewBox as { y?: number })?.y ?? 0) + whoOffset;
              const x =
                ((lp.viewBox as { x?: number; width?: number })?.x ?? 0) +
                ((lp.viewBox as { width?: number })?.width ?? 0);
              return (
                <g pointerEvents="none">
                  <text x={x + 8} y={y - 1} fill={c.who} fontSize={11.5} fontWeight={700}>
                    18 °C
                  </text>
                  <text x={x + 8} y={y + 11} fill={c.text} fontSize={10.5}>
                    WHO guideline
                  </text>
                </g>
              );
            }}
          />

          {/* User alert level — label placed strictly in right gutter */}
          <ReferenceLine
            y={alertLevel}
            stroke={c.alert}
            strokeWidth={1.8}
            strokeDasharray="6 4"
            label={(lp) => {
              const y = ((lp.viewBox as { y?: number })?.y ?? 0) + alertOffset;
              const x =
                ((lp.viewBox as { x?: number; width?: number })?.x ?? 0) +
                ((lp.viewBox as { width?: number })?.width ?? 0);
              return (
                <g pointerEvents="none">
                  <text x={x + 8} y={y - 1} fill={c.alert} fontSize={11.5} fontWeight={700}>
                    {`${fmtC(alertLevel).replace(/\.0$/, "")} °C`}
                  </text>
                  <text x={x + 8} y={y + 11} fill={c.alert} fontSize={10.5}>
                    Your alert level
                  </text>
                </g>
              );
            }}
          />

          {/* Highlighted minimum */}
          <ReferenceDot x={minTime} y={tonight.min_c} r={9} fill={c.dotHalo} stroke="none" />
          <ReferenceDot
            x={minTime}
            y={tonight.min_c}
            r={4.5}
            fill={c.dot}
            stroke={night ? "#0f1b30" : "#ffffff"}
            strokeWidth={1.5}
            label={
              <MinLabel
                tempText={`${fmtC(tonight.min_c)} °C`}
                timeText={`(${minTime}, min)`}
                fill={c.dotText}
                subFill={c.text}
                halo={c.halo}
                placeBelow={placeBelow}
              />
            }
          />
        </ComposedChart>
      </ResponsiveContainer>
    </div>
  );
}
