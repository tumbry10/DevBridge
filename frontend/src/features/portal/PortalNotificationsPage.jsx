import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query';
import {
  listNotifications,
  markAllNotificationsRead,
  markNotificationRead,
} from '../notifications/notificationsApi';

export default function PortalNotificationsPage() {
  const queryClient = useQueryClient();
  const notifQuery = useQuery({ queryKey: ['notifications'], queryFn: listNotifications });

  const readOneMutation = useMutation({
    mutationFn: (id) => markNotificationRead(id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['notifications'] }),
  });

  const readAllMutation = useMutation({
    mutationFn: markAllNotificationsRead,
    onSuccess: () => queryClient.invalidateQueries({ queryKey: ['notifications'] }),
  });

  const items = notifQuery.data?.results || [];

  return (
    <div>
      <div className="d-flex justify-content-between align-items-center mb-3">
        <h1 className="h4 text-primary mb-0">Notifications</h1>
        <button
          type="button"
          className="btn btn-outline-primary btn-sm"
          disabled={readAllMutation.isPending}
          onClick={() => readAllMutation.mutate()}
        >
          Mark All Read
        </button>
      </div>

      <div className="card shadow-sm">
        <div className="card-body">
          {items.length === 0 ? (
            <p className="small text-muted mb-0">You have no notifications yet.</p>
          ) : (
            <ul className="list-group list-group-flush small">
              {items.map((n) => (
                <li
                  key={n.public_id}
                  className={`list-group-item px-0 d-flex justify-content-between align-items-start gap-2 ${
                    n.is_read ? 'opacity-75' : ''
                  }`}
                >
                  <div>
                    <div className="fw-semibold">
                      {!n.is_read && (
                        <span className="badge text-bg-warning text-dark me-2">New</span>
                      )}
                      {n.title}
                    </div>
                    <div className="text-muted">{n.message}</div>
                  </div>
                  {!n.is_read && (
                    <button
                      type="button"
                      className="btn btn-outline-secondary btn-sm"
                      onClick={() => readOneMutation.mutate(n.public_id)}
                    >
                      Mark read
                    </button>
                  )}
                </li>
              ))}
            </ul>
          )}
        </div>
      </div>
    </div>
  );
}
