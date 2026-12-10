import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { getWorkspaceToday } from './workspaceApi';

export default function WorkspaceTodayPage() {
  const todayQuery = useQuery({
    queryKey: ['workspace-today'],
    queryFn: getWorkspaceToday,
  });

  if (todayQuery.isLoading) {
    return <p className="small text-muted">Loading Today view...</p>;
  }

  const data = todayQuery.data || {};
  const newRequests = data.new_requests || [];
  const openProposals = data.open_proposals || [];
  const dueMilestones = data.due_milestones || [];
  const counts = data.counts || {};

  return (
    <div>
      <div className="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-4">
        <div>
          <h1 className="h4 text-primary mb-0">Today</h1>
          <p className="small text-muted mb-0">
            Immediate priorities across intake, proposals, and active delivery.
          </p>
        </div>
        <div className="d-flex gap-2">
          <Link to="/workspace/enquiries" className="btn btn-outline-primary btn-sm">
            New Enquiries ({counts.new_enquiries || 0})
          </Link>
          <Link to="/workspace/pipeline" className="btn btn-primary btn-sm">
            Open Pipeline Board
          </Link>
        </div>
      </div>

      <div className="row g-4">
        <div className="col-lg-4">
          <div className="card shadow-sm db-accent-border h-100">
            <div className="card-body">
              <h2 className="h6 text-primary mb-3">New Requests ({newRequests.length})</h2>
              {newRequests.length === 0 ? (
                <p className="small text-muted mb-0">No new unreviewed requests.</p>
              ) : (
                <ul className="list-group list-group-flush small">
                  {newRequests.map((r) => (
                    <li key={r.public_id} className="list-group-item px-0">
                      <div className="d-flex justify-content-between">
                        <strong>{r.reference}</strong>
                        <span className="badge text-bg-light border">{r.age_days}d old</span>
                      </div>
                      <div>{r.title}</div>
                      <div className="text-muted">{r.client_email}</div>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        </div>

        <div className="col-lg-4">
          <div className="card shadow-sm db-accent-border h-100">
            <div className="card-body">
              <h2 className="h6 text-primary mb-3">Open Proposals ({openProposals.length})</h2>
              {openProposals.length === 0 ? (
                <p className="small text-muted mb-0">No proposals awaiting client response.</p>
              ) : (
                <ul className="list-group list-group-flush small">
                  {openProposals.map((p) => (
                    <li key={p.public_id} className="list-group-item px-0">
                      <div className="d-flex justify-content-between">
                        <strong>{p.reference}</strong>
                        <span className="badge text-bg-warning text-dark">
                          Sent {p.days_since_sent}d ago
                        </span>
                      </div>
                      <div>
                        {p.title} ({p.currency} {p.total_amount})
                      </div>
                      <div className="text-muted">Valid until {p.valid_until}</div>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        </div>

        <div className="col-lg-4">
          <div className="card shadow-sm db-accent-border h-100">
            <div className="card-body">
              <h2 className="h6 text-primary mb-3">Active Milestones ({dueMilestones.length})</h2>
              {dueMilestones.length === 0 ? (
                <p className="small text-muted mb-0">No active milestones due.</p>
              ) : (
                <ul className="list-group list-group-flush small">
                  {dueMilestones.map((m) => (
                    <li key={m.public_id} className="list-group-item px-0">
                      <div className="d-flex justify-content-between">
                        <strong>{m.project_reference}</strong>
                        <span className="badge text-bg-secondary">{m.status}</span>
                      </div>
                      <div>{m.title}</div>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

