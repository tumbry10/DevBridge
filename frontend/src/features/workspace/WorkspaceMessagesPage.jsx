import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { listConversations, listMessages, sendMessage } from '../communications/communicationsApi';
import { createCannedReply, listCannedReplies } from './workspaceApi';

export default function WorkspaceMessagesPage() {
  const queryClient = useQueryClient();
  const [selectedId, setSelectedId] = useState(null);
  const [body, setBody] = useState('');
  const [cannedTitle, setCannedTitle] = useState('');
  const [cannedBody, setCannedBody] = useState('');

  const convQuery = useQuery({ queryKey: ['conversations'], queryFn: listConversations });
  const msgQuery = useQuery({
    queryKey: ['messages', selectedId],
    queryFn: () => listMessages(selectedId),
    enabled: Boolean(selectedId),
  });
  const cannedQuery = useQuery({
    queryKey: ['canned-replies'],
    queryFn: listCannedReplies,
  });

  const sendMut = useMutation({
    mutationFn: () => sendMessage(selectedId, body),
    onSuccess: () => {
      setBody('');
      queryClient.invalidateQueries({ queryKey: ['messages', selectedId] });
      queryClient.invalidateQueries({ queryKey: ['conversations'] });
    },
  });

  const addCannedMut = useMutation({
    mutationFn: () => createCannedReply({ title: cannedTitle, body: cannedBody }),
    onSuccess: () => {
      setCannedTitle('');
      setCannedBody('');
      queryClient.invalidateQueries({ queryKey: ['canned-replies'] });
    },
  });

  const conversations = convQuery.data?.results || [];
  const messages = msgQuery.data?.results || [];
  const canned = cannedQuery.data || [];

  return (
    <div>
      <h1 className="h4 text-primary mb-3">Client Messages &amp; Canned Replies</h1>
      <div className="row g-3">
        <div className="col-md-4">
          <div className="list-group shadow-sm mb-3">
            {conversations.length === 0 ? (
              <div className="list-group-item small text-muted">No conversations yet.</div>
            ) : (
              conversations.map((c) => (
                <button
                  key={c.public_id}
                  type="button"
                  className={`list-group-item list-group-item-action text-start ${
                    selectedId === c.public_id ? 'active' : ''
                  }`}
                  onClick={() => setSelectedId(c.public_id)}
                >
                  <div className="fw-semibold small">
                    {c.client_email} · {c.request_reference || 'General'}
                  </div>
                  <div className="small opacity-75 text-truncate">
                    {c.last_message_preview || 'No messages yet'}
                  </div>
                </button>
              ))
            )}
          </div>

          <div className="card shadow-sm">
            <div className="card-body">
              <h2 className="h6 text-primary mb-2">New Canned Reply</h2>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  addCannedMut.mutate();
                }}
              >
                <input
                  type="text"
                  className="form-control form-control-sm mb-2"
                  placeholder="Title"
                  value={cannedTitle}
                  onChange={(e) => setCannedTitle(e.target.value)}
                  required
                />
                <textarea
                  rows={2}
                  className="form-control form-control-sm mb-2"
                  placeholder="Reusable reply text..."
                  value={cannedBody}
                  onChange={(e) => setCannedBody(e.target.value)}
                  required
                />
                <button type="submit" className="btn btn-outline-primary btn-sm w-100">
                  Save Canned Reply
                </button>
              </form>
            </div>
          </div>
        </div>

        <div className="col-md-8">
          <div className="card shadow-sm db-accent-border">
            <div className="card-body">
              {!selectedId ? (
                <p className="small text-muted mb-0">Select a client conversation to reply.</p>
              ) : (
                <>
                  <div className="mb-3" style={{ maxHeight: '320px', overflowY: 'auto' }}>
                    {messages.map((m) => (
                      <div key={m.public_id} className="mb-2 p-2 rounded bg-light small">
                        <div className="d-flex justify-content-between text-muted mb-1">
                          <strong>{m.sender_email}</strong>
                          <span>{m.sender_role}</span>
                        </div>
                        <div>{m.body}</div>
                      </div>
                    ))}
                  </div>

                  {canned.length > 0 && (
                    <div className="mb-2 d-flex flex-wrap gap-1">
                      {canned.map((r) => (
                        <button
                          key={r.id}
                          type="button"
                          className="btn btn-outline-secondary btn-sm py-0"
                          onClick={() => setBody(r.body)}
                        >
                          Insert: {r.title}
                        </button>
                      ))}
                    </div>
                  )}

                  <form
                    onSubmit={(e) => {
                      e.preventDefault();
                      if (body.trim()) sendMut.mutate();
                    }}
                    className="d-flex gap-2"
                  >
                    <input
                      type="text"
                      className="form-control form-control-sm"
                      placeholder="Reply to client..."
                      value={body}
                      onChange={(e) => setBody(e.target.value)}
                      required
                    />
                    <button type="submit" className="btn btn-primary btn-sm">
                      Send
                    </button>
                  </form>
                </>
              )}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

