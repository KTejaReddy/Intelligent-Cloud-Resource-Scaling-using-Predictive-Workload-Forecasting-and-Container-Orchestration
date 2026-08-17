import type { ReactNode } from "react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

const grid = "#1e293b";
const tick = { fill: "#64748b", fontSize: 10 };

const tooltipStyle = {
  backgroundColor: "#0d1424",
  border: "1px solid #1e293b",
  borderRadius: 10,
  fontSize: 12,
  color: "#e2e8f0",
};

export function fmtAxis(t: number): string {
  const d = new Date(t * (t < 1e12 ? 1000 : 1));
  return d.toLocaleTimeString("en-US", { hour: "2-digit", minute: "2-digit" });
}

export const CHART_COLORS = ["#818cf8", "#22d3ee", "#34d399", "#fbbf24", "#fb7185", "#a78bfa", "#38bdf8", "#f472b6"];

export function TimeAreaChart({
  data,
  xKey = "t",
  series,
  height = 220,
  yLabel,
}: {
  data: Record<string, unknown>[];
  xKey?: string;
  series: { key: string; color: string; name?: string; strokeDasharray?: string; fill?: boolean }[];
  height?: number;
  yLabel?: string;
}) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <AreaChart data={data} margin={{ top: 6, right: 8, bottom: 0, left: -18 }}>
        <defs>
          {series.map((s) => (
            <linearGradient key={s.key} id={`g-${s.key}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={s.color} stopOpacity={0.35} />
              <stop offset="100%" stopColor={s.color} stopOpacity={0.02} />
            </linearGradient>
          ))}
        </defs>
        <CartesianGrid stroke={grid} strokeDasharray="3 3" vertical={false} />
        <XAxis
          dataKey={xKey}
          tick={tick}
          tickFormatter={fmtAxis}
          axisLine={{ stroke: grid }}
          tickLine={false}
          minTickGap={40}
        />
        <YAxis tick={tick} axisLine={false} tickLine={false} label={yLabel ? { value: yLabel, angle: -90, style: { fill: "#475569", fontSize: 10 } } : undefined} />
        <Tooltip
          contentStyle={tooltipStyle}
          labelFormatter={(v) => fmtAxis(Number(v))}
          formatter={(value: number, name: string) => [Number(value).toLocaleString(), name]}
        />
        {series.map((s) => (
          <Area
            key={s.key}
            type="monotone"
            dataKey={s.key}
            name={s.name || s.key}
            stroke={s.color}
            strokeWidth={2}
            strokeDasharray={s.strokeDasharray}
            fill={s.fill === false ? "none" : `url(#g-${s.key})`}
            dot={false}
            connectNulls
          />
        ))}
      </AreaChart>
    </ResponsiveContainer>
  );
}

export function MultiLineChart({
  data,
  xKey = "t",
  series,
  height = 240,
}: {
  data: Record<string, unknown>[];
  xKey?: string;
  series: { key: string; color: string; name?: string }[];
  height?: number;
}) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={data} margin={{ top: 6, right: 8, bottom: 0, left: -18 }}>
        <CartesianGrid stroke={grid} strokeDasharray="3 3" vertical={false} />
        <XAxis dataKey={xKey} tick={tick} tickFormatter={fmtAxis} axisLine={{ stroke: grid }} tickLine={false} minTickGap={40} />
        <YAxis tick={tick} axisLine={false} tickLine={false} />
        <Tooltip contentStyle={tooltipStyle} labelFormatter={(v) => fmtAxis(Number(v))} />
        {series.map((s) => (
          <Line key={s.key} type="monotone" dataKey={s.key} name={s.name || s.key} stroke={s.color} strokeWidth={2} dot={false} />
        ))}
      </LineChart>
    </ResponsiveContainer>
  );
}

export function BarSeriesChart({
  data,
  xKey,
  series,
  height = 220,
  stacked,
}: {
  data: Record<string, unknown>[];
  xKey: string;
  series: { key: string; color: string; name?: string }[];
  height?: number;
  stacked?: boolean;
}) {
  return (
    <ResponsiveContainer width="100%" height={height}>
      <BarChart data={data} margin={{ top: 6, right: 8, bottom: 0, left: -18 }}>
        <CartesianGrid stroke={grid} strokeDasharray="3 3" vertical={false} />
        <XAxis dataKey={xKey} tick={tick} axisLine={{ stroke: grid }} tickLine={false} />
        <YAxis tick={tick} axisLine={false} tickLine={false} />
        <Tooltip contentStyle={tooltipStyle} cursor={{ fill: "rgba(99,102,241,0.06)" }} />
        {series.map((s) => (
          <Bar
            key={s.key}
            dataKey={s.key}
            name={s.name || s.key}
            fill={s.color}
            stackId={stacked ? "s" : undefined}
            radius={stacked ? undefined : [4, 4, 0, 0]}
          />
        ))}
      </BarChart>
    </ResponsiveContainer>
  );
}

export function DonutChart({
  data,
  height = 220,
  centerLabel,
  centerValue,
}: {
  data: { name: string; value: number }[];
  height?: number;
  centerLabel?: string;
  centerValue?: string;
}) {
  return (
    <div className="relative">
      <ResponsiveContainer width="100%" height={height}>
        <PieChart>
          <Pie data={data} dataKey="value" nameKey="name" innerRadius="62%" outerRadius="86%" paddingAngle={3} stroke="none">
            {data.map((_, i) => (
              <Cell key={i} fill={CHART_COLORS[i % CHART_COLORS.length]} />
            ))}
          </Pie>
          <Tooltip contentStyle={tooltipStyle} />
        </PieChart>
      </ResponsiveContainer>
      {(centerLabel || centerValue) && (
        <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
          {centerValue && <span className="tabular text-xl font-bold text-slate-100">{centerValue}</span>}
          {centerLabel && <span className="text-[10px] uppercase tracking-wider text-slate-500">{centerLabel}</span>}
        </div>
      )}
    </div>
  );
}

export function DonutLegend({ data }: { data: { name: string; value: number }[] }) {
  const total = data.reduce((a, b) => a + b.value, 0) || 1;
  return (
    <div className="flex flex-col gap-1.5">
      {data.map((d, i) => (
        <div key={d.name} className="flex items-center gap-2 text-xs">
          <span className="h-2.5 w-2.5 rounded-sm" style={{ background: CHART_COLORS[i % CHART_COLORS.length] }} />
          <span className="flex-1 truncate text-slate-400">{d.name}</span>
          <span className="tabular font-medium text-slate-200">{((d.value / total) * 100).toFixed(1)}%</span>
        </div>
      ))}
    </div>
  );
}

export function ChartLegend({ items }: { items: { color: string; label: string }[] }) {
  return (
    <div className="flex flex-wrap items-center gap-4">
      {items.map((i) => (
        <span key={i.label} className="flex items-center gap-1.5 text-[11px] text-slate-400">
          <span className="h-0.5 w-4 rounded" style={{ background: i.color }} />
          {i.label}
        </span>
      ))}
    </div>
  );
}
