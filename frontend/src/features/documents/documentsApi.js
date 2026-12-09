import apiClient from '../../shared/api/client';
import { ensureCsrfCookie } from '../auth/authApi';

export async function listDocuments() {
  const response = await apiClient.get('/documents/');
  return response.data;
}

export async function uploadDocument(formData) {
  await ensureCsrfCookie();
  const response = await apiClient.post('/documents/', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
  return response.data;
}

export function documentDownloadUrl(documentPublicId) {
  const base = import.meta.env.VITE_API_BASE_URL || '/api/v1';
  return `${base}/documents/${documentPublicId}/download/`;
}

