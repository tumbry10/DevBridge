import apiClient from '../../shared/api/client';
import { ensureCsrfCookie } from '../auth/authApi';

export async function listProjects() {
  const response = await apiClient.get('/projects/');
  return response.data;
}

export async function listProjectTasks(projectPublicId) {
  const response = await apiClient.get(`/projects/${projectPublicId}/tasks/`);
  return response.data;
}

export async function listProjectUpdates(projectPublicId) {
  const response = await apiClient.get(`/projects/${projectPublicId}/updates/`);
  return response.data;
}

export async function listProjectChangeRequests(projectPublicId) {
  const response = await apiClient.get(`/projects/${projectPublicId}/change-requests/`);
  return response.data;
}

export async function approveMilestone(projectPublicId, milestonePublicId, comment = '') {
  await ensureCsrfCookie();
  const response = await apiClient.post(
    `/projects/${projectPublicId}/milestones/${milestonePublicId}/approve/`,
    { comment }
  );
  return response.data;
}

export async function requestMilestoneChanges(projectPublicId, milestonePublicId, comment) {
  await ensureCsrfCookie();
  const response = await apiClient.post(
    `/projects/${projectPublicId}/milestones/${milestonePublicId}/request-changes/`,
    { comment }
  );
  return response.data;
}

export async function acceptChangeRequest(crPublicId) {
  await ensureCsrfCookie();
  const response = await apiClient.post(`/change-requests/${crPublicId}/accept/`);
  return response.data;
}

export async function declineChangeRequest(crPublicId) {
  await ensureCsrfCookie();
  const response = await apiClient.post(`/change-requests/${crPublicId}/decline/`);
  return response.data;
}

export async function completeProject(projectPublicId, note = '') {
  await ensureCsrfCookie();
  const response = await apiClient.post(`/projects/${projectPublicId}/complete/`, { note });
  return response.data;
}
