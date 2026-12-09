import apiClient from '../../shared/api/client';
import { ensureCsrfCookie } from '../auth/authApi';

export async function listConversations() {
  const response = await apiClient.get('/conversations/');
  return response.data;
}

export async function openConversation(payload) {
  await ensureCsrfCookie();
  const response = await apiClient.post('/conversations/', payload);
  return response.data;
}

export async function listMessages(conversationPublicId) {
  const response = await apiClient.get(`/conversations/${conversationPublicId}/messages/`);
  return response.data;
}

export async function sendMessage(conversationPublicId, body) {
  await ensureCsrfCookie();
  const response = await apiClient.post(`/conversations/${conversationPublicId}/messages/`, {
    body,
  });
  return response.data;
}

