import { BrowserRouter, HashRouter, Navigate, Route, Routes } from "react-router-dom";
import { QueryClientProvider } from "@tanstack/react-query";
import { AuthProvider, useAuth } from "./lib/auth";
import { queryClient } from "./lib/query";
import { ToastProvider } from "./lib/toast";
import { AppShell } from "./components/Shell";
import { Loading } from "./components/ui";
import Login from "./pages/Login";
import Dashboard from "./pages/Dashboard";
import InfrastructureMap from "./pages/InfrastructureMap";
import Clusters from "./pages/Clusters";
import ClusterDetail from "./pages/ClusterDetail";
import Nodes from "./pages/Nodes";
import NodeDetail from "./pages/NodeDetail";
import Pods from "./pages/Pods";
import Deployments from "./pages/Deployments";
import Containers from "./pages/Containers";
import Namespaces from "./pages/Namespaces";
import AutoScaling from "./pages/AutoScaling";
import ForecastCenter from "./pages/ForecastCenter";
import AIModels from "./pages/AIModels";
import CostOptimization from "./pages/CostOptimization";
import Analytics from "./pages/Analytics";
import Logs from "./pages/Logs";
import Alerts from "./pages/Alerts";
import SimulationLab from "./pages/SimulationLab";
import AuditLogs from "./pages/AuditLogs";
import Integrations from "./pages/Integrations";
import Settings from "./pages/Settings";

function Protected({ children }: { children: React.ReactNode }) {
  const { user, loading } = useAuth();
  if (loading) return <Loading label="Authenticating…" />;
  if (!user) return <Navigate to="/login" replace />;
  return <AppShell>{children}</AppShell>;
}

function Router() {
  const { user, loading } = useAuth();
  if (!loading && !user) return <Login />;
  if (loading) return <Loading label="Connecting to platform…" />;

  return (
    <Routes>
      <Route path="/login" element={<Navigate to="/" replace />} />
      <Route path="/" element={<Protected><Dashboard /></Protected>} />
      <Route path="/infrastructure" element={<Protected><InfrastructureMap /></Protected>} />
      <Route path="/clusters" element={<Protected><Clusters /></Protected>} />
      <Route path="/clusters/:id" element={<Protected><ClusterDetail /></Protected>} />
      <Route path="/nodes" element={<Protected><Nodes /></Protected>} />
      <Route path="/nodes/:id" element={<Protected><NodeDetail /></Protected>} />
      <Route path="/pods" element={<Protected><Pods /></Protected>} />
      <Route path="/deployments" element={<Protected><Deployments /></Protected>} />
      <Route path="/containers" element={<Protected><Containers /></Protected>} />
      <Route path="/namespaces" element={<Protected><Namespaces /></Protected>} />
      <Route path="/scaling" element={<Protected><AutoScaling /></Protected>} />
      <Route path="/forecast" element={<Protected><ForecastCenter /></Protected>} />
      <Route path="/ai-models" element={<Protected><AIModels /></Protected>} />
      <Route path="/cost" element={<Protected><CostOptimization /></Protected>} />
      <Route path="/analytics" element={<Protected><Analytics /></Protected>} />
      <Route path="/logs" element={<Protected><Logs /></Protected>} />
      <Route path="/alerts" element={<Protected><Alerts /></Protected>} />
      <Route path="/simulation" element={<Protected><SimulationLab /></Protected>} />
      <Route path="/audit" element={<Protected><AuditLogs /></Protected>} />
      <Route path="/integrations" element={<Protected><Integrations /></Protected>} />
      <Route path="/settings" element={<Protected><Settings /></Protected>} />
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

const AppRouter = import.meta.env.VITE_DEMO_MODE === "true" ? HashRouter : BrowserRouter;

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <ToastProvider>
          <AppRouter>
            <Router />
          </AppRouter>
        </ToastProvider>
      </AuthProvider>
    </QueryClientProvider>
  );
}
