import apiClient from '../../shared/api/client';
import { ensureCsrfCookie } from '../auth/authApi';

export async function listRequests() {
  const response = await apiClient.get('/requests/');
  return response.data;
}

export async function createRequest(payload) {
  await ensureCsrfCookie();
  const response = await apiClient.post('/requests/', payload);
  return response.data;
}

