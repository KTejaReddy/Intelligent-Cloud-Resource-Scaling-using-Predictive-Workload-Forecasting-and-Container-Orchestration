import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { api } from "../lib/api";
import type { Namespace } from "../types";
import { useAuth } from "../lib/auth";
import { useToast } from "../lib/toast";
import { Badge, Button, Card, EmptyState, Loading, StatusBadge } from "../components/ui";
import { PageHeader } from "../components/Shell";
import { fmtNum } from "../lib/format";

export default function Namespaces() {
  const { hasPerm } = useAuth();
  const canManage = hasPerm("namespaces.manage");
  const { push } = useToast();
  const qc = useQueryClient();

  const { data, isLoading } = useQuery({
    queryKey: ["namespaces"],
    queryFn: () => api.get<{ items: Namespace[] }>("/api/namespaces"),
    refetchInterval: 15000,
  });

  const deleteMut = useMutation({
    mutationFn: (id: number) => api.del(`/api/namespaces/${id}`),
    onSuccess: (_, id) => {
      push("success", "Namespace deleted", `#${id} removed`);
      qc.invalidateQueries({ queryKey: ["namespaces"] });
    },
  });

  if (isLoading) return <Loading />;
  const items = data?.items || [];
  const clusters = new Map<number, { name: string; pods: number }>();
  items.forEach((n) => {
    const c = clusters.get(n.cluster_id) || { name: n.cluster_name || `#${n.cluster_id}`, pods: 0 };
    c.pods += n.pods || 0;
    clusters.set(n.cluster_id, c);
  });

  return (
    <div className="space-y-4">
      <PageHeader title="🗂️ Namespaces" subtitle={`${items.length} namespaces across ${clusters.size} clusters`} />
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4">
        {items.length === 0 && <div className="col-span-full"><EmptyState title="No namespaces" /></div>}
        {items.map((n) => (
          <div key={n.id} className="panel group p-4 transition hover:border-indigo-500/30">
            <div className="flex items-start justify-between">
              <div>
                <div className="font-semibold text-slate-100">{n.name}</div>
                <div className="mt-0.5 text-[10px] text-slate-500">{n.cluster_name || `Cluster #${n.cluster_id}`}</div>
              </div>
              <StatusBadge status={n.status} />
            </div>
            <div className="mt-3 grid grid-cols-3 gap-2 text-center">
              <div className="rounded-lg border border-line bg-base-850 py-2">
                <div className="tabular text-sm font-bold text-slate-100">{fmtNum(n.pods)}</div>
                <div className="text-[9px] uppercase tracking-wider text-slate-500">Pods</div>
              </div>
              <div className="rounded-lg border border-line bg-base-850 py-2">
                <div className="tabular text-sm font-bold text-slate-100">{fmtNum(n.deployments)}</div>
                <div className="text-[9px] uppercase tracking-wider text-slate-500">Deploys</div>
              </div>
              <div className="rounded-lg border border-line bg-base-850 py-2">
                <div className="tabular text-sm font-bold text-slate-100">{fmtNum(n.services)}</div>
                <div className="text-[9px] uppercase tracking-wider text-slate-500">Svc</div>
              </div>
            </div>
            <div className="mt-3 flex items-center justify-between">
              <div className="flex gap-1.5">
                {Object.entries(n.labels || {}).map(([k, v]) => (
                  <Badge key={k} tone="slate">{k}={String(v)}</Badge>
                ))}
              </div>
              {canManage && (
                <Button size="xs" variant="danger" onClick={() => deleteMut.mutate(n.id)}>✕</Button>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
