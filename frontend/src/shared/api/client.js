import axios from 'axios';

const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || '/api/v1',
  withCredentials: true,
  xsrfCookieName: 'csrftoken',
  xsrfHeaderName: 'X-CSRFToken',
  headers: {
    'Content-Type': 'application/json',
  },
});

apiClient.interceptors.response.use(
  (response) => response,
  (error) => {
    const apiError = error.response?.data?.error;
    const normalized = {
      status: error.response?.status ?? 0,
      code: apiError?.code || 'NETWORK_ERROR',
      message: apiError?.message || error.message || 'An unexpected error occurred.',
      fields: apiError?.fields || {},
    };
    return Promise.reject(normalized);
  }
);

export default apiClient;

