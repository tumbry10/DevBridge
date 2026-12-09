import { useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { useQueryClient } from '@tanstack/react-query';
import { consumeMagicLink } from './authApi';
import { AUTH_QUERY_KEY } from './useAuth';

export default function MagicLinkCallbackPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const token = searchParams.get('token') || '';
  const [error, setError] = useState(token ? '' : 'Missing sign-in token.');
  const calledRef = useRef(false);

  useEffect(() => {
    if (!token || calledRef.current) return;
    calledRef.current = true;

    consumeMagicLink(token)
      .then((data) => {
        queryClient.setQueryData(AUTH_QUERY_KEY, data.user);
        if (data.target_request_id) {
          navigate('/portal/requests', { replace: true });
        } else {
          navigate(data.user.role === 'ENGINEER' ? '/workspace' : '/portal', { replace: true });
        }
      })
      .catch((err) => {
        setError(err.message || 'This sign-in link is invalid or has expired.');
      });
  }, [token, navigate, queryClient]);

  return (
    <main className="container py-5">
      <div className="row justify-content-center">
        <div className="col-md-6">
          <div className="card shadow-sm db-accent-border text-center p-4">
            {error ? (
              <>
                <h1 className="h5 text-danger mb-2">Link Could Not Be Verified</h1>
                <p className="small text-muted mb-3">{error}</p>
                <Link to="/login" className="btn btn-primary btn-sm">
                  Return to Sign In
                </Link>
              </>
            ) : (
              <>
                <div className="spinner-border text-primary mx-auto mb-3" role="status" />
                <h1 className="h5 text-primary mb-1">Verifying your link...</h1>
                <p className="small text-muted mb-0">Taking you to your DevBridge portal.</p>
              </>
            )}
          </div>
        </div>
      </div>
    </main>
  );
}

