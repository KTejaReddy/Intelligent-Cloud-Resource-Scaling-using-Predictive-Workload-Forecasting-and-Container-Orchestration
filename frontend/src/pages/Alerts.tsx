import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { api } from "../lib/api";
import type { Alert, Page, User } from "../types";
import { useAuth } from "../lib/auth";
import { useToast } from "../lib/toast";
import { Badge, Button, Card, EmptyState, Modal, Select, StatusBadge, Textarea } from "../components/ui";
import { DonutChart, DonutLegend } from "../components/charts";
import { PageHeader } from "../components/Shell";
import { timeAgo } from "../lib/format";

export default function Alerts() {
  const { hasPerm } = useAuth();
  const canManage = hasPerm("alerts.manage");
  const canResolve = hasPerm("alerts.resolve");
  const canEscalate = hasPerm("alerts.escalate");
  const { push } = useToast();
  const qc = useQueryClient();
  const [severity, setSeverity] = useState("");
  const [status, setStatus] = useState("");
  const [selected, setSelected] = useState<Alert | null>(null);
  const [comment, setComment] = useState("");

  const { data, isLoading } = useQuery({
    queryKey: ["alerts", severity, status],
    queryFn: () => api.get<Page<Alert>>(`/api/alerts?page_size=40&severity=${severity}&status=${status}`),
    refetchInterval: 10000,
  });

  const stats = useQuery({
    queryKey: ["alert-stats"],
    queryFn: () =>
      api.get<{
        by_severity: { name: string; value: number }[];
        by_status: { name: string; value: number }[];
        by_kind: { name: string; value: number }[];
        open: number; critical: number; mt_response_min: number;
      }>("/api/alerts/stats"),
    refetchInterval: 15000,
  });

  const users = useQuery({
    queryKey: ["users-min"],
    queryFn: () => api.get<User[]>("/api/auth/users"),
    enabled: canManage,
  });

  const inv = () => qc.invalidateQueries({ queryKey: ["alerts"] });

  const act = (fn: () => Promise<unknown>, msg: string) => ({
    onSuccess: () => { push("success", msg); inv(); setSelected(null); },
    onError: (e: Error) => push("error", "Action failed", e.message),
  });

  const assignMut = useMutation({
    mutationFn: ({ id, assignee_id }: { id: number; assignee_id: number }) => api.post(`/api/alerts/${id}/assign`, { assignee_id }),
    ...act(() => Promise.resolve(), "Alert assigned"),
  });
  const resolveMut = useMutation({
    mutationFn: (id: number) => api.post(`/api/alerts/${id}/resolve`),
    ...act(() => Promise.resolve(), "Alert resolved"),
  });
  const escalateMut = useMutation({
    mutationFn: (id: number) => api.post(`/api/alerts/${id}/escalate`, { note: "Escalated from console" }),
    ...act(() => Promise.resolve(), "Alert escalated to critical"),
  });
  const commentMut = useMutation({
    mutationFn: ({ id, body }: { id: number; body: string }) => api.post(`/api/alerts/${id}/comment`, { body }),
    onSuccess: () => { push("success", "Comment added"); inv(); setComment(""); },
  });

  const openCount = stats.data?.open ?? 0;

  return (
    <div className="space-y-4">
      <PageHeader
        title="🚨 Alert Center"
        subtitle="SOC-style incident triage — assign, escalate, resolve, audit"
        actions={
          <Badge tone={stats.data?.critical ? "red" : "green"} className="px-3 py-1.5">
            {stats.data?.critical || 0} critical · {openCount} open
          </Badge>
        }
      />

      <div className="grid gap-4 lg:grid-cols-4">
        <Card title="By Severity" subtitle="All time">
          <DonutChart data={stats.data?.by_severity || []} height={140} />
          <DonutLegend data={stats.data?.by_severity || []} />
        </Card>
        <Card title="By Status" subtitle="Lifecycle">
          <DonutChart data={stats.data?.by_status || []} height={140} />
          <DonutLegend data={stats.data?.by_status || []} />
        </Card>
        <Card title="By Type" subtitle="Detection source">
          <DonutChart data={stats.data?.by_kind || []} height={140} />
          <DonutLegend data={stats.data?.by_kind || []} />
        </Card>
        <Card title="Response SLA" subtitle="Mean time to acknowledge">
          <div className="flex h-[140px] flex-col items-center justify-center">
            <div className="tabular text-4xl font-bold text-gradient">{stats.data?.mt_response_min ?? "—"}</div>
            <div className="mt-1 text-[11px] text-slate-500">minutes median</div>
            <div className="mt-2 rounded-md border border-emerald-500/30 bg-emerald-500/10 px-2 py-1 text-[10px] text-emerald-300">
              SLA target: 15 min ✓
            </div>
          </div>
        </Card>
      </div>

      <Card pad={false}>
        <div className="border-b border-line p-3">
          <div className="flex flex-wrap gap-2">
            <FilterChip label="All" active={!severity && !status} onClick={() => { setSeverity(""); setStatus(""); }} />
            {["critical", "high", "medium", "low"].map((s) => (
              <FilterChip key={s} label={s} active={severity === s} onClick={() => setSeverity(severity === s ? "" : s)} />
            ))}
            <div className="mx-2 h-5 w-px bg-line" />
            {["open", "acknowledged", "escalated", "resolved"].map((s) => (
              <FilterChip key={s} label={s} active={status === s} onClick={() => setStatus(status === s ? "" : s)} />
            ))}
          </div>
        </div>

        <div className="thin-scroll max-h-[560px] overflow-y-auto">
          {isLoading ? (
            <EmptyState title="Loading alerts…" />
          ) : (data?.items || []).length === 0 ? (
            <EmptyState icon="🛡️" title="No alerts match" message="Adjust filters or enjoy the quiet." />
          ) : (
            data?.items.map((a, i) => (
              <motion.button
                key={a.id}
                initial={{ opacity: 0 }}
                animate={{ opacity: 1 }}
                transition={{ delay: Math.min(i * 0.02, 0.4) }}
                onClick={() => setSelected(a)}
                className="flex w-full items-start gap-3 border-b border-line/50 px-4 py-3 text-left transition hover:bg-indigo-500/[0.05]"
              >
                <SeverityDot severity={a.severity} />
                <div className="min-w-0 flex-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-xs font-semibold text-slate-100">{a.title}</span>
                    <Badge tone="slate">{a.kind}</Badge>
                    {a.assignee_name && <Badge tone="cyan">👤 {a.assignee_name}</Badge>}
                  </div>
                  <div className="mt-0.5 flex items-center gap-2 text-[10px] text-slate-500">
                    <span>{a.source}</span>
                    <span>·</span>
                    <span>{a.cluster_name || "platform"}</span>
                    <span>·</span>
                    <span>{timeAgo(a.created_at)}</span>
                  </div>
                </div>
                <StatusBadge status={a.status} />
              </motion.button>
            ))
          )}
        </div>
      </Card>

      <Modal open={!!selected} onClose={() => setSelected(null)} title={selected?.title} wide>
        {selected && (
          <div className="space-y-4">
            <div className="flex flex-wrap items-center gap-2">
              <StatusBadge status={selected.severity} />
              <StatusBadge status={selected.status} />
              <Badge tone="slate">{selected.kind}</Badge>
              <Badge tone="slate">src: {selected.source}</Badge>
              {selected.resource_name && <Badge tone="blue">{selected.resource_name}</Badge>}
            </div>
            <p className="text-xs leading-relaxed text-slate-300">{selected.description || "No description"}</p>

            <div className="flex flex-wrap items-center gap-2">
              {canAssign(selected, canManage) && users.data && (
                <Select
                  className="w-44"
                  value=""
                  onChange={(e) => assignMut.mutate({ id: selected.id, assignee_id: Number(e.target.value) })}
                >
                  <option value="">Assign to…</option>
                  {users.data.map((u) => (
                    <option key={u.id} value={u.id}>{u.full_name} ({u.username})</option>
                  ))}
                </Select>
              )}
              {canResolve && selected.status !== "resolved" && (
                <Button size="sm" variant="success" loading={resolveMut.isPending} onClick={() => resolveMut.mutate(selected.id)}>
                  ✓ Resolve
                </Button>
              )}
              {canEscalate && selected.status !== "escalated" && (
                <Button size="sm" variant="danger" loading={escalateMut.isPending} onClick={() => escalateMut.mutate(selected.id)}>
                  ⚠ Escalate
                </Button>
              )}
            </div>

            {selected.events && selected.events.length > 0 && (
              <div>
                <div className="panel-title mb-2">Lifecycle</div>
                <div className="space-y-1">
                  {selected.events.map((e, i) => (
                    <div key={i} className="flex items-center gap-2 font-mono text-[10px] text-slate-500">
                      <span className="text-emerald-400">●</span>
                      <span>{e.status}</span>
                      {e.note && <span className="text-amber-400">— {e.note}</span>}
                      <span className="ml-auto">{e.at ? timeAgo(e.at) : ""}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}

            <div>
              <div className="panel-title mb-2">Comments</div>
              <div className="mb-2 space-y-1.5">
                {(selected.comments || []).map((c, i) => (
                  <div key={i} className="rounded-lg border border-line bg-base-850 p-2.5 text-xs">
                    <span className="font-semibold text-indigo-300">{c.user}</span>
                    <span className="mx-1.5 text-slate-600">·</span>
                    <span className="text-[10px] text-slate-500">{timeAgo(c.at)}</span>
                    <p className="mt-1 text-slate-300">{c.body}</p>
                  </div>
                ))}
                {(!selected.comments || selected.comments.length === 0) && (
                  <div className="text-[11px] text-slate-600">No comments yet</div>
                )}
              </div>
              {canManage && (
                <div className="flex gap-2">
                  <Textarea
                    value={comment}
                    onChange={(e) => setComment(e.target.value)}
                    placeholder="Add investigation note…"
                    className="min-h-[56px]"
                  />
                  <Button
                    size="sm"
                    className="self-end"
                    disabled={!comment.trim()}
                    loading={commentMut.isPending}
                    onClick={() => commentMut.mutate({ id: selected.id, body: comment.trim() })}
                  >
                    Post
                  </Button>
                </div>
              )}
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}

function canAssign(a: Alert, canManage: boolean): boolean {
  return canManage && a.status !== "resolved";
}

function FilterChip({ label, active, onClick }: { label: string; active: boolean; onClick: () => void }) {
  return (
    <button
      onClick={onClick}
      className={`rounded-md px-2.5 py-1 text-[11px] font-medium capitalize transition ${
        active ? "bg-indigo-500/25 text-indigo-200 shadow-[inset_0_0_0_1px_rgba(99,102,241,0.5)]" : "bg-base-750 text-slate-400 hover:text-slate-200"
      }`}
    >
      {label}
    </button>
  );
}

function SeverityDot({ severity }: { severity: string }) {
  const map: Record<string, string> = {
    critical: "bg-rose-500 shadow-[0_0_8px_rgba(244,63,94,0.8)]",
    high: "bg-orange-500",
    medium: "bg-amber-400",
    low: "bg-sky-400",
  };
  return <span className={`mt-1 h-2.5 w-2.5 shrink-0 rounded-full ${map[severity] || "bg-slate-500"}`} />;
}
