import { createContext, useCallback, useContext, useState } from "react";
import type { ReactNode } from "react";
import { AnimatePresence, motion } from "framer-motion";

type ToastKind = "success" | "error" | "info";
interface Toast {
  id: number;
  kind: ToastKind;
  title: string;
  message?: string;
}

const ToastContext = createContext<{
  push: (kind: ToastKind, title: string, message?: string) => void;
}>({ push: () => {} });

export function ToastProvider({ children }: { children: ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);

  const push = useCallback((kind: ToastKind, title: string, message?: string) => {
    const id = Date.now() + Math.random();
    setToasts((t) => [...t, { id, kind, title, message }]);
    setTimeout(() => setToasts((t) => t.filter((x) => x.id !== id)), 4500);
  }, []);

  const icons: Record<ToastKind, string> = { success: "✅", error: "⛔", info: "ℹ️" };
  const borders: Record<ToastKind, string> = {
    success: "border-emerald-500/50",
    error: "border-rose-500/50",
    info: "border-indigo-500/50",
  };

  return (
    <ToastContext.Provider value={{ push }}>
      {children}
      <div className="pointer-events-none fixed right-4 top-4 z-[100] flex w-80 flex-col gap-2">
        <AnimatePresence>
          {toasts.map((t) => (
            <motion.div
              key={t.id}
              initial={{ opacity: 0, x: 60, scale: 0.95 }}
              animate={{ opacity: 1, x: 0, scale: 1 }}
              exit={{ opacity: 0, x: 60, scale: 0.95 }}
              className={`pointer-events-auto rounded-xl border bg-base-800/95 p-3 shadow-panel backdrop-blur ${borders[t.kind]}`}
            >
              <div className="flex items-start gap-2.5">
                <span className="mt-0.5 text-sm">{icons[t.kind]}</span>
                <div>
                  <div className="text-sm font-semibold text-slate-100">{t.title}</div>
                  {t.message && <div className="mt-0.5 text-xs text-slate-400">{t.message}</div>}
                </div>
              </div>
            </motion.div>
          ))}
        </AnimatePresence>
      </div>
    </ToastContext.Provider>
  );
}

export function useToast() {
  return useContext(ToastContext);
}
