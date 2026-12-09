import apiClient from '../../shared/api/client';
import { ensureCsrfCookie } from '../auth/authApi';

export async function listPublicServices() {
  const response = await apiClient.get('/public/services/');
  return response.data;
}

export async function listServiceIntakeQuestions(slug) {
  const response = await apiClient.get(`/public/services/${slug}/intake-questions/`);
  return response.data;
}

export async function submitGuestRequest(payload) {
  const response = await apiClient.post('/public/guest-requests/', payload);
  return response.data;
}

export async function listRequests() {
  const response = await apiClient.get('/requests/');
  return response.data;
}

export async function getRequestDetail(publicId) {
  const response = await apiClient.get(`/requests/${publicId}/`);
  return response.data;
}

export async function createRequest(payload) {
  await ensureCsrfCookie();
  const response = await apiClient.post('/requests/', payload);
  return response.data;
}

export async function transitionRequest(publicId, targetStatus, note = '') {
  await ensureCsrfCookie();
  const response = await apiClient.post(`/requests/${publicId}/transition/`, {
    target_status: targetStatus,
    note,
  });
  return response.data;
}
