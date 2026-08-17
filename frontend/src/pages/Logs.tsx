import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../lib/api";
import type { LogEntry, Page } from "../types";
import { Badge, Card, Select } from "../components/ui";
import { DataTable, useTableState } from "../components/DataTable";
import type { Column } from "../components/DataTable";
import { PageHeader } from "../components/Shell";
import { fmtDateTime } from "../lib/format";
import { useSocket } from "../lib/ws";

export default function Logs() {
  const table = useTableState();
  const [level, setLevel] = useState("");
  const [source, setSource] = useState("");
  const [autoScroll, setAutoScroll] = useState(true);
  const [liveLines, setLiveLines] = useState<{ t: string; level: string; source: string; message: string }[]>([]);
  const streamRef = useRef<HTMLDivElement>(null);

  const { data, isLoading } = useQuery({
    queryKey: ["logs", table.page, table.search, level, source],
    queryFn: () =>
      api.get<Page<LogEntry>>(
        `/api/logs?page=${table.page}&page_size=25&search=${table.search}&level=${level}&source=${source}`
      ),
  });

  const sources = useQuery({
    queryKey: ["log-sources"],
    queryFn: () => api.get<{ sources: { name: string; value: number }[] }>("/api/logs/sources"),
  });

  useSocket((event) => {
    if (event.type === "audit") {
      const d = event.data as Record<string, string>;
      setLiveLines((l) =>
        [...l, { t: new Date().toISOString(), level: "info", source: "cloudpilot", message: `${d.action} on ${d.resource} by ${d.username}` }].slice(-40)
      );
    }
  });

  useEffect(() => {
    if (autoScroll && streamRef.current) {
      streamRef.current.scrollTop = streamRef.current.scrollHeight;
    }
  }, [liveLines, autoScroll]);

  const columns: Column<LogEntry>[] = [
    {
      key: "timestamp",
      label: "Timestamp",
      render: (e) => <span className="tabular text-xs text-slate-400">{fmtDateTime(e.timestamp)}</span>,
    },
    { key: "level", label: "Level", render: (e) => <LevelBadge level={e.level} /> },
    { key: "source", label: "Source", render: (e) => <Badge tone="slate">{e.source}</Badge> },
    {
      key: "message",
      label: "Message",
      render: (e) => <span className="font-mono text-xs text-slate-300">{e.message}</span>,
    },
  ];

  const levelFilter = (
    <Select value={level} onChange={(e) => { setLevel(e.target.value); table.setPage(1); }} className="w-28">
      <option value="">All levels</option>
      <option value="info">info</option>
      <option value="warn">warn</option>
      <option value="error">error</option>
    </Select>
  );

  const sourceFilter = (
    <Select value={source} onChange={(e) => { setSource(e.target.value); table.setPage(1); }} className="w-44">
      <option value="">All sources</option>
      {(sources.data?.sources || []).map((s) => (
        <option key={s.name} value={s.name}>{s.name}</option>
      ))}
    </Select>
  );

  return (
    <div className="space-y-4">
      <PageHeader
        title="📜 Centralized Logs"
        subtitle="Aggregated platform, kubelet, apiserver, scheduler and app logs"
      />

      <Card title="Live Stream" subtitle="Realtime platform events" pad={false}>
        <div className="flex items-center justify-between border-b border-line px-4 py-2">
          <span className="flex items-center gap-2 text-[11px] text-slate-400">
            <span className="h-2 w-2 animate-pulse rounded-full bg-emerald-400" />
            listening for events
          </span>
          <button
            onClick={() => setAutoScroll(!autoScroll)}
            className={`rounded-md px-2 py-1 text-[10px] font-medium transition ${autoScroll ? "bg-indigo-500/20 text-indigo-300" : "bg-base-700 text-slate-400"}`}
          >
            auto-scroll {autoScroll ? "on" : "off"}
          </button>
        </div>
        <div ref={streamRef} className="thin-scroll h-44 overflow-y-auto bg-black/40 p-3 font-mono text-[11px] leading-5">
          {liveLines.length === 0 ? (
            <span className="text-slate-600">Waiting for events — try running a Simulation Lab scenario…</span>
          ) : (
            liveLines.map((l, i) => (
              <div key={i} className="flex gap-2 whitespace-nowrap">
                <span className="tabular text-slate-600">{fmtDateTime(l.t)}</span>
                <span className="text-sky-400">{l.level}</span>
                <span className="text-violet-400">{l.source}</span>
                <span className="text-slate-300">{l.message}</span>
              </div>
            ))
          )}
        </div>
      </Card>

      <Card pad={false}>
        <DataTable
          columns={columns}
          data={data?.items}
          meta={data?.meta}
          loading={isLoading}
          rowKey={(e) => e.id}
          onSearch={table.setSearch}
          onPage={table.setPage}
          searchPlaceholder="Search log messages…"
          toolbar={<>{levelFilter}{sourceFilter}</>}
        />
      </Card>
    </div>
  );
}

function LevelBadge({ level }: { level: string }) {
  const map: Record<string, string> = {
    info: "blue",
    warn: "amber",
    error: "red",
    debug: "slate",
  };
  return <Badge tone={map[level] || "slate"}>{level}</Badge>;
}
