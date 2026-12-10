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
import WorkspaceAuditLogsPage from './features/workspace/WorkspaceAuditLogsPage';
import WorkspaceClientsPage from './features/workspace/WorkspaceClientsPage';
import WorkspaceDocumentsPage from './features/workspace/WorkspaceDocumentsPage';
import WorkspaceEnquiriesPage from './features/workspace/WorkspaceEnquiriesPage';
import WorkspaceLayout from './features/workspace/WorkspaceLayout';
import WorkspaceMessagesPage from './features/workspace/WorkspaceMessagesPage';
import WorkspacePipelinePage from './features/workspace/WorkspacePipelinePage';
import WorkspaceProjectsPage from './features/workspace/WorkspaceProjectsPage';
import WorkspaceProposalsPage from './features/workspace/WorkspaceProposalsPage';
import WorkspaceReportsPage from './features/workspace/WorkspaceReportsPage';
import WorkspaceRequestsPage from './features/workspace/WorkspaceRequestsPage';
import WorkspaceTodayPage from './features/workspace/WorkspaceTodayPage';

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
        <Route path="/workspace" element={<WorkspaceLayout />}>
          <Route index element={<WorkspaceTodayPage />} />
          <Route path="pipeline" element={<WorkspacePipelinePage />} />
          <Route path="enquiries" element={<WorkspaceEnquiriesPage />} />
          <Route path="requests" element={<WorkspaceRequestsPage />} />
          <Route path="proposals" element={<WorkspaceProposalsPage />} />
          <Route path="projects" element={<WorkspaceProjectsPage />} />
          <Route path="clients" element={<WorkspaceClientsPage />} />
          <Route path="messages" element={<WorkspaceMessagesPage />} />
          <Route path="documents" element={<WorkspaceDocumentsPage />} />
          <Route path="notifications" element={<PortalNotificationsPage />} />
          <Route path="reports" element={<WorkspaceReportsPage />} />
          <Route path="audit-logs" element={<WorkspaceAuditLogsPage />} />
        </Route>
      </Route>

      <Route path="*" element={<Navigate to="/login" replace />} />
    </Routes>
  );
}
