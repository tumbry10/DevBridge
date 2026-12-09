import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  acceptChangeRequest,
  approveMilestone,
  completeProject,
  declineChangeRequest,
  listProjectChangeRequests,
  listProjects,
  listProjectTasks,
  listProjectUpdates,
  requestMilestoneChanges,
} from '../projects/projectsApi';

function ProjectDetailPanel({ project, onMutated }) {
  const [commentByMilestone, setCommentByMilestone] = useState({});
  const [feedback, setFeedback] = useState('');

  const tasksQuery = useQuery({
    queryKey: ['project-tasks', project.public_id],
    queryFn: () => listProjectTasks(project.public_id),
  });
  const updatesQuery = useQuery({
    queryKey: ['project-updates', project.public_id],
    queryFn: () => listProjectUpdates(project.public_id),
  });
  const crQuery = useQuery({
    queryKey: ['project-crs', project.public_id],
    queryFn: () => listProjectChangeRequests(project.public_id),
  });

  const approveMutation = useMutation({
    mutationFn: ({ mId, comment }) => approveMilestone(project.public_id, mId, comment),
    onSuccess: () => {
      setFeedback('Milestone approved.');
      onMutated();
    },
    onError: (err) => setFeedback(err.message || 'Could not approve milestone.'),
  });

  const changesMutation = useMutation({
    mutationFn: ({ mId, comment }) => requestMilestoneChanges(project.public_id, mId, comment),
    onSuccess: () => {
      setFeedback('Requested changes sent to your engineer.');
      onMutated();
    },
    onError: (err) => setFeedback(err.message || 'Please provide a comment explaining changes.'),
  });

  const acceptCrMutation = useMutation({
    mutationFn: (crId) => acceptChangeRequest(crId),
    onSuccess: () => {
      setFeedback('Change request accepted.');
      onMutated();
    },
    onError: (err) => setFeedback(err.message || 'Could not accept change request.'),
  });

  const declineCrMutation = useMutation({
    mutationFn: (crId) => declineChangeRequest(crId),
    onSuccess: () => {
      setFeedback('Change request declined.');
      onMutated();
    },
    onError: (err) => setFeedback(err.message || 'Could not decline change request.'),
  });

  const completeMutation = useMutation({
    mutationFn: () => completeProject(project.public_id),
    onSuccess: () => {
      setFeedback('Project signed off as Completed!');
      onMutated();
    },
    onError: (err) => setFeedback(err.message || 'Could not complete project.'),
  });

  const tasks = tasksQuery.data?.results || [];
  const updates = updatesQuery.data?.results || [];
  const crs = crQuery.data?.results || [];

  return (
    <div className="mt-3 border-top pt-3">
      {feedback && (
        <div className="alert alert-info py-2 small" role="status">
          {feedback}
        </div>
      )}

      <h3 className="h6 text-primary">Milestones</h3>
      <ul className="list-group list-group-flush small mb-3">
        {(project.milestones || []).map((m) => (
          <li key={m.public_id} className="list-group-item px-0">
            <div className="d-flex justify-content-between align-items-center">
              <strong>{m.title}</strong>
              <span className="badge text-bg-light border">{m.status_label}</span>
            </div>
            {m.status === 'SUBMITTED_FOR_REVIEW' && (
              <div className="mt-2 d-flex flex-wrap gap-2">
                <input
                  type="text"
                  className="form-control form-control-sm"
                  style={{ maxWidth: '280px' }}
                  placeholder="Optional approval note / required for changes"
                  value={commentByMilestone[m.public_id] || ''}
                  onChange={(e) =>
                    setCommentByMilestone((prev) => ({ ...prev, [m.public_id]: e.target.value }))
                  }
                />
                <button
                  type="button"
                  className="btn btn-primary btn-sm"
                  disabled={approveMutation.isPending}
                  onClick={() =>
                    approveMutation.mutate({
                      mId: m.public_id,
                      comment: commentByMilestone[m.public_id] || '',
                    })
                  }
                >
                  Approve Milestone
                </button>
                <button
                  type="button"
                  className="btn btn-outline-warning btn-sm text-dark"
                  disabled={changesMutation.isPending}
                  onClick={() =>
                    changesMutation.mutate({
                      mId: m.public_id,
                      comment: commentByMilestone[m.public_id] || '',
                    })
                  }
                >
                  Request Changes
                </button>
              </div>
            )}
          </li>
        ))}
      </ul>

      {project.status === 'DELIVERED' && (
        <div className="alert alert-success d-flex justify-content-between align-items-center py-2">
          <span className="small">All milestones are approved. Ready for final sign-off.</span>
          <button
            type="button"
            className="btn btn-primary btn-sm"
            disabled={completeMutation.isPending}
            onClick={() => completeMutation.mutate()}
          >
            Sign Off &amp; Complete Project
          </button>
        </div>
      )}

      {crs.length > 0 && (
        <div className="mb-3">
          <h3 className="h6 text-primary">Change Requests</h3>
          {crs.map((cr) => (
            <div key={cr.public_id} className="border rounded p-2 mb-2 bg-light small">
              <div className="d-flex justify-content-between">
                <strong>
                  {cr.reference} · {cr.title}
                </strong>
                <span className="badge text-bg-secondary">{cr.status}</span>
              </div>
              <p className="mb-1 text-muted">{cr.description}</p>
              <div className="mb-2">
                Delta: {cr.currency} {cr.amount_delta} · {cr.days_delta} days
              </div>
              {cr.status === 'SENT' && (
                <div className="d-flex gap-2">
                  <button
                    type="button"
                    className="btn btn-primary btn-sm"
                    onClick={() => acceptCrMutation.mutate(cr.public_id)}
                  >
                    Accept Change
                  </button>
                  <button
                    type="button"
                    className="btn btn-outline-danger btn-sm"
                    onClick={() => declineCrMutation.mutate(cr.public_id)}
                  >
                    Decline
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>
      )}

      <div className="row g-3">
        <div className="col-md-6">
          <h3 className="h6 text-primary">Client-Visible Tasks</h3>
          {tasks.length === 0 ? (
            <p className="small text-muted">No tasks shared yet.</p>
          ) : (
            <ul className="list-group list-group-flush small">
              {tasks.map((t) => (
                <li
                  key={t.public_id}
                  className="list-group-item px-0 py-1 d-flex justify-content-between"
                >
                  <span>{t.title}</span>
                  <span className="badge text-bg-light border">{t.status}</span>
                </li>
              ))}
            </ul>
          )}
        </div>
        <div className="col-md-6">
          <h3 className="h6 text-primary">Latest Updates</h3>
          {updates.length === 0 ? (
            <p className="small text-muted">No updates posted yet.</p>
          ) : (
            updates.map((u) => (
              <div key={u.public_id} className="border-bottom pb-2 mb-2 small">
                <strong>{u.title}</strong>
                <p className="mb-0 text-muted">{u.body}</p>
              </div>
            ))
          )}
        </div>
      </div>
    </div>
  );
}

export default function PortalProjectsPage() {
  const queryClient = useQueryClient();
  const [expandedId, setExpandedId] = useState(null);
  const projectsQuery = useQuery({ queryKey: ['projects'], queryFn: listProjects });
  const projects = projectsQuery.data?.results || [];

  function handleMutated() {
    queryClient.invalidateQueries({ queryKey: ['projects'] });
    queryClient.invalidateQueries({ queryKey: ['project-crs'] });
  }

  return (
    <div>
      <h1 className="h4 text-primary mb-3">My Projects</h1>
      {projectsQuery.isLoading ? (
        <p className="small text-muted">Loading projects...</p>
      ) : projects.length === 0 ? (
        <div className="card p-4 text-muted small">
          Active projects appear here automatically once you accept a proposal.
        </div>
      ) : (
        projects.map((proj) => {
          const isOpen = expandedId === proj.public_id;
          return (
            <div key={proj.public_id} className="card shadow-sm db-accent-border mb-3">
              <div className="card-body">
                <div className="d-flex justify-content-between align-items-center">
                  <div>
                    <span className="badge text-bg-primary me-2">{proj.reference}</span>
                    <strong>{proj.title}</strong>
                  </div>
                  <span className="badge text-bg-light border">{proj.client_status_label}</span>
                </div>
                <div className="mt-2 mb-3">
                  <div className="d-flex justify-content-between small text-muted mb-1">
                    <span>Milestone Progress</span>
                    <span>{proj.progress}%</span>
                  </div>
                  <div className="progress" style={{ height: '8px' }}>
                    <div
                      className="progress-bar bg-primary"
                      style={{ width: `${proj.progress}%` }}
                    />
                  </div>
                </div>
                <button
                  type="button"
                  className="btn btn-outline-primary btn-sm"
                  onClick={() => setExpandedId(isOpen ? null : proj.public_id)}
                >
                  {isOpen ? 'Hide Project Details' : 'Open Roadmap & Updates'}
                </button>
                {isOpen && <ProjectDetailPanel project={proj} onMutated={handleMutated} />}
              </div>
            </div>
          );
        })
      )}
    </div>
  );
}
