import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { transitionRequest } from '../requests/requestsApi';
import { getWorkspacePipeline } from './workspaceApi';

const STAGE_ORDER = [
  { key: 'SUBMITTED', label: 'Submitted' },
  { key: 'IN_REVIEW', label: 'In Review' },
  { key: 'AWAITING_CLIENT', label: 'Awaiting Client' },
  { key: 'PROPOSAL_SENT', label: 'Proposal Sent' },
  { key: 'WON', label: 'Won' },
  { key: 'LOST', label: 'Lost' },
];

export default function WorkspacePipelinePage() {
  const queryClient = useQueryClient();
  const pipeQuery = useQuery({
    queryKey: ['workspace-pipeline'],
    queryFn: getWorkspacePipeline,
  });

  const moveMutation = useMutation({
    mutationFn: ({ id, target }) => transitionRequest(id, target),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ['workspace-pipeline'] });
      queryClient.invalidateQueries({ queryKey: ['requests'] });
    },
  });

  const stages = pipeQuery.data?.stages || {};

  return (
    <div>
      <h1 className="h4 text-primary mb-3">Pipeline Board</h1>
      {pipeQuery.isLoading ? (
        <p className="small text-muted">Loading pipeline...</p>
      ) : (
        <div className="row g-3 flex-nowrap overflow-auto pb-2">
          {STAGE_ORDER.map((stage) => {
            const items = stages[stage.key] || [];
            return (
              <div
                key={stage.key}
                className="col-10 col-md-4 col-xl-2"
                style={{ minWidth: '240px' }}
              >
                <div className="card shadow-sm h-100">
                  <div className="card-header bg-white d-flex justify-content-between align-items-center py-2">
                    <strong className="small text-primary">{stage.label}</strong>
                    <span className="badge text-bg-light border">{items.length}</span>
                  </div>
                  <div className="card-body p-2">
                    {items.length === 0 ? (
                      <p className="small text-muted text-center my-3">Empty</p>
                    ) : (
                      items.map((req) => (
                        <div key={req.public_id} className="border rounded p-2 mb-2 bg-light small">
                          <div className="d-flex justify-content-between mb-1">
                            <span className="badge text-bg-dark">{req.reference}</span>
                            <span className="badge text-bg-warning text-dark">
                              {req.days_in_stage}d
                            </span>
                          </div>
                          <div className="fw-semibold">{req.title}</div>
                          <div className="text-muted mb-2">
                            {req.client_name || req.client_email}
                          </div>
                          {stage.key === 'SUBMITTED' && (
                            <button
                              type="button"
                              className="btn btn-outline-primary btn-sm w-100 py-0"
                              onClick={() =>
                                moveMutation.mutate({ id: req.public_id, target: 'IN_REVIEW' })
                              }
                            >
                              Move to In Review
                            </button>
                          )}
                          {stage.key === 'IN_REVIEW' && (
                            <button
                              type="button"
                              className="btn btn-outline-secondary btn-sm w-100 py-0"
                              onClick={() =>
                                moveMutation.mutate({
                                  id: req.public_id,
                                  target: 'AWAITING_CLIENT',
                                })
                              }
                            >
                              Request Info
                            </button>
                          )}
                        </div>
                      ))
                    )}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
