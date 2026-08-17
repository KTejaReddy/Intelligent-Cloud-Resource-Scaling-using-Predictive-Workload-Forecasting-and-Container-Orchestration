import { useMemo } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { api } from "../lib/api";
import type { DashboardOverview } from "../types";
import { useAuth } from "../lib/auth";
import { useLiveMetrics } from "../lib/ws";
import { Badge, Card, Loading, Progress, Skeleton, StatCard, StatusBadge } from "../components/ui";
import { DonutChart, DonutLegend, TimeAreaChart } from "../components/charts";
import { PageHeader, MetricRing } from "../components/Shell";
import { fmtMoney, fmtNum, fmtPct, timeAgo } from "../lib/format";

export default function Dashboard() {
  const { user } = useAuth();
  const { data, isLoading } = useQuery({
    queryKey: ["dashboard", "overview"],
    queryFn: () => api.get<DashboardOverview>("/api/dashboard/overview"),
    refetchInterval: 15000,
  });
  const live = useLiveMetrics();

  const cpuSeries = useQuery({
    queryKey: ["dashboard", "cpu"],
    queryFn: () => api.get<{ points: { t: number; value: number }[] }>("/api/dashboard/timeseries?metric=cpu&hours=24"),
    refetchInterval: 15000,
  });
  const memSeries = useQuery({
    queryKey: ["dashboard", "mem"],
    queryFn: () => api.get<{ points: { t: number; value: number }[] }>("/api/dashboard/timeseries?metric=mem&hours=24"),
    refetchInterval: 15000,
  });

  const s = data?.stats;

  const roleHero = useMemo(() => {
    if (!data) return null;
    const map: Record<string, { title: string; text: string; icon: string }> = {
      overview: { title: "Platform Operations", text: "Live fleet health, predictive scaling and cost across 7 providers.", icon: "◧" },
      deployments: { title: "Release Operations", text: "Deployment health, rollout status and scaling pipeline.", icon: "📦" },
      reliability: { title: "Reliability Center", text: "Node/pod health, alert load and SLO posture.", icon: "🛡️" },
      workloads: { title: "My Workloads", text: "Application health, resource usage and logs.", icon: "🧩" },
      cost: { title: "Financial Operations", text: "Spend, waste and optimization runway.", icon: "💰" },
      forecast: { title: "Forecasting Lab", text: "Model accuracy and prediction confidence.", icon: "🔮" },
    };
    return map[data.role_dashboard] || map.overview;
  }, [data]);

  if (isLoading) {
    return (
      <div className="space-y-4">
        <Skeleton className="h-8 w-64" />
        <div className="grid grid-cols-2 gap-4 md:grid-cols-4 xl:grid-cols-6">
          {Array.from({ length: 6 }).map((_, i) => (
            <Skeleton key={i} className="h-28" />
          ))}
        </div>
        <Skeleton className="h-72" />
      </div>
    );
  }

  return (
    <div className="space-y-4">
      <PageHeader
        title={
          <span className="flex items-center gap-2">
            {roleHero?.icon} {roleHero?.title}
            <span className="rounded-md border border-indigo-500/30 bg-indigo-500/10 px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-indigo-300">
              {user?.role_label}
            </span>
          </span>
        }
        subtitle={roleHero?.text}
        actions={
          <Link to="/simulation">
            <Badge tone="violet" className="px-3 py-1.5">
              🧪 Simulation Lab
            </Badge>
          </Link>
        }
      />

      {/* ------------------------------------------------------- stat grid */}
      <motion.div
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-6"
      >
        <StatCard icon="☁️" label="Clusters" value={fmtNum(s?.clusters)} sub={`${s?.healthy_clusters} healthy`} delta={s?.unavailable_clusters ? `${s.unavailable_clusters} down` : undefined} deltaUp={!s?.unavailable_clusters} />
        <StatCard icon="🖥️" label="Nodes" value={fmtNum(s?.nodes)} sub={`${s?.ready_nodes} ready`} delta={fmtPct((s?.ready_nodes ?? 0) / Math.max(s?.nodes ?? 1, 1) * 100)} deltaUp />
        <StatCard icon="🧩" label="Pods" value={fmtNum(s?.pods)} sub={`${s?.running_pods} running`} delta={fmtNum(s?.failed_pods) + " failed"} deltaUp={false} />
        <StatCard icon="🐳" label="Containers" value={fmtNum(s?.containers)} sub={`${fmtNum(s?.deployments)} deployments`} />
        <StatCard icon="💰" label="Monthly Cost" value={fmtMoney(s?.monthly_cost, 0)} sub="projected" delta={fmtPct(s?.cost_projection, 0)} />
        <StatCard icon="🚨" label="Open Alerts" value={fmtNum(s?.open_alerts)} sub={`${s?.critical_alerts} critical`} delta={fmtNum(s?.high_alerts) + " high"} deltaUp={false} />
      </motion.div>

      {/* -------------------------------------------------- primary charts */}
      <div className="grid gap-4 lg:grid-cols-3">
        <Card title="CPU Utilization" subtitle="Platform aggregate — last 24h" className="lg:col-span-2" actions={<MetricRing value={live?.cpu ?? s?.cpu_usage ?? 0} label="live" size={54} />}>
          {cpuSeries.isLoading ? <Skeleton className="h-52" /> : <TimeAreaChart data={cpuSeries.data?.points || []} series={[{ key: "value", color: "#818cf8", name: "CPU %" }]} height={230} yLabel="%" />}
        </Card>
        <Card title="Node Health" subtitle="Fleet status distribution" actions={<MetricRing value={s?.system_health ?? 0} label="health" size={54} />}>
          {data ? (
            <>
              <DonutChart data={data.node_status_distribution} height={170} centerValue={`${Math.round(s?.system_health ?? 0)}%`} centerLabel="healthy" />
              <DonutLegend data={data.node_status_distribution} />
            </>
          ) : (
            <Loading />
          )}
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card title="Memory Utilization" subtitle="Platform aggregate — last 24h" className="lg:col-span-2" actions={<MetricRing value={live?.mem ?? s?.mem_usage ?? 0} label="live" size={54} />}>
          {memSeries.isLoading ? <Skeleton className="h-48" /> : <TimeAreaChart data={memSeries.data?.points || []} series={[{ key: "value", color: "#22d3ee", name: "Memory %" }]} height={200} yLabel="%" />}
        </Card>
        <Card title="Providers" subtitle="Node distribution">
          {data ? (
            <>
              <DonutChart data={data.provider_distribution} height={160} centerValue={fmtNum(s?.nodes)} centerLabel="nodes" />
              <DonutLegend data={data.provider_distribution} />
            </>
          ) : (
            <Loading />
          )}
        </Card>
      </div>

      {/* ------------------------------------------------- activity feed */}
      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Recent Predictive Scaling" subtitle="Latest autonomous actions" pad={false}>
          <div className="max-h-80 overflow-y-auto">
            {data?.recent_scaling.map((e, i) => (
              <motion.div
                key={e.id}
                initial={{ opacity: 0, x: -8 }}
                animate={{ opacity: 1, x: 0 }}
                transition={{ delay: i * 0.04 }}
                className="flex items-center gap-3 border-b border-line/50 px-4 py-2.5 last:border-0"
              >
                <span className={e.direction === "scale_up" ? "text-rose-400" : "text-emerald-400"}>{e.direction === "scale_up" ? "▲" : "▼"}</span>
                <div className="min-w-0 flex-1">
                  <div className="truncate text-xs font-medium text-slate-200">{e.resource}</div>
                  <div className="text-[10px] text-slate-500">
                    {e.from} → {e.to} replicas · {e.model || "hpa"} · {timeAgo(e.created_at)}
                  </div>
                </div>
                <Badge tone={e.direction === "scale_up" ? "red" : "green"}>{e.direction}</Badge>
                <span className="tabular text-[11px] text-slate-400">{Math.round(e.confidence * 100)}%</span>
              </motion.div>
            ))}
          </div>
        </Card>
        <Card title="Live Alerts" subtitle="Open & acknowledged incidents" pad={false}>
          <div className="max-h-80 overflow-y-auto">
            {data?.recent_alerts.map((a, i) => (
              <Link
                key={a.id}
                to="/alerts"
                className="block border-b border-line/50 px-4 py-2.5 transition hover:bg-base-750/50 last:border-0"
              >
                <div className="flex items-center gap-2">
                  <StatusBadge status={a.severity} />
                  <span className="truncate text-xs font-medium text-slate-200">{a.title}</span>
                </div>
                <div className="mt-1 flex items-center gap-2 text-[10px] text-slate-500">
                  <Badge tone="slate">{a.kind}</Badge>
                  <span>{timeAgo(a.created_at)}</span>
                </div>
              </Link>
            ))}
          </div>
        </Card>
      </div>

      {/* ----------------------------------------------------- deployment bar */}
      <Card title="Deployment Health" subtitle="Rollout & availability posture">
        {data && (
          <div className="grid gap-3 md:grid-cols-3">
            {[
              { label: "Available", value: data.deployment_health.available, color: "from-emerald-500 to-teal-400" },
              { label: "Progressing", value: data.deployment_health.progressing, color: "from-sky-500 to-indigo-400" },
              { label: "Degraded", value: data.deployment_health.degraded, color: "from-rose-500 to-red-400" },
            ].map((d) => (
              <div key={d.label} className="rounded-xl border border-line bg-base-850 p-3">
                <div className="flex items-baseline justify-between">
                  <span className="text-[11px] font-medium text-slate-400">{d.label}</span>
                  <span className="tabular text-lg font-bold text-slate-100">{d.value}</span>
                </div>
                <div className="mt-2 h-1.5 overflow-hidden rounded-full bg-base-700">
                  <div className={`h-full rounded-full bg-gradient-to-r ${d.color}`} style={{ width: `${Math.min(100, d.value * 8)}%` }} />
                </div>
              </div>
            ))}
          </div>
        )}
      </Card>
    </div>
  );
}
