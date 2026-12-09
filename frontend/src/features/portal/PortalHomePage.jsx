import { useNavigate } from 'react-router-dom';
import { useAuth } from '../auth/useAuth';

export default function PortalHomePage() {
  const navigate = useNavigate();
  const { user, logout } = useAuth();

  async function handleLogout() {
    await logout();
    navigate('/login', { replace: true });
  }

  return (
    <div className="min-vh-100 db-surface-cream">
      <nav className="navbar navbar-dark bg-primary px-4">
        <span className="navbar-brand fw-semibold">DevBridge · Client Portal</span>
        <div className="d-flex align-items-center gap-3">
          <span className="text-light small">{user?.email}</span>
          <button type="button" className="btn btn-outline-light btn-sm" onClick={handleLogout}>
            Sign out
          </button>
        </div>
      </nav>
      <main className="container py-5">
        <div className="card shadow-sm">
          <div className="card-body p-4">
            <h1 className="h4 text-primary mb-2">Welcome, {user?.full_name || user?.email}</h1>
            <p className="text-muted mb-0">
              Your client portal session is active. Service requests, proposals, and project
              milestones will appear here.
            </p>
          </div>
        </div>
      </main>
    </div>
  );
}
