import { Navigate, Route, Routes } from 'react-router-dom';
import LoginPage from './features/auth/LoginPage';
import RegisterPage from './features/auth/RegisterPage';
import { RequireRole } from './features/auth/RouteGuards';
import PortalHomePage from './features/portal/PortalHomePage';
import WorkspaceHomePage from './features/workspace/WorkspaceHomePage';

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route path="/register" element={<RegisterPage />} />

      <Route element={<RequireRole allowedRole="CLIENT" />}>
        <Route path="/portal/*" element={<PortalHomePage />} />
      </Route>

      <Route element={<RequireRole allowedRole="ENGINEER" />}>
        <Route path="/workspace/*" element={<WorkspaceHomePage />} />
      </Route>

      <Route path="*" element={<Navigate to="/login" replace />} />
    </Routes>
  );
}

