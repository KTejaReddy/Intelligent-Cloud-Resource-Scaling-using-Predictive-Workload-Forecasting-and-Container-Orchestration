import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import type { Container, Page } from "../types";
import { Badge, Card, Progress, StatusBadge } from "../components/ui";
import { DataTable, useTableState } from "../components/DataTable";
import type { Column } from "../components/DataTable";
import { DonutChart, DonutLegend } from "../components/charts";
import { PageHeader } from "../components/Shell";
import { fmtNum } from "../lib/format";

export default function Containers() {
  const table = useTableState();
  const [status, setStatus] = useState("");
  const [health, setHealth] = useState("");

  const { data, isLoading } = useQuery({
    queryKey: ["containers", table.page, table.search, status, health],
    queryFn: () =>
      api.get<Page<Container>>(
        `/api/containers?page=${table.page}&page_size=15&search=${table.search}&status=${status}&health=${health}`
      ),
    refetchInterval: 8000,
  });

  const stats = useQuery({
    queryKey: ["container-stats"],
    queryFn: () => api.get<{ status: { name: string; value: number }[]; health: { name: string; value: number }[] }>("/api/containers/stats"),
    refetchInterval: 20000,
  });

  const columns: Column<Container>[] = [
    {
      key: "image",
      label: "Image",
      render: (c) => (
        <div className="flex items-center gap-2">
          <span className="text-sm">🐳</span>
          <div>
            <div className="font-medium text-slate-200">{c.name}</div>
            <div className="max-w-[260px] truncate font-mono text-[10px] text-slate-500">{c.image}</div>
          </div>
        </div>
      ),
    },
    { key: "pod_name", label: "Pod", render: (c) => <span className="max-w-[160px] truncate text-xs text-slate-400">{c.pod_name}</span> },
    { key: "status", label: "Status", render: (c) => <StatusBadge status={c.status} /> },
    { key: "health", label: "Health", render: (c) => <StatusBadge status={c.health} /> },
    {
      key: "cpu_usage",
      label: "CPU",
      render: (c) => (
        <div className="w-24">
          <div className="tabular mb-0.5 text-[11px] text-slate-400">{fmtNum(c.cpu_usage, 0)}m</div>
          <Progress value={(c.cpu_usage / Math.max(c.cpu_limits ?? 1, 1)) * 100} />
        </div>
      ),
    },
    {
      key: "mem_usage",
      label: "Memory",
      render: (c) => (
        <div className="w-24">
          <div className="tabular mb-0.5 text-[11px] text-slate-400">{fmtNum(c.mem_usage, 0)} MB</div>
          <Progress value={(c.mem_usage / Math.max(c.mem_limits ?? 1, 1)) * 100} />
        </div>
      ),
    },
    { key: "restarts", label: "Restarts", render: (c) => <span className={`tabular ${c.restarts > 3 ? "text-rose-400" : "text-slate-300"}`}>{c.restarts}</span> },
  ];

  return (
    <div className="space-y-4">
      <PageHeader title="🐳 Containers" subtitle={`${fmtNum(data?.meta.total)} container instances`} />
      <div className="grid gap-4 lg:grid-cols-3">
        <Card title="Container Status" subtitle="Runtime states">
          <DonutChart data={stats.data?.status || []} height={150} centerValue={fmtNum(stats.data?.status.reduce((a, b) => a + b.value, 0))} centerLabel="total" />
        </Card>
        <Card title="Health Checks" subtitle="Liveness / readiness">
          <DonutChart data={stats.data?.health || []} height={150} centerValue={fmtNum(stats.data?.health.reduce((a, b) => a + b.value, 0))} centerLabel="checked" />
        </Card>
        <Card title="Distribution" subtitle="By state">
          <DonutLegend data={stats.data?.status || []} />
          <div className="mt-3 flex flex-wrap gap-1.5">
            {(stats.data?.health || []).map((h) => (
              <Badge key={h.name} tone={h.name === "Healthy" ? "green" : h.name === "Unhealthy" ? "red" : "slate"}>
                {h.name}: {h.value}
              </Badge>
            ))}
          </div>
        </Card>
      </div>
      <Card pad={false}>
        <DataTable
          columns={columns}
          data={data?.items}
          meta={data?.meta}
          loading={isLoading}
          rowKey={(c) => c.id}
          onSearch={table.setSearch}
          onPage={table.setPage}
          searchPlaceholder="Search images…"
          toolbar={
            <>
              <select value={status} onChange={(e) => { setStatus(e.target.value); table.setPage(1); }} className="input-base w-36">
                <option value="">All status</option>
                <option value="Running">Running</option>
                <option value="Waiting">Waiting</option>
                <option value="Terminated">Terminated</option>
              </select>
              <select value={health} onChange={(e) => { setHealth(e.target.value); table.setPage(1); }} className="input-base w-36">
                <option value="">All health</option>
                <option value="Healthy">Healthy</option>
                <option value="Unhealthy">Unhealthy</option>
              </select>
            </>
          }
        />
      </Card>
    </div>
  );
}
