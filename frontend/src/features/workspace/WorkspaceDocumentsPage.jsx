import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { documentDownloadUrl, listDocuments, uploadDocument } from '../documents/documentsApi';
import { listProjects } from '../projects/projectsApi';

export default function WorkspaceDocumentsPage() {
  const queryClient = useQueryClient();
  const [projectId, setProjectId] = useState('');
  const [title, setTitle] = useState('');
  const [docType, setDocType] = useState('DELIVERABLE');
  const [visibility, setVisibility] = useState('CLIENT');
  const [file, setFile] = useState(null);
  const [feedback, setFeedback] = useState('');

  const docsQuery = useQuery({ queryKey: ['documents'], queryFn: listDocuments });
  const projectsQuery = useQuery({ queryKey: ['projects'], queryFn: listProjects });

  const uploadMut = useMutation({
    mutationFn: (formData) => uploadDocument(formData),
    onSuccess: () => {
      setTitle('');
      setFile(null);
      setFeedback('Document uploaded.');
      queryClient.invalidateQueries({ queryKey: ['documents'] });
    },
    onError: (err) => setFeedback(err.message || 'Upload failed.'),
  });

  function handleSubmit(event) {
    event.preventDefault();
    if (!file || !projectId) return;
    const fd = new FormData();
    fd.append('file', file);
    fd.append('title', title || file.name);
    fd.append('project_public_id', projectId);
    fd.append('document_type', docType);
    fd.append('visibility', visibility);
    uploadMut.mutate(fd);
  }

  const docs = docsQuery.data?.results || [];
  const projects = projectsQuery.data?.results || [];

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
          <h2 className="h6 text-primary mb-3">Upload Project Deliverable or Internal File</h2>
          <form onSubmit={handleSubmit} className="row g-2 align-items-end">
            <div className="col-md-3">
              <label className="form-label small">Project</label>
              <select
                className="form-select form-select-sm"
                value={projectId}
                onChange={(e) => setProjectId(e.target.value)}
                required
              >
                <option value="">Select project...</option>
                {projects.map((p) => (
                  <option key={p.public_id} value={p.public_id}>
                    {p.reference} — {p.title}
                  </option>
                ))}
              </select>
            </div>
            <div className="col-md-2">
              <label className="form-label small">Visibility</label>
              <select
                className="form-select form-select-sm"
                value={visibility}
                onChange={(e) => setVisibility(e.target.value)}
              >
                <option value="CLIENT">CLIENT Visible</option>
                <option value="INTERNAL">INTERNAL Only</option>
              </select>
            </div>
            <div className="col-md-2">
              <label className="form-label small">Type</label>
              <select
                className="form-select form-select-sm"
                value={docType}
                onChange={(e) => setDocType(e.target.value)}
              >
                <option value="DELIVERABLE">Deliverable</option>
                <option value="ATTACHMENT">Attachment</option>
                <option value="CONTRACT">Contract</option>
                <option value="OTHER">Other</option>
              </select>
            </div>
            <div className="col-md-3">
              <label className="form-label small">File</label>
              <input
                type="file"
                className="form-control form-control-sm"
                onChange={(e) => setFile(e.target.files?.[0] || null)}
                required
              />
            </div>
            <div className="col-md-2">
              <button type="submit" className="btn btn-primary btn-sm w-100">
                Upload
              </button>
            </div>
          </form>
        </div>
      </div>

      <div className="card shadow-sm">
        <div className="card-body">
          <ul className="list-group list-group-flush small">
            {docs.map((d) => (
              <li
                key={d.public_id}
                className="list-group-item px-0 d-flex justify-content-between align-items-center"
              >
                <div>
                  <span
                    className={`badge me-2 ${
                      d.visibility === 'INTERNAL' ? 'text-bg-dark' : 'text-bg-success'
                    }`}
                  >
                    {d.visibility}
                  </span>
                  <strong>{d.title}</strong> ({d.document_type})
                </div>
                <a
                  href={documentDownloadUrl(d.public_id)}
                  className="btn btn-outline-primary btn-sm"
                >
                  Download
                </a>
              </li>
            ))}
          </ul>
        </div>
      </div>
    </div>
  );
}
