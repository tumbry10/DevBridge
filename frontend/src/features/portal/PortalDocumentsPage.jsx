import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { documentDownloadUrl, listDocuments, uploadDocument } from '../documents/documentsApi';
import { listRequests } from '../requests/requestsApi';

export default function PortalDocumentsPage() {
  const queryClient = useQueryClient();
  const [title, setTitle] = useState('');
  const [requestId, setRequestId] = useState('');
  const [file, setFile] = useState(null);
  const [feedback, setFeedback] = useState('');

  const docsQuery = useQuery({ queryKey: ['documents'], queryFn: listDocuments });
  const reqsQuery = useQuery({ queryKey: ['requests'], queryFn: listRequests });

  const uploadMutation = useMutation({
    mutationFn: (formData) => uploadDocument(formData),
    onSuccess: () => {
      setTitle('');
      setFile(null);
      setFeedback('Document uploaded securely.');
      queryClient.invalidateQueries({ queryKey: ['documents'] });
    },
    onError: (err) => setFeedback(err.message || 'Upload failed.'),
  });

  function handleUpload(event) {
    event.preventDefault();
    if (!file || !requestId) return;
    setFeedback('');
    const formData = new FormData();
    formData.append('file', file);
    formData.append('title', title || file.name);
    formData.append('request_public_id', requestId);
    uploadMutation.mutate(formData);
  }

  const docs = docsQuery.data?.results || [];
  const requests = reqsQuery.data?.results || [];

  return (
    <div>
      <h1 className="h4 text-primary mb-3">Documents &amp; Deliverables</h1>

      {feedback && (
        <div className="alert alert-info py-2 small" role="status">
          {feedback}
        </div>
      )}

      <div className="card shadow-sm db-accent-border mb-4">
        <div className="card-body">
          <h2 className="h6 text-primary mb-3">Upload Supporting Attachment (Max 20 MB)</h2>
          <form onSubmit={handleUpload} className="row g-2 align-items-end">
            <div className="col-md-4">
              <label htmlFor="doc-req" className="form-label small">
                Service Request
              </label>
              <select
                id="doc-req"
                className="form-select form-select-sm"
                value={requestId}
                onChange={(e) => setRequestId(e.target.value)}
                required
              >
                <option value="">Select a request...</option>
                {requests.map((r) => (
                  <option key={r.public_id} value={r.public_id}>
                    {r.reference} — {r.title}
                  </option>
                ))}
              </select>
            </div>
            <div className="col-md-3">
              <label htmlFor="doc-title" className="form-label small">
                Title
              </label>
              <input
                id="doc-title"
                type="text"
                className="form-control form-control-sm"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g. Requirements Brief"
              />
            </div>
            <div className="col-md-3">
              <label htmlFor="doc-file" className="form-label small">
                File
              </label>
              <input
                id="doc-file"
                type="file"
                className="form-control form-control-sm"
                onChange={(e) => setFile(e.target.files?.[0] || null)}
                required
              />
            </div>
            <div className="col-md-2">
              <button
                type="submit"
                className="btn btn-primary btn-sm w-100"
                disabled={uploadMutation.isPending}
              >
                {uploadMutation.isPending ? 'Uploading...' : 'Upload'}
              </button>
            </div>
          </form>
        </div>
      </div>

      <div className="card shadow-sm">
        <div className="card-body">
          {docs.length === 0 ? (
            <p className="small text-muted mb-0">No shared documents yet.</p>
          ) : (
            <ul className="list-group list-group-flush small">
              {docs.map((doc) => (
                <li
                  key={doc.public_id}
                  className="list-group-item px-0 d-flex justify-content-between align-items-center"
                >
                  <div>
                    <strong>{doc.title}</strong>
                    <span className="badge text-bg-light border ms-2">{doc.document_type}</span>
                    <div className="text-muted">
                      Latest: v{doc.versions?.[0]?.version_number || 1} (
                      {doc.versions?.[0]?.original_filename})
                    </div>
                  </div>
                  <a
                    href={documentDownloadUrl(doc.public_id)}
                    className="btn btn-outline-primary btn-sm"
                  >
                    Download
                  </a>
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}

