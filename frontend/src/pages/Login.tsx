import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { motion } from "framer-motion";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { zodResolver } from "@hookform/resolvers/zod";
import { useAuth } from "../lib/auth";
import { useToast } from "../lib/toast";
import { Button, Field, Input } from "../components/ui";

const schema = z.object({
  username: z.string().min(1, "Username is required"),
  password: z.string().min(1, "Password is required"),
});
type Form = z.infer<typeof schema>;

const DEMO_ACCOUNTS = [
  { u: "admin", label: "Cloud Admin", desc: "Full platform control", color: "#6366f1" },
  { u: "devops", label: "DevOps Engineer", desc: "Deployments & scaling", color: "#0ea5e9" },
  { u: "sre", label: "Site Reliability", desc: "Alerts & on-call", color: "#f59e0b" },
  { u: "developer", label: "Developer", desc: "Workloads view", color: "#10b981" },
  { u: "opsmanager", label: "Ops Manager", desc: "Cost & reporting", color: "#8b5cf6" },
  { u: "researcher", label: "Researcher", desc: "ML experiments", color: "#ec4899" },
];

export default function Login() {
  const { login } = useAuth();
  const { push } = useToast();
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);
  const {
    register,
    handleSubmit,
    setValue,
    formState: { errors },
  } = useForm<Form>({ resolver: zodResolver(schema), defaultValues: { username: "admin", password: "Cloud@123" } });

  const submit = async (data: Form) => {
    setBusy(true);
    try {
      const user = await login(data.username, data.password);
      push("success", `Welcome, ${user.full_name.split(" ")[0]}!`, `Signed in as ${user.role_label}`);
      navigate("/");
    } catch (err) {
      push("error", "Login failed", (err as Error).message);
    } finally {
      setBusy(false);
    }
  };

  const quick = (u: string) => {
    setValue("username", u);
    setValue("password", "Cloud@123");
    submit({ username: u, password: "Cloud@123" });
  };

  return (
    <div className="bg-grid relative flex min-h-screen items-center justify-center bg-base-950 p-4">
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(ellipse_at_top,rgba(99,102,241,0.14),transparent_55%)]" />
      <motion.div
        initial={{ opacity: 0, y: 24 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.5 }}
        className="relative w-full max-w-md"
      >
        <div className="mb-6 text-center">
          <div className="mx-auto mb-3 flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-indigo-500 to-cyan-400 text-2xl font-black text-white shadow-glow">
            ◈
          </div>
          <h1 className="text-2xl font-bold tracking-tight text-slate-50">
            Cloud<span className="text-gradient">Pilot</span>
          </h1>
          <p className="mt-1 text-xs text-slate-500">
            Intelligent Cloud Resource Scaling · Predictive Workload Forecasting · Container Orchestration
          </p>
        </div>

        <div className="panel p-6">
          <form onSubmit={handleSubmit(submit)} className="space-y-4">
            <Field label="Username">
              <Input {...register("username")} autoFocus />
              {errors.username && <span className="mt-1 block text-[11px] text-rose-400">{errors.username.message}</span>}
            </Field>
            <Field label="Password">
              <Input type="password" {...register("password")} />
              {errors.password && <span className="mt-1 block text-[11px] text-rose-400">{errors.password.message}</span>}
            </Field>
            <Button type="submit" loading={busy} className="w-full">
              Sign in to Console
            </Button>
          </form>
        </div>

        <div className="mt-4">
          <div className="mb-2 text-center text-[10px] font-semibold uppercase tracking-[0.2em] text-slate-600">
            Demo role accounts · password <span className="font-mono text-slate-400">Cloud@123</span>
          </div>
          <div className="grid grid-cols-2 gap-2">
            {DEMO_ACCOUNTS.map((a) => (
              <motion.button
                key={a.u}
                whileHover={{ y: -2 }}
                whileTap={{ scale: 0.98 }}
                onClick={() => quick(a.u)}
                className="panel flex items-center gap-2.5 p-2.5 text-left transition hover:border-indigo-500/40"
              >
                <span
                  className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg text-xs font-bold text-white"
                  style={{ background: a.color }}
                >
                  {a.u[0].toUpperCase()}
                </span>
                <span className="min-w-0">
                  <span className="block truncate text-xs font-semibold text-slate-200">{a.label}</span>
                  <span className="block truncate text-[10px] text-slate-500">{a.desc}</span>
                </span>
              </motion.button>
            ))}
          </div>
        </div>
      </motion.div>
    </div>
  );
}
