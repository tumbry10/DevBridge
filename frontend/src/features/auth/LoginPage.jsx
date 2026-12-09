import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from './useAuth';

export default function LoginPage() {
  const navigate = useNavigate();
  const { login, loginState } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [errorMessage, setErrorMessage] = useState('');

  async function handleSubmit(event) {
    event.preventDefault();
    setErrorMessage('');
    try {
      const user = await login({ email, password });
      navigate(user.role === 'ENGINEER' ? '/workspace' : '/portal', { replace: true });
    } catch (error) {
      setErrorMessage(error.message || 'Sign in failed.');
    }
  }

  return (
    <main className="container py-5">
      <div className="row justify-content-center">
        <div className="col-md-6 col-lg-5">
          <div className="card shadow-sm db-accent-border">
            <div className="card-body p-4">
              <h1 className="h4 mb-1 text-primary">Sign in to DevBridge</h1>
              <p className="text-muted small mb-4">
                Access your client portal or engineer workspace.
              </p>

              {errorMessage && (
                <div className="alert alert-danger" role="alert">
                  {errorMessage}
                </div>
              )}

              <form onSubmit={handleSubmit}>
                <div className="mb-3">
                  <label htmlFor="login-email" className="form-label">
                    Email address
                  </label>
                  <input
                    id="login-email"
                    type="email"
                    className="form-control"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    required
                    autoComplete="email"
                  />
                </div>

                <div className="mb-3">
                  <label htmlFor="login-password" className="form-label">
                    Password
                  </label>
                  <input
                    id="login-password"
                    type="password"
                    className="form-control"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    required
                    autoComplete="current-password"
                  />
                </div>

                <button
                  type="submit"
                  className="btn btn-primary w-100"
                  disabled={loginState.isPending}
                >
                  {loginState.isPending ? 'Signing in...' : 'Sign in'}
                </button>
              </form>

              <p className="mt-4 mb-0 text-center small text-muted">
                New client? <Link to="/register">Create an account</Link>
              </p>
            </div>
          </div>
        </div>
      </div>
    </main>
  );
}

