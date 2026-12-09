import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  listConversations,
  listMessages,
  openConversation,
  sendMessage,
} from '../communications/communicationsApi';

export default function PortalMessagesPage() {
  const queryClient = useQueryClient();
  const [selectedId, setSelectedId] = useState(null);
  const [body, setBody] = useState('');

  const convQuery = useQuery({ queryKey: ['conversations'], queryFn: listConversations });
  const messagesQuery = useQuery({
    queryKey: ['messages', selectedId],
    queryFn: () => listMessages(selectedId),
    enabled: Boolean(selectedId),
  });

  const openGeneralMutation = useMutation({
    mutationFn: () => openConversation({ is_general: true }),
    onSuccess: (conv) => {
      queryClient.invalidateQueries({ queryKey: ['conversations'] });
      setSelectedId(conv.public_id);
    },
  });

  const sendMutation = useMutation({
    mutationFn: () => sendMessage(selectedId, body),
    onSuccess: () => {
      setBody('');
      queryClient.invalidateQueries({ queryKey: ['messages', selectedId] });
      queryClient.invalidateQueries({ queryKey: ['conversations'] });
    },
  });

  const conversations = convQuery.data?.results || [];
  const messages = messagesQuery.data?.results || [];

  function handleSend(event) {
    event.preventDefault();
    if (!selectedId || !body.trim()) return;
    sendMutation.mutate();
  }

  return (
    <div>
      <div className="d-flex justify-content-between align-items-center mb-3">
        <h1 className="h4 text-primary mb-0">Messages</h1>
        <button
          type="button"
          className="btn btn-outline-primary btn-sm"
          disabled={openGeneralMutation.isPending}
          onClick={() => openGeneralMutation.mutate()}
        >
          Open General Thread
        </button>
      </div>

      <div className="row g-3">
        <div className="col-md-4">
          <div className="list-group shadow-sm">
            {conversations.length === 0 ? (
              <div className="list-group-item small text-muted">
                No conversations yet. Click &ldquo;Open General Thread&rdquo; to start messaging.
              </div>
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
                    {c.request_reference
                      ? `${c.request_reference} · ${c.request_title}`
                      : 'General'}
                  </div>
                  <div className="small opacity-75 text-truncate">
                    {c.last_message_preview || 'No messages yet'}
                  </div>
                </button>
              ))
            )}
          </div>
        </div>

        <div className="col-md-8">
          <div className="card shadow-sm db-accent-border">
            <div className="card-body">
              {!selectedId ? (
                <p className="small text-muted mb-0">Select a conversation to view messages.</p>
              ) : (
                <>
                  <div className="mb-3" style={{ maxHeight: '360px', overflowY: 'auto' }}>
                    {messages.length === 0 ? (
                      <p className="small text-muted">No messages in this thread yet.</p>
                    ) : (
                      messages.map((m) => (
                        <div key={m.public_id} className="mb-2 p-2 rounded bg-light small">
                          <div className="d-flex justify-content-between text-muted mb-1">
                            <strong>{m.sender_email}</strong>
                            <span>{m.sender_role}</span>
                          </div>
                          <div>{m.body}</div>
                        </div>
                      ))
                    )}
                  </div>
                  <form onSubmit={handleSend} className="d-flex gap-2">
                    <input
                      type="text"
                      className="form-control form-control-sm"
                      placeholder="Write a message..."
                      value={body}
                      onChange={(e) => setBody(e.target.value)}
                      required
                    />
                    <button
                      type="submit"
                      className="btn btn-primary btn-sm"
                      disabled={sendMutation.isPending}
                    >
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
