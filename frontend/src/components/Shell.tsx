import { useEffect, useMemo, useState } from "react";
import type { ReactNode } from "react";
import { NavLink, useLocation, useNavigate } from "react-router-dom";
import { AnimatePresence, motion } from "framer-motion";
import { useAuth } from "../lib/auth";
import { useSocket } from "../lib/ws";
import { timeAgo } from "../lib/format";
import { Badge } from "./ui";
import { api } from "../lib/api";
import type { User } from "../types";

interface NavItem {
  to: string;
  label: string;
  icon: string;
  perm?: string;
  section: string;
  end?: boolean;
}

const NAV: NavItem[] = [
  { to: "/", label: "Dashboard", icon: "◧", section: "Operations", end: true },
  { to: "/infrastructure", label: "Infrastructure Map", icon: "🗺️", section: "Operations", perm: "infrastructure.view" },
  { to: "/clusters", label: "Clusters", icon: "☁️", section: "Infrastructure", perm: "clusters.view" },
  { to: "/nodes", label: "Nodes", icon: "🖥️", section: "Infrastructure", perm: "nodes.view" },
  { to: "/pods", label: "Pods", icon: "🧩", section: "Infrastructure", perm: "pods.view" },
  { to: "/deployments", label: "Deployments", icon: "📦", section: "Infrastructure", perm: "deployments.view" },
  { to: "/containers", label: "Containers", icon: "🐳", section: "Infrastructure", perm: "containers.view" },
  { to: "/namespaces", label: "Namespaces", icon: "🗂️", section: "Infrastructure", perm: "namespaces.view" },
  { to: "/scaling", label: "Auto Scaling", icon: "📈", section: "Intelligence", perm: "scaling.view" },
  { to: "/forecast", label: "Forecast Center", icon: "🔮", section: "Intelligence", perm: "forecast.view" },
  { to: "/ai-models", label: "AI Models", icon: "🧠", section: "Intelligence", perm: "ai.models.view" },
  { to: "/cost", label: "Cost Optimization", icon: "💰", section: "Intelligence", perm: "cost.view" },
  { to: "/analytics", label: "Performance Analytics", icon: "📊", section: "Intelligence", perm: "analytics.view" },
  { to: "/logs", label: "Logs", icon: "📜", section: "Observability", perm: "logs.view" },
  { to: "/alerts", label: "Alert Center", icon: "🚨", section: "Observability", perm: "alerts.view" },
  { to: "/simulation", label: "Simulation Lab", icon: "🧪", section: "Lab", perm: "simulation.view" },
  { to: "/audit", label: "Audit Logs", icon: "🛡️", section: "Governance", perm: "audit.view" },
  { to: "/integrations", label: "Integrations", icon: "🔌", section: "Governance", perm: "integrations.view" },
  { to: "/settings", label: "Settings", icon: "⚙️", section: "Governance", perm: "settings.view" },
];

const roleBadge: Record<string, { label: string; cls: string }> = {
  cloud_admin: { label: "Cloud Admin", cls: "text-violet-300 border-violet-500/40 bg-violet-500/10" },
  devops: { label: "DevOps", cls: "text-sky-300 border-sky-500/40 bg-sky-500/10" },
  sre: { label: "SRE", cls: "text-amber-300 border-amber-500/40 bg-amber-500/10" },
  developer: { label: "Developer", cls: "text-emerald-300 border-emerald-500/40 bg-emerald-500/10" },
  ops_manager: { label: "Ops Manager", cls: "text-fuchsia-300 border-fuchsia-500/40 bg-fuchsia-500/10" },
  researcher: { label: "Researcher", cls: "text-pink-300 border-pink-500/40 bg-pink-500/10" },
};

export function AppShell({ children }: { children: ReactNode }) {
  const { user, logout, hasPerm } = useAuth();
  const [collapsed, setCollapsed] = useState(false);
  const [clock, setClock] = useState(new Date());
  const [notifOpen, setNotifOpen] = useState(false);
  const [notifications, setNotifications] = useState<
    { id: number; title: string; body?: string; level: string; created_at?: string }[]
  >([]);
  const navigate = useNavigate();
  const location = useLocation();

  useEffect(() => {
    const t = setInterval(() => setClock(new Date()), 1000);
    return () => clearInterval(t);
  }, []);

  const wsConnected = useSocket((event) => {
    if (event.type === "audit" || event.type === "simulation" || event.type === "ai") {
      const d = event.data as Record<string, string | number>;
      setNotifications((n) => [
        { id: Date.now(), title: String(d.event || d.action || "Platform event"), body: String(d.resource || d.model || d.note || ""), level: "info", created_at: new Date().toISOString() },
        ...n,
      ].slice(0, 12));
    }
  });

  const items = useMemo(
    () => NAV.filter((n) => !n.perm || hasPerm(n.perm)),
    [hasPerm]
  );
  const sections = useMemo(() => {
    const out: { name: string; items: NavItem[] }[] = [];
    for (const item of items) {
      const sec = out.find((s) => s.name === item.section);
      if (sec) sec.items.push(item);
      else out.push({ name: item.section, items: [item] });
    }
    return out;
  }, [items]);

  const badge = roleBadge[user?.role || ""] || roleBadge.developer;
  const crumb = items.find((i) =>
    i.end ? location.pathname === i.to : location.pathname.startsWith(i.to)
  );

  return (
    <div className="flex h-screen overflow-hidden bg-base-950">
      {/* ---------------------------------------------------------- sidebar */}
      <aside
        className={cx("relative z-30 flex h-full shrink-0 flex-col border-r border-line bg-base-900/80 transition-all duration-300 backdrop-blur", collapsed ? "w-[68px]" : "w-[236px]")}
      >
        <div className="flex h-14 items-center gap-2.5 border-b border-line px-4">
          <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-gradient-to-br from-indigo-500 to-cyan-400 shadow-glow">
            <span className="text-sm font-black text-white">◈</span>
          </div>
          {!collapsed && (
            <div className="min-w-0">
              <div className="truncate text-sm font-bold text-slate-100">CloudPilot</div>
              <div className="text-[10px] text-slate-500">Intelligence Platform</div>
            </div>
          )}
        </div>

        <nav className="thin-scroll flex-1 overflow-y-auto px-2.5 py-3">
          {sections.map((sec) => (
            <div key={sec.name} className="mb-3">
              {!collapsed && (
                <div className="px-2 pb-1.5 pt-2 text-[10px] font-semibold uppercase tracking-[0.16em] text-slate-600">
                  {sec.name}
                </div>
              )}
              <div className="flex flex-col gap-0.5">
                {sec.items.map((item) => (
                  <NavLink
                    key={item.to}
                    to={item.to}
                    end={item.end}
                    className={({ isActive }) =>
                      cx(
                        "group relative flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-[13px] font-medium transition-all",
                        isActive
                          ? "bg-indigo-500/15 text-indigo-200"
                          : "text-slate-400 hover:bg-base-750 hover:text-slate-100"
                      )
                    }
                  >
                    {({ isActive }) => (
                      <>
                        {isActive && (
                          <motion.span
                            layoutId="nav-glow"
                            className="absolute left-0 top-1/2 h-5 w-1 -translate-y-1/2 rounded-r bg-gradient-to-b from-indigo-400 to-cyan-400"
                          />
                        )}
                        <span className={cx("w-5 text-center text-sm", isActive && "drop-shadow-[0_0_6px_rgba(129,140,248,0.8)]")}>
                          {item.icon}
                        </span>
                        {!collapsed && <span className="truncate">{item.label}</span>}
                      </>
                    )}
                  </NavLink>
                ))}
              </div>
            </div>
          ))}
        </nav>

        <div className="border-t border-line p-2.5">
          <button
            onClick={() => setCollapsed(!collapsed)}
            className="flex w-full items-center gap-2.5 rounded-lg px-2.5 py-2 text-xs text-slate-500 transition hover:bg-base-750 hover:text-slate-300"
          >
            <span className="w-5 text-center">⇤</span>
            {!collapsed && "Collapse"}
          </button>
        </div>
      </aside>

      {/* ------------------------------------------------------------- main */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="flex h-14 shrink-0 items-center gap-3 border-b border-line bg-base-900/60 px-4 backdrop-blur">
          <div className="min-w-0">
            <div className="text-sm font-semibold text-slate-200">{crumb?.label || "Console"}</div>
            <div className="flex items-center gap-1.5 text-[10px] text-slate-500">
              <span>{badge.label}</span>
              <span>·</span>
              <span className="flex items-center gap-1">
                <span className={cx("h-1.5 w-1.5 rounded-full", wsConnected ? "bg-emerald-400" : "bg-rose-500")} />
                {wsConnected ? "realtime" : "offline"}
              </span>
            </div>
          </div>

          <div className="ml-auto flex items-center gap-3">
            <div className="hidden text-right md:block">
              <div className="tabular text-xs font-semibold text-slate-300">
                {clock.toLocaleTimeString("en-US")}
              </div>
              <div className="text-[10px] text-slate-500">{clock.toLocaleDateString("en-US", { weekday: "short", month: "short", day: "numeric" })}</div>
            </div>

            <div className="relative">
              <button
                onClick={() => setNotifOpen(!notifOpen)}
                className="relative rounded-lg border border-line bg-base-850 p-2 text-sm transition hover:border-indigo-500/40"
              >
                🔔
                {notifications.length > 0 && (
                  <span className="absolute -right-1 -top-1 flex h-4 w-4 items-center justify-center rounded-full bg-rose-500 text-[9px] font-bold text-white">
                    {notifications.length}
                  </span>
                )}
              </button>
              <AnimatePresence>
                {notifOpen && (
                  <motion.div
                    initial={{ opacity: 0, y: 8, scale: 0.98 }}
                    animate={{ opacity: 1, y: 0, scale: 1 }}
                    exit={{ opacity: 0, y: 8, scale: 0.98 }}
                    className="absolute right-0 top-11 z-50 w-80 rounded-xl border border-line bg-base-850 p-2 shadow-panel"
                  >
                    <div className="px-2 py-1.5 text-[11px] font-semibold uppercase tracking-wider text-slate-500">
                      Live activity
                    </div>
                    {notifications.length === 0 ? (
                      <div className="px-2 py-4 text-center text-xs text-slate-500">No recent events</div>
                    ) : (
                      notifications.map((n) => (
                        <div key={n.id} className="rounded-lg px-2 py-2 transition hover:bg-base-750">
                          <div className="text-xs font-medium text-slate-200">{n.title}</div>
                          {n.body && <div className="mt-0.5 truncate text-[11px] text-slate-500">{n.body}</div>}
                          <div className="mt-0.5 text-[10px] text-slate-600">{timeAgo(n.created_at)}</div>
                        </div>
                      ))
                    )}
                  </motion.div>
                )}
              </AnimatePresence>
            </div>

            <button
              onClick={() => navigate("/settings")}
              className="flex items-center gap-2.5 rounded-lg border border-line bg-base-850 py-1.5 pl-1.5 pr-3 transition hover:border-indigo-500/40"
            >
              <span
                className="flex h-7 w-7 items-center justify-center rounded-md text-xs font-bold text-white"
                style={{ background: user?.avatar_color || "#6366f1" }}
              >
                {(user?.full_name || user?.username || "?").slice(0, 1).toUpperCase()}
              </span>
              <span className="hidden text-left md:block">
                <span className="block max-w-[120px] truncate text-xs font-semibold text-slate-200">
                  {user?.full_name || user?.username}
                </span>
                <span className="block text-[10px] text-slate-500">{user?.role_label || user?.role}</span>
              </span>
            </button>
            <button
              onClick={logout}
              title="Sign out"
              className="rounded-lg border border-line bg-base-850 p-2 text-sm text-slate-400 transition hover:border-rose-500/40 hover:text-rose-300"
            >
              ⎋
            </button>
          </div>
        </header>

        <main className="thin-scroll flex-1 overflow-y-auto p-4 lg:p-5">{children}</main>
      </div>
    </div>
  );
}

function cx(...parts: (string | false | undefined | null)[]) {
  return parts.filter(Boolean).join(" ");
}

export function PageHeader({
  title,
  subtitle,
  actions,
}: {
  title: ReactNode;
  subtitle?: ReactNode;
  actions?: ReactNode;
}) {
  return (
    <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
      <div>
        <h1 className="text-xl font-bold tracking-tight text-slate-50">{title}</h1>
        {subtitle && <p className="mt-0.5 text-xs text-slate-500">{subtitle}</p>}
      </div>
      {actions && <div className="flex items-center gap-2">{actions}</div>}
    </div>
  );
}

export function MetricRing({ value, label, size = 84, color }: { value: number; label: string; size?: number; color?: string }) {
  const r = (size - 10) / 2;
  const c = 2 * Math.PI * r;
  const pct = Math.max(0, Math.min(100, value));
  return (
    <div className="flex flex-col items-center gap-1">
      <div className="relative" style={{ width: size, height: size }}>
        <svg width={size} height={size} className="-rotate-90">
          <circle cx={size / 2} cy={size / 2} r={r} stroke="#1e293b" strokeWidth="7" fill="none" />
          <circle
            cx={size / 2}
            cy={size / 2}
            r={r}
            stroke={color || (pct > 85 ? "#f43f5e" : pct > 65 ? "#f59e0b" : "#34d399")}
            strokeWidth="7"
            fill="none"
            strokeLinecap="round"
            strokeDasharray={c}
            strokeDashoffset={c * (1 - pct / 100)}
            style={{ transition: "stroke-dashoffset 0.8s ease" }}
          />
        </svg>
        <div className="absolute inset-0 flex items-center justify-center">
          <span className="tabular text-sm font-bold text-slate-100">{Math.round(pct)}%</span>
        </div>
      </div>
      <span className="text-[10px] uppercase tracking-wider text-slate-500">{label}</span>
    </div>
  );
}
