import { useParams, Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import type { Node, Pod } from "../types";
import { Badge, Card, Loading, Progress, StatusBadge } from "../components/ui";
import { TimeAreaChart } from "../components/charts";
import { MetricRing, PageHeader } from "../components/Shell";
import { fmtNum } from "../lib/format";

interface Detail extends Node {
  pods: Pod[];
  cpu_series: { t: number; value: number }[];
  mem_series: { t: number; value: number }[];
  net_series: { t: number; value: number }[];
}

export default function NodeDetail() {
  const { id } = useParams();
  const { data, isLoading } = useQuery({
    queryKey: ["node", id],
    queryFn: () => api.get<Detail>(`/api/nodes/${id}`),
    refetchInterval: 8000,
  });

  if (isLoading) return <Loading label="Loading node…" />;
  if (!data) return <div className="text-sm text-slate-500">Node not found</div>;

  return (
    <div className="space-y-4">
      <PageHeader
        title={
          <span className="flex items-center gap-2">
            <Link to="/nodes" className="text-slate-500 hover:text-slate-300">←</Link>
            {data.name}
            <StatusBadge status={data.status} />
            {data.cordoned && <Badge tone="amber">cordoned</Badge>}
          </span>
        }
        subtitle={`${data.instance_type} · ${data.region}/${data.zone} · ${data.cpu_cores} vCPU · ${data.mem_total_gb} GiB · ${data.kubelet_version}`}
      />

      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {[
          { label: "CPU", value: `${Math.round(data.cpu_usage)}%`, ring: data.cpu_usage },
          { label: "Memory", value: `${Math.round(data.mem_usage)}%`, ring: data.mem_usage },
          { label: "Disk", value: `${Math.round(data.disk_usage)}%`, ring: data.disk_usage },
          { label: "Pods", value: fmtNum(data.pods.length), ring: Math.min(100, data.pods.length * 4) },
        ].map((m) => (
          <Card key={m.label} className="flex items-center justify-between">
            <div>
              <div className="panel-title">{m.label}</div>
              <div className="tabular mt-1 text-2xl font-bold text-slate-100">{m.value}</div>
            </div>
            <MetricRing value={m.ring} label="" size={58} />
          </Card>
        ))}
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card title="CPU" subtitle="24h" className="lg:col-span-2">
          <TimeAreaChart data={data.cpu_series} series={[{ key: "value", color: "#818cf8", name: "CPU %" }]} height={170} yLabel="%" />
        </Card>
        <Card title="Labels & Taints" subtitle="Scheduling constraints">
          <div className="space-y-1.5">
            {Object.entries(data.labels || {}).map(([k, v]) => (
              <div key={k} className="flex justify-between text-xs">
                <span className="font-mono text-cyan-300">{k}</span>
                <span className="text-slate-400">{String(v)}</span>
              </div>
            ))}
            {(data.taints || []).map((t, i) => (
              <Badge key={i} tone="amber" className="mt-1">{t.key}:{t.effect}</Badge>
            ))}
          </div>
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Memory" subtitle="24h">
          <TimeAreaChart data={data.mem_series} series={[{ key: "value", color: "#22d3ee", name: "Memory %" }]} height={160} yLabel="%" />
        </Card>
        <Card title="Network I/O" subtitle="MB/s — 24h">
          <TimeAreaChart data={data.net_series} series={[{ key: "value", color: "#34d399", name: "MB/s" }]} height={160} />
        </Card>
      </div>

      <Card title={`Pods on this node (${data.pods.length})`} subtitle="Workload placement" pad={false}>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-line bg-base-850 text-[11px] uppercase tracking-wider text-slate-500">
                <th className="px-4 py-2.5">Pod</th>
                <th className="px-4 py-2.5">Status</th>
                <th className="px-4 py-2.5">CPU</th>
                <th className="px-4 py-2.5">Memory</th>
                <th className="px-4 py-2.5">Restarts</th>
              </tr>
            </thead>
            <tbody>
              {data.pods.map((p) => (
                <tr key={p.id} className="border-b border-line/40 hover:bg-indigo-500/[0.05]">
                  <td className="px-4 py-2">
                    <div className="font-medium text-slate-200">{p.name}</div>
                    <div className="text-[10px] text-slate-500">{p.image}</div>
                  </td>
                  <td className="px-4 py-2"><StatusBadge status={p.status} /></td>
                  <td className="px-4 py-2"><Progress value={p.cpu_usage / Math.max(p.cpu_requests, 1) * 100} className="w-20" /></td>
                  <td className="px-4 py-2"><Progress value={p.mem_usage / Math.max(p.mem_requests, 1) * 100} className="w-20" /></td>
                  <td className="tabular px-4 py-2 text-slate-300">{p.restarts}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
