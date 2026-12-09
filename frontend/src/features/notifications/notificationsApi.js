import apiClient from '../../shared/api/client';
import { ensureCsrfCookie } from '../auth/authApi';

export async function listNotifications() {
  const response = await apiClient.get('/notifications/');
  return response.data;
}

export async function markNotificationRead(publicId) {
  await ensureCsrfCookie();
  const response = await apiClient.post(`/notifications/${publicId}/read/`);
  return response.data;
}

export async function markAllNotificationsRead() {
  await ensureCsrfCookie();
  const response = await apiClient.post('/notifications/read-all/');
  return response.data;
}

