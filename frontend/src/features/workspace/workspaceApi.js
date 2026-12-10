import apiClient from '../../shared/api/client';
import { ensureCsrfCookie } from '../auth/authApi';

export async function getWorkspaceToday() {
  const res = await apiClient.get('/workspace/today/');
  return res.data;
}

export async function getWorkspacePipeline() {
  const res = await apiClient.get('/workspace/pipeline/');
  return res.data;
}

export async function getWorkspaceReports() {
  const res = await apiClient.get('/workspace/reports/');
  return res.data;
}

export async function listWorkspaceEnquiries() {
  const res = await apiClient.get('/workspace/enquiries/');
  return res.data;
}

export async function convertEnquiry(publicId) {
  await ensureCsrfCookie();
  const res = await apiClient.post(`/workspace/enquiries/${publicId}/convert/`);
  return res.data;
}

export async function listWorkspaceClients() {
  const res = await apiClient.get('/workspace/clients/');
  return res.data;
}

export async function inviteClient(payload) {
  await ensureCsrfCookie();
  const res = await apiClient.post('/workspace/clients/invite/', payload);
  return res.data;
}

export async function updateClientNotes(publicId, internalNotes) {
  await ensureCsrfCookie();
  const res = await apiClient.patch(`/workspace/clients/${publicId}/notes/`, {
    internal_notes: internalNotes,
  });
  return res.data;
}

export async function listProposalTemplates() {
  const res = await apiClient.get('/workspace/proposal-templates/');
  return res.data;
}

export async function createProposalTemplate(payload) {
  await ensureCsrfCookie();
  const res = await apiClient.post('/workspace/proposal-templates/', payload);
  return res.data;
}

export async function deleteProposalTemplate(id) {
  await ensureCsrfCookie();
  await apiClient.delete(`/workspace/proposal-templates/${id}/`);
}

export async function withdrawProposal(publicId, comments = '') {
  await ensureCsrfCookie();
  const res = await apiClient.post(`/proposals/${publicId}/withdraw/`, { comments });
  return res.data;
}

export async function extendProposal(publicId, validUntil, note = '') {
  await ensureCsrfCookie();
  const res = await apiClient.post(`/proposals/${publicId}/extend/`, {
    valid_until: validUntil,
    note,
  });
  return res.data;
}

export async function listCannedReplies() {
  const res = await apiClient.get('/workspace/canned-replies/');
  return res.data;
}

export async function createCannedReply(payload) {
  await ensureCsrfCookie();
  const res = await apiClient.post('/workspace/canned-replies/', payload);
  return res.data;
}

export async function deleteCannedReply(id) {
  await ensureCsrfCookie();
  await apiClient.delete(`/workspace/canned-replies/${id}/`);
}

export async function listAuditLogs(params = {}) {
  const res = await apiClient.get('/workspace/audit-logs/', { params });
  return res.data;
}

export async function transitionProject(projectId, targetStatus, note = '') {
  await ensureCsrfCookie();
  const res = await apiClient.post(`/projects/${projectId}/transition/`, {
    target_status: targetStatus,
    note,
  });
  return res.data;
}

export async function startMilestone(projectId, milestoneId) {
  await ensureCsrfCookie();
  const res = await apiClient.post(`/projects/${projectId}/milestones/${milestoneId}/start/`);
  return res.data;
}

export async function submitMilestone(projectId, milestoneId) {
  await ensureCsrfCookie();
  const res = await apiClient.post(`/projects/${projectId}/milestones/${milestoneId}/submit/`);
  return res.data;
}

export async function createProjectTask(projectId, payload) {
  await ensureCsrfCookie();
  const res = await apiClient.post(`/projects/${projectId}/tasks/`, payload);
  return res.data;
}

export async function updateProjectTask(projectId, taskId, payload) {
  await ensureCsrfCookie();
  const res = await apiClient.patch(`/projects/${projectId}/tasks/${taskId}/`, payload);
  return res.data;
}

export async function createProjectUpdate(projectId, payload) {
  await ensureCsrfCookie();
  const res = await apiClient.post(`/projects/${projectId}/updates/`, payload);
  return res.data;
}

export async function createChangeRequest(projectId, payload) {
  await ensureCsrfCookie();
  const res = await apiClient.post(`/projects/${projectId}/change-requests/`, payload);
  return res.data;
}

export async function sendChangeRequest(crId) {
  await ensureCsrfCookie();
  const res = await apiClient.post(`/change-requests/${crId}/send/`);
  return res.data;
}

