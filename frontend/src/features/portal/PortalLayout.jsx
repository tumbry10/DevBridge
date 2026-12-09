import { useQuery } from '@tanstack/react-query';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import { useAuth } from '../auth/useAuth';
import { listNotifications } from '../notifications/notificationsApi';

const NAV_ITEMS = [
  { to: '/portal', label: 'Dashboard', end: true },
  { to: '/portal/requests', label: 'My Requests' },
  { to: '/portal/proposals', label: 'My Proposals' },
  { to: '/portal/projects', label: 'My Projects' },
  { to: '/portal/messages', label: 'Messages' },
  { to: '/portal/documents', label: 'Documents' },
  { to: '/portal/notifications', label: 'Notifications' },
  { to: '/portal/profile', label: 'Profile' },
];

export default function PortalLayout() {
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
        <span className="navbar-brand fw-semibold">DevBridge · Client Portal</span>
        <div className="d-flex align-items-center gap-3">
          <span className="text-light small d-none d-md-inline">{user?.email}</span>
          <button type="button" className="btn btn-outline-light btn-sm" onClick={handleLogout}>
            Sign out
          </button>
        </div>
      </nav>

      <div className="bg-white border-bottom">
        <div className="container">
          <ul className="nav nav-pills py-2 gap-1 flex-nowrap overflow-auto">
            {NAV_ITEMS.map((item) => (
              <li key={item.to} className="nav-item">
                <NavLink
                  to={item.to}
                  end={item.end}
                  className={({ isActive }) =>
                    `nav-link py-1 px-3 small text-nowrap ${isActive ? 'active' : 'text-dark'}`
                  }
                >
                  {item.label}
                  {item.to === '/portal/notifications' && unreadCount > 0 && (
                    <span className="badge text-bg-warning text-dark ms-1">{unreadCount}</span>
                  )}
                </NavLink>
              </li>
            ))}
          </ul>
        </div>
      </div>

      <main className="container py-4 flex-grow-1">
        <Outlet />
      </main>
    </div>
  );
}

