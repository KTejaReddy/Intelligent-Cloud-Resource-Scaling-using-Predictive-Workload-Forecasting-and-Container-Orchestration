import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import type { ForecastRun } from "../types";
import { Badge, Button, Card, Loading, Progress, Select, Skeleton, StatusBadge } from "../components/ui";
import { ChartLegend, TimeAreaChart, BarSeriesChart } from "../components/charts";
import { PageHeader } from "../components/Shell";
import { fmtNum } from "../lib/format";

const TARGETS = ["cpu", "memory", "requests", "latency", "queue", "network", "pods"];

export default function ForecastCenter() {
  const [target, setTarget] = useState("cpu");
  const [horizon, setHorizon] = useState(24);
  const [modelMode, setModelMode] = useState("ensemble");
  const [runId, setRunId] = useState(0);

  const run = useQuery({
    queryKey: ["forecast", target, horizon, modelMode, runId],
    queryFn: () =>
      api.get<ForecastRun>(
        `/api/forecast/run?target=${target}&horizon=${horizon}&models=${modelMode}`
      ),
  });

  const history = useQuery({
    queryKey: ["forecast-history"],
    queryFn: () => api.get<{ items: { id: number; target_type: string; target_name: string; model: string; confidence: number; metrics: Record<string, number>; created_at: string }[] }>("/api/forecast/history"),
  });

  const peaks = useQuery({
    queryKey: ["forecast-peaks", target],
    queryFn: () =>
      api.get<{ peak_hour: number; peak_value: number; avg_by_hour: { hour: number; value: number }[]; p95: number; mean: number; recommendation: string }>(
        `/api/forecast/peaks?target=${target}`
      ),
  });

  const combined = (run.data?.historical || []).map((h) => ({ ...h }));
  const fc = (run.data?.forecast_points || []).map((p) => ({ ...p, t: p.t }));

  return (
    <div className="space-y-4">
      <PageHeader
        title="🔮 Workload Forecast Center"
        subtitle="Compare LSTM, Prophet, ARIMA, XGBoost & ensemble forecasts with confidence bands"
        actions={
          <div className="flex items-center gap-2">
            <Select value={target} onChange={(e) => setTarget(e.target.value)} className="w-36">
              {TARGETS.map((t) => (
                <option key={t} value={t}>{t}</option>
              ))}
            </Select>
            <Select value={String(horizon)} onChange={(e) => setHorizon(Number(e.target.value))} className="w-32">
              {[6, 12, 24, 48, 72, 168].map((h) => (
                <option key={h} value={h}>{h}h horizon</option>
              ))}
            </Select>
            <Button onClick={() => setRunId((r) => r + 1)}>Run forecast</Button>
          </div>
        }
      />

      <div className="grid gap-4 xl:grid-cols-3">
        <Card
          title={`${target.toUpperCase()} — Historical & Forecast`}
          subtitle={`${modelMode === "ensemble" ? "Weighted ensemble" : modelMode} · ${horizon}h ahead`}
          className="xl:col-span-2"
          actions={run.data?.confidence !== undefined ? <Badge tone="green" dot>confidence {Math.round((run.data.confidence || 0) * 100)}%</Badge> : undefined}
        >
          {run.isLoading ? (
            <Skeleton className="h-64" />
          ) : (
            <>
              <TimeAreaChart
                data={[...combined.slice(-96), ...fc]}
                series={[
                  { key: "value", color: "#38bdf8", name: "Historical" },
                  { key: "value2", color: "#818cf8", name: "Forecast", fill: false },
                  { key: "upper", color: "#818cf8", name: "Upper (80%)", strokeDasharray: "4 3", fill: false },
                  { key: "lower", color: "#818cf8", name: "Lower (80%)", strokeDasharray: "4 3", fill: false },
                ]}
                height={280}
              />
              <div className="mt-2 flex flex-wrap gap-4 text-[11px] text-slate-400">
                <span>📌 solid = observed</span>
                <span>💠 dashed = 80% prediction interval</span>
                <span className="tabular">P95 <b className="text-cyan-300">{run.data?.peak?.p95}</b> · mean <b className="text-slate-300">{run.data?.peak?.mean}</b></span>
              </div>
            </>
          )}
        </Card>

        <Card title="Peak Hour Analysis" subtitle="Daily seasonality">
          {peaks.isLoading ? (
            <Loading />
          ) : (
            <>
              <div className="mb-2 flex items-center gap-2">
                <span className="text-[11px] text-slate-500">Peak hour</span>
                <Badge tone="violet" className="text-xs">
                  {String(peaks.data?.peak_hour ?? 0).padStart(2, "0")}:00
                </Badge>
                <span className="tabular text-xs font-bold text-slate-100">{peaks.data?.peak_value}</span>
              </div>
              <BarSeriesChart
                data={peaks.data?.avg_by_hour || []}
                xKey="hour"
                series={[{ key: "value", color: "#a78bfa" }]}
                height={150}
              />
              <p className="mt-2 rounded-lg border border-line bg-base-850 p-2.5 text-[11px] leading-relaxed text-slate-400">
                {peaks.data?.recommendation}
              </p>
            </>
          )}
        </Card>
      </div>

      <Card title="Model Comparison" subtitle="Walk-forward holdout evaluation (RMSE / MAE / MAPE)">
        <div className="grid gap-3 md:grid-cols-2 xl:grid-cols-5">
          {run.data?.models?.map((m) => (
            <div key={m.model} className="rounded-xl border border-line bg-base-850 p-3.5">
              <div className="flex items-center justify-between">
                <span className="text-xs font-semibold" style={{ color: m.color }}>{m.display}</span>
                {m.rank && <Badge tone="violet">#{m.rank}</Badge>}
              </div>
              <div className="mt-2.5 space-y-1.5">
                <MetricRow label="RMSE" value={m.metrics.rmse} />
                <MetricRow label="MAE" value={m.metrics.mae} />
                <MetricRow label="MAPE" value={m.metrics.mape} suffix="%" />
              </div>
              {m.confidence !== undefined && (
                <div className="mt-2.5">
                  <div className="mb-1 flex justify-between text-[10px] text-slate-500">
                    <span>Confidence</span>
                    <span className="tabular text-emerald-300">{Math.round(m.confidence * 100)}%</span>
                  </div>
                  <Progress value={m.confidence * 100} />
                </div>
              )}
            </div>
          ))}
        </div>
      </Card>

      <div className="grid gap-4 xl:grid-cols-2">
        <Card title="Recent Forecast Runs" subtitle="Stored history" pad={false}>
          <div className="thin-scroll max-h-72 overflow-y-auto">
            {(history.data?.items || []).map((h) => (
              <div key={h.id} className="flex items-center gap-3 border-b border-line/50 px-4 py-2.5 last:border-0">
                <Badge tone="slate">{h.target_type}</Badge>
                <span className="flex-1 truncate text-xs text-slate-200">{h.target_name}</span>
                <Badge tone="blue">{h.model}</Badge>
                <span className="tabular text-[11px] text-slate-400">{h.confidence ? Math.round(h.confidence * 100) + "%" : "—"}</span>
                <span className="tabular text-[10px] text-slate-500">RMSE {fmtNum(h.metrics?.rmse, 2)}</span>
              </div>
            ))}
          </div>
        </Card>
        <Card title="Model Library" subtitle="Available forecast engines">
          <div className="grid gap-2 sm:grid-cols-2">
            {["moving_average", "linear", "arima", "prophet", "lstm", "xgboost", "naive"].map((m) => (
              <button
                key={m}
                onClick={() => { setModelMode(m); setRunId((r) => r + 1); }}
                className={`flex items-center justify-between rounded-lg border px-3 py-2.5 text-left text-xs transition ${modelMode === m ? "border-indigo-400 bg-indigo-500/10" : "border-line bg-base-850 hover:border-indigo-500/30"}`}
              >
                <span className="font-medium text-slate-200">{m}</span>
                <Badge tone={m === "lstm" || m === "xgboost" ? "pink" : m === "prophet" ? "amber" : "cyan"}>
                  {m === "lstm" || m === "xgboost" ? "deep" : "fast"}
                </Badge>
              </button>
            ))}
          </div>
        </Card>
      </div>
    </div>
  );
}

function MetricRow({ label, value, suffix }: { label: string; value: number | null; suffix?: string }) {
  return (
    <div className="flex items-center justify-between text-[11px]">
      <span className="text-slate-500">{label}</span>
      <span className="tabular font-medium text-slate-200">
        {value === null || value === undefined ? "—" : value.toFixed(3) + (suffix || "")}
      </span>
    </div>
  );
}
