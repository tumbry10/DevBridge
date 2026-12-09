import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { getRequestDetail, listRequests, transitionRequest } from '../requests/requestsApi';

const CANCELLABLE = new Set(['SUBMITTED', 'IN_REVIEW', 'AWAITING_CLIENT', 'PROPOSAL_SENT']);

export default function PortalRequestsPage() {
  const queryClient = useQueryClient();
  const [selectedId, setSelectedId] = useState(null);
  const [feedback, setFeedback] = useState('');

  const requestsQuery = useQuery({ queryKey: ['requests'], queryFn: listRequests });
  const detailQuery = useQuery({
    queryKey: ['request-detail', selectedId],
    queryFn: () => getRequestDetail(selectedId),
    enabled: Boolean(selectedId),
  });

  const cancelMutation = useMutation({
    mutationFn: (id) => transitionRequest(id, 'CANCELLED', 'Cancelled by client in portal.'),
    onSuccess: () => {
      setFeedback('Request cancelled.');
      queryClient.invalidateQueries({ queryKey: ['requests'] });
      queryClient.invalidateQueries({ queryKey: ['request-detail', selectedId] });
    },
    onError: (err) => setFeedback(err.message || 'Could not cancel request.'),
  });

  const requests = requestsQuery.data?.results || [];
  const detail = detailQuery.data;

  return (
    <div>
      <div className="d-flex justify-content-between align-items-center mb-3">
        <h1 className="h4 text-primary mb-0">My Service Requests</h1>
        <Link to="/start-request" className="btn btn-primary btn-sm">
          + New Request
        </Link>
      </div>

      {feedback && (
        <div className="alert alert-info py-2 small" role="status">
          {feedback}
        </div>
      )}

      <div className="row g-4">
        <div className="col-lg-6">
          {requestsQuery.isLoading ? (
            <p className="small text-muted">Loading requests...</p>
          ) : requests.length === 0 ? (
            <div className="card p-4 text-muted small">
              You have no requests yet. Click &ldquo;+ New Request&rdquo; to begin.
            </div>
          ) : (
            requests.map((req) => (
              <div
                key={req.public_id}
                className={`card shadow-sm mb-2 ${
                  selectedId === req.public_id ? 'border-primary' : ''
                }`}
              >
                <div className="card-body">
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
                    onClick={() => setSelectedId(req.public_id)}
                  >
                    View Details &amp; History
                  </button>
                </div>
              </div>
            ))
          )}
        </div>

        <div className="col-lg-6">
          {detail && (
            <div className="card shadow-sm db-accent-border">
              <div className="card-body">
                <div className="d-flex justify-content-between align-items-start">
                  <div>
                    <span className="badge text-bg-dark me-2">{detail.reference}</span>
                    <h2 className="h5 d-inline text-primary">{detail.title}</h2>
                  </div>
                  <span className="badge text-bg-warning text-dark">
                    {detail.client_status_label}
                  </span>
                </div>
                <p className="small text-muted mt-2">{detail.description}</p>
                <div className="small mb-3">
                  <strong>Budget:</strong> {detail.budget_range_label}
                  {detail.timeline ? ` · Timeline: ${detail.timeline}` : ''}
                </div>

                {detail.answers?.length > 0 && (
                  <div className="mb-3">
                    <h3 className="h6 text-primary">Intake Answers</h3>
                    <ul className="list-group list-group-flush small">
                      {detail.answers.map((a, idx) => (
                        <li key={idx} className="list-group-item px-0 py-1">
                          <strong>{a.question_label_snapshot}:</strong> {String(a.answer_value)}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}

                <h3 className="h6 text-primary">Status History</h3>
                <ul className="list-group list-group-flush small mb-3">
                  {(detail.status_history || []).map((h, idx) => (
                    <li key={idx} className="list-group-item px-0 py-1">
                      <strong>{h.new_status}</strong> {h.note ? `— ${h.note}` : ''}
                    </li>
                  ))}
                </ul>

                {CANCELLABLE.has(detail.status) && (
                  <button
                    type="button"
                    className="btn btn-outline-danger btn-sm"
                    disabled={cancelMutation.isPending}
                    onClick={() => cancelMutation.mutate(detail.public_id)}
                  >
                    Cancel Request
                  </button>
                )}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

