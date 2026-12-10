import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { getRequestDetail, listRequests, transitionRequest } from '../requests/requestsApi';

export default function WorkspaceRequestsPage() {
  const queryClient = useQueryClient();
  const [selectedId, setSelectedId] = useState(null);
  const [note, setNote] = useState('');
  const [feedback, setFeedback] = useState('');

  const reqsQuery = useQuery({ queryKey: ['requests'], queryFn: listRequests });
  const detailQuery = useQuery({
    queryKey: ['request-detail', selectedId],
    queryFn: () => getRequestDetail(selectedId),
    enabled: Boolean(selectedId),
  });

  const transitionMutation = useMutation({
    mutationFn: ({ id, target }) => transitionRequest(id, target, note),
    onSuccess: (updated) => {
      setNote('');
      setFeedback(`Transitioned ${updated.reference} to ${updated.status}.`);
      queryClient.invalidateQueries({ queryKey: ['requests'] });
      queryClient.invalidateQueries({ queryKey: ['request-detail', selectedId] });
      queryClient.invalidateQueries({ queryKey: ['workspace-pipeline'] });
    },
    onError: (err) => setFeedback(err.message || 'Transition failed.'),
  });

  const requests = reqsQuery.data?.results || [];
  const detail = detailQuery.data;

  return (
    <div>
      <h1 className="h4 text-primary mb-3">Service Requests</h1>
      {feedback && (
        <div className="alert alert-info py-2 small" role="status">
          {feedback}
        </div>
      )}

      <div className="row g-4">
        <div className="col-lg-6">
          {requests.map((r) => (
            <div
              key={r.public_id}
              className={`card shadow-sm mb-2 ${selectedId === r.public_id ? 'border-primary' : ''}`}
            >
              <div className="card-body">
                <div className="d-flex justify-content-between">
                  <div>
                    <span className="badge text-bg-dark me-2">{r.reference}</span>
                    <strong>{r.title}</strong>
                  </div>
                  <span className="badge text-bg-secondary">{r.status}</span>
                </div>
                <div className="small text-muted mt-1 mb-2">
                  {r.client_name || r.client_email} · {r.budget_range_label}
                </div>
                <button
                  type="button"
                  className="btn btn-outline-primary btn-sm"
                  onClick={() => setSelectedId(r.public_id)}
                >
                  Inspect &amp; Transition
                </button>
              </div>
            </div>
          ))}
        </div>

        <div className="col-lg-6">
          {detail && (
            <div className="card shadow-sm db-accent-border">
              <div className="card-body">
                <h2 className="h5 text-primary">
                  {detail.reference} — {detail.title}
                </h2>
                <p className="small text-muted">{detail.description}</p>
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

                <div className="mb-2">
                  <input
                    type="text"
                    className="form-control form-control-sm"
                    placeholder="Optional transition note..."
                    value={note}
                    onChange={(e) => setNote(e.target.value)}
                  />
                </div>
                <div className="d-flex flex-wrap gap-2 mb-3">
                  {['IN_REVIEW', 'AWAITING_CLIENT', 'NOT_A_FIT', 'CLOSED'].map((st) => (
                    <button
                      key={st}
                      type="button"
                      className="btn btn-outline-primary btn-sm"
                      onClick={() =>
                        transitionMutation.mutate({ id: detail.public_id, target: st })
                      }
                    >
                      Move → {st}
                    </button>
                  ))}
                </div>

                <h3 className="h6 text-primary">Status History</h3>
                <ul className="list-group list-group-flush small">
                  {(detail.status_history || []).map((h, idx) => (
                    <li key={idx} className="list-group-item px-0 py-1">
                      <strong>{h.new_status}</strong> {h.note ? `— ${h.note}` : ''}
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
