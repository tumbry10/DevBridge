import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import { useAuth } from '../auth/useAuth';
import { listProjects } from '../projects/projectsApi';
import { createProposal, listRequestProposals, sendProposal } from '../proposals/proposalsApi';
import { listRequests } from '../requests/requestsApi';

function defaultValidUntil() {
  const date = new Date();
  date.setDate(date.getDate() + 14);
  return date.toISOString().slice(0, 10);
}

export default function WorkspaceHomePage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { user, logout } = useAuth();

  const [selectedRequest, setSelectedRequest] = useState(null);
  const [title, setTitle] = useState('');
  const [scope, setScope] = useState('');
  const [totalAmount, setTotalAmount] = useState('2500.00');
  const [estimatedDays, setEstimatedDays] = useState('21');
  const [validUntil, setValidUntil] = useState(defaultValidUntil);
  const [milestoneTitle, setMilestoneTitle] = useState('Initial Delivery');
  const [feedback, setFeedback] = useState('');

  const requestsQuery = useQuery({
    queryKey: ['requests'],
    queryFn: listRequests,
  });

  const projectsQuery = useQuery({
    queryKey: ['projects'],
    queryFn: listProjects,
  });

  const selectedProposalsQuery = useQuery({
    queryKey: ['proposals', selectedRequest?.public_id],
    queryFn: () => listRequestProposals(selectedRequest.public_id),
    enabled: Boolean(selectedRequest?.public_id),
  });

  const createProposalMutation = useMutation({
    mutationFn: ({ requestId, payload }) => createProposal(requestId, payload),
    onSuccess: (created) => {
      setFeedback(`Draft proposal ${created.reference} (v${created.version}) created.`);
      queryClient.invalidateQueries({ queryKey: ['proposals', selectedRequest?.public_id] });
    },
    onError: (err) => setFeedback(err.message || 'Could not create proposal.'),
  });

  const sendProposalMutation = useMutation({
    mutationFn: (proposalId) => sendProposal(proposalId),
    onSuccess: (sent) => {
      setFeedback(`Proposal ${sent.reference} sent to client.`);
      queryClient.invalidateQueries({ queryKey: ['requests'] });
      queryClient.invalidateQueries({ queryKey: ['proposals', selectedRequest?.public_id] });
    },
    onError: (err) => setFeedback(err.message || 'Could not send proposal.'),
  });

  async function handleLogout() {
    await logout();
    navigate('/login', { replace: true });
  }

  function handleSelectRequest(req) {
    setSelectedRequest(req);
    setTitle(`${req.title} — Proposal`);
    setScope(req.description);
    setFeedback('');
  }

  function handleCreateProposal(event) {
    event.preventDefault();
    if (!selectedRequest) return;
    setFeedback('');
    createProposalMutation.mutate({
      requestId: selectedRequest.public_id,
      payload: {
        title,
        scope,
        total_amount: totalAmount,
        currency: 'USD',
        estimated_days: Number(estimatedDays),
        valid_until: validUntil,
        milestones: milestoneTitle.trim()
          ? [{ title: milestoneTitle.trim(), amount: totalAmount }]
          : [],
      },
    });
  }

  const requests = requestsQuery.data?.results || [];
  const projects = projectsQuery.data?.results || [];
  const selectedProposals = selectedProposalsQuery.data?.results || [];

  return (
    <div className="min-vh-100 db-surface-cream">
      <nav className="navbar navbar-dark bg-primary px-4">
        <span className="navbar-brand fw-semibold">DevBridge · Engineer Workspace</span>
        <div className="d-flex align-items-center gap-3">
          <span className="text-light small">{user?.email}</span>
          <button type="button" className="btn btn-outline-light btn-sm" onClick={handleLogout}>
            Sign out
          </button>
        </div>
      </nav>

      <main className="container py-4">
        <div className="row g-4">
          <div className="col-lg-6">
            <div className="card shadow-sm mb-4">
              <div className="card-body">
                <h1 className="h5 text-primary mb-3">Incoming Service Requests</h1>
                {requestsQuery.isLoading ? (
                  <p className="text-muted small mb-0">Loading requests...</p>
                ) : requests.length === 0 ? (
                  <p className="text-muted small mb-0">No service requests yet.</p>
                ) : (
                  requests.map((req) => (
                    <div
                      key={req.public_id}
                      className={`border rounded p-3 mb-2 ${
                        selectedRequest?.public_id === req.public_id
                          ? 'border-primary bg-white'
                          : 'bg-light'
                      }`}
                    >
                      <div className="d-flex justify-content-between align-items-center">
                        <div>
                          <span className="badge text-bg-dark me-2">{req.reference}</span>
                          <strong>{req.title}</strong>
                        </div>
                        <span className="badge text-bg-secondary">{req.status}</span>
                      </div>
                      <p className="small text-muted mt-1 mb-2">
                        {req.client_name || req.client_email} · {req.budget_range_label}
                      </p>
                      <button
                        type="button"
                        className="btn btn-outline-primary btn-sm"
                        onClick={() => handleSelectRequest(req)}
                      >
                        Manage Proposals
                      </button>
                    </div>
                  ))
                )}
              </div>
            </div>

            <div className="card shadow-sm">
              <div className="card-body">
                <h2 className="h5 text-primary mb-3">Active Projects</h2>
                {projectsQuery.isLoading ? (
                  <p className="text-muted small mb-0">Loading projects...</p>
                ) : projects.length === 0 ? (
                  <p className="text-muted small mb-0">No active projects yet.</p>
                ) : (
                  projects.map((project) => (
                    <div key={project.public_id} className="border rounded p-3 mb-2 bg-white">
                      <div className="d-flex justify-content-between align-items-center">
                        <div>
                          <span className="badge text-bg-primary me-2">{project.reference}</span>
                          <strong>{project.title}</strong>
                        </div>
                        <span className="badge text-bg-light border">{project.status}</span>
                      </div>
                      <p className="small text-muted mb-1 mt-1">
                        Client: {project.client_email} · Progress: {project.progress}%
                      </p>
                      <div className="small text-muted">
                        Milestones: {project.milestones?.length || 0}
                      </div>
                    </div>
                  ))
                )}
              </div>
            </div>
          </div>

          <div className="col-lg-6">
            <div className="card shadow-sm db-accent-border">
              <div className="card-body">
                <h2 className="h5 text-primary mb-3">
                  {selectedRequest
                    ? `Proposals for ${selectedRequest.reference}`
                    : 'Select a Request to Create a Proposal'}
                </h2>

                {feedback && (
                  <div className="alert alert-info py-2 small" role="status">
                    {feedback}
                  </div>
                )}

                {selectedRequest && (
                  <>
                    <form onSubmit={handleCreateProposal} className="mb-4">
                      <div className="mb-2">
                        <label htmlFor="prop-title" className="form-label small fw-semibold">
                          Proposal title
                        </label>
                        <input
                          id="prop-title"
                          type="text"
                          className="form-control"
                          value={title}
                          onChange={(e) => setTitle(e.target.value)}
                          required
                        />
                      </div>
                      <div className="mb-2">
                        <label htmlFor="prop-scope" className="form-label small fw-semibold">
                          Scope
                        </label>
                        <textarea
                          id="prop-scope"
                          rows={3}
                          className="form-control"
                          value={scope}
                          onChange={(e) => setScope(e.target.value)}
                          required
                        />
                      </div>
                      <div className="row g-2 mb-2">
                        <div className="col-sm-4">
                          <label htmlFor="prop-amount" className="form-label small fw-semibold">
                            Total (USD)
                          </label>
                          <input
                            id="prop-amount"
                            type="number"
                            step="0.01"
                            className="form-control"
                            value={totalAmount}
                            onChange={(e) => setTotalAmount(e.target.value)}
                            required
                          />
                        </div>
                        <div className="col-sm-4">
                          <label htmlFor="prop-days" className="form-label small fw-semibold">
                            Est. days
                          </label>
                          <input
                            id="prop-days"
                            type="number"
                            min={1}
                            className="form-control"
                            value={estimatedDays}
                            onChange={(e) => setEstimatedDays(e.target.value)}
                            required
                          />
                        </div>
                        <div className="col-sm-4">
                          <label htmlFor="prop-valid" className="form-label small fw-semibold">
                            Valid until
                          </label>
                          <input
                            id="prop-valid"
                            type="date"
                            className="form-control"
                            value={validUntil}
                            onChange={(e) => setValidUntil(e.target.value)}
                            required
                          />
                        </div>
                      </div>
                      <div className="mb-3">
                        <label htmlFor="prop-milestone" className="form-label small fw-semibold">
                          Primary milestone
                        </label>
                        <input
                          id="prop-milestone"
                          type="text"
                          className="form-control"
                          value={milestoneTitle}
                          onChange={(e) => setMilestoneTitle(e.target.value)}
                        />
                      </div>
                      <button
                        type="submit"
                        className="btn btn-primary btn-sm"
                        disabled={createProposalMutation.isPending}
                      >
                        {createProposalMutation.isPending
                          ? 'Creating draft...'
                          : 'Create Draft Proposal'}
                      </button>
                    </form>

                    <h3 className="h6 text-muted">Existing Proposals</h3>
                    {selectedProposals.length === 0 ? (
                      <p className="small text-muted mb-0">No proposals created yet.</p>
                    ) : (
                      selectedProposals.map((p) => (
                        <div
                          key={p.public_id}
                          className="border rounded p-2 mb-2 d-flex justify-content-between align-items-center bg-white"
                        >
                          <div className="small">
                            <strong>{p.reference}</strong> (v{p.version}) · {p.currency}{' '}
                            {p.total_amount} ·{' '}
                            <span className="badge text-bg-secondary">{p.status}</span>
                          </div>
                          {p.status === 'DRAFT' && (
                            <button
                              type="button"
                              className="btn btn-success btn-sm"
                              disabled={sendProposalMutation.isPending}
                              onClick={() => sendProposalMutation.mutate(p.public_id)}
                            >
                              Send to Client
                            </button>
                          )}
                        </div>
                      ))
                    )}
                  </>
                )}
              </div>
            </div>
          </div>
        </div>
      </main>
    </div>
  );
}
