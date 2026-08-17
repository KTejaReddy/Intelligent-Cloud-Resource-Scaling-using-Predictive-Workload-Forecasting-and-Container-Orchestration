import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../lib/api";
import { useAuth } from "../lib/auth";
import { useToast } from "../lib/toast";
import { Badge, Button, Card, Field, Input, Loading, Select, Switch } from "../components/ui";
import { PageHeader } from "../components/Shell";
import { timeAgo } from "../lib/format";

interface SettingsData {
  settings: Record<string, unknown>;
  profile: {
    full_name: string; email: string; username: string; role: string;
    avatar_color: string; preferences: Record<string, unknown>;
  };
}

export default function Settings() {
  const { user, hasPerm, refresh } = useAuth();
  const { push } = useToast();
  const qc = useQueryClient();
  const canManage = hasPerm("settings.manage");
  const [saving, setSaving] = useState(false);

  const { data, isLoading } = useQuery({
    queryKey: ["settings"],
    queryFn: () => api.get<SettingsData>("/api/settings"),
  });

  const [form, setForm] = useState<Record<string, string>>({});

  const saveMut = useMutation({
    mutationFn: (body: Record<string, unknown>) => api.patch("/api/settings", body),
    onMutate: () => setSaving(true),
    onSettled: () => setSaving(false),
    onSuccess: () => { push("success", "Settings saved", "Configuration updated"); qc.invalidateQueries({ queryKey: ["settings"] }); refresh(); },
    onError: (e) => push("error", "Save failed", (e as Error).message),
  });

  const passwordMut = useMutation({
    mutationFn: (body: { old_password: string; new_password: string }) => api.post("/api/auth/change-password", body),
    onSuccess: () => push("success", "Password changed", "Use your new password next login"),
    onError: (e) => push("error", "Change failed", (e as Error).message),
  });

  const apiKeys = useQuery({
    queryKey: ["api-keys"],
    queryFn: () => api.get<{ id: number; name: string; prefix: string; scopes: string[]; revoked: boolean; last_used?: string; created_at?: string }[]>("/api/auth/api-keys"),
  });

  const [pw, setPw] = useState({ old_password: "", new_password: "" });
  const [keyName, setKeyName] = useState("");

  const createKeyMut = useMutation({
    mutationFn: () => api.post<{ key: string; name: string }>("/api/auth/api-keys", { name: keyName }),
    onSuccess: (r) => {
      push("success", "API key created", `Copy now: ${r.key}`);
      setKeyName("");
      qc.invalidateQueries({ queryKey: ["api-keys"] });
    },
  });

  const revokeKeyMut = useMutation({
    mutationFn: (id: number) => api.del(`/api/auth/api-keys/${id}`),
    onSuccess: () => { push("info", "Key revoked"); qc.invalidateQueries({ queryKey: ["api-keys"] }); },
  });

  if (isLoading) return <Loading label="Loading settings…" />;
  const s = data?.settings || {};
  const p = data?.profile;

  const textFields: { key: string; label: string; type?: string }[] = [
    { key: "platform_name", label: "Platform name" },
    { key: "cost_currency", label: "Cost currency" },
    { key: "forecast_refresh_minutes", label: "Forecast refresh (minutes)", type: "number" },
    { key: "log_retention_days", label: "Log retention (days)", type: "number" },
    { key: "scaling_grace_period", label: "Scaling grace period (s)", type: "number" },
    { key: "reserved_percent", label: "Reserved instance commitment (%)", type: "number" },
    { key: "alert_webhook", label: "Alert webhook URL" },
  ];

  return (
    <div className="space-y-4">
      <PageHeader title="⚙️ Settings" subtitle="Platform configuration, profile, API keys & security" />

      <div className="grid gap-4 xl:grid-cols-3">
        <Card title="Profile" subtitle="Identity & role">
          <div className="flex items-center gap-3">
            <span
              className="flex h-12 w-12 items-center justify-center rounded-xl text-lg font-bold text-white"
              style={{ background: p?.avatar_color || user?.avatar_color || "#6366f1" }}
            >
              {(p?.full_name || user?.full_name || "?").slice(0, 1).toUpperCase()}
            </span>
            <div>
              <div className="text-sm font-semibold text-slate-100">{p?.full_name || user?.full_name}</div>
              <div className="text-[11px] text-slate-500">{p?.email}</div>
            </div>
          </div>
          <div className="mt-4 space-y-2 text-xs">
            <Row k="Username" v={p?.username || user?.username} />
            <Row k="Role" v={p?.role || user?.role} />
            <Row k="Permissions" v={`${user?.permissions?.length || 0} granted`} />
            <Row k="Last login" v={timeAgo(user?.last_login)} />
          </div>
          <div className="mt-4 flex flex-wrap gap-1.5">
            {user?.permissions?.slice(0, 14).map((perm) => (
              <Badge key={perm} tone="slate">{perm.split(".")[0]}.{perm.split(".")[1]}</Badge>
            ))}
          </div>
        </Card>

        <Card title="Platform Settings" subtitle={canManage ? "Persisted to backend" : "Read-only for your role"}>
          <div className="space-y-3">
            {textFields.map((f) => (
              <Field key={f.key} label={f.label}>
                <Input
                  type={f.type}
                  disabled={!canManage}
                  defaultValue={String(s[f.key] ?? "")}
                  onChange={(e) => setForm({ ...form, [f.key]: e.target.value })}
                />
              </Field>
            ))}
            <div className="flex items-center justify-between rounded-lg border border-line bg-base-850 px-3 py-2.5">
              <span className="text-xs text-slate-400">Spot instance pool enabled</span>
              <Switch checked={Boolean(s.spot_enabled)} disabled={!canManage} onChange={(v) => saveMut.mutate({ spot_enabled: v })} />
            </div>
            <Button
              disabled={!canManage || Object.keys(form).length === 0}
              loading={saving}
              onClick={() => saveMut.mutate(form)}
              className="w-full"
            >
              Save settings
            </Button>
          </div>
        </Card>

        <div className="space-y-4">
          <Card title="Change Password" subtitle="JWT session refresh required">
            <div className="space-y-3">
              <Field label="Current password">
                <Input type="password" value={pw.old_password} onChange={(e) => setPw({ ...pw, old_password: e.target.value })} />
              </Field>
              <Field label="New password" hint="Min 8 characters">
                <Input type="password" value={pw.new_password} onChange={(e) => setPw({ ...pw, new_password: e.target.value })} />
              </Field>
              <Button
                variant="outline"
                className="w-full"
                disabled={pw.new_password.length < 8}
                loading={passwordMut.isPending}
                onClick={() => passwordMut.mutate(pw)}
              >
                Update password
              </Button>
            </div>
          </Card>

          <Card title="API Keys" subtitle="For programmatic access">
            <div className="space-y-2">
              {(apiKeys.data || []).map((k) => (
                <div key={k.id} className="flex items-center gap-2 rounded-lg border border-line bg-base-850 px-3 py-2">
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center gap-2">
                      <span className="truncate text-xs font-medium text-slate-200">{k.name}</span>
                      {k.revoked && <Badge tone="red">revoked</Badge>}
                    </div>
                    <div className="text-[10px] text-slate-500">
                      {k.prefix}•••••• · {k.scopes.length} scopes · {k.last_used ? `last used ${timeAgo(k.last_used)}` : "never used"}
                    </div>
                  </div>
                  {!k.revoked && (
                    <Button size="xs" variant="danger" onClick={() => revokeKeyMut.mutate(k.id)}>Revoke</Button>
                  )}
                </div>
              ))}
              <div className="flex gap-2">
                <Input value={keyName} onChange={(e) => setKeyName(e.target.value)} placeholder="New key name…" />
                <Button size="sm" variant="outline" disabled={!keyName} loading={createKeyMut.isPending} onClick={() => createKeyMut.mutate()}>
                  Create
                </Button>
              </div>
            </div>
          </Card>
        </div>
      </div>
    </div>
  );
}

function Row({ k, v }: { k: string; v?: string }) {
  return (
    <div className="flex justify-between">
      <span className="text-slate-500">{k}</span>
      <span className="font-medium text-slate-200">{v || "—"}</span>
    </div>
  );
}
