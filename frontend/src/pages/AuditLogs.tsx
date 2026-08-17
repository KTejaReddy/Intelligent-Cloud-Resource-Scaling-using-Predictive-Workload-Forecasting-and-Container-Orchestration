import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import type { AuditEntry, Page } from "../types";
import { Badge, Card, Select } from "../components/ui";
import { DataTable, useTableState } from "../components/DataTable";
import type { Column } from "../components/DataTable";
import { PageHeader } from "../components/Shell";
import { fmtDateTime } from "../lib/format";

export default function AuditLogs() {
  const table = useTableState();
  const [username, setUsername] = useState("");
  const [resource, setResource] = useState("");

  const { data, isLoading } = useQuery({
    queryKey: ["audit", table.page, table.search, username, resource],
    queryFn: () =>
      api.get<Page<AuditEntry>>(
        `/api/audit?page=${table.page}&page_size=25&search=${table.search}&username=${username}&resource=${resource}`
      ),
  });

  const stats = useQuery({
    queryKey: ["audit-stats"],
    queryFn: () => api.get<{ total: number; last_24h: number; by_action: { name: string; value: number }[]; by_user: { name: string; value: number }[] }>("/api/audit/stats"),
  });

  const columns: Column<AuditEntry>[] = [
    {
      key: "created_at",
      label: "Timestamp",
      render: (e) => <span className="tabular text-xs text-slate-400">{fmtDateTime(e.created_at)}</span>,
    },
    { key: "username", label: "User", render: (e) => <Badge tone="slate">{e.username || "system"}</Badge> },
    { key: "action", label: "Action", render: (e) => <Badge tone="blue">{e.action}</Badge> },
    { key: "resource", label: "Resource", render: (e) => <span className="text-xs text-slate-300">{e.resource}</span> },
    {
      key: "resource_id",
      label: "Resource ID",
      render: (e) => <span className="tabular font-mono text-[11px] text-slate-500">{e.resource_id || "—"}</span> },
    { key: "ip", label: "IP", render: (e) => <span className="font-mono text-[11px] text-slate-500">{e.ip || "—"}</span> },
    { key: "severity", label: "Severity", render: (e) => <Badge tone={e.severity === "warn" ? "amber" : "slate"}>{e.severity}</Badge> },
  ];

  return (
    <div className="space-y-4">
      <PageHeader
        title="🛡️ Audit Logs"
        subtitle="Immutable trail of every privileged action — compliance ready"
        actions={
          <Badge tone="violet" className="px-3 py-1.5">
            {stats.data?.total.toLocaleString() || "—"} events · {stats.data?.last_24h || 0} last 24h
          </Badge>
        }
      />

      <Card pad={false}>
        <DataTable
          columns={columns}
          data={data?.items}
          meta={data?.meta}
          loading={isLoading}
          rowKey={(e) => e.id}
          onSearch={table.setSearch}
          onPage={table.setPage}
          searchPlaceholder="Search actions…"
          toolbar={
            <>
              <Select value={username} onChange={(e) => { setUsername(e.target.value); table.setPage(1); }} className="w-36">
                <option value="">All users</option>
                {(stats.data?.by_user || []).map((u) => (
                  <option key={u.name} value={u.name}>{u.name}</option>
                ))}
              </Select>
              <Select value={resource} onChange={(e) => { setResource(e.target.value); table.setPage(1); }} className="w-40">
                <option value="">All resources</option>
                {["auth", "iam", "infrastructure", "workload", "autoscaling", "forecasting", "machine_learning", "alerts", "simulation", "integrations", "settings", "cost"].map((r) => (
                  <option key={r} value={r}>{r}</option>
                ))}
              </Select>
            </>
          }
        />
      </Card>
    </div>
  );
}
