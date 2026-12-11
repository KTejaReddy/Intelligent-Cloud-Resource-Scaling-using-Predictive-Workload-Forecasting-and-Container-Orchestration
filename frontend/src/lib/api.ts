import type { LoginResponse } from "../types";

const TOKEN_KEY = "cloudpilot_token";
const IS_DEMO = import.meta.env.VITE_DEMO_MODE === "true";

const DEMO_USER = {
  id: 1,
  username: "admin",
  name: "Aarav (Demo Cloud Admin)",
  role: "admin",
  permissions: ["*"],
};

const DEMO_CLUSTERS = [
  { id: 1, name: "dev-aws-eu-15", provider: "aws", region: "eu-west-1", k8s_version: "v1.29.6", status: "Healthy", nodes: 30, cpu_pct: 38, mem_pct: 53, monthly_cost: 4347 },
  { id: 2, name: "prod-aws-ap-1", provider: "aws", region: "ap-southeast-1", k8s_version: "v1.31.1", status: "Healthy", nodes: 30, cpu_pct: 37, mem_pct: 88, monthly_cost: 4298 },
  { id: 3, name: "prod-azure-westeurope-2", provider: "azure", region: "westeurope", k8s_version: "v1.31.1", status: "Healthy", nodes: 32, cpu_pct: 46, mem_pct: 88, monthly_cost: 6915 },
  { id: 4, name: "dr-azure-centralindia-16", provider: "azure", region: "centralindia", k8s_version: "v1.30.2", status: "Healthy", nodes: 31, cpu_pct: 53, mem_pct: 38, monthly_cost: 5487 },
  { id: 5, name: "prod-gcp-asia-3", provider: "gcp", region: "asia-south1", k8s_version: "v1.28.10", status: "Healthy", nodes: 24, cpu_pct: 34, mem_pct: 30, monthly_cost: 5051 },
  { id: 6, name: "dev-onprem-dc-14", provider: "onprem", region: "dc-1", k8s_version: "v1.29.6", status: "Degraded", nodes: 30, cpu_pct: 74, mem_pct: 44, monthly_cost: 1278 },
];

function demoResponse<T>(path: string, options: RequestInit): T {
  const clean = path.split("?")[0];
  if (clean === "/api/auth/login") {
    setToken("demo-static-token");
    return { access_token: "demo-static-token", user: DEMO_USER } as unknown as T;
  }
  if (clean === "/api/auth/me") {
    if (!getToken()) setToken("demo-static-token");
    return DEMO_USER as unknown as T;
  }
  if (clean === "/api/auth/users") return [DEMO_USER] as unknown as T;
  if (clean === "/api/clusters") {
    return { items: DEMO_CLUSTERS, meta: { total: DEMO_CLUSTERS.length, pages: 1, page: 1, page_size: 20 } } as unknown as T;
  }
  if (clean.startsWith("/api/clusters/")) {
    return { ...DEMO_CLUSTERS[0], nodes_list: [], deployments: [] } as unknown as T;
  }
  if (clean === "/api/topology" || clean === "/api/infrastructure/map") {
    return {
      nodes: DEMO_CLUSTERS.map((c, idx) => ({ id: `cluster-${c.id}`, label: c.name, type: "cluster", status: c.status, x: (idx % 3) * 260, y: Math.floor(idx / 3) * 160 })),
      edges: [],
    } as unknown as T;
  }
  if (clean === "/api/dashboard/overview" || clean === "/api/overview") {
    return {
      role_dashboard: "overview",
      stats: {
        clusters: 6,
        healthy_clusters: 5,
        unavailable_clusters: 0,
        clusters_healthy: 5,
        clusters_degraded: 1,
        nodes: 177,
        pods: 1420,
        pods_running: 1402,
        deployments: 84,
        avg_cpu: 47,
        avg_mem: 56,
        cpu_usage: 47,
        mem_usage: 56,
        system_health: 92,
        monthly_cost: 27376,
        alerts_open: 2,
        open_alerts: 2,
        critical_alerts: 0,
        high_alerts: 1,
      },
      node_status_distribution: [
        { name: "Ready", value: 168, color: "#10b981" },
        { name: "Degraded", value: 9, color: "#f59e0b" },
      ],
      provider_distribution: [
        { name: "AWS", value: 60, color: "#818cf8" },
        { name: "Azure", value: 63, color: "#22d3ee" },
        { name: "GCP", value: 24, color: "#34d399" },
        { name: "On-Prem", value: 30, color: "#f472b6" },
      ],
      deployment_health: {
        available: 78,
        progressing: 4,
        degraded: 2,
      },
      recent_scaling: [
        { id: 1, deployment: "api-gateway", cluster: "prod-aws-ap-1", from_replicas: 4, to_replicas: 6, reason: "Predictive peak forecast (Sample)", created_at: "2026-11-15T10:00:00Z" },
      ],
      recent_alerts: [
        { id: 1, title: "Elevated memory on dev-onprem-dc-14 (Sample)", severity: "warning", status: "open", created_at: "2026-11-15T09:45:00Z" },
      ],
      provider_breakdown: [
        { name: "AWS", value: 2 },
        { name: "Azure", value: 2 },
        { name: "GCP", value: 1 },
        { name: "On-Prem", value: 1 },
      ],
      demo_mode: true,
    } as unknown as T;
  }
  if (clean === "/api/cost/overview") {
    return { monthly_total: 27376, potential_savings: 4120, idle_spend: 1840, efficiency_score: 82 } as unknown as T;
  }
  if (clean === "/api/scaling/stats") {
    return { total: 48, scale_ups: 29, scale_downs: 19, predictive_share: 78, avg_confidence: 0.89, by_model: [{ name: "Prophet", value: 22 }, { name: "XGBoost", value: 26 }] } as unknown as T;
  }
  if (clean.includes("/stats")) {
    return { status: [{ name: "Healthy", value: 5 }, { name: "Degraded", value: 1 }], health: [], by_action: [], by_user: [] } as unknown as T;
  }
  if (options.method && options.method !== "GET") {
    throw new ApiError(400, "Static demo mode: scaling and mutation actions are disabled without the backend.");
  }
  return { items: [], meta: { total: 0, pages: 1, page: 1, page_size: 20 }, series: [], points: [], sources: [] } as unknown as T;
}

export const getToken = () => localStorage.getItem(TOKEN_KEY);
export const setToken = (t: string) => localStorage.setItem(TOKEN_KEY, t);
export const clearToken = () => localStorage.removeItem(TOKEN_KEY);

export class ApiError extends Error {
  status: number;
  detail: string;
  constructor(status: number, detail: string) {
    super(detail);
    this.status = status;
    this.detail = detail;
  }
}

async function request<T>(path: string, options: RequestInit = {}, raw = false): Promise<T> {
  if (IS_DEMO) {
    return demoResponse<T>(path, options);
  }
  const token = getToken();
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };
  if (token) headers.Authorization = `Bearer ${token}`;

  const res = await fetch(path, { ...options, headers });
  if (res.status === 401 && !path.includes("/login")) {
    clearToken();
    if (!location.pathname.startsWith("/login")) location.href = "/login";
    throw new ApiError(401, "Session expired");
  }
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      detail = body.detail || detail;
    } catch {
      /* ignore */
    }
    throw new ApiError(res.status, detail);
  }
  if (raw) return res as unknown as T;
  return (await res.json()) as T;
}

export const api = {
  get: <T>(path: string) => request<T>(path),
  post: <T>(path: string, body?: unknown) =>
    request<T>(path, { method: "POST", body: JSON.stringify(body ?? {}) }),
  patch: <T>(path: string, body?: unknown) =>
    request<T>(path, { method: "PATCH", body: JSON.stringify(body ?? {}) }),
  put: <T>(path: string, body?: unknown) =>
    request<T>(path, { method: "PUT", body: JSON.stringify(body ?? {}) }),
  del: <T>(path: string) => request<T>(path, { method: "DELETE" }),
  raw: <T>(path: string) => request<T>(path, {}, true),
};

export async function login(username: string, password: string): Promise<LoginResponse> {
  const data = await request<LoginResponse>("/api/auth/login", {
    method: "POST",
    body: JSON.stringify({ username, password }),
  });
  setToken(data.access_token);
  return data;
}

export function wsUrl(path = "/api/metrics/ws/events"): string {
  const proto = location.protocol === "https:" ? "wss" : "ws";
  return `${proto}://${location.host}${path}`;
}
