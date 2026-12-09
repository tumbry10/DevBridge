import { Navigate, Outlet, useLocation } from 'react-router-dom';
import { useAuth } from './useAuth';

export function RequireRole({ allowedRole }) {
  const { user, isLoading } = useAuth();
  const location = useLocation();

  if (isLoading) {
    return (
      <div className="container py-5 text-center" role="status">
        <div className="spinner-border text-primary" aria-hidden="true" />
        <p className="mt-3 text-muted">Loading your session...</p>
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" state={{ from: location }} replace />;
  }

  if (allowedRole && user.role !== allowedRole) {
    const fallback = user.role === 'ENGINEER' ? '/workspace' : '/portal';
    return <Navigate to={fallback} replace />;
  }

  return <Outlet />;
}

