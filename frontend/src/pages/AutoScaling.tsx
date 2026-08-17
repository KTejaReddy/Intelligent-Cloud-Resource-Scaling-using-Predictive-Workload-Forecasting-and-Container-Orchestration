import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { api } from "../lib/api";
import type { ScalingEvent, ScalingRecommendation } from "../types";
import { useAuth } from "../lib/auth";
import { useToast } from "../lib/toast";
import { Badge, Button, Card, Loading, Progress, Select, StatusBadge, Switch } from "../components/ui";
import { TimeAreaChart, BarSeriesChart } from "../components/charts";
import { DataTable, useTableState } from "../components/DataTable";
import type { Column } from "../components/DataTable";
import { PageHeader } from "../components/Shell";
import { timeAgo } from "../lib/format";

export default function AutoScaling() {
  const { hasPerm } = useAuth();
  const canApply = hasPerm("scaling.apply");
  const canManage = hasPerm("scaling.manage");
  const { push } = useToast();
  const qc = useQueryClient();
  const table = useTableState();
  const [direction, setDirection] = useState("");

  const recs = useQuery({
    queryKey: ["scaling", "recommendations"],
    queryFn: () => api.get<{ items: ScalingRecommendation[] }>("/api/scaling/recommendations?limit=10"),
    refetchInterval: 20000,
  });

  const events = useQuery({
    queryKey: ["scaling", "events", table.page, direction],
    queryFn: () => api.get<{ items: ScalingEvent[]; meta: { total: number; pages: number; page: number; page_size: number } }>(
      `/api/scaling/events?page=${table.page}&page_size=10&direction=${direction}`
    ),
    refetchInterval: 15000,
  });

  const stats = useQuery({
    queryKey: ["scaling", "stats"],
    queryFn: () => api.get<{ total: number; scale_ups: number; scale_downs: number; predictive_share: number; avg_confidence: number; by_model: { name: string; value: number }[] }>("/api/scaling/stats"),
    refetchInterval: 20000,
  });

  const applyMut = useMutation({
    mutationFn: ({ id, replicas }: { id: number; replicas: number }) =>
      api.post(`/api/deployments/${id}/scale`, { replicas, manual: false, reason: "Applied from predictive recommendation" }),
    onSuccess: () => {
      push("success", "Scaling action applied", "Predictive recommendation executed");
      qc.invalidateQueries({ queryKey: ["scaling"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
    },
    onError: (e) => push("error", "Apply failed", (e as Error).message),
  });

  const policyMut = useMutation({
    mutationFn: ({ id, patch }: { id: number; patch: Record<string, unknown> }) =>
      api.patch(`/api/scaling/policies/${id}`, patch),
    onSuccess: () => {
      push("success", "Policy updated", "Autoscaling policy saved");
      qc.invalidateQueries({ queryKey: ["scaling"] });
    },
  });

  const policies = useQuery({
    queryKey: ["scaling", "policies"],
    queryFn: () => api.get<{ items: { id: number; deployment: string; min_replicas: number; max_replicas: number; target_cpu: number; target_mem: number; scaling_enabled: boolean; replicas: number }[] }>("/api/scaling/policies"),
    refetchInterval: 20000,
  });

  const eventColumns: Column<ScalingEvent>[] = [
    {
      key: "resource_name",
      label: "Workload",
      render: (e) => (
        <div>
          <div className="font-medium text-slate-200">{e.resource_name}</div>
          <div className="text-[10px] text-slate-500">{e.trigger} · {e.model || "hpa"}</div>
        </div>
      ),
    },
    { key: "direction", label: "Action", render: (e) => <StatusBadge status={e.direction === "scale_up" ? "critical" : "resolved"} /> },
    {
      key: "replicas",
      label: "Replicas",
      render: (e) => (
        <span className="tabular text-slate-200">
          <span className="text-slate-500">{e.from_replicas}</span> → <span className="font-bold text-gradient">{e.to_replicas}</span>
        </span>
      ),
    },
    {
      key: "confidence",
      label: "Confidence",
      render: (e) => (
        <div className="w-24">
          <Progress value={e.confidence * 100} />
        </div>
      ),
    },
    { key: "status", label: "Status", render: (e) => <StatusBadge status={e.status} /> },
    { key: "created_at", label: "Time", render: (e) => <span className="text-xs text-slate-400">{timeAgo(e.created_at)}</span> },
  ];

  return (
    <div className="space-y-4">
      <PageHeader
        title="📈 Predictive Auto Scaling"
        subtitle="Machine-learning driven scaling before performance degrades — not after"
      />

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {[
          { label: "Total actions", value: stats.data?.total ?? "—" },
          { label: "Scale ups", value: stats.data?.scale_ups ?? "—", tone: "text-rose-300" },
          { label: "Predictive share", value: stats.data ? `${stats.data.predictive_share}%` : "—", tone: "text-cyan-300" },
          { label: "Avg confidence", value: stats.data ? `${(stats.data.avg_confidence * 100).toFixed(0)}%` : "—", tone: "text-emerald-300" },
        ].map((s) => (
          <div key={s.label} className="panel p-3.5">
            <div className="text-[10px] font-medium uppercase tracking-wider text-slate-500">{s.label}</div>
            <div className={`tabular mt-1 text-xl font-bold ${s.tone || "text-slate-100"}`}>{s.value}</div>
          </div>
        ))}
      </div>

      <div className="grid gap-4 xl:grid-cols-2">
        <Card title="Predictive Recommendations" subtitle="Ensemble forecast → proactive replica sizing" pad={false}>
          <div className="thin-scroll max-h-[520px] overflow-y-auto">
            {recs.isLoading ? (
              <Loading />
            ) : recs.data?.items.length === 0 ? (
              <div className="py-10 text-center text-xs text-slate-500">All workloads within forecast envelope — no action needed 🎉</div>
            ) : (
              recs.data?.items.map((r, i) => (
                <motion.div
                  key={r.deployment_id}
                  initial={{ opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: i * 0.05 }}
                  className="border-b border-line/50 p-4 last:border-0"
                >
                  <div className="flex items-start justify-between gap-3">
                    <div className="min-w-0">
                      <div className="flex items-center gap-2">
                        <span className="font-semibold text-slate-100">{r.deployment}</span>
                        <Badge tone={r.direction === "scale_up" ? "red" : "green"}>
                          {r.direction === "scale_up" ? "▲ scale up" : "▼ scale down"}
                        </Badge>
                        <Badge tone="violet">{r.replicas} → {r.recommended_replicas}</Badge>
                      </div>
                      <p className="mt-1.5 text-[11px] leading-relaxed text-slate-400">{r.reason}</p>
                      <div className="mt-2 flex flex-wrap items-center gap-x-4 gap-y-1 text-[10px] text-slate-500">
                        <span>CPU now <b className="text-slate-300">{r.cpu_util}%</b> → forecast P95 <b className="text-cyan-300">{r.cpu_forecast_p95}%</b></span>
                        <span>Memory P95 <b className="text-violet-300">{r.mem_forecast_p95}%</b></span>
                        <span>Target {r.target_cpu}% · bounds {r.min_replicas}–{r.max_replicas}</span>
                      </div>
                    </div>
                    <div className="flex shrink-0 flex-col items-end gap-1.5">
                      <div className="flex items-center gap-1">
                        <span className="text-[10px] text-slate-500">confidence</span>
                        <span className="tabular text-xs font-bold text-emerald-300">{Math.round(r.confidence * 100)}%</span>
                      </div>
                      {canApply && (
                        <Button size="xs" loading={applyMut.isPending} onClick={() => applyMut.mutate({ id: r.deployment_id, replicas: r.recommended_replicas })}>
                          Apply {r.recommended_replicas} replicas
                        </Button>
                      )}
                    </div>
                  </div>
                  {r.expected_usage.timeline.length > 0 && (
                    <div className="mt-3">
                      <TimeAreaChart
                        data={r.expected_usage.timeline.map((p) => ({ ...p, t: p.t }))}
                        series={[{ key: "cpu", color: "#818cf8", name: "Forecast CPU %" }]}
                        height={110}
                      />
                    </div>
                  )}
                </motion.div>
              ))
            )}
          </div>
        </Card>

        <div className="space-y-4">
          <Card title="Scaling Policy" subtitle="HPA + predictive guardrails">
            <div className="thin-scroll max-h-[300px] overflow-y-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-line text-[10px] uppercase tracking-wider text-slate-500">
                    <th className="py-2">Deployment</th>
                    <th className="py-2">Replicas</th>
                    <th className="py-2">Target</th>
                    <th className="py-2">Predictive</th>
                  </tr>
                </thead>
                <tbody>
                  {(policies.data?.items || []).slice(0, 8).map((p) => (
                    <tr key={p.id} className="border-b border-line/40">
                      <td className="py-2 font-medium text-slate-200">{p.deployment}</td>
                      <td className="tabular py-2 text-slate-300">{p.min_replicas}–{p.max_replicas}</td>
                      <td className="tabular py-2 text-slate-400">{p.target_cpu}%</td>
                      <td className="py-2">
                        {canManage ? (
                          <Switch checked={p.scaling_enabled} onChange={(v) => policyMut.mutate({ id: p.id, patch: { scaling_enabled: v } })} />
                        ) : (
                          <StatusBadge status={p.scaling_enabled ? "trained" : "disconnected"} />
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
          <Card title="Model Mix" subtitle="Trigger source distribution">
            <BarSeriesChart
              data={(stats.data?.by_model || []).map((m) => ({ name: m.name, value: m.value }))}
              xKey="name"
              series={[{ key: "value", color: "#818cf8" }]}
              height={160}
            />
          </Card>
        </div>
      </div>

      <Card title="Scaling History" subtitle="Auditable autonomous & manual actions" pad={false}>
        <DataTable
          columns={eventColumns}
          data={events.data?.items}
          meta={events.data?.meta}
          loading={events.isLoading}
          rowKey={(e) => e.id}
          onPage={table.setPage}
          toolbar={
            <Select value={direction} onChange={(e) => { setDirection(e.target.value); table.setPage(1); }} className="w-36">
              <option value="">All directions</option>
              <option value="scale_up">Scale up</option>
              <option value="scale_down">Scale down</option>
            </Select>
          }
        />
      </Card>
    </div>
  );
}
