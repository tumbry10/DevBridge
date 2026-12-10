import { useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  createProposal,
  listProposals,
  proposalPdfUrl,
  sendProposal,
} from '../proposals/proposalsApi';
import { listRequests } from '../requests/requestsApi';
import {
  createProposalTemplate,
  extendProposal,
  listProposalTemplates,
  withdrawProposal,
} from './workspaceApi';

function defaultValidUntil() {
  const d = new Date();
  d.setDate(d.getDate() + 14);
  return d.toISOString().slice(0, 10);
}

export default function WorkspaceProposalsPage() {
  const queryClient = useQueryClient();
  const [requestId, setRequestId] = useState('');
  const [title, setTitle] = useState('');
  const [scope, setScope] = useState('');
  const [assumptions, setAssumptions] = useState('');
  const [exclusions, setExclusions] = useState('');
  const [terms, setTerms] = useState('');
  const [totalAmount, setTotalAmount] = useState('3500.00');
  const [estimatedDays, setEstimatedDays] = useState('21');
  const [validUntil, setValidUntil] = useState(defaultValidUntil);
  const [milestoneTitle, setMilestoneTitle] = useState('Phase 1 Delivery');
  const [tplName, setTplName] = useState('');
  const [feedback, setFeedback] = useState('');

  const reqsQuery = useQuery({ queryKey: ['requests'], queryFn: listRequests });
  const propsQuery = useQuery({ queryKey: ['proposals'], queryFn: listProposals });
  const templatesQuery = useQuery({
    queryKey: ['proposal-templates'],
    queryFn: listProposalTemplates,
  });

  const createMutation = useMutation({
    mutationFn: () =>
      createProposal(requestId, {
        title,
        scope,
        assumptions,
        exclusions,
        terms,
        total_amount: totalAmount,
        currency: 'USD',
        estimated_days: Number(estimatedDays),
        valid_until: validUntil,
        milestones: milestoneTitle.trim()
          ? [{ title: milestoneTitle.trim(), amount: totalAmount }]
          : [],
      }),
    onSuccess: (created) => {
      setFeedback(`Draft proposal ${created.reference} (v${created.version}) created.`);
      queryClient.invalidateQueries({ queryKey: ['proposals'] });
    },
    onError: (err) => setFeedback(err.message || 'Could not create proposal.'),
  });

  const sendMutation = useMutation({
    mutationFn: (id) => sendProposal(id),
    onSuccess: (p) => {
      setFeedback(`Proposal ${p.reference} sent to client.`);
      queryClient.invalidateQueries({ queryKey: ['proposals'] });
      queryClient.invalidateQueries({ queryKey: ['requests'] });
    },
  });

  const withdrawMutation = useMutation({
    mutationFn: (id) => withdrawProposal(id),
    onSuccess: (p) => {
      setFeedback(`Proposal ${p.reference} withdrawn.`);
      queryClient.invalidateQueries({ queryKey: ['proposals'] });
    },
  });

  const extendMutation = useMutation({
    mutationFn: (id) => extendProposal(id, defaultValidUntil(), 'Extended by 14 days'),
    onSuccess: (p) => {
      setFeedback(`Proposal ${p.reference} extended until ${p.valid_until}.`);
      queryClient.invalidateQueries({ queryKey: ['proposals'] });
    },
  });

  const saveTemplateMutation = useMutation({
    mutationFn: () =>
      createProposalTemplate({
        name: tplName,
        default_scope: scope,
        default_assumptions: assumptions,
        default_exclusions: exclusions,
        default_terms: terms,
      }),
    onSuccess: () => {
      setTplName('');
      setFeedback('Saved proposal template.');
      queryClient.invalidateQueries({ queryKey: ['proposal-templates'] });
    },
  });

  function applyTemplate(tpl) {
    setScope(tpl.default_scope || '');
    setAssumptions(tpl.default_assumptions || '');
    setExclusions(tpl.default_exclusions || '');
    setTerms(tpl.default_terms || '');
    setFeedback(`Loaded template "${tpl.name}".`);
  }

  const requests = reqsQuery.data?.results || [];
  const proposals = propsQuery.data?.results || [];
  const templates = templatesQuery.data || [];

  return (
    <div>
      <h1 className="h4 text-primary mb-3">Proposals &amp; Templates</h1>
      {feedback && (
        <div className="alert alert-info py-2 small" role="status">
          {feedback}
        </div>
      )}

      <div className="row g-4">
        <div className="col-lg-5">
          <div className="card shadow-sm db-accent-border">
            <div className="card-body">
              <h2 className="h6 text-primary mb-3">Create Draft Proposal</h2>

              {templates.length > 0 && (
                <div className="mb-3">
                  <label className="form-label small text-muted">Apply Template</label>
                  <div className="d-flex flex-wrap gap-1">
                    {templates.map((t) => (
                      <button
                        key={t.id}
                        type="button"
                        className="btn btn-outline-secondary btn-sm py-0"
                        onClick={() => applyTemplate(t)}
                      >
                        {t.name}
                      </button>
                    ))}
                  </div>
                </div>
              )}

              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  createMutation.mutate();
                }}
              >
                <div className="mb-2">
                  <label className="form-label small">Service Request *</label>
                  <select
                    className="form-select form-select-sm"
                    value={requestId}
                    onChange={(e) => setRequestId(e.target.value)}
                    required
                  >
                    <option value="">Select request...</option>
                    {requests.map((r) => (
                      <option key={r.public_id} value={r.public_id}>
                        {r.reference} — {r.title}
                      </option>
                    ))}
                  </select>
                </div>
                <div className="mb-2">
                  <label className="form-label small">Proposal Title *</label>
                  <input
                    type="text"
                    className="form-control form-control-sm"
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                    required
                  />
                </div>
                <div className="mb-2">
                  <label className="form-label small">Scope *</label>
                  <textarea
                    rows={3}
                    className="form-control form-control-sm"
                    value={scope}
                    onChange={(e) => setScope(e.target.value)}
                    required
                  />
                </div>
                <div className="row g-2 mb-2">
                  <div className="col-4">
                    <label className="form-label small">Total (USD)</label>
                    <input
                      type="number"
                      step="0.01"
                      className="form-control form-control-sm"
                      value={totalAmount}
                      onChange={(e) => setTotalAmount(e.target.value)}
                      required
                    />
                  </div>
                  <div className="col-4">
                    <label className="form-label small">Days</label>
                    <input
                      type="number"
                      min={1}
                      className="form-control form-control-sm"
                      value={estimatedDays}
                      onChange={(e) => setEstimatedDays(e.target.value)}
                      required
                    />
                  </div>
                  <div className="col-4">
                    <label className="form-label small">Valid Until</label>
                    <input
                      type="date"
                      className="form-control form-control-sm"
                      value={validUntil}
                      onChange={(e) => setValidUntil(e.target.value)}
                      required
                    />
                  </div>
                </div>
                <div className="mb-3">
                  <label className="form-label small">Primary Milestone</label>
                  <input
                    type="text"
                    className="form-control form-control-sm"
                    value={milestoneTitle}
                    onChange={(e) => setMilestoneTitle(e.target.value)}
                  />
                </div>
                <button
                  type="submit"
                  className="btn btn-primary btn-sm w-100"
                  disabled={createMutation.isPending}
                >
                  Create Draft Proposal
                </button>
              </form>

              <hr />
              <div className="d-flex gap-2">
                <input
                  type="text"
                  className="form-control form-control-sm"
                  placeholder="Save current copy as template..."
                  value={tplName}
                  onChange={(e) => setTplName(e.target.value)}
                />
                <button
                  type="button"
                  className="btn btn-outline-primary btn-sm text-nowrap"
                  disabled={!tplName.trim()}
                  onClick={() => saveTemplateMutation.mutate()}
                >
                  Save Template
                </button>
              </div>
            </div>
          </div>
        </div>

        <div className="col-lg-7">
          {proposals.map((p) => (
            <div key={p.public_id} className="card shadow-sm mb-2">
              <div className="card-body">
                <div className="d-flex flex-wrap justify-content-between align-items-center gap-2">
                  <div>
                    <span className="badge text-bg-dark me-2">{p.reference}</span>
                    <strong>{p.title}</strong>
                    <span className="badge text-bg-light border ms-2">v{p.version}</span>
                  </div>
                  <span className="badge text-bg-primary">{p.status}</span>
                </div>
                <div className="small text-muted mt-1 mb-2">
                  {p.request_reference} · {p.currency} {p.total_amount} · Valid until{' '}
                  {p.valid_until}
                </div>
                <div className="d-flex flex-wrap gap-2">
                  <a
                    href={proposalPdfUrl(p.public_id)}
                    className="btn btn-outline-primary btn-sm"
                    target="_blank"
                    rel="noopener noreferrer"
                  >
                    Preview PDF
                  </a>
                  {p.status === 'DRAFT' && (
                    <button
                      type="button"
                      className="btn btn-success btn-sm"
                      onClick={() => sendMutation.mutate(p.public_id)}
                    >
                      Send to Client
                    </button>
                  )}
                  {p.status === 'SENT' && (
                    <button
                      type="button"
                      className="btn btn-outline-danger btn-sm"
                      onClick={() => withdrawMutation.mutate(p.public_id)}
                    >
                      Withdraw
                    </button>
                  )}
                  {(p.status === 'SENT' || p.status === 'EXPIRED') && (
                    <button
                      type="button"
                      className="btn btn-outline-secondary btn-sm"
                      onClick={() => extendMutation.mutate(p.public_id)}
                    >
                      Extend +14d
                    </button>
                  )}
                </div>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
