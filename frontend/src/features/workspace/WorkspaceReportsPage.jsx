import { useQuery } from '@tanstack/react-query';
import { getWorkspaceReports } from './workspaceApi';

export default function WorkspaceReportsPage() {
  const repQuery = useQuery({
    queryKey: ['workspace-reports'],
    queryFn: getWorkspaceReports,
  });

  if (repQuery.isLoading) {
    return <p className="small text-muted">Loading operational reports...</p>;
  }

  const data = repQuery.data || {};
  const pipelineCounts = data.pipeline_counts || {};
  const proposals = data.proposals || {};
  const utmSources = data.utm_sources || [];

  return (
    <div>
      <h1 className="h4 text-primary mb-3">Operational Reports</h1>

      <div className="row g-3 mb-4">
        <div className="col-md-4">
          <div className="card shadow-sm db-accent-border">
            <div className="card-body">
              <div className="small text-muted">Proposal Win Rate</div>
              <div className="h3 text-primary mb-0">{proposals.win_rate_percent ?? 0}%</div>
              <div className="small text-muted">
                Accepted: {proposals.accepted || 0} · Declined: {proposals.declined || 0} · Expired:{' '}
                {proposals.expired || 0}
              </div>
            </div>
          </div>
        </div>
        <div className="col-md-4">
          <div className="card shadow-sm db-accent-border">
            <div className="card-body">
              <div className="small text-muted">Average First Response Time</div>
              <div className="h3 text-primary mb-0">{data.avg_response_hours ?? 0} hrs</div>
            </div>
          </div>
        </div>
      </div>

      <div className="row g-4">
        <div className="col-md-6">
          <div className="card shadow-sm">
            <div className="card-body">
              <h2 className="h6 text-primary mb-3">Pipeline Breakdown</h2>
              <ul className="list-group list-group-flush small">
                {Object.entries(pipelineCounts).map(([st, count]) => (
                  <li key={st} className="list-group-item px-0 d-flex justify-content-between">
                    <span>{st}</span>
                    <strong>{count}</strong>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </div>

        <div className="col-md-6">
          <div className="card shadow-sm">
            <div className="card-body">
              <h2 className="h6 text-primary mb-3">Enquiry Lead Sources (UTM)</h2>
              {utmSources.length === 0 ? (
                <p className="small text-muted mb-0">No enquiry attribution data yet.</p>
              ) : (
                <ul className="list-group list-group-flush small">
                  {utmSources.map((row) => (
                    <li
                      key={row.utm_source}
                      className="list-group-item px-0 d-flex justify-content-between"
                    >
                      <span>{row.utm_source}</span>
                      <strong>{row.count}</strong>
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
