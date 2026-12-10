import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { convertEnquiry, listWorkspaceEnquiries } from './workspaceApi';

export default function WorkspaceEnquiriesPage() {
  const queryClient = useQueryClient();
  const [feedback, setFeedback] = useState('');

  const enqQuery = useQuery({
    queryKey: ['workspace-enquiries'],
    queryFn: listWorkspaceEnquiries,
  });

  const convertMutation = useMutation({
    mutationFn: (id) => convertEnquiry(id),
    onSuccess: (data) => {
      setFeedback(
        `Converted to request ${data.request.reference} and queued client magic-link invite.`
      );
      queryClient.invalidateQueries({ queryKey: ['workspace-enquiries'] });
      queryClient.invalidateQueries({ queryKey: ['requests'] });
    },
    onError: (err) => setFeedback(err.message || 'Could not convert enquiry.'),
  });

  const enquiries = enqQuery.data?.results || [];

  return (
    <div>
      <h1 className="h4 text-primary mb-3">Public Enquiries</h1>
      {feedback && (
        <div className="alert alert-info py-2 small" role="status">
          {feedback}
        </div>
      )}

      {enquiries.length === 0 ? (
        <div className="card p-4 small text-muted">No enquiries submitted yet.</div>
      ) : (
        enquiries.map((enq) => (
          <div key={enq.public_id} className="card shadow-sm mb-2">
            <div className="card-body">
              <div className="d-flex flex-wrap justify-content-between align-items-start gap-2">
                <div>
                  <span className="badge text-bg-dark me-2">{enq.reference}</span>
                  <strong>{enq.subject}</strong>
                  {enq.utm_source && (
                    <span className="badge text-bg-light border ms-2">UTM: {enq.utm_source}</span>
                  )}
                </div>
                <span className="badge text-bg-secondary">{enq.status}</span>
              </div>
              <div className="small text-muted mt-1">
                From {enq.name} ({enq.email}){enq.company ? ` · ${enq.company}` : ''}
              </div>
              <p className="small mt-2 mb-2">{enq.message}</p>
              {enq.status !== 'CONVERTED' ? (
                <button
                  type="button"
                  className="btn btn-primary btn-sm"
                  disabled={convertMutation.isPending}
                  onClick={() => convertMutation.mutate(enq.public_id)}
                >
                  Convert to Client Invite + Request
                </button>
              ) : (
                <span className="small text-success fw-semibold">
                  Converted → {enq.converted_request_reference}
                </span>
              )}
            </div>
          </div>
        ))
      )}
    </div>
  );
}

