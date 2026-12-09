import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { requestMagicLink } from './authApi';
import { useAuth } from './useAuth';

export default function LoginPage() {
  const navigate = useNavigate();
  const { login, loginState } = useAuth();
  const [mode, setMode] = useState('password');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [errorMessage, setErrorMessage] = useState('');
  const [magicSentMessage, setMagicSentMessage] = useState('');
  const [sendingMagic, setSendingMagic] = useState(false);

  async function handlePasswordSubmit(event) {
    event.preventDefault();
    setErrorMessage('');
    try {
      const user = await login({ email, password });
      navigate(user.role === 'ENGINEER' ? '/workspace' : '/portal', { replace: true });
    } catch (error) {
      setErrorMessage(error.message || 'Sign in failed.');
    }
  }

  async function handleMagicLinkSubmit(event) {
    event.preventDefault();
    setErrorMessage('');
    setMagicSentMessage('');
    setSendingMagic(true);
    try {
      const res = await requestMagicLink(email);
      setMagicSentMessage(res.detail || 'Check your email for a single-use sign-in link.');
    } catch (error) {
      setErrorMessage(error.message || 'Could not send magic link.');
    } finally {
      setSendingMagic(false);
    }
  }

  return (
    <main className="container py-5">
      <div className="row justify-content-center">
        <div className="col-md-6 col-lg-5">
          <div className="card shadow-sm db-accent-border">
            <div className="card-body p-4">
              <h1 className="h4 mb-1 text-primary">Sign in to DevBridge</h1>
              <p className="text-muted small mb-3">
                Access your client portal or engineer workspace.
              </p>

              <div className="btn-group w-100 mb-3" role="tablist">
                <button
                  type="button"
                  className={`btn btn-sm ${mode === 'password' ? 'btn-primary' : 'btn-outline-primary'}`}
                  onClick={() => {
                    setMode('password');
                    setErrorMessage('');
                  }}
                >
                  Email &amp; Password
                </button>
                <button
                  type="button"
                  className={`btn btn-sm ${mode === 'magic' ? 'btn-primary' : 'btn-outline-primary'}`}
                  onClick={() => {
                    setMode('magic');
                    setErrorMessage('');
                  }}
                >
                  Magic Link (Clients)
                </button>
              </div>

              {errorMessage && (
                <div className="alert alert-danger py-2 small" role="alert">
                  {errorMessage}
                </div>
              )}

              {magicSentMessage && (
                <div className="alert alert-success py-2 small" role="status">
                  {magicSentMessage}
                </div>
              )}

              {mode === 'password' ? (
                <form onSubmit={handlePasswordSubmit}>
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
              ) : (
                <form onSubmit={handleMagicLinkSubmit}>
                  <div className="mb-3">
                    <label htmlFor="magic-email" className="form-label">
                      Client email address
                    </label>
                    <input
                      id="magic-email"
                      type="email"
                      className="form-control"
                      value={email}
                      onChange={(e) => setEmail(e.target.value)}
                      required
                      autoComplete="email"
                    />
                  </div>
                  <button type="submit" className="btn btn-primary w-100" disabled={sendingMagic}>
                    {sendingMagic ? 'Sending link...' : 'Email Me a Sign-In Link'}
                  </button>
                </form>
              )}

              <div className="mt-4 text-center small text-muted d-flex flex-column gap-1">
                <span>
                  New visitor? <Link to="/start-request">Start a project request</Link>
                </span>
                <span>
                  Or <Link to="/register">create a client account</Link>
                </span>
              </div>
            </div>
          </div>
        </div>
      </div>
    </main>
  );
}
