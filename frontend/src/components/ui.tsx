import { forwardRef } from "react";
import type { ReactNode, ButtonHTMLAttributes, InputHTMLAttributes, SelectHTMLAttributes } from "react";
import { AnimatePresence, motion } from "framer-motion";
import { clamp } from "../lib/format";

export function cx(...parts: (string | false | undefined | null)[]) {
  return parts.filter(Boolean).join(" ");
}

/* ---------------------------------------------------------------- Button */
type BtnVariant = "primary" | "secondary" | "ghost" | "danger" | "outline" | "success";
interface BtnProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: BtnVariant;
  size?: "xs" | "sm" | "md";
  loading?: boolean;
}

const btnStyles: Record<BtnVariant, string> = {
  primary:
    "bg-gradient-to-r from-indigo-500 to-violet-500 text-white shadow-glow hover:from-indigo-400 hover:to-violet-400 border border-indigo-400/30",
  secondary: "bg-base-750 text-slate-200 hover:bg-base-700 border border-line",
  ghost: "text-slate-300 hover:bg-base-750 hover:text-white border border-transparent",
  danger: "bg-rose-500/90 text-white hover:bg-rose-500 border border-rose-400/40",
  success: "bg-emerald-500/90 text-white hover:bg-emerald-500 border border-emerald-400/40",
  outline: "border border-line text-slate-300 hover:border-indigo-500/50 hover:text-white bg-transparent",
};

const btnSizes = {
  xs: "px-2 py-1 text-[11px] rounded-md",
  sm: "px-2.5 py-1.5 text-xs rounded-lg",
  md: "px-4 py-2 text-sm rounded-lg",
};

export function Button({
  variant = "primary",
  size = "md",
  loading,
  className,
  children,
  disabled,
  ...rest
}: BtnProps) {
  return (
    <button
      className={cx(
        "inline-flex items-center justify-center gap-1.5 font-semibold transition-all duration-150 active:scale-[0.98] disabled:cursor-not-allowed disabled:opacity-50",
        btnStyles[variant],
        btnSizes[size],
        className
      )}
      disabled={disabled || loading}
      {...rest}
    >
      {loading && <Spinner className="h-3.5 w-3.5" />}
      {children}
    </button>
  );
}

/* ------------------------------------------------------------------ Card */
export function Card({
  title,
  subtitle,
  actions,
  children,
  className,
  pad = true,
}: {
  title?: ReactNode;
  subtitle?: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
  className?: string;
  pad?: boolean;
}) {
  return (
    <div className={cx("panel", className)}>
      {(title || actions) && (
        <div className="flex items-center justify-between border-b border-line/70 px-4 py-3">
          <div>
            <div className="text-sm font-semibold text-slate-100">{title}</div>
            {subtitle && <div className="mt-0.5 text-[11px] text-slate-500">{subtitle}</div>}
          </div>
          {actions && <div className="flex items-center gap-2">{actions}</div>}
        </div>
      )}
      <div className={pad ? "p-4" : ""}>{children}</div>
    </div>
  );
}

/* ------------------------------------------------------------------ Badge */
const badgeTones: Record<string, string> = {
  green: "bg-emerald-500/10 text-emerald-300 border-emerald-500/30",
  red: "bg-rose-500/10 text-rose-300 border-rose-500/30",
  amber: "bg-amber-500/10 text-amber-300 border-amber-500/30",
  blue: "bg-sky-500/10 text-sky-300 border-sky-500/30",
  violet: "bg-violet-500/10 text-violet-300 border-violet-500/30",
  cyan: "bg-cyan-500/10 text-cyan-300 border-cyan-500/30",
  slate: "bg-slate-500/10 text-slate-300 border-slate-500/30",
  pink: "bg-pink-500/10 text-pink-300 border-pink-500/30",
};

export function Badge({
  tone = "slate",
  dot,
  children,
  className,
}: {
  tone?: string;
  dot?: boolean;
  children: ReactNode;
  className?: string;
}) {
  return (
    <span
      className={cx(
        "inline-flex items-center gap-1.5 rounded-md border px-2 py-0.5 text-[11px] font-medium whitespace-nowrap",
        badgeTones[tone] || badgeTones.slate,
        className
      )}
    >
      {dot && <span className="h-1.5 w-1.5 rounded-full bg-current" />}
      {children}
    </span>
  );
}

/* -------------------------------------------------------------- StatusBadge */
const statusTones: Record<string, string> = {
  Healthy: "green", Running: "green", Ready: "green", Active: "green", Available: "green",
  Connected: "green", completed: "green", Succeeded: "green", success: "green", ok: "green",
  Degraded: "amber", Pending: "amber", Warning: "amber", warn: "amber",
  Progressing: "blue", acknowledged: "amber", training: "blue", running: "blue",
  CrashLoopBackOff: "red", NotReady: "red", Unavailable: "red", Error: "red", Failed: "red",
  critical: "red", error: "red", failed: "red", Unhealthy: "red", escalated: "pink",
  open: "amber", high: "red", medium: "amber", low: "blue",
  disconnected: "slate", Terminated: "slate", Waiting: "blue", stopped: "slate",
  resolved: "green", SchedulingDisabled: "amber", ready: "slate", trained: "green",
};

export function StatusBadge({ status, className }: { status?: string; className?: string }) {
  const key = (status || "").toLowerCase();
  let tone = "slate";
  for (const [k, v] of Object.entries(statusTones)) {
    if (key === k.toLowerCase()) {
      tone = v;
      break;
    }
  }
  return (
    <Badge tone={tone} dot className={className}>
      {status || "—"}
    </Badge>
  );
}

/* ----------------------------------------------------------------- Inputs */
export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(
  (props, ref) => <input ref={ref} {...props} className={cx("input-base", props.className)} />
);
Input.displayName = "Input";

export function Textarea(props: React.TextareaHTMLAttributes<HTMLTextAreaElement>) {
  return <textarea {...props} className={cx("input-base min-h-[80px] resize-y", props.className)} />;
}

export function Select(props: SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <select {...props} className={cx("input-base appearance-none pr-8", props.className)}>
      {props.children}
    </select>
  );
}

export function Field({ label, children, hint }: { label: string; children: ReactNode; hint?: string }) {
  return (
    <label className="block">
      <span className="mb-1.5 block text-xs font-medium text-slate-400">{label}</span>
      {children}
      {hint && <span className="mt-1 block text-[11px] text-slate-500">{hint}</span>}
    </label>
  );
}

/* ------------------------------------------------------------------ Modal */
export function Modal({
  open,
  onClose,
  title,
  children,
  wide,
}: {
  open: boolean;
  onClose: () => void;
  title: ReactNode;
  children: ReactNode;
  wide?: boolean;
}) {
  return (
    <AnimatePresence>
      {open && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          className="fixed inset-0 z-50 flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm"
          onClick={onClose}
        >
          <motion.div
            initial={{ opacity: 0, y: 24, scale: 0.97 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 24, scale: 0.97 }}
            transition={{ type: "spring", damping: 26, stiffness: 320 }}
            className={cx(
              "panel w-full overflow-hidden border-line bg-base-850 shadow-glow",
              wide ? "max-w-3xl" : "max-w-md"
            )}
            onClick={(e) => e.stopPropagation()}
          >
            <div className="flex items-center justify-between border-b border-line px-5 py-3.5">
              <h3 className="text-sm font-semibold text-slate-100">{title}</h3>
              <button
                onClick={onClose}
                className="rounded-md p-1 text-slate-400 transition hover:bg-base-700 hover:text-white"
              >
                ✕
              </button>
            </div>
            <div className="max-h-[75vh] overflow-y-auto p-5">{children}</div>
          </motion.div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}

/* ------------------------------------------------------------------- Tabs */
export function Tabs({
  tabs,
  active,
  onChange,
}: {
  tabs: { key: string; label: string; count?: number }[];
  active: string;
  onChange: (key: string) => void;
}) {
  return (
    <div className="flex gap-1 overflow-x-auto rounded-lg border border-line bg-base-850 p-1">
      {tabs.map((t) => (
        <button
          key={t.key}
          onClick={() => onChange(t.key)}
          className={cx(
            "flex items-center gap-1.5 whitespace-nowrap rounded-md px-3 py-1.5 text-xs font-medium transition",
            active === t.key
              ? "bg-indigo-500/20 text-indigo-200 shadow-[inset_0_0_0_1px_rgba(99,102,241,0.4)]"
              : "text-slate-400 hover:text-slate-200"
          )}
        >
          {t.label}
          {t.count !== undefined && (
            <span className="rounded bg-base-700 px-1.5 text-[10px] text-slate-300">{t.count}</span>
          )}
        </button>
      ))}
    </div>
  );
}

/* ---------------------------------------------------------------- Spinner */
export function Spinner({ className }: { className?: string }) {
  return (
    <svg className={cx("animate-spin", className)} viewBox="0 0 24 24" fill="none">
      <circle cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="3" opacity="0.2" />
      <path d="M22 12a10 10 0 0 0-10-10" stroke="currentColor" strokeWidth="3" strokeLinecap="round" />
    </svg>
  );
}

export function Loading({ label = "Loading…" }: { label?: string }) {
  return (
    <div className="flex flex-col items-center justify-center gap-3 py-14 text-slate-500">
      <Spinner className="h-7 w-7 text-indigo-400" />
      <span className="text-xs">{label}</span>
    </div>
  );
}

export function EmptyState({ icon = "🗂️", title, message }: { icon?: string; title: string; message?: string }) {
  return (
    <div className="flex flex-col items-center justify-center gap-2 py-14 text-center">
      <div className="text-3xl opacity-70">{icon}</div>
      <div className="text-sm font-medium text-slate-300">{title}</div>
      {message && <div className="max-w-sm text-xs text-slate-500">{message}</div>}
    </div>
  );
}

export function Skeleton({ className }: { className?: string }) {
  return <div className={cx("skeleton", className)} />;
}

/* ----------------------------------------------------------------- Switch */
export function Switch({
  checked,
  onChange,
  disabled,
}: {
  checked: boolean;
  onChange: (v: boolean) => void;
  disabled?: boolean;
}) {
  return (
    <button
      type="button"
      disabled={disabled}
      onClick={() => onChange(!checked)}
      className={cx(
        "relative h-5.5 h-[22px] w-[40px] rounded-full transition-colors",
        checked ? "bg-indigo-500" : "bg-base-700",
        disabled && "opacity-40"
      )}
    >
      <span
        className={cx(
          "absolute top-[3px] h-4 w-4 rounded-full bg-white transition-all",
          checked ? "left-[20px]" : "left-[3px]"
        )}
      />
    </button>
  );
}

/* --------------------------------------------------------------- Progress */
export function Progress({
  value,
  max = 100,
  tone,
  className,
  showLabel,
}: {
  value: number;
  max?: number;
  tone?: "auto" | "cyan";
  className?: string;
  showLabel?: boolean;
}) {
  const pct = clamp((value / max) * 100);
  const color =
    tone === "cyan"
      ? "from-cyan-500 to-sky-400"
      : pct > 85
        ? "from-rose-500 to-red-400"
        : pct > 65
          ? "from-amber-500 to-orange-400"
          : "from-emerald-500 to-teal-400";
  return (
    <div className={cx("flex items-center gap-2", className)}>
      <div className="h-1.5 w-full overflow-hidden rounded-full bg-base-700/80">
        <div
          className={cx("h-full rounded-full bg-gradient-to-r transition-all duration-700", color)}
          style={{ width: `${pct}%` }}
        />
      </div>
      {showLabel && <span className="tabular w-10 text-right text-[11px] text-slate-400">{Math.round(pct)}%</span>}
    </div>
  );
}

/* -------------------------------------------------------------- StatCard */
export function StatCard({
  icon,
  label,
  value,
  sub,
  delta,
  deltaUp,
  spark,
}: {
  icon?: ReactNode;
  label: string;
  value: ReactNode;
  sub?: ReactNode;
  delta?: string;
  deltaUp?: boolean;
  spark?: number[];
}) {
  return (
    <motion.div
      whileHover={{ y: -2 }}
      className="panel group relative overflow-hidden p-4 transition-colors hover:border-indigo-500/30"
    >
      {spark && spark.length > 1 && (
        <Sparkline data={spark} className="absolute right-3 bottom-3 h-8 w-20 opacity-40" />
      )}
      <div className="flex items-center justify-between">
        <span className="text-[11px] font-medium uppercase tracking-wider text-slate-500">{label}</span>
        {icon && <span className="text-lg opacity-80">{icon}</span>}
      </div>
      <div className="mt-1.5 flex items-baseline gap-2">
        <span className="tabular text-2xl font-bold text-slate-50">{value}</span>
        {delta && (
          <span
            className={cx(
              "text-[11px] font-semibold",
              deltaUp === undefined ? "text-slate-400" : deltaUp ? "text-emerald-400" : "text-rose-400"
            )}
          >
            {delta}
          </span>
        )}
      </div>
      {sub && <div className="mt-1 text-[11px] text-slate-500">{sub}</div>}
    </motion.div>
  );
}

/* ------------------------------------------------------------- Sparkline */
import { Area, AreaChart, ResponsiveContainer } from "recharts";

export function Sparkline({ data, className, color = "#818cf8" }: { data: number[]; className?: string; color?: string }) {
  const points = data.map((v, i) => ({ i, v }));
  return (
    <div className={cx("pointer-events-none", className)}>
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={points} margin={{ top: 2, right: 0, bottom: 2, left: 0 }}>
          <defs>
            <linearGradient id={`spark-${color.replace("#", "")}`} x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor={color} stopOpacity={0.5} />
              <stop offset="100%" stopColor={color} stopOpacity={0} />
            </linearGradient>
          </defs>
          <Area
            type="monotone"
            dataKey="v"
            stroke={color}
            strokeWidth={1.5}
            fill={`url(#spark-${color.replace("#", "")})`}
            isAnimationActive={false}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
