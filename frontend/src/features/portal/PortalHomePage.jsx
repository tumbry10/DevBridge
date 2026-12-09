import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../auth/useAuth';
import { listProjects } from '../projects/projectsApi';
import { acceptProposal, declineProposal, listRequestProposals } from '../proposals/proposalsApi';
import { createRequest, listRequests } from '../requests/requestsApi';

function RequestProposalsSection({ requestPublicId, onDecisionSuccess }) {
  const [confirmAcceptId, setConfirmAcceptId] = useState(null);
  const [feedback, setFeedback] = useState('');

  const proposalsQuery = useQuery({
    queryKey: ['proposals', requestPublicId],
    queryFn: () => listRequestProposals(requestPublicId),
  });

  const acceptMutation = useMutation({
    mutationFn: (proposalId) => acceptProposal(proposalId),
    onSuccess: (data) => {
      setConfirmAcceptId(null);
      setFeedback(`Proposal accepted! Project ${data.project.reference} is now set up.`);
      onDecisionSuccess();
    },
    onError: (err) => setFeedback(err.message || 'Could not accept proposal.'),
  });

  const declineMutation = useMutation({
    mutationFn: (proposalId) => declineProposal(proposalId),
    onSuccess: () => {
      setFeedback('Proposal declined.');
      onDecisionSuccess();
    },
    onError: (err) => setFeedback(err.message || 'Could not decline proposal.'),
  });

  if (proposalsQuery.isLoading) {
    return <p className="small text-muted mb-0">Loading proposals...</p>;
  }

  const proposals = proposalsQuery.data?.results || [];
  if (proposals.length === 0) {
    return <p className="small text-muted mb-0">No proposals ready yet.</p>;
  }

  return (
    <div className="mt-3">
      {feedback && (
        <div className="alert alert-info py-2 small" role="status">
          {feedback}
        </div>
      )}
      {proposals.map((proposal) => (
        <div key={proposal.public_id} className="border rounded p-3 mb-2 bg-white">
          <div className="d-flex justify-content-between align-items-start gap-2">
            <div>
              <span className="badge text-bg-light border me-2">{proposal.reference}</span>
              <strong>{proposal.title}</strong>
              <span className="badge text-bg-secondary ms-2">v{proposal.version}</span>
            </div>
            <span className="badge text-bg-primary">{proposal.status}</span>
          </div>
          <p className="small text-muted mt-2 mb-2">{proposal.scope}</p>
          <div className="d-flex flex-wrap gap-3 small mb-2">
            <span>
              <strong>Total:</strong> {proposal.currency} {proposal.total_amount}
            </span>
            <span>
              <strong>Est. timeline:</strong> {proposal.estimated_days} days
            </span>
            <span>
              <strong>Valid until:</strong> {proposal.valid_until}
            </span>
          </div>

          {proposal.milestones?.length > 0 && (
            <ul className="list-group list-group-flush small mb-3">
              {proposal.milestones.map((m, idx) => (
                <li
                  key={`${proposal.public_id}-m-${idx}`}
                  className="list-group-item px-0 py-1 d-flex justify-content-between"
                >
                  <span>{m.title}</span>
                  {m.amount && (
                    <span className="text-muted">
                      {proposal.currency} {m.amount}
                    </span>
                  )}
                </li>
              ))}
            </ul>
          )}

          {proposal.status === 'SENT' && (
            <div className="d-flex flex-wrap gap-2">
              {confirmAcceptId === proposal.public_id ? (
                <>
                  <button
                    type="button"
                    className="btn btn-primary btn-sm"
                    disabled={acceptMutation.isPending}
                    onClick={() => acceptMutation.mutate(proposal.public_id)}
                  >
                    {acceptMutation.isPending
                      ? 'Creating project...'
                      : 'Confirm Accept & Start Project'}
                  </button>
                  <button
                    type="button"
                    className="btn btn-outline-secondary btn-sm"
                    onClick={() => setConfirmAcceptId(null)}
                  >
                    Cancel
                  </button>
                </>
              ) : (
                <>
                  <button
                    type="button"
                    className="btn btn-primary btn-sm"
                    onClick={() => setConfirmAcceptId(proposal.public_id)}
                  >
                    Accept Proposal
                  </button>
                  <button
                    type="button"
                    className="btn btn-outline-danger btn-sm"
                    disabled={declineMutation.isPending}
                    onClick={() => declineMutation.mutate(proposal.public_id)}
                  >
                    Decline
                  </button>
                </>
              )}
            </div>
          )}
        </div>
      ))}
    </div>
  );
}

export default function PortalHomePage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { user, logout } = useAuth();

  const [title, setTitle] = useState('');
  const [description, setDescription] = useState('');
  const [budgetRange, setBudgetRange] = useState('NOT_SURE');
  const [timeline, setTimeline] = useState('');
  const [formError, setFormError] = useState('');
  const [selectedRequestId, setSelectedRequestId] = useState(null);

  const requestsQuery = useQuery({
    queryKey: ['requests'],
    queryFn: listRequests,
  });

  const projectsQuery = useQuery({
    queryKey: ['projects'],
    queryFn: listProjects,
  });

  const createRequestMutation = useMutation({
    mutationFn: createRequest,
    onSuccess: () => {
      setTitle('');
      setDescription('');
      setBudgetRange('NOT_SURE');
      setTimeline('');
      setFormError('');
      queryClient.invalidateQueries({ queryKey: ['requests'] });
    },
    onError: (err) => setFormError(err.message || 'Could not submit request.'),
  });

  function handleDecisionSuccess() {
    queryClient.invalidateQueries({ queryKey: ['requests'] });
    queryClient.invalidateQueries({ queryKey: ['projects'] });
    queryClient.invalidateQueries({ queryKey: ['proposals'] });
  }

  async function handleLogout() {
    await logout();
    navigate('/login', { replace: true });
  }

  function handleSubmitRequest(event) {
    event.preventDefault();
    setFormError('');
    createRequestMutation.mutate({
      title,
      description,
      budget_range: budgetRange,
      timeline,
    });
  }

  const requests = requestsQuery.data?.results || [];
  const projects = projectsQuery.data?.results || [];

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

      <main className="container py-4">
        <div className="row g-4">
          <div className="col-lg-5">
            <div className="card shadow-sm db-accent-border">
              <div className="card-body">
                <h1 className="h5 text-primary mb-3">Start a Service Request</h1>
                {formError && (
                  <div className="alert alert-danger py-2 small" role="alert">
                    {formError}
                  </div>
                )}
                <form onSubmit={handleSubmitRequest}>
                  <div className="mb-3">
                    <label htmlFor="req-title" className="form-label small fw-semibold">
                      Project title
                    </label>
                    <input
                      id="req-title"
                      type="text"
                      className="form-control"
                      value={title}
                      onChange={(e) => setTitle(e.target.value)}
                      required
                    />
                  </div>
                  <div className="mb-3">
                    <label htmlFor="req-desc" className="form-label small fw-semibold">
                      Goals &amp; description
                    </label>
                    <textarea
                      id="req-desc"
                      rows={3}
                      className="form-control"
                      value={description}
                      onChange={(e) => setDescription(e.target.value)}
                      required
                    />
                  </div>
                  <div className="row g-2 mb-3">
                    <div className="col-sm-6">
                      <label htmlFor="req-budget" className="form-label small fw-semibold">
                        Budget range
                      </label>
                      <select
                        id="req-budget"
                        className="form-select"
                        value={budgetRange}
                        onChange={(e) => setBudgetRange(e.target.value)}
                      >
                        <option value="NOT_SURE">Not sure yet</option>
                        <option value="UNDER_1K">Under $1,000</option>
                        <option value="1K_5K">$1,000 – $5,000</option>
                        <option value="5K_15K">$5,000 – $15,000</option>
                        <option value="15K_PLUS">$15,000+</option>
                      </select>
                    </div>
                    <div className="col-sm-6">
                      <label htmlFor="req-timeline" className="form-label small fw-semibold">
                        Desired timeline
                      </label>
                      <input
                        id="req-timeline"
                        type="text"
                        className="form-control"
                        placeholder="e.g. 6 weeks"
                        value={timeline}
                        onChange={(e) => setTimeline(e.target.value)}
                      />
                    </div>
                  </div>
                  <button
                    type="submit"
                    className="btn btn-primary w-100"
                    disabled={createRequestMutation.isPending}
                  >
                    {createRequestMutation.isPending ? 'Submitting...' : 'Submit Request'}
                  </button>
                </form>
              </div>
            </div>
          </div>

          <div className="col-lg-7">
            <div className="card shadow-sm mb-4">
              <div className="card-body">
                <h2 className="h5 text-primary mb-3">My Requests &amp; Proposals</h2>
                {requestsQuery.isLoading ? (
                  <p className="text-muted small mb-0">Loading requests...</p>
                ) : requests.length === 0 ? (
                  <p className="text-muted small mb-0">You have not submitted any requests yet.</p>
                ) : (
                  requests.map((req) => {
                    const isExpanded = selectedRequestId === req.public_id;
                    return (
                      <div key={req.public_id} className="border rounded p-3 mb-2 bg-light">
                        <div className="d-flex justify-content-between align-items-center gap-2">
                          <div>
                            <span className="badge text-bg-dark me-2">{req.reference}</span>
                            <strong>{req.title}</strong>
                          </div>
                          <span className="badge text-bg-warning text-dark">
                            {req.client_status_label}
                          </span>
                        </div>
                        <p className="small text-muted mt-2 mb-2">{req.description}</p>
                        <button
                          type="button"
                          className="btn btn-outline-primary btn-sm"
                          onClick={() => setSelectedRequestId(isExpanded ? null : req.public_id)}
                        >
                          {isExpanded ? 'Hide Proposals' : 'View Proposals'}
                        </button>
                        {isExpanded && (
                          <RequestProposalsSection
                            requestPublicId={req.public_id}
                            onDecisionSuccess={handleDecisionSuccess}
                          />
                        )}
                      </div>
                    );
                  })
                )}
              </div>
            </div>

            <div className="card shadow-sm">
              <div className="card-body">
                <h2 className="h5 text-primary mb-3">My Projects</h2>
                {projectsQuery.isLoading ? (
                  <p className="text-muted small mb-0">Loading projects...</p>
                ) : projects.length === 0 ? (
                  <p className="text-muted small mb-0">
                    Active projects appear automatically once you accept a proposal.
                  </p>
                ) : (
                  projects.map((project) => (
                    <div key={project.public_id} className="border rounded p-3 mb-2 bg-white">
                      <div className="d-flex justify-content-between align-items-center">
                        <div>
                          <span className="badge text-bg-primary me-2">{project.reference}</span>
                          <strong>{project.title}</strong>
                        </div>
                        <span className="badge text-bg-light border">
                          {project.client_status_label}
                        </span>
                      </div>
                      <div className="mt-2">
                        <div className="d-flex justify-content-between small text-muted mb-1">
                          <span>Progress</span>
                          <span>{project.progress}%</span>
                        </div>
                        <div className="progress" style={{ height: '8px' }}>
                          <div
                            className="progress-bar bg-primary"
                            style={{ width: `${project.progress}%` }}
                          />
                        </div>
                      </div>
                      {project.milestones?.length > 0 && (
                        <ul className="list-group list-group-flush small mt-2">
                          {project.milestones.map((m) => (
                            <li
                              key={m.public_id}
                              className="list-group-item px-0 py-1 d-flex justify-content-between"
                            >
                              <span>{m.title}</span>
                              <span className="badge text-bg-light border">{m.status_label}</span>
                            </li>
                          ))}
                        </ul>
                      )}
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}
