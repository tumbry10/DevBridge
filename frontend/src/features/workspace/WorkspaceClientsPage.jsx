import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { inviteClient, listWorkspaceClients, updateClientNotes } from './workspaceApi';

export default function WorkspaceClientsPage() {
  const queryClient = useQueryClient();
  const [email, setEmail] = useState('');
  const [fullName, setFullName] = useState('');
  const [companyName, setCompanyName] = useState('');
  const [internalNotes, setInternalNotes] = useState('');
  const [editingNotes, setEditingNotes] = useState({});
  const [feedback, setFeedback] = useState('');

  const clientsQuery = useQuery({
    queryKey: ['workspace-clients'],
    queryFn: listWorkspaceClients,
  });

  const inviteMutation = useMutation({
    mutationFn: () =>
      inviteClient({
        email,
        full_name: fullName,
        company_name: companyName,
        internal_notes: internalNotes,
      }),
    onSuccess: (created) => {
      setEmail('');
      setFullName('');
      setCompanyName('');
      setInternalNotes('');
      setFeedback(`Magic-link invite queued for ${created.email}.`);
      queryClient.invalidateQueries({ queryKey: ['workspace-clients'] });
    },
    onError: (err) => setFeedback(err.message || 'Could not invite client.'),
  });

  const notesMutation = useMutation({
    mutationFn: ({ id, notes }) => updateClientNotes(id, notes),
    onSuccess: () => {
      setFeedback('Private internal notes saved.');
      queryClient.invalidateQueries({ queryKey: ['workspace-clients'] });
    },
  });

  const clients = clientsQuery.data?.results || [];

  return (
    <div>
      <h1 className="h4 text-primary mb-3">Clients &amp; Invites</h1>
      {feedback && (
        <div className="alert alert-info py-2 small" role="status">
          {feedback}
        </div>
      )}

      <div className="row g-4">
        <div className="col-lg-4">
          <div className="card shadow-sm db-accent-border">
            <div className="card-body">
              <h2 className="h6 text-primary mb-3">Invite Offline Client (Magic Link)</h2>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  inviteMutation.mutate();
                }}
              >
                <div className="mb-2">
                  <label className="form-label small">Full name *</label>
                  <input
                    type="text"
                    className="form-control form-control-sm"
                    value={fullName}
                    onChange={(e) => setFullName(e.target.value)}
                    required
                  />
                </div>
                <div className="mb-2">
                  <label className="form-label small">Email *</label>
                  <input
                    type="email"
                    className="form-control form-control-sm"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    required
                  />
                </div>
                <div className="mb-2">
                  <label className="form-label small">Company</label>
                  <input
                    type="text"
                    className="form-control form-control-sm"
                    value={companyName}
                    onChange={(e) => setCompanyName(e.target.value)}
                  />
                </div>
                <div className="mb-3">
                  <label className="form-label small">
                    <span className="badge text-bg-dark me-1">INTERNAL</span> Private notes
                  </label>
                  <textarea
                    rows={2}
                    className="form-control form-control-sm"
                    value={internalNotes}
                    onChange={(e) => setInternalNotes(e.target.value)}
                  />
                </div>
                <button
                  type="submit"
                  className="btn btn-primary btn-sm w-100"
                  disabled={inviteMutation.isPending}
                >
                  Send Magic-Link Invite
                </button>
              </form>
            </div>
          </div>
        </div>

        <div className="col-lg-8">
          {clients.map((c) => {
            const draftNote = editingNotes[c.public_id] ?? c.internal_notes ?? '';
            return (
              <div key={c.public_id} className="card shadow-sm mb-2">
                <div className="card-body">
                  <div className="d-flex justify-content-between align-items-center">
                    <div>
                      <strong>{c.full_name || c.email}</strong>
                      {c.company_name && (
                        <span className="text-muted small"> · {c.company_name}</span>
                      )}
                      <div className="small text-muted">{c.email}</div>
                    </div>
                    <div className="small text-muted">
                      Requests: {c.requests_count} · Projects: {c.projects_count}
                    </div>
                  </div>
                  <div className="mt-2 d-flex gap-2 align-items-center">
                    <span className="badge text-bg-dark">INTERNAL</span>
                    <input
                      type="text"
                      className="form-control form-control-sm"
                      placeholder="Engineer-only private notes..."
                      value={draftNote}
                      onChange={(e) =>
                        setEditingNotes((prev) => ({ ...prev, [c.public_id]: e.target.value }))
                      }
                    />
                    <button
                      type="button"
                      className="btn btn-outline-primary btn-sm"
                      onClick={() => notesMutation.mutate({ id: c.public_id, notes: draftNote })}
                    >
                      Save
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
