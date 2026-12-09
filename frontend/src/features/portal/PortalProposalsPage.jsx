import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  acceptProposal,
  declineProposal,
  listProposals,
  proposalPdfUrl,
} from '../proposals/proposalsApi';

export default function PortalProposalsPage() {
  const queryClient = useQueryClient();
  const [confirmAcceptId, setConfirmAcceptId] = useState(null);
  const [declineReason, setDeclineReason] = useState('');
  const [feedback, setFeedback] = useState('');

  const proposalsQuery = useQuery({ queryKey: ['proposals'], queryFn: listProposals });

  const acceptMutation = useMutation({
    mutationFn: (id) => acceptProposal(id),
    onSuccess: (data) => {
      setConfirmAcceptId(null);
      setFeedback(`Proposal accepted! Project ${data.project.reference} has been created.`);
      queryClient.invalidateQueries({ queryKey: ['proposals'] });
      queryClient.invalidateQueries({ queryKey: ['projects'] });
      queryClient.invalidateQueries({ queryKey: ['requests'] });
    },
    onError: (err) => setFeedback(err.message || 'Could not accept proposal.'),
  });

  const declineMutation = useMutation({
    mutationFn: ({ id, reason }) => declineProposal(id, reason),
    onSuccess: () => {
      setDeclineReason('');
      setFeedback('Proposal declined.');
      queryClient.invalidateQueries({ queryKey: ['proposals'] });
      queryClient.invalidateQueries({ queryKey: ['requests'] });
    },
    onError: (err) => setFeedback(err.message || 'Could not decline proposal.'),
  });

  const proposals = proposalsQuery.data?.results || [];

  return (
    <div>
      <h1 className="h4 text-primary mb-3">My Proposals</h1>

      {feedback && (
        <div className="alert alert-info py-2 small" role="status">
          {feedback}
        </div>
      )}

      {proposalsQuery.isLoading ? (
        <p className="small text-muted">Loading proposals...</p>
      ) : proposals.length === 0 ? (
        <div className="card p-4 text-muted small">
          Proposals sent by your engineer will appear here for review.
        </div>
      ) : (
        proposals.map((p) => (
          <div key={p.public_id} className="card shadow-sm db-accent-border mb-3">
            <div className="card-body">
              <div className="d-flex flex-wrap justify-content-between align-items-start gap-2 mb-2">
                <div>
                  <span className="badge text-bg-dark me-2">{p.reference}</span>
                  <strong className="fs-5 text-primary">{p.title}</strong>
                  <span className="badge text-bg-secondary ms-2">v{p.version}</span>
                </div>
                <div className="d-flex gap-2 align-items-center">
                  <span className="badge text-bg-primary">{p.status}</span>
                  <a
                    href={proposalPdfUrl(p.public_id)}
                    className="btn btn-outline-primary btn-sm"
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    Download PDF
                  </a>
                </div>
              </div>

              <div className="bg-light rounded p-3 mb-3 d-flex flex-wrap gap-4 small">
                <div>
                  <strong>Total:</strong> {p.currency} {p.total_amount}
                </div>
                <div>
                  <strong>Timeline:</strong> {p.estimated_days} days
                </div>
                <div>
                  <strong>Valid until:</strong> {p.valid_until}
                </div>
              </div>

              <p className="small mb-3">{p.scope}</p>

              {p.deliverables?.length > 0 && (
                <div className="mb-3">
                  <h2 className="h6 text-primary">Deliverables</h2>
                  <ul className="small mb-0">
                    {p.deliverables.map((d, idx) => (
                      <li key={idx}>
                        <strong>{d.title}</strong>
                        {d.description ? ` — ${d.description}` : ''}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {p.milestones?.length > 0 && (
                <div className="mb-3">
                  <h2 className="h6 text-primary">Milestone Plan</h2>
                  <ul className="list-group list-group-flush small">
                    {p.milestones.map((m, idx) => (
                      <li
                        key={idx}
                        className="list-group-item px-0 py-1 d-flex justify-content-between"
                      >
                        <span>{m.title}</span>
                        {m.amount && (
                          <span className="text-muted">
                            {p.currency} {m.amount}
                          </span>
                        )}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {p.status === 'SENT' && (
                <div className="border-top pt-3 d-flex flex-wrap gap-2 align-items-center">
                  {confirmAcceptId === p.public_id ? (
                    <>
                      <button
                        type="button"
                        className="btn btn-primary btn-sm"
                        disabled={acceptMutation.isPending}
                        onClick={() => acceptMutation.mutate(p.public_id)}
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
                        onClick={() => setConfirmAcceptId(p.public_id)}
                      >
                        Accept Proposal
                      </button>
                      <input
                        type="text"
                        className="form-control form-control-sm"
                        style={{ maxWidth: '240px' }}
                        placeholder="Optional decline reason"
                        value={declineReason}
                        onChange={(e) => setDeclineReason(e.target.value)}
                      />
                      <button
                        type="button"
                        className="btn btn-outline-danger btn-sm"
                        disabled={declineMutation.isPending}
                        onClick={() =>
                          declineMutation.mutate({ id: p.public_id, reason: declineReason })
                        }
                      >
                        Decline
                      </button>
                    </>
                  )}
                </div>
              )}
            </div>
          </div>
        ))
      )}
    </div>
  );
}

