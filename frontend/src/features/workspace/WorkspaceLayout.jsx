import { useQuery } from '@tanstack/react-query';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import { useAuth } from '../auth/useAuth';
import { listNotifications } from '../notifications/notificationsApi';

const ADMIN_URL = import.meta.env.VITE_ADMIN_URL || 'http://127.0.0.1:8000/manage-devbridge/';

const NAV_ITEMS = [
  { to: '/workspace', label: 'Today', end: true },
  { to: '/workspace/pipeline', label: 'Pipeline' },
  { to: '/workspace/enquiries', label: 'Enquiries' },
  { to: '/workspace/requests', label: 'Requests' },
  { to: '/workspace/proposals', label: 'Proposals' },
  { to: '/workspace/projects', label: 'Projects' },
  { to: '/workspace/clients', label: 'Clients' },
  { to: '/workspace/messages', label: 'Messages' },
  { to: '/workspace/documents', label: 'Documents' },
  { to: '/workspace/notifications', label: 'Notifications' },
  { to: '/workspace/reports', label: 'Reports' },
  { to: '/workspace/audit-logs', label: 'Activity Logs' },
];

export default function WorkspaceLayout() {
  const navigate = useNavigate();
  const { user, logout } = useAuth();

  const notifQuery = useQuery({
    queryKey: ['notifications'],
    queryFn: listNotifications,
  });
  const unreadCount = (notifQuery.data?.results || []).filter((n) => !n.is_read).length;

  async function handleLogout() {
    await logout();
    navigate('/login', { replace: true });
  }

  return (
    <div className="min-vh-100 db-surface-cream d-flex flex-column">
      <nav className="navbar navbar-dark bg-primary px-4">
        <span className="navbar-brand fw-semibold">DevBridge · Engineer Workspace</span>
        <div className="d-flex align-items-center gap-3">
          <a
            href={ADMIN_URL}
            target="_blank"
            rel="noopener noreferrer"
            className="btn btn-outline-warning btn-sm"
          >
            Content Admin ↗
          </a>
          <span className="text-light small d-none d-md-inline">{user?.email}</span>
          <button type="button" className="btn btn-outline-light btn-sm" onClick={handleLogout}>
            Sign out
          </button>
        </div>
      </nav>

      <div className="bg-white border-bottom">
        <div className="container-fluid px-4">
          <ul className="nav nav-pills py-2 gap-1 flex-nowrap overflow-auto">
            {NAV_ITEMS.map((item) => (
              <li key={item.to} className="nav-item">
                <NavLink
                  to={item.to}
                  end={item.end}
                  className={({ isActive }) =>
                    `nav-link py-1 px-2 small text-nowrap ${isActive ? 'active' : 'text-dark'}`
                  }
                >
                  {item.label}
                  {item.to === '/workspace/notifications' && unreadCount > 0 && (
                    <span className="badge text-bg-warning text-dark ms-1">{unreadCount}</span>
                  )}
                </NavLink>
              </li>
            ))}
          </ul>
        </div>
      </div>

      <main className="container-fluid px-4 py-4 flex-grow-1">
        <Outlet />
      </main>
    </div>
  );
}
