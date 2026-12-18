import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { Layout } from "./components/Layout";
import { AuthProvider, useAuth } from "./hooks/useAuth";
import { I18nProvider, useI18n } from "./hooks/useI18n";
import { AdminPage } from "./pages/AdminPage";
import { AlertsPage } from "./pages/AlertsPage";
import { AuditPage } from "./pages/AuditPage";
import { CommunicationsPage } from "./pages/CommunicationsPage";
import { DashboardPage } from "./pages/DashboardPage";
import { FairnessPage } from "./pages/FairnessPage";
import { GraphPage } from "./pages/GraphPage";
import { LoginPage } from "./pages/LoginPage";
import { MonitoringPage } from "./pages/MonitoringPage";
import { OutcomesPage } from "./pages/OutcomesPage";
import { PatientDetailPage } from "./pages/PatientDetailPage";
import { PatientsPage } from "./pages/PatientsPage";
import { PortalPage } from "./pages/PortalPage";
import { ResearchPage } from "./pages/ResearchPage";

function homeForRole(role) {
  if (role === "patient") return "/portal";
  if (role === "researcher") return "/research";
  return "/";
}

function ProtectedRoute({ children, allowedRoles }) {
  const { user, loading } = useAuth();
  const { t } = useI18n();
  if (loading) {
    return (
      <div className="min-h-screen flex items-center justify-center text-sm text-slate-500">
        {t("verifyingSession")}
      </div>
    );
  }
  if (!user) {
    return <Navigate to="/login" replace />;
  }
  if (allowedRoles && !allowedRoles.includes(user.role)) {
    return <Navigate to={homeForRole(user.role)} replace />;
  }
  return children;
}

export default function App() {
  return (
    <I18nProvider>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route
              element={
                <ProtectedRoute>
                  <Layout />
                </ProtectedRoute>
              }
            >
              <Route
                path="/"
                element={
                  <ProtectedRoute allowedRoles={["super_admin", "admin", "doctor"]}>
                    <DashboardPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/patients"
                element={
                  <ProtectedRoute allowedRoles={["super_admin", "admin", "doctor"]}>
                    <PatientsPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/patients/:id"
                element={
                  <ProtectedRoute allowedRoles={["super_admin", "admin", "doctor"]}>
                    <PatientDetailPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/alerts"
                element={
                  <ProtectedRoute allowedRoles={["super_admin", "admin", "doctor"]}>
                    <AlertsPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/outcomes"
                element={
                  <ProtectedRoute allowedRoles={["super_admin", "admin", "doctor", "researcher"]}>
                    <OutcomesPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/graph"
                element={
                  <ProtectedRoute allowedRoles={["super_admin", "admin", "doctor", "researcher"]}>
                    <GraphPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/audit"
                element={
                  <ProtectedRoute allowedRoles={["super_admin", "admin", "doctor"]}>
                    <AuditPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/fairness"
                element={
                  <ProtectedRoute allowedRoles={["super_admin", "admin", "doctor", "researcher"]}>
                    <FairnessPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/research"
                element={
                  <ProtectedRoute allowedRoles={["super_admin", "admin", "researcher"]}>
                    <ResearchPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/portal"
                element={
                  <ProtectedRoute allowedRoles={["patient"]}>
                    <PortalPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/communications"
                element={
                  <ProtectedRoute allowedRoles={["super_admin", "admin", "doctor", "patient"]}>
                    <CommunicationsPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/monitoring"
                element={
                  <ProtectedRoute allowedRoles={["super_admin", "admin", "doctor", "patient"]}>
                    <MonitoringPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="/admin"
                element={
                  <ProtectedRoute allowedRoles={["super_admin", "admin"]}>
                    <AdminPage />
                  </ProtectedRoute>
                }
              />
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </I18nProvider>
  );
}
