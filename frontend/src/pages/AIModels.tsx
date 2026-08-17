import { useEffect, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../lib/api";
import type { AIModel } from "../types";
import { useAuth } from "../lib/auth";
import { useToast } from "../lib/toast";
import { Badge, Button, Card, Loading, Progress, Select, Skeleton } from "../components/ui";
import { BarSeriesChart, TimeAreaChart } from "../components/charts";
import { PageHeader } from "../components/Shell";
import { useSocket } from "../lib/ws";

export default function AIModels() {
  const { hasPerm } = useAuth();
  const canTrain = hasPerm("ai.models.train");
  const canDeploy = hasPerm("ai.models.deploy");
  const { push } = useToast();
  const qc = useQueryClient();
  const [target, setTarget] = useState("cpu");

  const { data, isLoading } = useQuery({
    queryKey: ["ai-models"],
    queryFn: () => api.get<{ items: AIModel[] }>("/api/ai/models"),
    refetchInterval: 3000,
  });

  // live-refresh when a training completes
  useSocket((event) => {
    if (event.type === "ai") {
      const d = event.data as Record<string, string>;
      if (d.event === "training_complete") {
        push("success", `Model ${d.model} trained`, "Evaluation metrics updated");
        qc.invalidateQueries({ queryKey: ["ai-models"] });
      }
    }
  });

  const trainMut = useMutation({
    mutationFn: (model: string) => api.post("/api/ai/train", { model, target }),
    onSuccess: (_, model) => {
      push("info", "Training started", `${model} is training on ${target} workload`);
      qc.invalidateQueries({ queryKey: ["ai-models"] });
    },
    onError: (e) => push("error", "Training failed", (e as Error).message),
  });

  const deployMut = useMutation({
    mutationFn: (model: string) => api.post(`/api/ai/deploy/${model}`),
    onSuccess: () => push("success", "Model deployed", "Now serving live forecasts"),
  });

  const compare = useQuery({
    queryKey: ["ai-compare"],
    queryFn: () => api.get<{ items: { model: string; display: string; color: string; rank: number; confidence: number; metrics: { rmse: number; mae: number; mape: number } }[] }>("/api/ai/compare"),
  });

  if (isLoading) return <Loading label="Loading model registry…" />;

  return (
    <div className="space-y-4">
      <PageHeader
        title="🧠 AI Model Registry"
        subtitle="Train, evaluate and deploy forecasting models"
        actions={
          <Select value={target} onChange={(e) => setTarget(e.target.value)} className="w-40">
            {["cpu", "memory", "requests", "latency", "network"].map((t) => (
              <option key={t} value={t}>target: {t}</option>
            ))}
          </Select>
        }
      />

      <div className="grid gap-4 lg:grid-cols-2 xl:grid-cols-3">
        {data?.items.map((m) => (
          <Card key={m.name} className="relative overflow-hidden">
            <div className="absolute inset-x-0 top-0 h-0.5" style={{ background: `linear-gradient(90deg, ${m.color}, transparent)` }} />
            <div className="flex items-start justify-between">
              <div>
                <div className="font-semibold" style={{ color: m.color }}>{m.display}</div>
                <div className="mt-0.5 text-[11px] text-slate-500">{m.description}</div>
              </div>
              <StatusBadge2 status={m.status} />
            </div>

            {m.status === "training" ? (
              <div className="mt-4">
                <div className="mb-1 flex justify-between text-[10px] text-slate-500">
                  <span>Training…</span><span>backprop in progress</span>
                </div>
                <div className="h-1.5 overflow-hidden rounded-full bg-base-700">
                  <div className="h-full animate-pulse rounded-full bg-gradient-to-r from-indigo-500 to-cyan-400" style={{ width: "60%" }} />
                </div>
              </div>
            ) : (
              <>
                <div className="mt-4 grid grid-cols-3 gap-2">
                  <MiniStat label="RMSE" value={m.metrics?.rmse?.toFixed(2) ?? "—"} />
                  <MiniStat label="MAE" value={m.metrics?.mae?.toFixed(2) ?? "—"} />
                  <MiniStat label="MAPE" value={m.metrics ? m.metrics.mape.toFixed(1) + "%" : "—"} />
                </div>
                {m.loss && m.loss.length > 1 ? (
                  <div className="mt-3">
                    <div className="mb-1 text-[10px] uppercase tracking-wider text-slate-500">Training loss</div>
                    <TimeAreaChart
                      data={m.loss.map((v, i) => ({ i, value: v }))}
                      xKey="i"
                      series={[{ key: "value", color: m.color, name: "loss" }]}
                      height={90}
                    />
                  </div>
                ) : (
                  <div className="mt-3 rounded-lg border border-line bg-base-850 p-3 text-center text-[10px] text-slate-500">
                    No training run yet — train to see loss curves
                  </div>
                )}
                <div className="mt-3 flex items-center gap-2">
                  {canTrain && (
                    <Button size="sm" variant={m.status === "trained" ? "secondary" : "primary"} loading={trainMut.isPending} onClick={() => trainMut.mutate(m.name)}>
                      {m.status === "trained" ? "↻ Retrain" : "Train"}
                    </Button>
                  )}
                  {canDeploy && m.status === "trained" && (
                    <Button size="sm" variant="success" onClick={() => deployMut.mutate(m.name)}>
                      Deploy
                    </Button>
                  )}
                  <Badge tone="slate" className="ml-auto">{m.fast ? "fast" : "deep"}</Badge>
                </div>
              </>
            )}
          </Card>
        ))}
      </div>

      <div className="grid gap-4 xl:grid-cols-2">
        <Card title="Holdout Accuracy Benchmark" subtitle={`Walk-forward evaluation on ${target} workload`}>
          {compare.isLoading ? (
            <Skeleton className="h-52" />
          ) : (
            <BarSeriesChart
              data={(compare.data?.items || []).map((m) => ({ name: m.display.split(" ")[0], rmse: m.metrics.rmse }))}
              xKey="name"
              series={[{ key: "rmse", color: "#818cf8", name: "RMSE" }]}
              height={220}
            />
          )}
        </Card>
        <Card title="Ranking" subtitle="Lower RMSE wins">
          <div className="space-y-2">
            {(compare.data?.items || [])
              .slice()
              .sort((a, b) => (a.metrics.rmse || 999) - (b.metrics.rmse || 999))
              .map((m, i) => (
                <div key={m.model} className="flex items-center gap-3 rounded-lg border border-line bg-base-850 px-3 py-2">
                  <span className={`flex h-6 w-6 items-center justify-center rounded-md text-[10px] font-bold ${i === 0 ? "bg-amber-500/20 text-amber-300" : i === 1 ? "bg-slate-500/20 text-slate-300" : i === 2 ? "bg-amber-700/20 text-amber-600" : "bg-base-700 text-slate-500"}`}>
                    {i + 1}
                  </span>
                  <span className="flex-1 text-xs font-medium" style={{ color: m.color }}>{m.display}</span>
                  <span className="tabular text-[11px] text-slate-400">RMSE {m.metrics.rmse?.toFixed(3)}</span>
                  <span className="tabular text-[11px] text-emerald-300">{Math.round((m.confidence || 0) * 100)}%</span>
                </div>
              ))}
          </div>
        </Card>
      </div>
    </div>
  );
}

function MiniStat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-lg border border-line bg-base-850 p-2 text-center">
      <div className="tabular text-sm font-bold text-slate-100">{value}</div>
      <div className="text-[9px] uppercase tracking-wider text-slate-500">{label}</div>
    </div>
  );
}

function StatusBadge2({ status }: { status: string }) {
  const map: Record<string, [string, string]> = {
    ready: ["Ready", "slate"],
    trained: ["Trained", "green"],
    training: ["Training", "amber"],
  };
  const [label, tone] = map[status] || [status, "slate"];
  return <Badge tone={tone} dot>{label}</Badge>;
}
