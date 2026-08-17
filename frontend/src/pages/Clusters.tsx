import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../lib/api";
import type { Cluster, Page } from "../types";
import { useAuth } from "../lib/auth";
import { useToast } from "../lib/toast";
import { Button, Card, Field, Input, Modal, Progress, Select, StatusBadge } from "../components/ui";
import { DataTable, useTableState } from "../components/DataTable";
import type { Column } from "../components/DataTable";
import { PageHeader } from "../components/Shell";
import { fmtMoney, fmtNum, fmtPct } from "../lib/format";

const PROVIDERS = ["aws", "azure", "gcp", "digitalocean", "oracle", "openstack", "onprem"];
const PROVIDER_LOGO: Record<string, string> = {
  aws: "☁️", azure: "🔷", gcp: "🟢", digitalocean: "🌊", oracle: "🟥", openstack: "⛅", onprem: "🏢",
};

export default function Clusters() {
  const { hasPerm } = useAuth();
  const canManage = hasPerm("clusters.manage");
  const navigate = useNavigate();
  const { push } = useToast();
  const qc = useQueryClient();
  const table = useTableState();
  const [provider, setProvider] = useState("");
  const [status, setStatus] = useState("");
  const [createOpen, setCreateOpen] = useState(false);
  const [form, setForm] = useState({ name: "", provider: "aws", region: "us-east-1", version: "1.30.2" });

  const { data, isLoading } = useQuery({
    queryKey: ["clusters", table.page, table.sort, table.search, provider, status],
    queryFn: () =>
      api.get<Page<Cluster>>(
        `/api/clusters?page=${table.page}&page_size=12&sort=${table.sort || "name"}&search=${table.search}&provider=${provider}&status=${status}`
      ),
  });

  const createMut = useMutation({
    mutationFn: () => api.post("/api/clusters", form),
    onSuccess: () => {
      push("success", "Cluster created", `${form.name} registered in the fleet`);
      setCreateOpen(false);
      qc.invalidateQueries({ queryKey: ["clusters"] });
      qc.invalidateQueries({ queryKey: ["dashboard"] });
    },
    onError: (e) => push("error", "Create failed", (e as Error).message),
  });

  const columns: Column<Cluster>[] = [
    {
      key: "name",
      label: "Cluster",
      sortable: true,
      render: (c) => (
        <div className="flex items-center gap-2.5">
          <span className="flex h-8 w-8 items-center justify-center rounded-lg border border-line bg-base-750 text-sm">
            {PROVIDER_LOGO[c.provider] || "☁️"}
          </span>
          <div>
            <div className="font-medium text-slate-200">{c.name}</div>
            <div className="text-[10px] text-slate-500">
              {c.provider} · {c.region} · v{c.version}
            </div>
          </div>
        </div>
      ),
    },
    { key: "status", label: "Status", render: (c) => <StatusBadge status={c.status} /> },
    { key: "node_count", label: "Nodes", sortable: true, render: (c) => <span className="tabular">{fmtNum(c.node_count)}</span> },
    {
      key: "cpu_usage",
      label: "CPU",
      sortable: true,
      render: (c) => <Progress value={c.cpu_usage} className="w-24" showLabel />,
    },
    {
      key: "mem_usage",
      label: "Memory",
      sortable: true,
      render: (c) => <Progress value={c.mem_usage} className="w-24" showLabel />,
    },
    {
      key: "cost_monthly",
      label: "Monthly Cost",
      sortable: true,
      render: (c) => <span className="tabular font-medium text-slate-200">{fmtMoney(c.cost_monthly, 0)}</span>,
    },
  ];

  return (
    <div className="space-y-4">
      <PageHeader
        title="☁️ Clusters"
        subtitle="Multi-cloud Kubernetes fleets — EKS, AKS, GKE, DOKS, OKE, OpenStack & on-prem"
        actions={
          canManage ? (
            <Button onClick={() => setCreateOpen(true)}>＋ Register Cluster</Button>
          ) : undefined
        }
      />

      <Card pad={false}>
        <DataTable
          columns={columns}
          data={data?.items}
          meta={data?.meta}
          loading={isLoading}
          rowKey={(c) => c.id}
          onSearch={table.setSearch}
          onSort={(k) => table.setSort(k ?? "")}
          sortKey={table.sort.replace(/^-/, "")}
          sortDir={table.sort.startsWith("-") ? "desc" : "asc"}
          onPage={table.setPage}
          searchPlaceholder="Search clusters…"
          rowClick={(c) => navigate(`/clusters/${c.id}`)}
          toolbar={
            <>
              <Select value={provider} onChange={(e) => { setProvider(e.target.value); table.setPage(1); }} className="w-36">
                <option value="">All providers</option>
                {PROVIDERS.map((p) => (
                  <option key={p} value={p}>{p}</option>
                ))}
              </Select>
              <Select value={status} onChange={(e) => { setStatus(e.target.value); table.setPage(1); }} className="w-32">
                <option value="">All status</option>
                <option value="Healthy">Healthy</option>
                <option value="Degraded">Degraded</option>
                <option value="Unavailable">Unavailable</option>
              </Select>
            </>
          }
        />
      </Card>

      <Modal open={createOpen} onClose={() => setCreateOpen(false)} title="Register a new cluster">
        <div className="space-y-4">
          <Field label="Cluster name">
            <Input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="prod-aws-eu-west-1" />
          </Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Provider">
              <Select value={form.provider} onChange={(e) => setForm({ ...form, provider: e.target.value })}>
                {PROVIDERS.map((p) => (
                  <option key={p} value={p}>{p}</option>
                ))}
              </Select>
            </Field>
            <Field label="Region">
              <Input value={form.region} onChange={(e) => setForm({ ...form, region: e.target.value })} />
            </Field>
          </div>
          <Field label="Kubernetes version">
            <Select value={form.version} onChange={(e) => setForm({ ...form, version: e.target.value })}>
              {["1.30.2", "1.29.6", "1.28.10", "1.31.1"].map((v) => (
                <option key={v} value={v}>{v}</option>
              ))}
            </Select>
          </Field>
          <div className="flex justify-end gap-2 pt-2">
            <Button variant="ghost" onClick={() => setCreateOpen(false)}>Cancel</Button>
            <Button loading={createMut.isPending} disabled={!form.name} onClick={() => createMut.mutate()}>
              Register cluster
            </Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
