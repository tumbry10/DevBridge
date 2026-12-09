import apiClient from '../../shared/api/client';

export async function listProjects() {
  const response = await apiClient.get('/projects/');
  return response.data;
}

