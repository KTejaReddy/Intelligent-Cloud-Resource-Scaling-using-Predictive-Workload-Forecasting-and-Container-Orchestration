import { useParams, Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../lib/api";
import type { Cluster } from "../types";
import { useAuth } from "../lib/auth";
import { useToast } from "../lib/toast";
import { Button, Card, Loading, Progress, StatusBadge } from "../components/ui";
import { TimeAreaChart } from "../components/charts";
import { MetricRing, PageHeader } from "../components/Shell";
import { fmtMoney, fmtNum, fmtPct } from "../lib/format";

interface Detail extends Cluster {
  node_count: number;
  pod_count: number;
  deployment_count: number;
  service_count: number;
  running_pods: number;
  cpu_series: { t: number; value: number }[];
  mem_series: { t: number; value: number }[];
  net_series: { t: number; value: number }[];
  nodes: { id: number; name: string; status: string; cpu_usage: number; mem_usage: number; instance_type: string }[];
}

export default function ClusterDetail() {
  const { id } = useParams();
  const { hasPerm } = useAuth();
  const canManage = hasPerm("clusters.manage");
  const { push } = useToast();
  const qc = useQueryClient();

  const { data, isLoading } = useQuery({
    queryKey: ["cluster", id],
    queryFn: () => api.get<Detail>(`/api/clusters/${id}`),
    refetchInterval: 10000,
  });

  const deleteMut = useMutation({
    mutationFn: () => api.del(`/api/clusters/${id}`),
    onSuccess: () => {
      push("success", "Cluster removed", data?.name);
      qc.invalidateQueries({ queryKey: ["clusters"] });
      location.href = "/clusters";
    },
  });

  if (isLoading) return <Loading label="Loading cluster…" />;
  if (!data) return <div className="text-sm text-slate-500">Cluster not found</div>;

  return (
    <div className="space-y-4">
      <PageHeader
        title={
          <span className="flex items-center gap-2">
            <Link to="/clusters" className="text-slate-500 hover:text-slate-300">←</Link>
            {data.name}
            <StatusBadge status={data.status} />
          </span>
        }
        subtitle={`${data.provider} · ${data.region} · Kubernetes v${data.version} · ${data.api_endpoint}`}
        actions={
          canManage ? (
            <>
              <Button variant="outline" onClick={() => push("info", "Rolling restart triggered", `${data.name} control-plane nodes recycling`)}>
                ↻ Refresh
              </Button>
              <Button variant="danger" onClick={() => deleteMut.mutate()} loading={deleteMut.isPending}>
                🗑 Delete
              </Button>
            </>
          ) : undefined
        }
      />

      <div className="grid grid-cols-2 gap-3 md:grid-cols-4 xl:grid-cols-6">
        <MetricCard label="Nodes" value={fmtNum(data.node_count)} />
        <MetricCard label="Pods" value={fmtNum(data.pod_count)} sub={`${fmtNum(data.running_pods)} running`} />
        <MetricCard label="Deployments" value={fmtNum(data.deployment_count)} />
        <MetricCard label="Services" value={fmtNum(data.service_count)} />
        <MetricCard label="Total CPU" value={`${fmtNum(data.cpu_total)}c`} />
        <MetricCard label="Monthly Cost" value={fmtMoney(data.cost_monthly, 0)} />
      </div>

      <div className="grid gap-4 lg:grid-cols-3">
        <Card title="CPU Utilization" subtitle="24h" className="lg:col-span-2" actions={<MetricRing value={data.cpu_usage} label="now" size={56} />}>
          <TimeAreaChart data={data.cpu_series} series={[{ key: "value", color: "#818cf8", name: "CPU %" }]} height={220} yLabel="%" />
        </Card>
        <Card title="Capacity" subtitle="Cluster resources">
          <div className="space-y-4">
            <div>
              <div className="mb-1 flex justify-between text-xs"><span className="text-slate-400">CPU</span><span className="tabular text-slate-200">{fmtPct(data.cpu_usage)}</span></div>
              <Progress value={data.cpu_usage} />
            </div>
            <div>
              <div className="mb-1 flex justify-between text-xs"><span className="text-slate-400">Memory</span><span className="tabular text-slate-200">{fmtPct(data.mem_usage)}</span></div>
              <Progress value={data.mem_usage} />
            </div>
            <div>
              <div className="mb-1 flex justify-between text-xs"><span className="text-slate-400">Disk</span><span className="tabular text-slate-200">{fmtPct(data.disk_usage)}</span></div>
              <Progress value={data.disk_usage} />
            </div>
          </div>
        </Card>
      </div>

      <div className="grid gap-4 lg:grid-cols-2">
        <Card title="Memory Utilization" subtitle="24h">
          <TimeAreaChart data={data.mem_series} series={[{ key: "value", color: "#22d3ee", name: "Memory %" }]} height={180} yLabel="%" />
        </Card>
        <Card title="Network Throughput" subtitle="Inbound MB/s — 24h">
          <TimeAreaChart data={data.net_series} series={[{ key: "value", color: "#34d399", name: "MB/s" }]} height={180} />
        </Card>
      </div>

      <Card title="Nodes" subtitle={`${data.nodes.length} shown`} pad={false}>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead>
              <tr className="border-b border-line bg-base-850 text-[11px] uppercase tracking-wider text-slate-500">
                <th className="px-4 py-2.5">Node</th>
                <th className="px-4 py-2.5">Instance</th>
                <th className="px-4 py-2.5">Status</th>
                <th className="px-4 py-2.5">CPU</th>
                <th className="px-4 py-2.5">Memory</th>
              </tr>
            </thead>
            <tbody>
              {data.nodes.map((n) => (
                <tr key={n.id} className="border-b border-line/40 hover:bg-indigo-500/[0.05]">
                  <td className="px-4 py-2 font-medium text-slate-200">{n.name}</td>
                  <td className="px-4 py-2 text-slate-400">{n.instance_type}</td>
                  <td className="px-4 py-2"><StatusBadge status={n.status} /></td>
                  <td className="px-4 py-2"><Progress value={n.cpu_usage} className="w-24" showLabel /></td>
                  <td className="px-4 py-2"><Progress value={n.mem_usage} className="w-24" showLabel /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}

function MetricCard({ label, value, sub }: { label: string; value: string; sub?: string }) {
  return (
    <div className="panel p-3.5">
      <div className="text-[10px] font-medium uppercase tracking-wider text-slate-500">{label}</div>
      <div className="tabular mt-1 text-lg font-bold text-slate-100">{value}</div>
      {sub && <div className="text-[10px] text-slate-500">{sub}</div>}
    </div>
  );
}
