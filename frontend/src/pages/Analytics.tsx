import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import { Card, Loading, Select, Skeleton } from "../components/ui";
import { MultiLineChart, TimeAreaChart } from "../components/charts";
import { PageHeader, MetricRing } from "../components/Shell";
import { fmtNum, fmtPct } from "../lib/format";

interface Perf {
  range: string;
  cpu: { t: number; value: number }[];
  memory: { t: number; value: number }[];
  disk: { t: number; value: number }[];
  network_in: { t: number; value: number }[];
  response_time: { t: number; value: number }[];
  latency_p95: { t: number; value: number }[];
  error_rate: { t: number; value: number }[];
  availability: { t: number; value: number }[];
  slo: { availability: number; uptime_pct: number; error_rate: number; p95_latency_ms: number; slo_target: number };
  container_health: { healthy: number; unhealthy: number; running: number };
  node_utilization: { name: string; cpu: number; mem: number; status: string }[];
  totals: { nodes: number; ready_nodes: number; pods: number; running_pods: number; containers: number };
}

export default function Analytics() {
  const [range, setRange] = useState("24h");
  const { data, isLoading } = useQuery({
    queryKey: ["analytics", range],
    queryFn: () => api.get<Perf>(`/api/analytics/performance?rng_range=${range}`),
    refetchInterval: 15000,
  });

  if (isLoading) return <Loading label="Crunching telemetry…" />;
  const d = data!;

  return (
    <div className="space-y-4">
      <PageHeader
        title="📊 Performance Analytics"
        subtitle="SLO telemetry, resource trends and capacity heat"
        actions={
          <Select value={range} onChange={(e) => setRange(e.target.value)} className="w-36">
            <option value="24h">Last 24 hours</option>
            <option value="7d">Last 7 days</option>
            <option value="30d">Last 30 days</option>
          </Select>
        }
      />

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {[
          { label: "Availability", value: `${d.slo.availability.toFixed(2)}%`, ring: d.slo.availability, color: d.slo.availability >= d.slo.slo_target ? "#34d399" : "#f59e0b" },
          { label: "Uptime (30d)", value: `${d.slo.uptime_pct.toFixed(2)}%`, ring: d.slo.uptime_pct, color: "#34d399" },
          { label: "Error rate", value: `${d.slo.error_rate.toFixed(2)}%`, ring: 100 - d.slo.error_rate, color: "#f43f5e" },
          { label: "P95 Latency", value: `${d.slo.p95_latency_ms}ms`, ring: Math.min(100, d.slo.p95_latency_ms / 5), color: "#38bdf8" },
        ].map((m) => (
          <Card key={m.label} className="flex items-center justify-between">
            <div>
              <div className="panel-title">{m.label}</div>
              <div className="tabular mt-1 text-xl font-bold text-slate-100">{m.value}</div>
              <div className="mt-0.5 text-[10px] text-slate-500">SLO target {d.slo.slo_target}%</div>
            </div>
            <MetricRing value={m.ring} label="" size={56} color={m.color} />
          </Card>
        ))}
      </div>

      <Card title="Resource Utilization" subtitle={`${range} window — platform aggregate`}>
        <MultiLineChart
          data={(d.cpu || []).map((p, i) => ({
            t: p.t,
            cpu: p.value,
            mem: d.memory?.[i]?.value,
            disk: d.disk?.[i]?.value,
          }))}
          series={[
            { key: "cpu", color: "#818cf8", name: "CPU %" },
            { key: "mem", color: "#22d3ee", name: "Memory %" },
            { key: "disk", color: "#fbbf24", name: "Disk %" },
          ]}
          height={260}
        />
      </Card>

      <div className="grid gap-4 xl:grid-cols-3">
        <Card title="Response Time" subtitle="P50 vs P95 (ms)">
          <MultiLineChart
            data={(d.response_time || []).map((p, i) => ({ t: p.t, p50: p.value, p95: d.latency_p95?.[i]?.value }))}
            series={[
              { key: "p50", color: "#34d399", name: "P50" },
              { key: "p95", color: "#fb7185", name: "P95" },
            ]}
            height={190}
          />
        </Card>
        <Card title="Error Rate & Availability" subtitle="Over time">
          <TimeAreaChart
            data={(d.error_rate || []).map((p, i) => ({ t: p.t, error: p.value, avail: d.availability?.[i]?.value }))}
            series={[
              { key: "error", color: "#f43f5e", name: "Errors %" },
              { key: "avail", color: "#34d399", name: "Availability %" },
            ]}
            height={190}
          />
        </Card>
        <Card title="Container Health" subtitle="Liveness probes">
          <div className="flex h-[190px] flex-col justify-center space-y-3">
            {[
              { label: "Healthy", value: d.container_health.healthy, color: "from-emerald-500 to-teal-400" },
              { label: "Unhealthy", value: d.container_health.unhealthy, color: "from-rose-500 to-red-400" },
              { label: "Running", value: d.container_health.running, color: "from-sky-500 to-indigo-400" },
            ].map((h) => (
              <div key={h.label}>
                <div className="mb-1 flex justify-between text-xs">
                  <span className="text-slate-400">{h.label}</span>
                  <span className="tabular text-slate-200">{h.value}</span>
                </div>
                <div className="h-2 overflow-hidden rounded-full bg-base-700">
                  <div className={`h-full rounded-full bg-gradient-to-r ${h.color}`} style={{ width: `${Math.min(100, h.value * 3)}%` }} />
                </div>
              </div>
            ))}
          </div>
        </Card>
      </div>

      <Card title="Node Utilization Heat" subtitle="Top nodes by usage">
        {d.node_utilization.length === 0 ? (
          <Skeleton className="h-40" />
        ) : (
          <div className="grid grid-cols-2 gap-2 md:grid-cols-3 xl:grid-cols-5">
            {d.node_utilization.map((n) => (
              <div key={n.name} className="rounded-lg border border-line bg-base-850 p-2.5">
                <div className="flex items-center justify-between">
                  <span className="max-w-[120px] truncate text-[11px] font-medium text-slate-300">{n.name}</span>
                  <span className={`h-2 w-2 rounded-full ${n.status === "Ready" ? "bg-emerald-400" : "bg-rose-500"}`} />
                </div>
                <div className="mt-2 h-8 w-full overflow-hidden rounded bg-gradient-to-t" style={{
                  background: `linear-gradient(to top, ${n.cpu > 85 ? "#f43f5e" : n.cpu > 65 ? "#f59e0b" : "#34d399"} ${n.cpu}%, #0d1424 ${n.cpu}%)`,
                }} />
                <div className="mt-1.5 flex justify-between text-[10px] text-slate-500">
                  <span>CPU {Math.round(n.cpu)}%</span>
                  <span>MEM {Math.round(n.mem)}%</span>
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
