import { useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { Link, useNavigate, useSearchParams } from 'react-router-dom';
import { useAuth } from '../auth/useAuth';
import {
  createRequest,
  listPublicServices,
  listServiceIntakeQuestions,
  submitGuestRequest,
} from './requestsApi';

const DRAFT_STORAGE_KEY = 'devbridge_request_wizard_draft_v1';

function loadDraft(initialService) {
  try {
    const raw = localStorage.getItem(DRAFT_STORAGE_KEY);
    if (raw) {
      const parsed = JSON.parse(raw);
      return {
        service_slug: initialService || parsed.service_slug || '',
        title: parsed.title || '',
        description: parsed.description || '',
        requirements: parsed.requirements || '',
        budget_range: parsed.budget_range || 'NOT_SURE',
        timeline: parsed.timeline || '',
        guest_name: parsed.guest_name || '',
        guest_email: parsed.guest_email || '',
        answers: parsed.answers || {},
      };
    }
  } catch {
    // Ignore storage read errors
  }
  return {
    service_slug: initialService || '',
    title: '',
    description: '',
    requirements: '',
    budget_range: 'NOT_SURE',
    timeline: '',
    guest_name: '',
    guest_email: '',
    answers: {},
  };
}

export default function RequestWizardPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { user } = useAuth();
  const isClient = user?.role === 'CLIENT';

  const [step, setStep] = useState(1);
  const [draft, setDraft] = useState(() => loadDraft(searchParams.get('service') || ''));
  const [consent, setConsent] = useState(false);
  const [errorMessage, setErrorMessage] = useState('');
  const [submittedRequest, setSubmittedRequest] = useState(null);

  useEffect(() => {
    try {
      localStorage.setItem(DRAFT_STORAGE_KEY, JSON.stringify(draft));
    } catch {
      // Ignore storage write errors
    }
  }, [draft]);

  const servicesQuery = useQuery({
    queryKey: ['public-services'],
    queryFn: listPublicServices,
  });

  const questionsQuery = useQuery({
    queryKey: ['service-intake-questions', draft.service_slug],
    queryFn: () => listServiceIntakeQuestions(draft.service_slug),
    enabled: Boolean(draft.service_slug),
  });

  const submitMutation = useMutation({
    mutationFn: (payload) => (isClient ? createRequest(payload) : submitGuestRequest(payload)),
    onSuccess: (created) => {
      try {
        localStorage.removeItem(DRAFT_STORAGE_KEY);
      } catch {
        // Ignore
      }
      setSubmittedRequest(created);
      if (isClient) {
        queryClient.invalidateQueries({ queryKey: ['requests'] });
      }
    },
    onError: (err) => setErrorMessage(err.message || 'Could not submit your request.'),
  });

  const services = servicesQuery.data?.results || [];
  const questions = questionsQuery.data || [];

  function updateField(field, value) {
    setDraft((prev) => ({ ...prev, [field]: value }));
  }

  function updateAnswer(questionId, value) {
    setDraft((prev) => ({
      ...prev,
      answers: { ...prev.answers, [questionId]: value },
    }));
  }

  function handleSubmit(event) {
    event.preventDefault();
    setErrorMessage('');
    const formattedAnswers = questions
      .filter((q) => draft.answers[q.id] !== undefined && draft.answers[q.id] !== '')
      .map((q) => ({ question_id: q.id, answer_value: draft.answers[q.id] }));

    const basePayload = {
      service_slug: draft.service_slug || null,
      title: draft.title,
      description: draft.description,
      requirements: draft.requirements,
      budget_range: draft.budget_range,
      timeline: draft.timeline,
      answers: formattedAnswers,
    };

    if (isClient) {
      submitMutation.mutate(basePayload);
    } else {
      submitMutation.mutate({
        ...basePayload,
        guest_name: draft.guest_name,
        guest_email: draft.guest_email,
        consent,
      });
    }
  }

  if (submittedRequest) {
    return (
      <main className="container py-5">
        <div className="row justify-content-center">
          <div className="col-lg-7">
            <div className="card shadow-sm db-accent-border p-4">
              <span className="badge text-bg-success align-self-start mb-2">
                {submittedRequest.reference}
              </span>
              <h1 className="h4 text-primary mb-2">
                {isClient ? 'Service Request Submitted' : 'Check Your Email to Verify'}
              </h1>
              <p className="text-muted mb-3">
                {isClient
                  ? `Your request "${submittedRequest.title}" (${submittedRequest.reference}) has been received. We typically respond within 1 business day.`
                  : `We saved your request "${submittedRequest.title}" (${submittedRequest.reference}) and sent a 15-minute verification link to ${draft.guest_email}. Click that link to activate your portal and submit the request.`}
              </p>
              <div className="d-flex gap-2">
                {isClient ? (
                  <button
                    type="button"
                    className="btn btn-primary"
                    onClick={() => navigate('/portal/requests')}
                  >
                    Go to My Requests
                  </button>
                ) : (
                  <Link to="/login" className="btn btn-outline-primary">
                    Go to Client Sign In
                  </Link>
                )}
              </div>
            </div>
          </div>
        </div>
      </main>
    );
  }

  return (
    <main className="container py-5">
      <div className="row justify-content-center">
        <div className="col-lg-8">
          <div className="d-flex justify-content-between align-items-center mb-3">
            <div>
              <h1 className="h3 text-primary mb-0">Start a Project Request</h1>
              <p className="small text-muted mb-0">
                Step {step} of 4 · Draft autosaved in your browser
              </p>
            </div>
            {isClient ? (
              <Link to="/portal" className="btn btn-outline-secondary btn-sm">
                Back to Portal
              </Link>
            ) : (
              <Link to="/login" className="btn btn-outline-primary btn-sm">
                Already a client? Sign in
              </Link>
            )}
          </div>

          <div className="progress mb-4" style={{ height: '6px' }}>
            <div className="progress-bar bg-primary" style={{ width: `${(step / 4) * 100}%` }} />
          </div>

          {errorMessage && (
            <div className="alert alert-danger py-2 small" role="alert">
              {errorMessage}
            </div>
          )}

          <form onSubmit={handleSubmit} className="card shadow-sm db-accent-border p-4">
            {step === 1 && (
              <div>
                <h2 className="h5 text-primary mb-3">1. Choose a Service (Optional)</h2>
                <div className="row g-2 mb-3">
                  <div className="col-12">
                    <button
                      type="button"
                      className={`btn w-100 text-start ${
                        draft.service_slug === '' ? 'btn-primary' : 'btn-outline-secondary'
                      }`}
                      onClick={() => updateField('service_slug', '')}
                    >
                      <strong>Custom Engineering Project</strong>
                      <div className="small opacity-75">
                        Not sure which category fits? Describe your goals directly.
                      </div>
                    </button>
                  </div>
                  {services.map((svc) => (
                    <div key={svc.slug} className="col-md-6">
                      <button
                        type="button"
                        className={`btn w-100 h-100 text-start ${
                          draft.service_slug === svc.slug ? 'btn-primary' : 'btn-outline-secondary'
                        }`}
                        onClick={() => updateField('service_slug', svc.slug)}
                      >
                        <strong>{svc.title}</strong>
                        <div className="small opacity-75">{svc.summary}</div>
                      </button>
                    </div>
                  ))}
                </div>
                <button type="button" className="btn btn-primary" onClick={() => setStep(2)}>
                  Continue
                </button>
              </div>
            )}

            {step === 2 && (
              <div>
                <h2 className="h5 text-primary mb-3">2. Goals &amp; Project Details</h2>
                <div className="mb-3">
                  <label htmlFor="wiz-title" className="form-label">
                    Project title *
                  </label>
                  <input
                    id="wiz-title"
                    type="text"
                    className="form-control"
                    value={draft.title}
                    onChange={(e) => updateField('title', e.target.value)}
                    required
                  />
                </div>
                <div className="mb-3">
                  <label htmlFor="wiz-desc" className="form-label">
                    What are you looking to build or solve? *
                  </label>
                  <textarea
                    id="wiz-desc"
                    rows={4}
                    className="form-control"
                    value={draft.description}
                    onChange={(e) => updateField('description', e.target.value)}
                    required
                  />
                </div>

                {questions.map((q) => (
                  <div key={q.id} className="mb-3">
                    <label htmlFor={`q-${q.id}`} className="form-label">
                      {q.label} {q.is_required ? '*' : ''}
                    </label>
                    {q.field_type === 'TEXTAREA' ? (
                      <textarea
                        id={`q-${q.id}`}
                        rows={2}
                        className="form-control"
                        value={draft.answers[q.id] || ''}
                        onChange={(e) => updateAnswer(q.id, e.target.value)}
                        required={q.is_required}
                      />
                    ) : (
                      <input
                        id={`q-${q.id}`}
                        type="text"
                        className="form-control"
                        value={draft.answers[q.id] || ''}
                        onChange={(e) => updateAnswer(q.id, e.target.value)}
                        required={q.is_required}
                      />
                    )}
                    {q.help_text && <div className="form-text">{q.help_text}</div>}
                  </div>
                ))}

                <div className="d-flex justify-content-between">
                  <button
                    type="button"
                    className="btn btn-outline-secondary"
                    onClick={() => setStep(1)}
                  >
                    Back
                  </button>
                  <button
                    type="button"
                    className="btn btn-primary"
                    disabled={!draft.title.trim() || !draft.description.trim()}
                    onClick={() => setStep(3)}
                  >
                    Continue
                  </button>
                </div>
              </div>
            )}

            {step === 3 && (
              <div>
                <h2 className="h5 text-primary mb-3">3. Budget Range &amp; Timeline</h2>
                <div className="row g-3 mb-3">
                  <div className="col-md-6">
                    <label htmlFor="wiz-budget" className="form-label">
                      Indicative budget range
                    </label>
                    <select
                      id="wiz-budget"
                      className="form-select"
                      value={draft.budget_range}
                      onChange={(e) => updateField('budget_range', e.target.value)}
                    >
                      <option value="NOT_SURE">Not sure yet</option>
                      <option value="UNDER_1K">Under $1,000</option>
                      <option value="1K_5K">$1,000 – $5,000</option>
                      <option value="5K_15K">$5,000 – $15,000</option>
                      <option value="15K_PLUS">$15,000+</option>
                    </select>
                  </div>
                  <div className="col-md-6">
                    <label htmlFor="wiz-timeline" className="form-label">
                      Target timeline
                    </label>
                    <input
                      id="wiz-timeline"
                      type="text"
                      className="form-control"
                      placeholder="e.g. 6–8 weeks"
                      value={draft.timeline}
                      onChange={(e) => updateField('timeline', e.target.value)}
                    />
                  </div>
                </div>
                <div className="mb-3">
                  <label htmlFor="wiz-req" className="form-label">
                    Additional notes or integrations (optional)
                  </label>
                  <textarea
                    id="wiz-req"
                    rows={3}
                    className="form-control"
                    value={draft.requirements}
                    onChange={(e) => updateField('requirements', e.target.value)}
                  />
                </div>
                <div className="d-flex justify-content-between">
                  <button
                    type="button"
                    className="btn btn-outline-secondary"
                    onClick={() => setStep(2)}
                  >
                    Back
                  </button>
                  <button type="button" className="btn btn-primary" onClick={() => setStep(4)}>
                    Continue
                  </button>
                </div>
              </div>
            )}

            {step === 4 && (
              <div>
                <h2 className="h5 text-primary mb-3">4. Review &amp; Submit</h2>
                <div className="bg-light rounded p-3 mb-3 small">
                  <div>
                    <strong>Title:</strong> {draft.title}
                  </div>
                  <div>
                    <strong>Budget:</strong> {draft.budget_range}
                  </div>
                  {draft.timeline && (
                    <div>
                      <strong>Timeline:</strong> {draft.timeline}
                    </div>
                  )}
                </div>

                {!isClient && (
                  <>
                    <div className="row g-3 mb-3">
                      <div className="col-md-6">
                        <label htmlFor="wiz-name" className="form-label">
                          Your full name *
                        </label>
                        <input
                          id="wiz-name"
                          type="text"
                          className="form-control"
                          value={draft.guest_name}
                          onChange={(e) => updateField('guest_name', e.target.value)}
                          required
                        />
                      </div>
                      <div className="col-md-6">
                        <label htmlFor="wiz-email" className="form-label">
                          Your email address *
                        </label>
                        <input
                          id="wiz-email"
                          type="email"
                          className="form-control"
                          value={draft.guest_email}
                          onChange={(e) => updateField('guest_email', e.target.value)}
                          required
                        />
                      </div>
                    </div>
                    <div className="form-check mb-3">
                      <input
                        id="wiz-consent"
                        type="checkbox"
                        className="form-check-input"
                        checked={consent}
                        onChange={(e) => setConsent(e.target.checked)}
                        required
                      />
                      <label htmlFor="wiz-consent" className="form-check-label small">
                        I agree to be contacted about this project request and receive a
                        verification link.
                      </label>
                    </div>
                  </>
                )}

                <div className="d-flex justify-content-between">
                  <button
                    type="button"
                    className="btn btn-outline-secondary"
                    onClick={() => setStep(3)}
                  >
                    Back
                  </button>
                  <button
                    type="submit"
                    className="btn btn-primary"
                    disabled={submitMutation.isPending}
                  >
                    {submitMutation.isPending ? 'Submitting...' : 'Submit Project Request'}
                  </button>
                </div>
              </div>
            )}
          </form>
        </div>
      </div>
    </main>
  );
}

