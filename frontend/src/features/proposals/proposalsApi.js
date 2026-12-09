import apiClient from '../../shared/api/client';
import { ensureCsrfCookie } from '../auth/authApi';

export async function listProposals() {
  const response = await apiClient.get('/proposals/');
  return response.data;
}

export async function listRequestProposals(requestPublicId) {
  const response = await apiClient.get(`/requests/${requestPublicId}/proposals/`);
  return response.data;
}

export async function createProposal(requestPublicId, payload) {
  await ensureCsrfCookie();
  const response = await apiClient.post(`/requests/${requestPublicId}/proposals/`, payload);
  return response.data;
}

export async function sendProposal(proposalPublicId) {
  await ensureCsrfCookie();
  const response = await apiClient.post(`/proposals/${proposalPublicId}/send/`);
  return response.data;
}

export async function acceptProposal(proposalPublicId, comments = '') {
  await ensureCsrfCookie();
  const response = await apiClient.post(`/proposals/${proposalPublicId}/accept/`, { comments });
  return response.data;
}

export async function declineProposal(proposalPublicId, comments = '') {
  await ensureCsrfCookie();
  const response = await apiClient.post(`/proposals/${proposalPublicId}/decline/`, { comments });
  return response.data;
}

export function proposalPdfUrl(proposalPublicId) {
  const base = import.meta.env.VITE_API_BASE_URL || '/api/v1';
  return `${base}/proposals/${proposalPublicId}/pdf/`;
}
