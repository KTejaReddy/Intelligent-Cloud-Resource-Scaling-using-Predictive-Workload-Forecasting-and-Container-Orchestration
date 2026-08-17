import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../lib/api";
import type { CostOverview } from "../types";
import { useAuth } from "../lib/auth";
import { useToast } from "../lib/toast";
import { Badge, Button, Card, Loading, Progress } from "../components/ui";
import { BarSeriesChart, DonutChart, DonutLegend, TimeAreaChart } from "../components/charts";
import { PageHeader } from "../components/Shell";
import { fmtMoney, fmtNum, fmtPct } from "../lib/format";

export default function CostOptimization() {
  const { hasPerm } = useAuth();
  const canManage = hasPerm("cost.manage");
  const { push } = useToast();
  const qc = useQueryClient();

  const overview = useQuery({
    queryKey: ["cost", "overview"],
    queryFn: () => api.get<CostOverview>("/api/cost/overview"),
    refetchInterval: 30000,
  });

  const trend = useQuery({
    queryKey: ["cost", "trend"],
    queryFn: () => api.get<{ items: { month: string; total: number; compute: number; storage: number; network: number; idle: number }[] }>("/api/cost/trend"),
  });

  const recs = useQuery({
    queryKey: ["cost", "recs"],
    queryFn: () => api.get<{ items: { id: string; category: string; title: string; description: string; impact: string; effort: string; risk: string; savings_pct: number }[] }>("/api/cost/recommendations"),
  });

  const generateMut = useMutation({
    mutationFn: () => api.post("/api/cost/reports/generate"),
    onSuccess: () => {
      push("success", "Report generated", "August 2026 cost report saved");
      qc.invalidateQueries({ queryKey: ["cost"] });
    },
  });

  if (overview.isLoading) return <Loading label="Computing cost model…" />;
  const d = overview.data;

  const catTone: Record<string, string> = {
    rightsizing: "blue",
    spot: "cyan",
    reserved: "violet",
    scaling: "amber",
    storage: "green",
  };

  return (
    <div className="space-y-4">
      <PageHeader
        title="💰 Cost Optimization"
        subtitle="Spend intelligence, waste detection and savings runway"
        actions={
          canManage ? (
            <Button onClick={() => generateMut.mutate()} loading={generateMut.isPending}>
              Generate report
            </Button>
          ) : undefined
        }
      />

      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        <CostStat label="Current month" value={fmtMoney(d?.current_month.total, 0)} sub={`${d?.month_change_pct ?? 0}% vs last month`} delta={d?.month_change_pct ?? 0} />
        <CostStat label="Projected month" value={fmtMoney(d?.projected_month, 0)} sub="on current burn rate" />
        <CostStat label="Idle spend" value={fmtMoney(d?.idle_cost, 0)} sub={`${fmtNum(d?.waste.idle_nodes)} idle nodes`} />
        <CostStat label="Savings potential" value={fmtMoney(d?.savings_potential, 0)} sub="rightsizing + spot + reserved" accent />
      </div>

      <div className="grid gap-4 xl:grid-cols-3">
        <Card title="Spend Trend" subtitle="Last 6 months">
          <TimeAreaChart
            data={(trend.data?.items || []).map((t) => ({ t: new Date(t.month).getTime() / 1000, total: t.total / 1000 }))}
            series={[{ key: "total", color: "#818cf8", name: "k$" }]}
            height={200}
          />
        </Card>
        <Card title="Cost Breakdown" subtitle="By category">
          <DonutChart data={d?.breakdown.by_type || []} height={160} centerValue={fmtMoney(d?.current_month.total, 0)} centerLabel="total" />
          <DonutLegend data={d?.breakdown.by_type || []} />
        </Card>
        <Card title="By Provider" subtitle="Node spend">
          <DonutChart data={d?.breakdown.by_provider || []} height={160} centerValue={fmtNum(d?.node_count)} centerLabel="nodes" />
          <DonutLegend data={d?.breakdown.by_provider || []} />
        </Card>
      </div>

      <div className="grid gap-4 xl:grid-cols-2">
        <Card title="Waste Analysis" subtitle="Unused & under-utilized capacity">
          <div className="space-y-3">
            {[
              { label: "Idle nodes (<20% util)", value: d?.waste.idle_nodes ?? 0 },
              { label: "Under-utilized nodes (20–35%)", value: d?.waste.underutilized_nodes ?? 0 },
              { label: "Unused containers (pending)", value: d?.waste.unused_containers ?? 0 },
            ].map((w) => (
              <div key={w.label} className="flex items-center gap-3">
                <span className="w-56 text-xs text-slate-400">{w.label}</span>
                <Progress value={Math.min(100, w.value * 6)} className="flex-1" />
                <span className="tabular w-12 text-right text-xs font-semibold text-slate-200">{w.value}</span>
              </div>
            ))}
            <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-3 text-xs text-rose-300">
              💸 {fmtMoney(d?.waste.total_waste, 0)}/mo is burning on wasted capacity — {fmtPct((d?.waste.total_waste ?? 0) / Math.max(d?.current_month.total ?? 1, 1) * 100)} of total spend
            </div>
          </div>
        </Card>
        <Card title="Breakdown by Region" subtitle="Top 10 regions">
          <BarSeriesChart
            data={(d?.breakdown.by_region || []).slice(0, 10)}
            xKey="name"
            series={[{ key: "value", color: "#22d3ee", name: "spend" }]}
            height={220}
          />
        </Card>
      </div>

      <Card title="Optimization Recommendations" subtitle="Ranked by financial impact" pad={false}>
        <div className="thin-scroll max-h-[440px] overflow-y-auto">
          {recs.data?.items.map((r, i) => (
            <div key={r.id + i} className="flex items-start gap-3 border-b border-line/50 px-4 py-3 last:border-0">
              <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-line bg-base-750 text-sm">
                {r.category === "rightsizing" ? "📐" : r.category === "spot" ? "⚡" : r.category === "reserved" ? "🔒" : "🎚️"}
              </span>
              <div className="min-w-0 flex-1">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="text-xs font-semibold text-slate-100">{r.title}</span>
                  <Badge tone={catTone[r.category] || "slate"}>{r.category}</Badge>
                  <Badge tone="slate">{r.effort} effort</Badge>
                  <Badge tone={r.risk === "Low" ? "green" : r.risk === "Medium" ? "amber" : "red"}>{r.risk} risk</Badge>
                </div>
                <p className="mt-1 text-[11px] leading-relaxed text-slate-400">{r.description}</p>
              </div>
              <div className="shrink-0 text-right">
                <div className="text-sm font-bold text-emerald-300">{r.impact}</div>
                <div className="text-[10px] text-slate-500">per month</div>
              </div>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}

function CostStat({ label, value, sub, delta, accent }: { label: string; value: string; sub?: string; delta?: number; accent?: boolean }) {
  return (
    <div className={`panel p-4 ${accent ? "border-emerald-500/30" : ""}`}>
      <div className="text-[10px] font-medium uppercase tracking-wider text-slate-500">{label}</div>
      <div className={`tabular mt-1 text-xl font-bold ${accent ? "text-emerald-300" : "text-slate-100"}`}>{value}</div>
      <div className={`mt-0.5 text-[10px] ${delta !== undefined && delta < 0 ? "text-emerald-400" : "text-slate-500"}`}>
        {sub}
      </div>
    </div>
  );
}
