import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { listAuditLogs } from './workspaceApi';

export default function WorkspaceAuditLogsPage() {
  const [objectType, setObjectType] = useState('');
  const [action, setAction] = useState('');

  const logsQuery = useQuery({
    queryKey: ['audit-logs', objectType, action],
    queryFn: () =>
      listAuditLogs({
        ...(objectType ? { object_type: objectType } : {}),
        ...(action ? { action } : {}),
      }),
  });

  const logs = logsQuery.data?.results || [];

  return (
    <div>
      <h1 className="h4 text-primary mb-3">Activity &amp; Audit Logs (Read-Only)</h1>

      <div className="row g-2 mb-3">
        <div className="col-md-3">
          <input
            type="text"
            className="form-control form-control-sm"
            placeholder="Filter object_type (e.g. Proposal)"
            value={objectType}
            onChange={(e) => setObjectType(e.target.value)}
          />
        </div>
        <div className="col-md-3">
          <input
            type="text"
            className="form-control form-control-sm"
            placeholder="Filter action (e.g. PROPOSAL_SENT)"
            value={action}
            onChange={(e) => setAction(e.target.value)}
          />
        </div>
      </div>

      <div className="card shadow-sm">
        <div className="table-responsive">
          <table className="table table-sm mb-0 small">
            <thead className="table-light">
              <tr>
                <th>Time (UTC)</th>
                <th>Action</th>
                <th>Object</th>
                <th>Actor</th>
                <th>Description</th>
              </tr>
            </thead>
            <tbody>
              {logs.map((row) => (
                <tr key={row.id}>
                  <td className="text-nowrap">{row.created_at?.slice(0, 19).replace('T', ' ')}</td>
                  <td>
                    <span className="badge text-bg-light border">{row.action}</span>
                  </td>
                  <td>
                    {row.object_type} ({String(row.object_id).slice(0, 8)})
                  </td>
                  <td>{row.actor_email || 'System'}</td>
                  <td>{row.description}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

