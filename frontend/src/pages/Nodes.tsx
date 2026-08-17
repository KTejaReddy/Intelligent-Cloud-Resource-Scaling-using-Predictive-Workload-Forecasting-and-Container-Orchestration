import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../lib/api";
import type { Node, Page } from "../types";
import { useAuth } from "../lib/auth";
import { useToast } from "../lib/toast";
import { Button, Card, Progress, Select, StatusBadge } from "../components/ui";
import { DataTable, useTableState } from "../components/DataTable";
import type { Column } from "../components/DataTable";
import { PageHeader } from "../components/Shell";
import { fmtMoney, fmtNum, fmtPct } from "../lib/format";

export default function Nodes() {
  const { hasPerm } = useAuth();
  const canManage = hasPerm("nodes.manage");
  const navigate = useNavigate();
  const { push } = useToast();
  const qc = useQueryClient();
  const table = useTableState();
  const [status, setStatus] = useState("");
  const [provider, setProvider] = useState("");

  const { data, isLoading } = useQuery({
    queryKey: ["nodes", table.page, table.sort, table.search, status, provider],
    queryFn: () =>
      api.get<Page<Node>>(
        `/api/nodes?page=${table.page}&page_size=15&sort=${table.sort || "name"}&search=${table.search}&status=${status}&provider=${provider}`
      ),
    refetchInterval: 10000,
  });

  const cordonMut = useMutation({
    mutationFn: ({ id, cordon }: { id: number; cordon: boolean }) =>
      api.post(`/api/nodes/${id}/cordon?cordon=${cordon}`),
    onSuccess: (_, vars) => {
      push("success", vars.cordon ? "Node cordoned" : "Node uncordoned", "Scheduling state updated");
      qc.invalidateQueries({ queryKey: ["nodes"] });
    },
    onError: (e) => push("error", "Action failed", (e as Error).message),
  });

  const drainMut = useMutation({
    mutationFn: (id: number) => api.post<{ pods_rescheduled: number }>(`/api/nodes/${id}/drain`),
    onSuccess: (r, id) => {
      push("success", "Node drained", `${r.pods_rescheduled} pods rescheduled`);
      qc.invalidateQueries({ queryKey: ["nodes"] });
    },
  });

  const columns: Column<Node>[] = [
    {
      key: "name",
      label: "Node",
      sortable: true,
      render: (n) => (
        <div>
          <div className="font-medium text-slate-200">{n.name}</div>
          <div className="text-[10px] text-slate-500">{n.instance_type} · {n.region} · {n.os_image?.split(" ")[0]}</div>
        </div>
      ),
    },
    { key: "cluster_id", label: "Cluster", render: (n) => <span className="text-slate-400">#{n.cluster_id}</span> },
    { key: "status", label: "Status", render: (n) => <StatusBadge status={n.live_status || n.status} /> },
    {
      key: "cpu_usage",
      label: "CPU",
      sortable: true,
      render: (n) => <Progress value={n.cpu_usage} className="w-20" showLabel />,
    },
    {
      key: "mem_usage",
      label: "Memory",
      sortable: true,
      render: (n) => <Progress value={n.mem_usage} className="w-20" showLabel />,
    },
    {
      key: "pod_count",
      label: "Pods",
      render: (n) => <span className="tabular text-slate-300">{fmtNum(n.pod_count)}</span>,
    },
    {
      key: "cost_monthly",
      label: "Cost",
      sortable: true,
      render: (n) => <span className="tabular text-slate-300">{fmtMoney(n.cost_monthly, 0)}</span>,
    },
    ...(canManage
      ? [
          {
            key: "actions",
            label: "Actions",
            render: (n: Node) => (
              <div className="flex gap-1.5" onClick={(e) => e.stopPropagation()}>
                <Button size="xs" variant="outline" onClick={() => cordonMut.mutate({ id: n.id, cordon: !n.cordoned })}>
                  {n.cordoned ? "Uncordon" : "Cordon"}
                </Button>
                <Button size="xs" variant="danger" onClick={() => drainMut.mutate(n.id)}>Drain</Button>
              </div>
            ),
          } as Column<Node>,
        ]
      : []),
  ];

  return (
    <div className="space-y-4">
      <PageHeader
        title="🖥️ Nodes"
        subtitle={`${fmtNum(data?.meta.total)} worker nodes across the fleet`}
      />
      <Card pad={false}>
        <DataTable
          columns={columns}
          data={data?.items}
          meta={data?.meta}
          loading={isLoading}
          rowKey={(n) => n.id}
          onSearch={table.setSearch}
          onSort={(k) => table.setSort(k ?? "")}
          sortKey={table.sort.replace(/^-/, "")}
          sortDir={table.sort.startsWith("-") ? "desc" : "asc"}
          onPage={table.setPage}
          searchPlaceholder="Search nodes…"
          rowClick={(n) => navigate(`/nodes/${n.id}`)}
          toolbar={
            <>
              <Select value={status} onChange={(e) => { setStatus(e.target.value); table.setPage(1); }} className="w-36">
                <option value="">All status</option>
                <option value="Ready">Ready</option>
                <option value="NotReady">NotReady</option>
                <option value="SchedulingDisabled">SchedulingDisabled</option>
              </Select>
              <Select value={provider} onChange={(e) => { setProvider(e.target.value); table.setPage(1); }} className="w-36">
                <option value="">All providers</option>
                {["aws", "azure", "gcp", "digitalocean", "oracle", "openstack", "onprem"].map((p) => (
                  <option key={p} value={p}>{p}</option>
                ))}
              </Select>
            </>
          }
        />
      </Card>
    </div>
  );
}
