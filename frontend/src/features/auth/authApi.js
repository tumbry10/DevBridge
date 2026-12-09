import apiClient from '../../shared/api/client';

export async function ensureCsrfCookie() {
  await apiClient.get('/auth/csrf/');
}

export async function fetchCurrentUser() {
  try {
    const response = await apiClient.get('/auth/me/');
    return response.data;
  } catch (error) {
    if (error.status === 401 || error.status === 403) {
      return null;
    }
    throw error;
  }
}

export async function loginRequest(payload) {
  await ensureCsrfCookie();
  const response = await apiClient.post('/auth/login/', payload);
  return response.data;
}

export async function registerRequest(payload) {
  await ensureCsrfCookie();
  const response = await apiClient.post('/auth/register/', payload);
  return response.data;
}

export async function requestMagicLink(email) {
  await ensureCsrfCookie();
  const response = await apiClient.post('/auth/magic-link/request/', { email });
  return response.data;
}

export async function consumeMagicLink(token) {
  await ensureCsrfCookie();
  const response = await apiClient.post('/auth/magic-link/consume/', { token });
  return response.data;
}

export async function logoutRequest() {
  await ensureCsrfCookie();
  const response = await apiClient.post('/auth/logout/');
  return response.data;
}
