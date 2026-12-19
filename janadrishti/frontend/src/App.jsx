import React, { useContext } from 'react';
import { BrowserRouter as Router, Routes, Route, Navigate } from 'react-router-dom';
import { ThemeProvider } from './components/ThemeContext';
import { AuthProvider } from './context/AuthContext';
import { AuthContext } from './context/authStore';
import Layout from './components/Layout';
import CitizenLayout from './components/CitizenLayout';
import OversightLayout from './components/OversightLayout';
import AdminLayout from './components/AdminLayout';
import ProtectedRoute from './components/ProtectedRoute';

// Public Pages
import LandingPage from './pages/LandingPage';
import Login from './pages/Login';
import Register from './pages/Register';

// Citizen Pages (Strictly CITIZEN role)
import CitizenDashboard from './pages/CitizenDashboard';
import CitizenAssistant from './pages/CitizenAssistant';
import CitizenServices from './pages/CitizenServices';
import SakalaChecker from './pages/SakalaChecker';
import ComplaintGenerator from './pages/ComplaintGenerator';
import RtiGenerator from './pages/RtiGenerator';
import ApplicationTracker from './pages/ApplicationTracker';
import MyGrievances from './pages/MyGrievances';
import MyRtiApplications from './pages/MyRtiApplications';
import ChatHistory from './pages/ChatHistory';
import CitizenProfile from './pages/CitizenProfile';
import CitizenTransparencyView from './pages/CitizenTransparencyView';

// Oversight Officer Pages (Strictly OFFICER / OVERSIGHT_OFFICER role)
import OversightDashboard from './pages/OversightDashboard';
import TransparencyDiagnostic from './pages/TransparencyDiagnostic';
import TransparencyIndexPage from './pages/TransparencyIndexPage';
import OversightAnalyticsViews from './pages/OversightAnalyticsViews';
import GovernanceAnalyticsAssistant from './pages/GovernanceAnalyticsAssistant';

// System Admin Pages (Strictly ADMIN role)
import AdminDashboard from './pages/AdminDashboard';

const RoleDashboardRedirect = () => {
  const { user, loading } = useContext(AuthContext);
  if (loading) return null;
  if (!user) return <Navigate to="/login" replace />;
  if (user.role === 'CITIZEN') return <Navigate to="/citizen/dashboard" replace />;
  if (user.role === 'OFFICER' || user.role === 'OVERSIGHT_OFFICER') {
    return <Navigate to="/oversight/dashboard" replace />;
  }
  return <Navigate to="/admin/dashboard" replace />;
};

const CitizenRoute = ({ children }) => (
  <ProtectedRoute allowedRoles={['CITIZEN']}>
    <CitizenLayout>{children}</CitizenLayout>
  </ProtectedRoute>
);

const OversightRoute = ({ children }) => (
  <ProtectedRoute allowedRoles={['OFFICER', 'OVERSIGHT_OFFICER']}>
    <OversightLayout>{children}</OversightLayout>
  </ProtectedRoute>
);

const AdminRoute = ({ children }) => (
  <ProtectedRoute allowedRoles={['ADMIN']}>
    <AdminLayout>{children}</AdminLayout>
  </ProtectedRoute>
);

function App() {
  return (
    <ThemeProvider>
      <AuthProvider>
        <Router>
          <Routes>
            {/* Public Routes */}
            <Route path="/login" element={<Login />} />
            <Route path="/register" element={<Register />} />
            <Route
              path="/"
              element={
                <Layout>
                  <LandingPage />
                </Layout>
              }
            />

            {/* Citizen Portal Routes */}
            <Route path="/citizen/dashboard" element={<CitizenRoute><CitizenDashboard /></CitizenRoute>} />
            <Route path="/citizen/assistant" element={<CitizenRoute><CitizenAssistant /></CitizenRoute>} />
            <Route path="/citizen/services" element={<CitizenRoute><CitizenServices /></CitizenRoute>} />
            <Route path="/citizen/sakala" element={<CitizenRoute><SakalaChecker /></CitizenRoute>} />
            <Route path="/citizen/sakala-checker" element={<CitizenRoute><SakalaChecker /></CitizenRoute>} />
            <Route path="/citizen/complaint-draft" element={<CitizenRoute><ComplaintGenerator /></CitizenRoute>} />
            <Route path="/citizen/complaint-generator" element={<CitizenRoute><ComplaintGenerator /></CitizenRoute>} />
            <Route path="/citizen/rti-draft" element={<CitizenRoute><RtiGenerator /></CitizenRoute>} />
            <Route path="/citizen/rti-generator" element={<CitizenRoute><RtiGenerator /></CitizenRoute>} />
            <Route path="/citizen/applications" element={<CitizenRoute><ApplicationTracker /></CitizenRoute>} />
            <Route path="/citizen/tracking" element={<CitizenRoute><ApplicationTracker /></CitizenRoute>} />
            <Route path="/citizen/grievances" element={<CitizenRoute><MyGrievances /></CitizenRoute>} />
            <Route path="/citizen/rti-history" element={<CitizenRoute><MyRtiApplications /></CitizenRoute>} />
            <Route path="/citizen/chat-history" element={<CitizenRoute><ChatHistory /></CitizenRoute>} />
            <Route path="/citizen/history" element={<CitizenRoute><ChatHistory /></CitizenRoute>} />
            <Route path="/citizen/profile" element={<CitizenRoute><CitizenProfile /></CitizenRoute>} />
            <Route path="/citizen/transparency" element={<CitizenRoute><CitizenTransparencyView /></CitizenRoute>} />

            {/* Legacy /assistant locked strictly to CITIZEN */}
            <Route path="/assistant" element={<CitizenRoute><CitizenAssistant /></CitizenRoute>} />

            {/* Oversight Officer Portal Routes */}
            <Route path="/oversight/dashboard" element={<OversightRoute><OversightDashboard /></OversightRoute>} />
            <Route path="/oversight/transparency-diagnostic" element={<OversightRoute><TransparencyDiagnostic /></OversightRoute>} />
            <Route path="/oversight/transparency-index" element={<OversightRoute><TransparencyIndexPage /></OversightRoute>} />
            <Route path="/oversight/department-analytics" element={<OversightRoute><OversightAnalyticsViews mode="departments" /></OversightRoute>} />
            <Route path="/oversight/office-analytics" element={<OversightRoute><OversightAnalyticsViews mode="offices" /></OversightRoute>} />
            <Route path="/oversight/service-performance" element={<OversightRoute><OversightAnalyticsViews mode="services" /></OversightRoute>} />
            <Route path="/oversight/complaint-patterns" element={<OversightRoute><OversightAnalyticsViews mode="patterns" /></OversightRoute>} />
            <Route path="/oversight/anomaly-intelligence" element={<OversightRoute><OversightAnalyticsViews mode="anomalies" /></OversightRoute>} />
            <Route path="/oversight/rti-patterns" element={<OversightRoute><OversightAnalyticsViews mode="rti-patterns" /></OversightRoute>} />
            <Route path="/oversight/digitization-gaps" element={<OversightRoute><OversightAnalyticsViews mode="digitization-gaps" /></OversightRoute>} />
            <Route path="/oversight/file-analytics" element={<OversightRoute><OversightAnalyticsViews mode="file-analytics" /></OversightRoute>} />
            <Route path="/oversight/bottlenecks" element={<OversightRoute><OversightAnalyticsViews mode="bottlenecks" /></OversightRoute>} />
            <Route path="/oversight/analytics-assistant" element={<OversightRoute><GovernanceAnalyticsAssistant /></OversightRoute>} />
            <Route path="/oversight/reports" element={<OversightRoute><OversightAnalyticsViews mode="reports" /></OversightRoute>} />
            <Route path="/oversight/profile" element={<OversightRoute><CitizenProfile /></OversightRoute>} />

            {/* System Administrator Portal Routes */}
            <Route path="/admin/dashboard" element={<AdminRoute><AdminDashboard section="dashboard" /></AdminRoute>} />
            <Route path="/admin/users" element={<AdminRoute><AdminDashboard section="users" /></AdminRoute>} />
            <Route path="/admin/roles" element={<AdminRoute><AdminDashboard section="roles" /></AdminRoute>} />
            <Route path="/admin/departments" element={<AdminRoute><AdminDashboard section="departments" /></AdminRoute>} />
            <Route path="/admin/services" element={<AdminRoute><AdminDashboard section="services" /></AdminRoute>} />
            <Route path="/admin/knowledge-base" element={<AdminRoute><AdminDashboard section="knowledge-base" /></AdminRoute>} />
            <Route path="/admin/websites" element={<AdminRoute><AdminDashboard section="websites" /></AdminRoute>} />
            <Route path="/admin/translations" element={<AdminRoute><AdminDashboard section="translations" /></AdminRoute>} />
            <Route path="/admin/ai-settings" element={<AdminRoute><AdminDashboard section="ai-settings" /></AdminRoute>} />
            <Route path="/admin/ai-config" element={<AdminRoute><AdminDashboard section="ai-config" /></AdminRoute>} />
            <Route path="/admin/data-sources" element={<AdminRoute><AdminDashboard section="data-sources" /></AdminRoute>} />
            <Route path="/admin/audit-logs" element={<AdminRoute><AdminDashboard section="audit-logs" /></AdminRoute>} />
            <Route path="/admin/settings" element={<AdminRoute><AdminDashboard section="settings" /></AdminRoute>} />
            <Route path="/admin/profile" element={<AdminRoute><CitizenProfile /></AdminRoute>} />

            {/* Legacy /admin and /dashboard */}
            <Route path="/admin" element={<AdminRoute><AdminDashboard section="dashboard" /></AdminRoute>} />
            <Route path="/dashboard" element={<RoleDashboardRedirect />} />

            {/* Catch-all Redirect */}
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Router>
      </AuthProvider>
    </ThemeProvider>
  );
}

export default App;
