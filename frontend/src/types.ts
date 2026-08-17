// CloudPilot platform API types (mirrors the FastAPI backend contracts)

export interface Meta {
  page: number;
  page_size: number;
  total: number;
  pages: number;
}

export interface Page<T> {
  items: T[];
  meta: Meta;
}

export interface User {
  id: number;
  username: string;
  email: string;
  full_name: string;
  role: string;
  role_label?: string;
  permissions?: string[];
  avatar_color?: string;
  dashboard?: string;
  last_login?: string | null;
}

export interface LoginResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface Cluster {
  id: number;
  name: string;
  provider: string;
  region: string;
  version: string;
  status: string;
  node_count: number;
  cpu_total: number;
  mem_total: number;
  cpu_usage: number;
  mem_usage: number;
  disk_usage: number;
  net_in: number;
  net_out: number;
  cost_monthly: number;
  api_endpoint?: string;
  created_at?: string;
}

export interface Node {
  id: number;
  cluster_id: number;
  name: string;
  provider: string;
  instance_type: string;
  region: string;
  zone?: string;
  cpu_cores: number;
  mem_total_gb: number;
  status: string;
  cpu_usage: number;
  mem_usage: number;
  disk_usage: number;
  net_in: number;
  net_out: number;
  kubelet_version?: string;
  os_image?: string;
  cost_monthly: number;
  cordoned?: boolean;
  pod_count?: number;
  live_status?: string;
  labels?: Record<string, string>;
  taints?: { key?: string; effect?: string; value?: string }[];
}

export interface Pod {
  id: number;
  cluster_id: number;
  namespace_id: number;
  node_id: number | null;
  deployment_id?: number | null;
  name: string;
  image: string;
  status: string;
  phase: string;
  restarts: number;
  qos: string;
  cpu_usage: number;
  mem_usage: number;
  cpu_requests: number;
  mem_requests: number;
  namespace?: string;
  node?: string | null;
  live_status?: string;
  created_at?: string;
}

export interface Container {
  id: number;
  pod_id: number;
  name: string;
  image: string;
  status: string;
  health: string;
  restarts: number;
  cpu_usage: number;
  mem_usage: number;
  cpu_limits?: number;
  mem_limits?: number;
  pod_name?: string;
}

export interface Deployment {
  id: number;
  cluster_id: number;
  namespace_id: number;
  name: string;
  image: string;
  strategy: string;
  replicas: number;
  ready: number;
  available: number;
  updated: number;
  status: string;
  cpu_requests: number;
  mem_requests: number;
  cpu_limits: number;
  mem_limits: number;
  min_replicas: number;
  max_replicas: number;
  target_cpu: number;
  target_mem: number;
  scaling_enabled: boolean;
  namespace?: string;
  cluster?: string;
  cpu_util?: number;
}

export interface Namespace {
  id: number;
  cluster_id: number;
  name: string;
  status: string;
  pod_count: number;
  pods?: number;
  deployments?: number;
  services?: number;
  cluster_name?: string;
  labels?: Record<string, string>;
}

export interface Service {
  id: number;
  cluster_id: number;
  namespace_id: number;
  name: string;
  kind: string;
  cluster_ip?: string;
  external_ip?: string;
  ports: { port: number; targetPort: number; protocol: string }[];
  status: string;
}

export interface ScalingRecommendation {
  deployment_id: number;
  deployment: string;
  cluster_id: number;
  replicas: number;
  recommended_replicas: number;
  direction: "scale_up" | "scale_down" | "hold";
  confidence: number;
  reason: string;
  cpu_util: number;
  mem_util: number;
  cpu_forecast_p95: number;
  mem_forecast_p95: number;
  model: string;
  target_cpu: number;
  min_replicas: number;
  max_replicas: number;
  scaling_enabled: boolean;
  expected_usage: {
    timeline: { t: number; cpu: number }[];
    projected_peak_pct: number;
    post_scale_cpu_pct: number;
  };
}

export interface ScalingEvent {
  id: number;
  resource_name: string;
  resource_type: string;
  direction: string;
  from_replicas: number;
  to_replicas: number;
  reason?: string;
  trigger: string;
  model?: string;
  confidence: number;
  status: string;
  cluster_name?: string;
  created_at: string;
}

export interface Alert {
  id: number;
  title: string;
  description?: string;
  severity: string;
  kind: string;
  status: string;
  source: string;
  cluster_id?: number;
  cluster_name?: string;
  resource_name?: string;
  assignee_id?: number;
  assignee_name?: string;
  comments?: { user: string; at: string; body: string }[];
  events?: { status: string; at: string; note?: string }[];
  resolved_at?: string;
  created_at: string;
}

export interface ModelMetric {
  model: string;
  display: string;
  color: string;
  rank?: number;
  confidence?: number;
  metrics: { rmse: number | null; mae: number | null; mape: number | null };
  loss?: number[];
}

export interface ForecastPoint {
  t: number;
  value: number;
  upper?: number;
  lower?: number;
}

export interface ForecastRun {
  target: string;
  unit: string;
  horizon: number;
  model: string;
  display?: string;
  color?: string;
  confidence?: number;
  weights?: Record<string, number>;
  models: ModelMetric[];
  historical: { t: number; value: number }[];
  forecast_points: ForecastPoint[];
  peak?: { peak_hour: number; peak_value: number; avg_by_hour: { hour: number; value: number }[]; p95: number; mean: number; recommendation: string };
  metrics?: { rmse?: number | null };
}

export interface AIModel {
  name: string;
  display: string;
  description: string;
  color: string;
  needs_training: boolean;
  fast: boolean;
  status: "ready" | "trained" | "training";
  metrics?: { rmse: number; mae: number; mape: number };
  loss?: number[];
  importances?: Record<string, number>;
  trained_at?: number;
}

export interface CostOverview {
  current_month: { total: number; compute: number; storage: number; network: number; services: number };
  projected_month: number;
  previous_month: number;
  month_change_pct: number;
  idle_cost: number;
  savings_potential: number;
  cluster_count: number;
  node_count: number;
  waste: { idle_nodes: number; underutilized_nodes: number; unused_containers: number; total_waste: number };
  breakdown: {
    by_provider: { name: string; value: number }[];
    by_region: { name: string; value: number }[];
    by_type: { name: string; value: number }[];
  };
}

export interface Integration {
  id: number;
  name: string;
  category: string;
  type: string;
  endpoint?: string;
  status: string;
  latency_ms?: number;
  last_checked?: string;
  usage?: { requests_24h?: number; success_rate?: number };
  enabled: boolean;
  logo: string;
  has_key?: boolean;
}

export interface SimulationScenario {
  key: string;
  label: string;
  description: string;
  params: { key: string; label: string; type: string; default: number; min: number; max: number }[];
}

export interface SimulationRun {
  id: number;
  scenario: string;
  label: string;
  status: string;
  progress: number;
  results: Record<string, unknown>;
  created_by?: string;
  started_at?: string;
  finished_at?: string;
}

export interface AuditEntry {
  id: number;
  username?: string;
  action: string;
  resource: string;
  resource_id?: string;
  details?: Record<string, unknown>;
  ip?: string;
  severity: string;
  created_at: string;
}

export interface LogEntry {
  id: number;
  level: string;
  source: string;
  message: string;
  timestamp?: string;
  cluster_id?: number;
}

export interface DashboardOverview {
  stats: Record<string, number>;
  role_dashboard: string;
  recent_alerts: { id: number; title: string; severity: string; status: string; kind: string; created_at?: string }[];
  recent_scaling: { id: number; resource: string; direction: string; from: number; to: number; confidence: number; model?: string; trigger: string; created_at?: string }[];
  deployment_health: { available: number; progressing: number; degraded: number };
  pod_status_distribution: { name: string; value: number }[];
  node_status_distribution: { name: string; value: number }[];
  provider_distribution: { name: string; value: number }[];
}
