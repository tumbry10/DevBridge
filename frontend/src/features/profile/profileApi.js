import apiClient from '../../shared/api/client';
import { ensureCsrfCookie } from '../auth/authApi';

export async function getProfile() {
  const response = await apiClient.get('/profile/');
  return response.data;
}

export async function updateProfile(payload) {
  await ensureCsrfCookie();
  const response = await apiClient.patch('/profile/', payload);
  return response.data;
}

export async function listNotificationPreferences() {
  const response = await apiClient.get('/profile/notifications/');
  return response.data;
}

export async function updateNotificationPreference(payload) {
  await ensureCsrfCookie();
  const response = await apiClient.patch('/profile/notifications/', payload);
  return response.data;
}

export async function exportClientData() {
  await ensureCsrfCookie();
  const response = await apiClient.post('/profile/export/');
  return response.data;
}

export async function requestAccountDeletion() {
  await ensureCsrfCookie();
  const response = await apiClient.post('/profile/delete-request/', { confirm: true });
  return response.data;
}

