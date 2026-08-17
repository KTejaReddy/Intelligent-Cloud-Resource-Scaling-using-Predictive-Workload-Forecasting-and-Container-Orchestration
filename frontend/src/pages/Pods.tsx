import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../lib/api";
import type { Page, Pod } from "../types";
import { useAuth } from "../lib/auth";
import { useToast } from "../lib/toast";
import { Badge, Button, Card, Modal, Progress, Select, StatusBadge } from "../components/ui";
import { DataTable, useTableState } from "../components/DataTable";
import type { Column } from "../components/DataTable";
import { PageHeader } from "../components/Shell";
import { fmtNum, timeAgo } from "../lib/format";

const QoS_TONE: Record<string, string> = { Guaranteed: "green", Burstable: "amber", BestEffort: "slate" };

export default function Pods() {
  const { hasPerm } = useAuth();
  const canManage = hasPerm("pods.manage");
  const { push } = useToast();
  const qc = useQueryClient();
  const table = useTableState();
  const [status, setStatus] = useState("");
  const [logPod, setLogPod] = useState<Pod | null>(null);

  const { data, isLoading } = useQuery({
    queryKey: ["pods", table.page, table.sort, table.search, status],
    queryFn: () =>
      api.get<Page<Pod>>(
        `/api/pods?page=${table.page}&page_size=15&sort=${table.sort || "-created_at"}&search=${table.search}&status=${status}`
      ),
    refetchInterval: 8000,
  });

  const restartMut = useMutation({
    mutationFn: (id: number) => api.post(`/api/pods/${id}/restart`),
    onSuccess: (_, id) => {
      push("success", "Pod restarted", `Pod #${id} cycling`);
      qc.invalidateQueries({ queryKey: ["pods"] });
    },
  });

  const deleteMut = useMutation({
    mutationFn: (id: number) => api.del(`/api/pods/${id}`),
    onSuccess: () => {
      push("success", "Pod deleted", "Terminated and removed");
      qc.invalidateQueries({ queryKey: ["pods"] });
    },
  });

  const logs = useQuery({
    queryKey: ["pod-logs", logPod?.id],
    queryFn: () => api.post<{ t: number; level: string; message: string }[]>(`/api/pods/${logPod!.id}/logs?lines=120`, {}),
    enabled: !!logPod,
  });

  const columns: Column<Pod>[] = [
    {
      key: "name",
      label: "Pod",
      render: (p) => (
        <div>
          <div className="font-medium text-slate-200">{p.name}</div>
          <div className="max-w-[260px] truncate font-mono text-[10px] text-slate-500">{p.image}</div>
        </div>
      ),
    },
    { key: "namespace", label: "Namespace", render: (p) => <Badge tone="slate">{p.namespace || "—"}</Badge> },
    { key: "node", label: "Node", render: (p) => <span className="text-xs text-slate-400">{p.node || "—"}</span> },
    { key: "status", label: "Status", render: (p) => <StatusBadge status={p.live_status || p.status} /> },
    {
      key: "cpu_usage",
      label: "CPU",
      sortable: true,
      render: (p) => (
        <div className="w-24">
          <div className="tabular mb-0.5 text-[11px] text-slate-400">{fmtNum(p.cpu_usage, 0)}m / {fmtNum(p.cpu_requests, 0)}m</div>
          <Progress value={(p.cpu_usage / Math.max(p.cpu_requests, 1)) * 100} />
        </div>
      ),
    },
    { key: "restarts", label: "Restarts", sortable: true, render: (p) => <span className={`tabular ${p.restarts > 3 ? "text-rose-400" : "text-slate-300"}`}>{p.restarts}</span> },
    { key: "qos", label: "QoS", render: (p) => <Badge tone={QoS_TONE[p.qos]}>{p.qos}</Badge> },
    { key: "created_at", label: "Age", render: (p) => <span className="text-xs text-slate-400">{timeAgo(p.created_at)}</span> },
    ...(canManage
      ? [
          {
            key: "actions",
            label: "Actions",
            render: (p: Pod) => (
              <div className="flex gap-1.5" onClick={(e) => e.stopPropagation()}>
                <Button size="xs" variant="outline" onClick={() => setLogPod(p)}>Logs</Button>
                <Button size="xs" variant="secondary" onClick={() => restartMut.mutate(p.id)}>Restart</Button>
                <Button size="xs" variant="danger" onClick={() => deleteMut.mutate(p.id)}>✕</Button>
              </div>
            ),
          } as Column<Pod>,
        ]
      : []),
  ];

  return (
    <div className="space-y-4">
      <PageHeader title="🧩 Pods" subtitle={`${fmtNum(data?.meta.total)} pods across the fleet`} />
      <Card pad={false}>
        <DataTable
          columns={columns}
          data={data?.items}
          meta={data?.meta}
          loading={isLoading}
          rowKey={(p) => p.id}
          onSearch={table.setSearch}
          onSort={(k) => table.setSort(k ?? "")}
          sortKey={table.sort.replace(/^-/, "")}
          sortDir={table.sort.startsWith("-") ? "desc" : "asc"}
          onPage={table.setPage}
          searchPlaceholder="Search pods…"
          toolbar={
            <Select value={status} onChange={(e) => { setStatus(e.target.value); table.setPage(1); }} className="w-40">
              <option value="">All statuses</option>
              {["Running", "Pending", "CrashLoopBackOff", "Error", "Succeeded", "Failed"].map((s) => (
                <option key={s} value={s}>{s}</option>
              ))}
            </Select>
          }
        />
      </Card>

      <Modal open={!!logPod} onClose={() => setLogPod(null)} title={`Logs — ${logPod?.name}`} wide>
        <div className="rounded-lg border border-line bg-black/50 p-3">
          <div className="mb-2 flex gap-2 text-[10px]">
            {["INFO", "WARN", "ERROR"].map((l) => (
              <span key={l} className={`rounded px-1.5 py-0.5 font-mono ${l === "ERROR" ? "bg-rose-500/20 text-rose-300" : l === "WARN" ? "bg-amber-500/20 text-amber-300" : "bg-sky-500/20 text-sky-300"}`}>{l}</span>
            ))}
          </div>
          <div className="thin-scroll max-h-[420px] overflow-y-auto font-mono text-[11px] leading-5">
            {logs.isLoading ? (
              <div className="text-slate-500">Streaming logs…</div>
            ) : (
              (logs.data || []).map((l, i) => (
                <div key={i} className="flex gap-2">
                  <span className="tabular text-slate-600">[{String(l.t).padStart(5, "0")}s]</span>
                  <span className={
                    l.level === "ERROR" ? "text-rose-300" : l.level === "WARN" ? "text-amber-300" : "text-slate-400"
                  }>
                    {l.level}
                  </span>
                  <span className="text-slate-300">{l.message}</span>
                </div>
              ))
            )}
          </div>
        </div>
      </Modal>
    </div>
  );
}
