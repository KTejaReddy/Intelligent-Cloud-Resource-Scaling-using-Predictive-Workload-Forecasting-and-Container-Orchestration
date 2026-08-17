import { useEffect, useMemo, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { motion } from "framer-motion";
import { api } from "../lib/api";
import type { Cluster } from "../types";
import { Badge, Card, Loading, Select, StatusBadge } from "../components/ui";
import { PageHeader } from "../components/Shell";
import { fmtNum } from "../lib/format";

interface TopoNode {
  id: string;
  name: string;
  kind: "cluster" | "node" | "pod";
  status: string;
  cpu: number;
  mem: number;
  pods?: number;
  x: number;
  y: number;
  clusterId?: number;
  nodeId?: number;
}

const KIND_COLOR: Record<string, string> = {
  cluster: "#818cf8",
  node: "#22d3ee",
  pod: "#34d399",
};

const STATUS_FILL: Record<string, string> = {
  Healthy: "#10b981",
  Ready: "#10b981",
  Running: "#10b981",
  Available: "#10b981",
  Active: "#10b981",
  Degraded: "#f59e0b",
  Pending: "#f59e0b",
  Progressing: "#38bdf8",
  NotReady: "#f43f5e",
  Unavailable: "#f43f5e",
  Error: "#f43f5e",
  CrashLoopBackOff: "#f43f5e",
  Failed: "#f43f5e",
};

export default function InfrastructureMap() {
  const [clusterId, setClusterId] = useState<number | "all">("all");
  const [selected, setSelected] = useState<string | null>(null);
  const [zoom, setZoom] = useState(1);
  const [pan, setPan] = useState({ x: 0, y: 0 });
  const dragRef = useRef<{ startX: number; startY: number; panX: number; panY: number } | null>(null);

  const clusters = useQuery({
    queryKey: ["clusters", "list", "map"],
    queryFn: () => api.get<{ items: Cluster[] }>("/api/clusters?page_size=100"),
  });

  const topo = useQuery({
    queryKey: ["topology", clusterId],
    queryFn: async () => {
      if (clusterId === "all") {
        const res = await api.get<{ items: Cluster[] }>("/api/clusters?page_size=100");
        return res.items;
      }
      const res = await api.get<{ cluster: Cluster; nodes: unknown[]; pods: unknown[] }>(
        `/api/clusters/${clusterId}/topology`
      );
      return [res.cluster];
    },
    enabled: true,
  });

  const nodes: TopoNode[] = useMemo(() => {
    const out: TopoNode[] = [];
    if (clusterId === "all") {
      (topo.data as Cluster[] | undefined)?.forEach((c, ci) => {
        const row = Math.floor(ci / 5);
        const col = ci % 5;
        out.push({
          id: `c${c.id}`,
          name: c.name,
          kind: "cluster",
          status: c.status,
          cpu: c.cpu_usage,
          mem: c.mem_usage,
          pods: c.node_count,
          x: 130 + col * 250,
          y: 90 + row * 190,
          clusterId: c.id,
        });
      });
    } else if (topo.data) {
      const t = topo.data as unknown as { cluster: Cluster; nodes: { id: number; name: string; status: string; cpu: number; mem: number; pods: number }[] };
      out.push({
        id: `c${t.cluster.id}`,
        name: t.cluster.name,
        kind: "cluster",
        status: t.cluster.status,
        cpu: t.cluster.cpu_usage,
        mem: t.cluster.mem_usage,
        pods: t.cluster.node_count,
        x: 200,
        y: 80,
        clusterId: t.cluster.id,
      });
      t.nodes.forEach((n, i) => {
        const col = i % 4;
        const row = Math.floor(i / 4);
        out.push({
          id: `n${n.id}`,
          name: n.name,
          kind: "node",
          status: n.status,
          cpu: n.cpu,
          mem: n.mem,
          pods: n.pods,
          x: 520 + col * 240,
          y: 60 + row * 120,
          clusterId: t.cluster.id,
          nodeId: n.id,
        });
      });
    }
    return out;
  }, [topo.data, clusterId]);

  const [minX, minY, maxX, maxY] = useMemo(() => {
    if (nodes.length === 0) return [0, 0, 1200, 600];
    return [
      Math.min(...nodes.map((n) => n.x)) - 120,
      Math.min(...nodes.map((n) => n.y)) - 80,
      Math.max(...nodes.map((n) => n.x)) + 180,
      Math.max(...nodes.map((n) => n.y)) + 120,
    ];
  }, [nodes]);

  // wheel zoom
  useEffect(() => {
    const el = document.getElementById("topo-stage");
    const onWheel = (e: WheelEvent) => {
      e.preventDefault();
      setZoom((z) => Math.max(0.4, Math.min(2.4, z - e.deltaY * 0.0015)));
    };
    el?.addEventListener("wheel", onWheel, { passive: false });
    return () => el?.removeEventListener("wheel", onWheel);
  }, []);

  const detail = selected ? nodes.find((n) => n.id === selected) : null;

  return (
    <div className="space-y-4">
      <PageHeader
        title="🗺️ Infrastructure Map"
        subtitle="Interactive topology — drag to pan, scroll to zoom, click entities for details"
        actions={
          <Select
            value={String(clusterId)}
            onChange={(e) => setClusterId(e.target.value === "all" ? "all" : Number(e.target.value))}
            className="w-56"
          >
            <option value="all">All clusters (topology)</option>
            {(clusters.data?.items || []).map((c) => (
              <option key={c.id} value={c.id}>
                {c.name} — {c.provider}
              </option>
            ))}
          </Select>
        }
      />

      <div className="grid gap-4 xl:grid-cols-[1fr_300px]">
        <Card pad={false} className="relative overflow-hidden">
          <div
            id="topo-stage"
            className="bg-grid relative h-[560px] cursor-grab overflow-hidden active:cursor-grabbing"
            onMouseDown={(e) => {
              dragRef.current = { startX: e.clientX, startY: e.clientY, panX: pan.x, panY: pan.y };
            }}
            onMouseMove={(e) => {
              if (!dragRef.current) return;
              setPan({
                x: dragRef.current.panX + (e.clientX - dragRef.current.startX),
                y: dragRef.current.panY + (e.clientY - dragRef.current.startY),
              });
            }}
            onMouseUp={() => (dragRef.current = null)}
            onMouseLeave={() => (dragRef.current = null)}
          >
            <svg width="100%" height="100%" style={{ display: "block" }}>
              <g transform={`translate(${pan.x}, ${pan.y}) scale(${zoom})`}>
                {/* edges cluster -> nodes */}
                {nodes.filter((n) => n.kind === "node").map((n) => {
                  const parent = nodes.find((c) => c.id === `c${n.clusterId}`);
                  if (!parent) return null;
                  return (
                    <g key={`e-${n.id}`}>
                      <line
                        x1={parent.x}
                        y1={parent.y + 30}
                        x2={n.x - 34}
                        y2={n.y}
                        stroke="#334155"
                        strokeWidth="1"
                        strokeDasharray="5 4"
                        className="animate-dash-flow"
                      />
                      <circle cx={n.x - 34} cy={n.y} r="2.5" fill="#22d3ee" className="animate-pulse" />
                    </g>
                  );
                })}
                {/* animated data pulses */}
                {nodes.filter((n) => n.kind === "node").map((n, i) => {
                  const parent = nodes.find((c) => c.id === `c${n.clusterId}`);
                  if (!parent) return null;
                  const dx = n.x - 34 - parent.x;
                  const dy = n.y - (parent.y + 30);
                  const len = Math.sqrt(dx * dx + dy * dy) || 1;
                  const px = parent.x + (dx / len) * ((i % 5) / 5) * len;
                  const py = parent.y + 30 + (dy / len) * ((i % 5) / 5) * len;
                  return <circle key={`p-${n.id}`} cx={px} cy={py} r="2" fill="#818cf8" opacity="0.8" />;
                })}
              </g>
            </svg>

            {/* HTML entity layer (kept crisp regardless of zoom) */}
            <div
              className="absolute inset-0"
              style={{ transform: `translate(${pan.x}px, ${pan.y}px) scale(${zoom})`, transformOrigin: "0 0" }}
            >
              {nodes.map((n) => (
                <motion.button
                  key={n.id}
                  initial={{ opacity: 0, scale: 0.8 }}
                  animate={{ opacity: 1, scale: 1 }}
                  onClick={(e) => {
                    e.stopPropagation();
                    setSelected(n.id);
                  }}
                  style={{ left: n.x, top: n.y, width: n.kind === "cluster" ? 150 : 112 }}
                  className={cx(
                    "absolute flex flex-col items-center gap-1 rounded-xl border bg-base-850/95 p-2.5 shadow-panel backdrop-blur transition-all hover:scale-105",
                    selected === n.id ? "border-indigo-400 shadow-glow" : "border-line"
                  )}
                >
                  <span className="flex h-9 w-9 items-center justify-center rounded-lg text-lg" style={{ background: `${KIND_COLOR[n.kind]}22`, border: `1px solid ${KIND_COLOR[n.kind]}55` }}>
                    {n.kind === "cluster" ? "☁️" : n.kind === "node" ? "🖥️" : "🧩"}
                  </span>
                  <span className="max-w-full truncate text-[10px] font-semibold text-slate-200">{n.name}</span>
                  <span className="flex items-center gap-1">
                    <span className="h-1.5 w-1.5 rounded-full" style={{ background: STATUS_FILL[n.status] || "#64748b" }} />
                    <span className="text-[9px] text-slate-500">{n.status}</span>
                  </span>
                  {n.kind !== "cluster" && (
                    <div className="flex gap-1.5 text-[9px] tabular text-slate-400">
                      <span className="text-cyan-300">{Math.round(n.cpu)}%</span>
                      <span className="text-violet-300">{Math.round(n.mem)}%</span>
                    </div>
                  )}
                </motion.button>
              ))}
            </div>

            <div className="absolute bottom-3 right-3 flex items-center gap-1.5">
              {["cluster", "node", "pod"].map((k) => (
                <span key={k} className="flex items-center gap-1.5 rounded-md border border-line bg-base-850/90 px-2 py-1 text-[10px] text-slate-400">
                  <span className="h-2 w-2 rounded-sm" style={{ background: KIND_COLOR[k] }} />
                  {k}
                </span>
              ))}
              <span className="rounded-md border border-line bg-base-850/90 px-2 py-1 text-[10px] tabular text-slate-400">
                {Math.round(zoom * 100)}%
              </span>
            </div>
          </div>
        </Card>

        {/* ---------------------------------------------------- detail panel */}
        <div className="space-y-4">
          <Card title="Entity Details">
            {detail ? (
              <div className="space-y-3">
                <div className="flex items-center gap-3">
                  <span className="flex h-11 w-11 items-center justify-center rounded-xl text-xl" style={{ background: `${KIND_COLOR[detail.kind]}22`, border: `1px solid ${KIND_COLOR[detail.kind]}55` }}>
                    {detail.kind === "cluster" ? "☁️" : detail.kind === "node" ? "🖥️" : "🧩"}
                  </span>
                  <div>
                    <div className="text-sm font-semibold text-slate-100">{detail.name}</div>
                    <StatusBadge status={detail.status} />
                  </div>
                </div>
                <div className="grid grid-cols-2 gap-2">
                  <div className="rounded-lg border border-line bg-base-850 p-2.5">
                    <div className="text-[10px] text-slate-500">CPU</div>
                    <div className="tabular text-sm font-bold text-cyan-300">{detail.cpu.toFixed(1)}%</div>
                  </div>
                  <div className="rounded-lg border border-line bg-base-850 p-2.5">
                    <div className="text-[10px] text-slate-500">Memory</div>
                    <div className="tabular text-sm font-bold text-violet-300">{detail.mem.toFixed(1)}%</div>
                  </div>
                  {detail.kind === "cluster" && (
                    <div className="rounded-lg border border-line bg-base-850 p-2.5">
                      <div className="text-[10px] text-slate-500">Nodes</div>
                      <div className="tabular text-sm font-bold text-slate-100">{fmtNum(detail.pods)}</div>
                    </div>
                  )}
                  {detail.kind === "node" && (
                    <div className="rounded-lg border border-line bg-base-850 p-2.5">
                      <div className="text-[10px] text-slate-500">Pods</div>
                      <div className="tabular text-sm font-bold text-slate-100">{fmtNum(detail.pods)}</div>
                    </div>
                  )}
                </div>
                {detail.kind === "node" && (
                  <button className="w-full rounded-lg border border-indigo-500/40 bg-indigo-500/10 py-2 text-xs font-semibold text-indigo-300 transition hover:bg-indigo-500/20">
                    Inspect node →
                  </button>
                )}
              </div>
            ) : (
              <div className="py-8 text-center text-xs text-slate-500">
                Select an entity on the map
                <div className="mt-1 text-[10px]">Pods appear inside node drill-downs</div>
              </div>
            )}
          </Card>

          <Card title="Legend" subtitle="Status colors">
            <div className="grid grid-cols-2 gap-1.5">
              {Object.entries(STATUS_FILL).map(([k, v]) => (
                <span key={k} className="flex items-center gap-1.5 text-[11px] text-slate-400">
                  <span className="h-2 w-2 rounded-full" style={{ background: v }} />
                  {k}
                </span>
              ))}
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}

function cx(...parts: (string | false | undefined | null)[]) {
  return parts.filter(Boolean).join(" ");
}
