import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  approveMilestone,
  completeProject,
  listProjectChangeRequests,
  listProjects,
  listProjectTasks,
  listProjectUpdates,
} from '../projects/projectsApi';
import {
  createChangeRequest,
  createProjectTask,
  createProjectUpdate,
  sendChangeRequest,
  startMilestone,
  submitMilestone,
  transitionProject,
  updateProjectTask,
} from './workspaceApi';

function useActionMutation(fn, okMsg, onChanged, setFeedback) {
  return useMutation({
    mutationFn: fn,
    onSuccess: () => {
      setFeedback(okMsg);
      onChanged();
    },
    onError: (err) => setFeedback(err.message || 'Action failed.'),
  });
}

function WorkspaceProjectManager({ project, onChanged }) {
  const [overrideNote, setOverrideNote] = useState('');
  const [taskTitle, setTaskTitle] = useState('');
  const [taskVis, setTaskVis] = useState('INTERNAL');
  const [updateTitle, setUpdateTitle] = useState('');
  const [updateBody, setUpdateBody] = useState('');
  const [updateVis, setUpdateVis] = useState('CLIENT');
  const [crTitle, setCrTitle] = useState('');
  const [crDesc, setCrDesc] = useState('');
  const [crAmount, setCrAmount] = useState('0.00');
  const [crDays, setCrDays] = useState('0');
  const [feedback, setFeedback] = useState('');

  const tasksQuery = useQuery({
    queryKey: ['project-tasks', project.public_id],
    queryFn: () => listProjectTasks(project.public_id),
  });
  const updatesQuery = useQuery({
    queryKey: ['project-updates', project.public_id],
    queryFn: () => listProjectUpdates(project.public_id),
  });
  const crsQuery = useQuery({
    queryKey: ['project-crs', project.public_id],
    queryFn: () => listProjectChangeRequests(project.public_id),
  });

  const statusMut = useActionMutation(
    ({ target, note }) => transitionProject(project.public_id, target, note),
    'Project status updated.',
    onChanged,
    setFeedback
  );
  const startMsMut = useActionMutation(
    (mId) => startMilestone(project.public_id, mId),
    'Milestone started.',
    onChanged,
    setFeedback
  );
  const submitMsMut = useActionMutation(
    (mId) => submitMilestone(project.public_id, mId),
    'Milestone submitted for client review.',
    onChanged,
    setFeedback
  );
  const overrideMsMut = useActionMutation(
    ({ mId, note }) => approveMilestone(project.public_id, mId, note),
    'Milestone approved via audited override.',
    onChanged,
    setFeedback
  );
  const overrideCompMut = useActionMutation(
    (note) => completeProject(project.public_id, note),
    'Project completed via audited override.',
    onChanged,
    setFeedback
  );
  const addTaskMut = useActionMutation(
    () => createProjectTask(project.public_id, { title: taskTitle, visibility: taskVis }),
    'Task added.',
    onChanged,
    setFeedback
  );
  const doneTaskMut = useActionMutation(
    (tId) => updateProjectTask(project.public_id, tId, { status: 'DONE' }),
    'Task marked DONE.',
    onChanged,
    setFeedback
  );
  const addUpdateMut = useActionMutation(
    () =>
      createProjectUpdate(project.public_id, {
        title: updateTitle,
        body: updateBody,
        visibility: updateVis,
      }),
    'Project update posted.',
    onChanged,
    setFeedback
  );
  const addCrMut = useActionMutation(
    () =>
      createChangeRequest(project.public_id, {
        title: crTitle,
        description: crDesc,
        amount_delta: crAmount,
        days_delta: Number(crDays),
      }),
    'Draft change request created.',
    onChanged,
    setFeedback
  );
  const sendCrMut = useActionMutation(
    (crId) => sendChangeRequest(crId),
    'Change request sent to client.',
    onChanged,
    setFeedback
  );

  const tasks = tasksQuery.data?.results || [];
  const updates = updatesQuery.data?.results || [];
  const crs = crsQuery.data?.results || [];

  return (
    <div className="mt-3 border-top pt-3">
      {feedback && (
        <div className="alert alert-info py-2 small" role="status">
          {feedback}
        </div>
      )}

      <div className="d-flex flex-wrap gap-2 align-items-center mb-3">
        {['IN_PROGRESS', 'IN_REVIEW', 'DELIVERED', 'ON_HOLD'].map((st) => (
          <button
            key={st}
            type="button"
            className="btn btn-outline-primary btn-sm"
            onClick={() => statusMut.mutate({ target: st, note: '' })}
          >
            Set {st}
          </button>
        ))}
        <input
          type="text"
          className="form-control form-control-sm"
          style={{ maxWidth: '240px' }}
          placeholder="Required note for audited overrides..."
          value={overrideNote}
          onChange={(e) => setOverrideNote(e.target.value)}
        />
        {project.status === 'DELIVERED' && (
          <button
            type="button"
            className="btn btn-warning btn-sm text-dark"
            onClick={() => overrideCompMut.mutate(overrideNote)}
          >
            Override Complete
          </button>
        )}
      </div>

      <h3 className="h6 text-primary">Milestones</h3>
      <ul className="list-group list-group-flush small mb-3">
        {(project.milestones || []).map((m) => (
          <li
            key={m.public_id}
            className="list-group-item px-0 d-flex flex-wrap justify-content-between align-items-center gap-2"
          >
            <div>
              <strong>{m.title}</strong>{' '}
              <span className="badge text-bg-light border">{m.status}</span>
            </div>
            <div className="d-flex gap-1">
              {(m.status === 'NOT_STARTED' || m.status === 'CHANGES_REQUESTED') && (
                <button
                  type="button"
                  className="btn btn-outline-primary btn-sm py-0"
                  onClick={() => startMsMut.mutate(m.public_id)}
                >
                  Start
                </button>
              )}
              {(m.status === 'IN_PROGRESS' || m.status === 'CHANGES_REQUESTED') && (
                <button
                  type="button"
                  className="btn btn-primary btn-sm py-0"
                  onClick={() => submitMsMut.mutate(m.public_id)}
                >
                  Submit for Review
                </button>
              )}
              {m.status === 'SUBMITTED_FOR_REVIEW' && (
                <button
                  type="button"
                  className="btn btn-warning btn-sm py-0 text-dark"
                  onClick={() => overrideMsMut.mutate({ mId: m.public_id, note: overrideNote })}
                >
                  Override Approve
                </button>
              )}
            </div>
          </li>
        ))}
      </ul>

      <div className="row g-3">
        <div className="col-md-4">
          <h3 className="h6 text-primary">Tasks (Internal &amp; Client)</h3>
          <form
            className="d-flex flex-column gap-1 mb-2"
            onSubmit={(e) => {
              e.preventDefault();
              addTaskMut.mutate();
              setTaskTitle('');
            }}
          >
            <input
              type="text"
              className="form-control form-control-sm"
              placeholder="New task title"
              value={taskTitle}
              onChange={(e) => setTaskTitle(e.target.value)}
              required
            />
            <div className="d-flex gap-1">
              <select
                className="form-select form-select-sm"
                value={taskVis}
                onChange={(e) => setTaskVis(e.target.value)}
              >
                <option value="INTERNAL">INTERNAL (Private)</option>
                <option value="CLIENT">CLIENT Visible</option>
              </select>
              <button type="submit" className="btn btn-primary btn-sm">
                Add
              </button>
            </div>
          </form>
          <ul className="list-group list-group-flush small">
            {tasks.map((t) => (
              <li
                key={t.public_id}
                className="list-group-item px-0 py-1 d-flex justify-content-between"
              >
                <span>
                  {t.visibility === 'INTERNAL' && (
                    <span className="badge text-bg-dark me-1">INTERNAL</span>
                  )}
                  {t.title} ({t.status})
                </span>
                {t.status !== 'DONE' && (
                  <button
                    type="button"
                    className="btn btn-link btn-sm p-0"
                    onClick={() => doneTaskMut.mutate(t.public_id)}
                  >
                    Done
                  </button>
                )}
              </li>
            ))}
          </ul>
        </div>

        <div className="col-md-4">
          <h3 className="h6 text-primary">Project Updates</h3>
          <form
            className="d-flex flex-column gap-1 mb-2"
            onSubmit={(e) => {
              e.preventDefault();
              addUpdateMut.mutate();
              setUpdateTitle('');
              setUpdateBody('');
            }}
          >
            <input
              type="text"
              className="form-control form-control-sm"
              placeholder="Update title"
              value={updateTitle}
              onChange={(e) => setUpdateTitle(e.target.value)}
              required
            />
            <textarea
              rows={2}
              className="form-control form-control-sm"
              placeholder="Update details..."
              value={updateBody}
              onChange={(e) => setUpdateBody(e.target.value)}
              required
            />
            <div className="d-flex gap-1">
              <select
                className="form-select form-select-sm"
                value={updateVis}
                onChange={(e) => setUpdateVis(e.target.value)}
              >
                <option value="CLIENT">CLIENT Visible</option>
                <option value="INTERNAL">INTERNAL (Private)</option>
              </select>
              <button type="submit" className="btn btn-primary btn-sm">
                Post
              </button>
            </div>
          </form>
          {updates.map((u) => (
            <div key={u.public_id} className="border-bottom py-1 small">
              {u.visibility === 'INTERNAL' && (
                <span className="badge text-bg-dark me-1">INTERNAL</span>
              )}
              <strong>{u.title}</strong>
            </div>
          ))}
        </div>

        <div className="col-md-4">
          <h3 className="h6 text-primary">Change Requests</h3>
          <form
            className="d-flex flex-column gap-1 mb-2"
            onSubmit={(e) => {
              e.preventDefault();
              addCrMut.mutate();
              setCrTitle('');
              setCrDesc('');
            }}
          >
            <input
              type="text"
              className="form-control form-control-sm"
              placeholder="Change request title"
              value={crTitle}
              onChange={(e) => setCrTitle(e.target.value)}
              required
            />
            <input
              type="text"
              className="form-control form-control-sm"
              placeholder="Scope description"
              value={crDesc}
              onChange={(e) => setCrDesc(e.target.value)}
              required
            />
            <div className="d-flex gap-1">
              <input
                type="number"
                step="0.01"
                className="form-control form-control-sm"
                value={crAmount}
                onChange={(e) => setCrAmount(e.target.value)}
                placeholder="Amount Δ"
              />
              <input
                type="number"
                className="form-control form-control-sm"
                value={crDays}
                onChange={(e) => setCrDays(e.target.value)}
                placeholder="Days Δ"
              />
              <button type="submit" className="btn btn-primary btn-sm">
                Draft
              </button>
            </div>
          </form>
          {crs.map((cr) => (
            <div
              key={cr.public_id}
              className="border-bottom py-1 small d-flex justify-content-between align-items-center"
            >
              <span>
                {cr.reference} ({cr.status})
              </span>
              {cr.status === 'DRAFT' && (
                <button
                  type="button"
                  className="btn btn-success btn-sm py-0"
                  onClick={() => sendCrMut.mutate(cr.public_id)}
                >
                  Send
                </button>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}

export default function WorkspaceProjectsPage() {
  const queryClient = useQueryClient();
  const [expandedId, setExpandedId] = useState(null);
  const projectsQuery = useQuery({ queryKey: ['projects'], queryFn: listProjects });
  const projects = projectsQuery.data?.results || [];

  function handleChanged() {
    queryClient.invalidateQueries({ queryKey: ['projects'] });
    queryClient.invalidateQueries({ queryKey: ['project-tasks'] });
    queryClient.invalidateQueries({ queryKey: ['project-updates'] });
    queryClient.invalidateQueries({ queryKey: ['project-crs'] });
  }

  return (
    <div>
      <h1 className="h4 text-primary mb-3">Projects Delivery</h1>
      {projects.length === 0 ? (
        <div className="card p-4 small text-muted">No active projects yet.</div>
      ) : (
        projects.map((p) => {
          const isOpen = expandedId === p.public_id;
          return (
            <div key={p.public_id} className="card shadow-sm db-accent-border mb-3">
              <div className="card-body">
                <div className="d-flex justify-content-between align-items-center">
                  <div>
                    <span className="badge text-bg-primary me-2">{p.reference}</span>
                    <strong>{p.title}</strong>
                    <span className="small text-muted ms-2">({p.client_email})</span>
                  </div>
                  <span className="badge text-bg-secondary">
                    {p.status} · {p.progress}%
                  </span>
                </div>
                <button
                  type="button"
                  className="btn btn-outline-primary btn-sm mt-2"
                  onClick={() => setExpandedId(isOpen ? null : p.public_id)}
                >
                  {isOpen ? 'Collapse Controls' : 'Manage Milestones, Tasks & CRs'}
                </button>
                {isOpen && <WorkspaceProjectManager project={p} onChanged={handleChanged} />}
              </div>
            </div>
          );
        })
      )}
    </div>
  );
}
