import { useEffect, useState } from 'react';
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import { useNavigate } from 'react-router-dom';
import {
  exportClientData,
  getProfile,
  listNotificationPreferences,
  requestAccountDeletion,
  updateNotificationPreference,
  updateProfile,
} from '../profile/profileApi';

const OPTIONAL_EVENTS = [
  { key: 'PROPOSAL_SENT', label: 'Proposal ready for review' },
  { key: 'MILESTONE_SUBMITTED', label: 'Milestone submitted for approval' },
  { key: 'NEW_MESSAGE', label: 'New conversation message' },
  { key: 'DELIVERABLE_UPLOADED', label: 'New deliverable uploaded' },
];

export default function PortalProfilePage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [form, setForm] = useState({
    full_name: '',
    company_name: '',
    phone: '',
    address: '',
    timezone: 'Africa/Harare',
  });
  const [feedback, setFeedback] = useState('');
  const [confirmDelete, setConfirmDelete] = useState(false);

  const profileQuery = useQuery({ queryKey: ['profile'], queryFn: getProfile });
  const prefsQuery = useQuery({
    queryKey: ['notification-preferences'],
    queryFn: listNotificationPreferences,
  });

  useEffect(() => {
    if (profileQuery.data) {
      setForm({
        full_name: profileQuery.data.full_name || '',
        company_name: profileQuery.data.company_name || '',
        phone: profileQuery.data.phone || '',
        address: profileQuery.data.address || '',
        timezone: profileQuery.data.timezone || 'Africa/Harare',
      });
    }
  }, [profileQuery.data]);

  const saveProfileMutation = useMutation({
    mutationFn: () => updateProfile(form),
    onSuccess: () => {
      setFeedback('Profile updated.');
      queryClient.invalidateQueries({ queryKey: ['profile'] });
      queryClient.invalidateQueries({ queryKey: ['auth', 'me'] });
    },
    onError: (err) => setFeedback(err.message || 'Could not update profile.'),
  });

  const prefMutation = useMutation({
    mutationFn: (payload) => updateNotificationPreference(payload),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['notification-preferences'] }),
  });

  const exportMutation = useMutation({
    mutationFn: exportClientData,
    onSuccess: (data) => {
      const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = 'devbridge-my-data.json';
      a.click();
      URL.revokeObjectURL(url);
      setFeedback('Data export downloaded.');
    },
  });

  const deleteMutation = useMutation({
    mutationFn: requestAccountDeletion,
    onSuccess: () => {
      queryClient.clear();
      navigate('/login', { replace: true });
    },
    onError: (err) => setFeedback(err.message || 'Could not anonymise account.'),
  });

  const prefsMap = Object.fromEntries((prefsQuery.data || []).map((p) => [p.event_type, p]));

  return (
    <div>
      <h1 className="h4 text-primary mb-3">Profile &amp; Privacy</h1>

      {feedback && (
        <div className="alert alert-info py-2 small" role="status">
          {feedback}
        </div>
      )}

      <div className="row g-4">
        <div className="col-lg-6">
          <div className="card shadow-sm db-accent-border">
            <div className="card-body">
              <h2 className="h6 text-primary mb-3">Account Details</h2>
              <form
                onSubmit={(e) => {
                  e.preventDefault();
                  saveProfileMutation.mutate();
                }}
              >
                <div className="mb-2">
                  <label className="form-label small">Full name</label>
                  <input
                    type="text"
                    className="form-control form-control-sm"
                    value={form.full_name}
                    onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                    required
                  />
                </div>
                <div className="mb-2">
                  <label className="form-label small">Company</label>
                  <input
                    type="text"
                    className="form-control form-control-sm"
                    value={form.company_name}
                    onChange={(e) => setForm({ ...form, company_name: e.target.value })}
                  />
                </div>
                <div className="mb-2">
                  <label className="form-label small">Phone</label>
                  <input
                    type="text"
                    className="form-control form-control-sm"
                    value={form.phone}
                    onChange={(e) => setForm({ ...form, phone: e.target.value })}
                  />
                </div>
                <div className="mb-3">
                  <label className="form-label small">Timezone</label>
                  <input
                    type="text"
                    className="form-control form-control-sm"
                    value={form.timezone}
                    onChange={(e) => setForm({ ...form, timezone: e.target.value })}
                  />
                </div>
                <button
                  type="submit"
                  className="btn btn-primary btn-sm"
                  disabled={saveProfileMutation.isPending}
                >
                  Save Profile
                </button>
              </form>
            </div>
          </div>
        </div>

        <div className="col-lg-6">
          <div className="card shadow-sm mb-3">
            <div className="card-body">
              <h2 className="h6 text-primary mb-2">Notification Preferences</h2>
              <p className="small text-muted">
                Security emails (magic links &amp; password resets) remain enabled for your safety.
              </p>
              {OPTIONAL_EVENTS.map((ev) => {
                const pref = prefsMap[ev.key] || { email_enabled: true, in_app_enabled: true };
                return (
                  <div
                    key={ev.key}
                    className="d-flex justify-content-between align-items-center border-bottom py-2 small"
                  >
                    <span>{ev.label}</span>
                    <div className="form-check form-switch mb-0">
                      <input
                        className="form-check-input"
                        type="checkbox"
                        checked={pref.email_enabled}
                        onChange={(e) =>
                          prefMutation.mutate({
                            event_type: ev.key,
                            email_enabled: e.target.checked,
                            in_app_enabled: pref.in_app_enabled,
                          })
                        }
                      />
                      <label className="form-check-label">Email</label>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>

          <div className="card shadow-sm border-danger">
            <div className="card-body">
              <h2 className="h6 text-danger mb-2">Data Export &amp; Account Deletion</h2>
              <div className="d-flex flex-wrap gap-2">
                <button
                  type="button"
                  className="btn btn-outline-primary btn-sm"
                  disabled={exportMutation.isPending}
                  onClick={() => exportMutation.mutate()}
                >
                  Export My Data (JSON)
                </button>
                {confirmDelete ? (
                  <>
                    <button
                      type="button"
                      className="btn btn-danger btn-sm"
                      disabled={deleteMutation.isPending}
                      onClick={() => deleteMutation.mutate()}
                    >
                      Confirm Anonymise &amp; Disable Account
                    </button>
                    <button
                      type="button"
                      className="btn btn-outline-secondary btn-sm"
                      onClick={() => setConfirmDelete(false)}
                    >
                      Cancel
                    </button>
                  </>
                ) : (
                  <button
                    type="button"
                    className="btn btn-outline-danger btn-sm"
                    onClick={() => setConfirmDelete(true)}
                  >
                    Request Account Deletion
                  </button>
                )}
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
