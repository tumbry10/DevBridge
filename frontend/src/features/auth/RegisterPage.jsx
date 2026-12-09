import { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from './useAuth';

export default function RegisterPage() {
  const navigate = useNavigate();
  const { register, registerState } = useAuth();
  const [fullName, setFullName] = useState('');
  const [companyName, setCompanyName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [errorMessage, setErrorMessage] = useState('');
  const [fieldErrors, setFieldErrors] = useState({});

  async function handleSubmit(event) {
    event.preventDefault();
    setErrorMessage('');
    setFieldErrors({});
    try {
      await register({
        full_name: fullName,
        company_name: companyName,
        email,
        password,
      });
      navigate('/portal', { replace: true });
    } catch (error) {
      setErrorMessage(error.message || 'Registration failed.');
      setFieldErrors(error.fields || {});
    }
  }

  return (
    <main className="container py-5">
      <div className="row justify-content-center">
        <div className="col-md-6 col-lg-5">
          <div className="card shadow-sm db-accent-border">
            <div className="card-body p-4">
              <h1 className="h4 mb-1 text-primary">Create a Client Account</h1>
              <p className="text-muted small mb-4">
                Track project requests, proposals, milestones, and deliverables.
              </p>

              {errorMessage && (
                <div className="alert alert-danger" role="alert">
                  {errorMessage}
                </div>
              )}

              <form onSubmit={handleSubmit}>
                <div className="mb-3">
                  <label htmlFor="reg-name" className="form-label">
                    Full name
                  </label>
                  <input
                    id="reg-name"
                    type="text"
                    className={`form-control ${fieldErrors.full_name ? 'is-invalid' : ''}`}
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    required
                  />
                  {fieldErrors.full_name && (
                    <div className="invalid-feedback">{fieldErrors.full_name[0]}</div>
                  )}
                </div>

                <div className="mb-3">
                  <label htmlFor="reg-company" className="form-label">
                    Company (optional)
                  </label>
                  <input
                    id="reg-company"
                    type="text"
                    className="form-control"
                    value={companyName}
                    onChange={(e) => setCompanyName(e.target.value)}
                  />
                </div>

                <div className="mb-3">
                  <label htmlFor="reg-email" className="form-label">
                    Email address
                  </label>
                  <input
                    id="reg-email"
                    type="email"
                    className={`form-control ${fieldErrors.email ? 'is-invalid' : ''}`}
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    required
                    autoComplete="email"
                  />
                  {fieldErrors.email && (
                    <div className="invalid-feedback">{fieldErrors.email[0]}</div>
                  )}
                </div>

                <div className="mb-3">
                  <label htmlFor="reg-password" className="form-label">
                    Password
                  </label>
                  <input
                    id="reg-password"
                    type="password"
                    className={`form-control ${fieldErrors.password ? 'is-invalid' : ''}`}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    required
                    minLength={8}
                    autoComplete="new-password"
                  />
                  {fieldErrors.password && (
                    <div className="invalid-feedback">{fieldErrors.password[0]}</div>
                  )}
                </div>

                <button
                  type="submit"
                  className="btn btn-primary w-100"
                  disabled={registerState.isPending}
                >
                  {registerState.isPending ? 'Creating account...' : 'Create account'}
                </button>
              </form>

              <p className="mt-4 mb-0 text-center small text-muted">
                Already have an account? <Link to="/login">Sign in</Link>
              </p>
            </div>
          </div>
        </div>
      </div>
    </main>
  );
}

