import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { api } from "../lib/api";
import type { SimulationRun, SimulationScenario } from "../types";
import { useAuth } from "../lib/auth";
import { useToast } from "../lib/toast";
import { Badge, Button, Card, Loading, Modal, Progress, Select } from "../components/ui";
import { PageHeader } from "../components/Shell";
import { useSocket } from "../lib/ws";
import { timeAgo } from "../lib/format";

const SCENARIO_ICON: Record<string, string> = {
  traffic_spike: "🚀", cpu_spike: "🔥", memory_leak: "🧠", node_failure: "💥",
  pod_crash: "🧩", container_failure: "🐳", ddos: "🌊", cluster_failure: "🏚️",
  scaling_delay: "⏳", auto_recovery: "🩺",
};

export default function SimulationLab() {
  const { hasPerm } = useAuth();
  const canRun = hasPerm("simulation.run");
  const { push } = useToast();
  const qc = useQueryClient();
  const [launching, setLaunching] = useState<SimulationScenario | null>(null);
  const [params, setParams] = useState<Record<string, number>>({});
  const [clusterId, setClusterId] = useState(1);
  const [liveProgress, setLiveProgress] = useState<Record<number, number>>({});

  const scenarios = useQuery({
    queryKey: ["sim-scenarios"],
    queryFn: () => api.get<{ items: SimulationScenario[] }>("/api/simulation/scenarios"),
  });

  const runs = useQuery({
    queryKey: ["sim-runs"],
    queryFn: () => api.get<{ items: SimulationRun[] }>("/api/simulation/runs?limit=20"),
    refetchInterval: 2500,
  });

  const clusters = useQuery({
    queryKey: ["clusters-min2"],
    queryFn: () => api.get<{ items: { id: number; name: string; status: string }[] }>("/api/clusters?page_size=100"),
  });

  useSocket((event) => {
    if (event.type === "simulation") {
      const d = event.data as { run_id: number; progress: number; note?: string; error?: string };
      setLiveProgress((p) => ({ ...p, [d.run_id]: d.progress }));
      if (d.error) push("error", "Simulation failed", d.error);
    }
  }, true);

  const runMut = useMutation<
    { id: number; scenario: string },
    Error,
    { scenario: string; params: Record<string, number> }
  >({
    mutationFn: ({ scenario, params: p }) =>
      api.post<{ id: number; scenario: string }>("/api/simulation/run", {
        scenario,
        params: { cluster_id: clusterId, ...p },
      }),
    onSuccess: (r: { id: number; scenario: string }) => {
      push("success", "Simulation started", `${r.scenario} running against cluster #${clusterId}`);
      setLaunching(null);
      setLiveProgress((p) => ({ ...p, [r.id]: 0 }));
      qc.invalidateQueries({ queryKey: ["sim-runs"] });
    },
    onError: (e) => push("error", "Launch failed", (e as Error).message),
  });

  const stopMut = useMutation({
    mutationFn: (id: number) => api.post(`/api/simulation/runs/${id}/stop`),
    onSuccess: () => { push("info", "Simulation stopped"); qc.invalidateQueries({ queryKey: ["sim-runs"] }); },
  });

  const openLaunch = (s: SimulationScenario) => {
    setLaunching(s);
    const defaults: Record<string, number> = {};
    s.params.forEach((p) => (defaults[p.key] = p.default));
    setParams(defaults);
  };

  return (
    <div className="space-y-4">
      <PageHeader
        title="🧪 Simulation Lab"
        subtitle="Chaos-drill failure injection against the live fleet — watch the predictive engine react"
        actions={
          <div className="flex items-center gap-2">
            <Select value={clusterId} onChange={(e) => setClusterId(Number(e.target.value))} className="w-52">
              {(clusters.data?.items || []).map((c) => (
                <option key={c.id} value={c.id}>{c.name}</option>
              ))}
            </Select>
          </div>
        }
      />

      <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-5">
        {scenarios.data?.items.map((s, i) => (
          <motion.button
            key={s.key}
            whileHover={{ y: -3 }}
            whileTap={{ scale: 0.98 }}
            onClick={() => canRun && openLaunch(s)}
            disabled={!canRun}
            initial={{ opacity: 0, y: 10 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: i * 0.03 }}
            className="panel group flex flex-col items-center gap-2 p-4 text-center transition hover:border-indigo-500/40 disabled:opacity-40"
          >
            <span className="text-2xl transition group-hover:scale-110">{SCENARIO_ICON[s.key] || "🧪"}</span>
            <span className="text-xs font-semibold text-slate-200">{s.label}</span>
            <span className="text-[10px] leading-relaxed text-slate-500">{s.description}</span>
            <span className="mt-auto rounded-md border border-line bg-base-750 px-2 py-0.5 text-[10px] text-slate-400 transition group-hover:border-indigo-500/50 group-hover:text-indigo-300">
              {canRun ? "Run scenario →" : "view only"}
            </span>
          </motion.button>
        ))}
      </div>

      <Card title="Active & Recent Runs" subtitle="Live progress via WebSocket" pad={false}>
        {runs.isLoading ? (
          <Loading />
        ) : (
          <div className="thin-scroll max-h-[440px] overflow-y-auto">
            {(runs.data?.items || []).map((r) => {
              const progress = liveProgress[r.id] ?? r.progress ?? 0;
              const running = r.status === "running";
              return (
                <div key={r.id} className="border-b border-line/50 px-4 py-3 last:border-0">
                  <div className="flex items-center gap-3">
                    <span className="text-lg">{SCENARIO_ICON[r.scenario] || "🧪"}</span>
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="text-xs font-semibold text-slate-200">{r.label}</span>
                        <Badge tone={r.status === "completed" ? "green" : r.status === "running" ? "blue" : r.status === "failed" ? "red" : "slate"} dot>
                          {r.status}
                        </Badge>
                        <span className="text-[10px] text-slate-500">
                          by {r.created_by || "system"} · {timeAgo(r.started_at)}
                        </span>
                      </div>
                      <div className="mt-2 flex items-center gap-3">
                        <Progress value={progress} className="flex-1" />
                        <span className="tabular w-10 text-right text-[11px] font-semibold text-slate-300">
                          {Math.round(progress)}%
                        </span>
                        {running && canRun && (
                          <Button size="xs" variant="danger" onClick={() => stopMut.mutate(r.id)}>Stop</Button>
                        )}
                      </div>
                    </div>
                  </div>
                  {Object.keys(r.results || {}).length > 0 && r.status === "completed" && (
                    <div className="mt-2 flex flex-wrap gap-1.5 pl-8">
                      {Object.entries(r.results).map(([k, v]) =>
                        k !== "note" ? (
                          <Badge key={k} tone="violet">{k}: {String(v)}</Badge>
                        ) : null
                      )}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </Card>

      <Modal open={!!launching} onClose={() => setLaunching(null)} title={`${SCENARIO_ICON[launching?.key || ""] || "🧪"} ${launching?.label}`}>
        {launching && (
          <div className="space-y-4">
            <p className="text-xs leading-relaxed text-slate-400">{launching.description}</p>
            <div className="grid gap-3 sm:grid-cols-2">
              {launching.params.map((p) => (
                <label key={p.key} className="block">
                  <span className="mb-1.5 block text-xs font-medium text-slate-400">{p.label}</span>
                  <input
                    type="number"
                    min={p.min}
                    max={p.max}
                    value={params[p.key] ?? p.default}
                    onChange={(e) => setParams({ ...params, [p.key]: Number(e.target.value) })}
                    className="input-base"
                  />
                </label>
              ))}
            </div>
            <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-3 text-[11px] text-amber-300">
              ⚠️ This injects simulated failures into cluster #{clusterId}. Dashboard, alerts and scaling history will react in realtime, then auto-recover.
            </div>
            <div className="flex justify-end gap-2">
              <Button variant="ghost" onClick={() => setLaunching(null)}>Cancel</Button>
              <Button loading={runMut.isPending} onClick={() => runMut.mutate({ scenario: launching.key, params })}>
                ▶ Launch simulation
              </Button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
