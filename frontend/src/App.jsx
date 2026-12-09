import { Navigate, Route, Routes } from 'react-router-dom';
import LoginPage from './features/auth/LoginPage';
import MagicLinkCallbackPage from './features/auth/MagicLinkCallbackPage';
import RegisterPage from './features/auth/RegisterPage';
import { RequireRole } from './features/auth/RouteGuards';
import PortalDashboardPage from './features/portal/PortalDashboardPage';
import PortalDocumentsPage from './features/portal/PortalDocumentsPage';
import PortalLayout from './features/portal/PortalLayout';
import PortalMessagesPage from './features/portal/PortalMessagesPage';
import PortalNotificationsPage from './features/portal/PortalNotificationsPage';
import PortalProfilePage from './features/portal/PortalProfilePage';
import PortalProjectsPage from './features/portal/PortalProjectsPage';
import PortalProposalsPage from './features/portal/PortalProposalsPage';
import PortalRequestsPage from './features/portal/PortalRequestsPage';
import RequestWizardPage from './features/requests/RequestWizardPage';
import WorkspaceHomePage from './features/workspace/WorkspaceHomePage';

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />
      <Route path="/start-request" element={<RequestWizardPage />} />
      <Route path="/auth/magic-link" element={<MagicLinkCallbackPage />} />

      <Route element={<RequireRole allowedRole="CLIENT" />}>
        <Route path="/portal" element={<PortalLayout />}>
          <Route index element={<PortalDashboardPage />} />
          <Route path="requests" element={<PortalRequestsPage />} />
          <Route path="proposals" element={<PortalProposalsPage />} />
          <Route path="projects" element={<PortalProjectsPage />} />
          <Route path="messages" element={<PortalMessagesPage />} />
          <Route path="documents" element={<PortalDocumentsPage />} />
          <Route path="notifications" element={<PortalNotificationsPage />} />
          <Route path="profile" element={<PortalProfilePage />} />
        </Route>
      </Route>

      <Route element={<RequireRole allowedRole="ENGINEER" />}>
        <Route path="/workspace/*" element={<WorkspaceHomePage />} />
      </Route>

      <Route path="*" element={<Navigate to="/login" replace />} />
    </Routes>
  );
}
