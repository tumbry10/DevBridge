import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { useAuth } from '../auth/useAuth';
import { listProjects } from '../projects/projectsApi';
import { listProposals } from '../proposals/proposalsApi';
import { listRequests } from '../requests/requestsApi';

export default function PortalDashboardPage() {
  const { user } = useAuth();
  const requestsQuery = useQuery({ queryKey: ['requests'], queryFn: listRequests });
  const proposalsQuery = useQuery({ queryKey: ['proposals'], queryFn: listProposals });
  const projectsQuery = useQuery({ queryKey: ['projects'], queryFn: listProjects });

  const requests = requestsQuery.data?.results || [];
  const proposals = proposalsQuery.data?.results || [];
  const projects = projectsQuery.data?.results || [];

  const awaitingInfo = requests.filter((r) => r.status === 'AWAITING_CLIENT');
  const pendingProposals = proposals.filter((p) => p.status === 'SENT');
  const submittedMilestones = projects.flatMap((proj) =>
    (proj.milestones || [])
      .filter((m) => m.status === 'SUBMITTED_FOR_REVIEW')
      .map((m) => ({ ...m, projectTitle: proj.title, projectRef: proj.reference }))
  );
  const deliveredProjects = projects.filter((p) => p.status === 'DELIVERED');

  const totalActions =
    awaitingInfo.length +
    pendingProposals.length +
    submittedMilestones.length +
    deliveredProjects.length;

  return (
    <div>
      <div className="d-flex flex-wrap justify-content-between align-items-center gap-2 mb-4">
        <div>
          <h1 className="h4 text-primary mb-0">Welcome, {user?.full_name || user?.email}</h1>
          <p className="small text-muted mb-0">
            Here is what needs your attention across your projects.
          </p>
        </div>
        <Link to="/start-request" className="btn btn-primary btn-sm">
          + Start a New Request
        </Link>
      </div>

      <section className="card shadow-sm db-accent-border mb-4">
        <div className="card-body">
          <h2 className="h5 text-primary mb-3">
            Needs Your Attention{' '}
            <span className="badge text-bg-warning text-dark ms-1">{totalActions}</span>
          </h2>
          {totalActions === 0 ? (
            <p className="small text-muted mb-0">
              You are all caught up! No pending approvals or clarifications right now.
            </p>
          ) : (
            <div className="list-group list-group-flush">
              {pendingProposals.map((p) => (
                <div
                  key={p.public_id}
                  className="list-group-item px-0 d-flex justify-content-between align-items-center"
                >
                  <div>
                    <span className="badge text-bg-primary me-2">Proposal Ready</span>
                    <strong>{p.title}</strong> ({p.currency} {p.total_amount})
                  </div>
                  <Link to="/portal/proposals" className="btn btn-outline-primary btn-sm">
                    Review Proposal
                  </Link>
                </div>
              ))}
              {awaitingInfo.map((r) => (
                <div
                  key={r.public_id}
                  className="list-group-item px-0 d-flex justify-content-between align-items-center"
                >
                  <div>
                    <span className="badge text-bg-warning text-dark me-2">Clarification</span>
                    <strong>{r.title}</strong> ({r.reference})
                  </div>
                  <Link to="/portal/messages" className="btn btn-outline-primary btn-sm">
                    Reply in Messages
                  </Link>
                </div>
              ))}
              {submittedMilestones.map((m) => (
                <div
                  key={m.public_id}
                  className="list-group-item px-0 d-flex justify-content-between align-items-center"
                >
                  <div>
                    <span className="badge text-bg-info text-dark me-2">Milestone Review</span>
                    <strong>{m.title}</strong> on {m.projectRef}
                  </div>
                  <Link to="/portal/projects" className="btn btn-outline-primary btn-sm">
                    Review Milestone
                  </Link>
                </div>
              ))}
              {deliveredProjects.map((proj) => (
                <div
                  key={proj.public_id}
                  className="list-group-item px-0 d-flex justify-content-between align-items-center"
                >
                  <div>
                    <span className="badge text-bg-success me-2">Ready for Sign-Off</span>
                    <strong>{proj.title}</strong> ({proj.reference})
                  </div>
                  <Link to="/portal/projects" className="btn btn-primary btn-sm">
                    Sign Off Delivery
                  </Link>
                </div>
              ))}
            </div>
          )}
        </div>
      </section>

      <div className="row g-3">
        <div className="col-md-4">
          <div className="card shadow-sm h-100">
            <div className="card-body">
              <div className="small text-muted">Service Requests</div>
              <div className="h3 text-primary mb-2">{requests.length}</div>
              <Link to="/portal/requests" className="small">
                View all requests →
              </Link>
            </div>
          </div>
        </div>
        <div className="col-md-4">
          <div className="card shadow-sm h-100">
            <div className="card-body">
              <div className="small text-muted">Proposals</div>
              <div className="h3 text-primary mb-2">{proposals.length}</div>
              <Link to="/portal/proposals" className="small">
                Review proposals →
              </Link>
            </div>
          </div>
        </div>
        <div className="col-md-4">
          <div className="card shadow-sm h-100">
            <div className="card-body">
              <div className="small text-muted">Active Projects</div>
              <div className="h3 text-primary mb-2">{projects.length}</div>
              <Link to="/portal/projects" className="small">
                Track milestones →
              </Link>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

