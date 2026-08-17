import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { api } from "../lib/api";
import type { Integration } from "../types";
import { useAuth } from "../lib/auth";
import { useToast } from "../lib/toast";
import { Badge, Button, Card, EmptyState, Field, Input, Loading, Modal, Select, StatusBadge } from "../components/ui";
import { PageHeader } from "../components/Shell";
import { fmtMs, timeAgo } from "../lib/format";

export default function Integrations() {
  const { hasPerm } = useAuth();
  const canManage = hasPerm("integrations.manage");
  const { push } = useToast();
  const qc = useQueryClient();
  const [category, setCategory] = useState("");
  const [testingId, setTestingId] = useState<number | null>(null);
  const [addOpen, setAddOpen] = useState(false);
  const [form, setForm] = useState({ name: "", category: "cloud", type: "aws", endpoint: "", api_key: "" });

  const { data, isLoading } = useQuery({
    queryKey: ["integrations", category],
    queryFn: () => api.get<{ items: Integration[] }>(`/api/integrations?category=${category}`),
    refetchInterval: 15000,
  });

  const logs = useQuery({
    queryKey: ["integration-logs"],
    queryFn: () => api.get<{ items: { t: number; integration: string; level: string; message: string }[] }>("/api/integrations/logs"),
    refetchInterval: 20000,
  });

  const testMut = useMutation({
    mutationFn: (id: number) => api.post<{ ok: boolean; latency_ms: number; message: string }>(`/api/integrations/${id}/test`),
    onMutate: (id) => setTestingId(id),
    onSettled: () => setTestingId(null),
    onSuccess: (r, id) => {
      const name = data?.items.find((i) => i.id === id)?.name || `#${id}`;
      if (r.ok) push("success", `${name} connected`, `${r.message} · latency ${fmtMs(r.latency_ms)}`);
      else push("error", `${name} unreachable`, r.message);
      qc.invalidateQueries({ queryKey: ["integrations"] });
    },
    onError: (e) => push("error", "Test failed", (e as Error).message),
  });

  const deleteMut = useMutation({
    mutationFn: (id: number) => api.del(`/api/integrations/${id}`),
    onSuccess: () => { push("info", "Integration removed"); qc.invalidateQueries({ queryKey: ["integrations"] }); },
  });

  const addMut = useMutation({
    mutationFn: () => api.post("/api/integrations", form),
    onSuccess: () => { push("success", "Integration added", form.name); setAddOpen(false); qc.invalidateQueries({ queryKey: ["integrations"] }); },
    onError: (e) => push("error", "Add failed", (e as Error).message),
  });

  const categories = ["", "cloud", "kubernetes", "monitoring", "ci_cd", "iac", "communication", "ai", "webhook"];

  return (
    <div className="space-y-4">
      <PageHeader
        title="🔌 Integration Center"
        subtitle="Connect cloud providers, Kubernetes, monitoring, CI/CD, AI and communication backends"
        actions={canManage ? <Button onClick={() => setAddOpen(true)}>＋ Add integration</Button> : undefined}
      />

      <div className="flex flex-wrap gap-2">
        {categories.map((c) => (
          <button
            key={c}
            onClick={() => setCategory(c)}
            className={`rounded-md px-3 py-1.5 text-[11px] font-medium capitalize transition ${
              category === c ? "bg-indigo-500/25 text-indigo-200 shadow-[inset_0_0_0_1px_rgba(99,102,241,0.5)]" : "bg-base-750 text-slate-400 hover:text-slate-200"
            }`}
          >
            {c || "all"}
          </button>
        ))}
      </div>

      {isLoading ? (
        <Loading />
      ) : (
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {data?.items.map((it, i) => (
            <motion.div
              key={it.id}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ delay: Math.min(i * 0.02, 0.3) }}
              className="panel p-4 transition hover:border-indigo-500/30"
            >
              <div className="flex items-start gap-3">
                <span className="flex h-10 w-10 items-center justify-center rounded-xl border border-line bg-base-750 text-lg">
                  {it.logo || "🔌"}
                </span>
                <div className="min-w-0 flex-1">
                  <div className="flex items-center gap-2">
                    <span className="truncate text-sm font-semibold text-slate-100">{it.name}</span>
                    <StatusBadge status={it.status} />
                  </div>
                  <div className="mt-0.5 text-[10px] text-slate-500">
                    {it.type} · {it.category}
                  </div>
                </div>
              </div>
              <div className="mt-3 space-y-1 text-[11px] text-slate-400">
                <div className="flex justify-between">
                  <span className="text-slate-500">Endpoint</span>
                  <span className="max-w-[180px] truncate font-mono text-[10px]">{it.endpoint || "—"}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-500">Latency</span>
                  <span className="tabular">{it.latency_ms !== null && it.latency_ms !== undefined ? fmtMs(it.latency_ms) : "—"}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-500">Checked</span>
                  <span>{it.last_checked ? timeAgo(it.last_checked) : "never"}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-slate-500">Requests / 24h</span>
                  <span className="tabular">{it.usage?.requests_24h?.toLocaleString() || 0}</span>
                </div>
              </div>
              <div className="mt-3 flex items-center justify-between">
                <div className="flex items-center gap-2">
                  {canManage ? (
                    <>
                      <Button size="xs" variant="outline" loading={testingId === it.id} onClick={() => testMut.mutate(it.id)}>
                        Test
                      </Button>
                      <Button size="xs" variant="danger" onClick={() => deleteMut.mutate(it.id)}>✕</Button>
                    </>
                  ) : (
                    <Badge tone={it.enabled ? "green" : "slate"} dot>{it.enabled ? "enabled" : "disabled"}</Badge>
                  )}
                </div>
                {it.usage?.success_rate !== undefined && (
                  <span className="tabular text-[10px] text-slate-500">{(it.usage.success_rate * 100).toFixed(1)}% success</span>
                )}
              </div>
            </motion.div>
          ))}
        </div>
      )}

      <Card title="Integration Activity" subtitle="Recent connection events" pad={false}>
        {logs.isLoading ? (
          <Loading />
        ) : (logs.data?.items || []).length === 0 ? (
          <EmptyState title="No activity yet" />
        ) : (
          <div className="thin-scroll max-h-72 overflow-y-auto">
            {logs.data?.items.map((l, i) => (
              <div key={i} className="flex items-center gap-3 border-b border-line/50 px-4 py-2 last:border-0">
                <span className="text-[10px] text-slate-500">{timeAgo(new Date(l.t * 1000).toISOString())}</span>
                <Badge tone="slate">{l.integration}</Badge>
                <Badge tone={l.level === "error" ? "red" : l.level === "warn" ? "amber" : "blue"}>{l.level}</Badge>
                <span className="truncate font-mono text-[11px] text-slate-300">{l.message}</span>
              </div>
            ))}
          </div>
        )}
      </Card>

      <Modal open={addOpen} onClose={() => setAddOpen(false)} title="Add integration">
        <div className="space-y-4">
          <Field label="Name">
            <Input value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Production AWS" />
          </Field>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Category">
              <Select value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })}>
                {categories.filter(Boolean).map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </Select>
            </Field>
            <Field label="Type">
              <Input value={form.type} onChange={(e) => setForm({ ...form, type: e.target.value })} placeholder="aws" />
            </Field>
          </div>
          <Field label="Endpoint">
            <Input value={form.endpoint} onChange={(e) => setForm({ ...form, endpoint: e.target.value })} placeholder="https://api.example.com" />
          </Field>
          <Field label="API key" hint="Encrypted at rest (Fernet)">
            <Input type="password" value={form.api_key} onChange={(e) => setForm({ ...form, api_key: e.target.value })} placeholder="sk-••••••••" />
          </Field>
          <div className="flex justify-end gap-2">
            <Button variant="ghost" onClick={() => setAddOpen(false)}>Cancel</Button>
            <Button loading={addMut.isPending} disabled={!form.name} onClick={() => addMut.mutate()}>Add</Button>
          </div>
        </div>
      </Modal>
    </div>
  );
}
