import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../lib/api";
import type { Deployment, Page } from "../types";
import { useAuth } from "../lib/auth";
import { useToast } from "../lib/toast";
import { Badge, Button, Card, Field, Input, Modal, Progress, Select, StatusBadge } from "../components/ui";
import { DataTable, useTableState } from "../components/DataTable";
import type { Column } from "../components/DataTable";
import { PageHeader } from "../components/Shell";
import { fmtNum } from "../lib/format";

export default function Deployments() {
  const { hasPerm } = useAuth();
  const canManage = hasPerm("deployments.manage");
  const canScale = hasPerm("scaling.apply");
  const { push } = useToast();
  const qc = useQueryClient();
  const table = useTableState();
  const [createOpen, setCreateOpen] = useState(false);
  const [scaleTarget, setScaleTarget] = useState<Deployment | null>(null);
  const [newReplicas, setNewReplicas] = useState(1);
  const [form, setForm] = useState({
    name: "", cluster_id: 1, namespace_id: 1, image: "cloudpilot/app:1.0.0",
    replicas: 2, cpu_requests: 250, mem_requests: 512, min_replicas: 1, max_replicas: 10, target_cpu: 65,
  });

  const { data, isLoading } = useQuery({
    queryKey: ["deployments", table.page, table.sort, table.search],
    queryFn: () =>
      api.get<Page<Deployment>>(
        `/api/deployments?page=${table.page}&page_size=15&sort=${table.sort || "name"}&search=${table.search}`
      ),
    refetchInterval: 10000,
  });

  const clusters = useQuery({ queryKey: ["clusters-min"], queryFn: () => api.get<{ items: { id: number; name: string }[] }>("/api/clusters?page_size=100") });
  const namespaces = useQuery({ queryKey: ["namespaces-min"], queryFn: () => api.get<{ items: { id: number; cluster_id: number; name: string }[] }>("/api/namespaces") });

  const scaleMut = useMutation({
    mutationFn: ({ id, replicas }: { id: number; replicas: number }) =>
      api.post(`/api/deployments/${id}/scale`, { replicas, manual: true, reason: "Manual adjustment from console" }),
    onSuccess: () => {
      push("success", "Deployment scaled", `Replica count updated`);
      setScaleTarget(null);
      qc.invalidateQueries({ queryKey: ["deployments"] });
      qc.invalidateQueries({ queryKey: ["scaling"] });
    },
    onError: (e) => push("error", "Scale failed", (e as Error).message),
  });

  const rolloutMut = useMutation({
    mutationFn: (id: number) => api.post(`/api/deployments/${id}/rollout-restart`),
    onSuccess: () => {
      push("success", "Rollout restarted", "New replicaset rolling out");
      qc.invalidateQueries({ queryKey: ["deployments"] });
    },
  });

  const createMut = useMutation({
    mutationFn: () => api.post("/api/deployments", form),
    onSuccess: () => {
      push("success", "Deployment created", form.name);
      setCreateOpen(false);
      qc.invalidateQueries({ queryKey: ["deployments"] });
    },
    onError: (e) => push("error", "Create failed", (e as Error).message),
  });

  const columns: Column<Deployment>[] = [
    {
      key: "name",
      label: "Deployment",
      sortable: true,
      render: (d) => (
        <div>
          <div className="font-medium text-slate-200">{d.name}</div>
          <div className="max-w-[240px] truncate font-mono text-[10px] text-slate-500">{d.image}</div>
        </div>
      ),
    },
    { key: "namespace", label: "Namespace", render: (d) => <Badge tone="slate">{d.namespace}</Badge> },
    { key: "status", label: "Status", render: (d) => <StatusBadge status={d.status} /> },
    {
      key: "replicas",
      label: "Replicas",
      sortable: true,
      render: (d) => (
        <div className="w-28">
          <div className="tabular mb-0.5 text-[11px] text-slate-400">{d.ready}/{d.replicas} ready</div>
          <Progress value={(d.ready / Math.max(d.replicas, 1)) * 100} />
        </div>
      ),
    },
    {
      key: "cpu_util",
      label: "CPU Util",
      render: (d) => <Progress value={d.cpu_util ?? 0} className="w-20" showLabel />,
    },
    {
      key: "strategy",
      label: "Strategy",
      render: (d) => <Badge tone={d.strategy === "RollingUpdate" ? "blue" : "violet"}>{d.strategy}</Badge>,
    },
    {
      key: "scaling_enabled",
      label: "Predictive",
      render: (d) => (
        <Badge tone={d.scaling_enabled ? "green" : "slate"} dot>
          {d.scaling_enabled ? `HPA ${d.min_replicas}–${d.max_replicas}` : "disabled"}
        </Badge>
      ),
    },
    ...(canManage
      ? [
          {
            key: "actions",
            label: "Actions",
            render: (d: Deployment) => (
              <div className="flex gap-1.5" onClick={(e) => e.stopPropagation()}>
                {canScale && (
                  <Button size="xs" variant="outline" onClick={() => { setScaleTarget(d); setNewReplicas(d.replicas); }}>
                    Scale
                  </Button>
                )}
                <Button size="xs" variant="secondary" onClick={() => rolloutMut.mutate(d.id)}>Rollout</Button>
              </div>
            ),
          } as Column<Deployment>,
        ]
      : []),
  ];

  return (
    <div className="space-y-4">
      <PageHeader
        title="📦 Deployments"
        subtitle="Workload controllers with predictive HPA policies"
        actions={canManage ? <Button onClick={() => setCreateOpen(true)}>＋ Deploy</Button> : undefined}
      />
      <Card pad={false}>
        <DataTable
          columns={columns}
          data={data?.items}
          meta={data?.meta}
          loading={isLoading}
          rowKey={(d) => d.id}
          onSearch={table.setSearch}
          onSort={(k) => table.setSort(k ?? "")}
          sortKey={table.sort.replace(/^-/, "")}
          sortDir={table.sort.startsWith("-") ? "desc" : "asc"}
          onPage={table.setPage}
          searchPlaceholder="Search deployments…"
        />
      </Card>

      <Modal open={!!scaleTarget} onClose={() => setScaleTarget(null)} title={`Scale — ${scaleTarget?.name}`}>
        <div className="space-y-4">
          <div className="flex items-baseline justify-between rounded-lg border border-line bg-base-850 p-3">
            <span className="text-xs text-slate-400">Current</span>
            <span className="tabular text-xl font-bold text-slate-100">{scaleTarget?.replicas}</span>
            <span className="text-xs text-slate-500">→</span>
            <span className="tabular text-xl font-bold text-gradient">{newReplicas}</span>
            <span className="text-xs text-slate-400">target</span>
          </div>
          <Field label={`Replicas (${scaleTarget?.min_replicas}–${scaleTarget?.max_replicas})`}>
            <Input
              type="number"
              min={scaleTarget?.min_replicas}
              max={scaleTarget?.max_replicas}
              value={newReplicas}
              onChange={(e) => setNewReplicas(Number(e.target.value))}
            />
          </Field>
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setScaleTarget(null)}>Cancel</Button>
            <Button
              loading={scaleMut.isPending}
              onClick={() => scaleTarget && scaleMut.mutate({ id: scaleTarget.id, replicas: newReplicas })}
            >
              Apply scale
            </Button>
          </div>
        </div>
      </Modal>

      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="Create deployment" wide>
        <div className="grid gap-4 sm:grid-cols-2">
          <Field label="Name">
            <Input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="payment-service" />
          </Field>
          <Field label="Container image">
            <Input value={form.image} onChange={(e) => setForm({ ...form, image: e.target.value })} />
          </Field>
          <Field label="Cluster">
            <Select value={form.cluster_id} onChange={(e) => setForm({ ...form, cluster_id: Number(e.target.value) })}>
              {(clusters.data?.items || []).map((c) => (
                <option key={c.id} value={c.id}>{c.name}</option>
              ))}
            </Select>
          </Field>
          <Field label="Namespace">
            <Select value={form.namespace_id} onChange={(e) => setForm({ ...form, namespace_id: Number(e.target.value) })}>
              {(namespaces.data?.items || [])
                .filter((n) => n.cluster_id === form.cluster_id)
                .map((n) => (
                  <option key={n.id} value={n.id}>{n.name}</option>
                ))}
            </Select>
          </Field>
          <Field label="Replicas">
            <Input type="number" value={form.replicas} onChange={(e) => setForm({ ...form, replicas: Number(e.target.value) })} />
          </Field>
          <Field label="CPU request (millicores)">
            <Input type="number" value={form.cpu_requests} onChange={(e) => setForm({ ...form, cpu_requests: Number(e.target.value) })} />
          </Field>
          <Field label="Memory request (MB)">
            <Input type="number" value={form.mem_requests} onChange={(e) => setForm({ ...form, mem_requests: Number(e.target.value) })} />
          </Field>
          <Field label="Target CPU %">
            <Input type="number" value={form.target_cpu} onChange={(e) => setForm({ ...form, target_cpu: Number(e.target.value) })} />
          </Field>
        </div>
        <div className="mt-4 flex justify-end gap-2">
          <Button variant="ghost" onClick={() => setCreateOpen(false)}>Cancel</Button>
          <Button loading={createMut.isPending} disabled={!form.name} onClick={() => createMut.mutate()}>Deploy</Button>
        </div>
      </Modal>
    </div>
  );
}
