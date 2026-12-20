import { API_BASE_URL, apiFetchJson } from './httpClient';

function toQuery(params = {}) {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') {
      qs.set(key, String(value));
    }
  });
  const encoded = qs.toString();
  return encoded ? `?${encoded}` : '';
}

// Overview
export function fetchAdminOverview() {
  return apiFetchJson('/api/v1/admin/overview');
}

// Step-up Authentication
export function fetchStepUpStatus() {
  return apiFetchJson('/api/v1/auth/mfa/step-up/status');
}

export function verifyStepUpCode(code) {
  return apiFetchJson('/api/v1/auth/mfa/step-up', {
    method: 'POST',
    body: { code },
  });
}

// Officer Application Review Queue
export function fetchAdminApplications(params = {}) {
  return apiFetchJson(`/api/v1/admin/officer-applications${toQuery(params)}`);
}

export function fetchAdminApplicationDetail(applicationId) {
  return apiFetchJson(`/api/v1/admin/officer-applications/${encodeURIComponent(applicationId)}`);
}

export function adminStartApplicationReview(applicationId, payload) {
  return apiFetchJson(
    `/api/v1/admin/officer-applications/${encodeURIComponent(applicationId)}/start-review`,
    { method: 'POST', body: payload }
  );
}

export function adminApproveApplication(applicationId, payload) {
  return apiFetchJson(
    `/api/v1/admin/officer-applications/${encodeURIComponent(applicationId)}/approve`,
    { method: 'POST', body: payload }
  );
}

export function adminRejectApplication(applicationId, payload) {
  return apiFetchJson(
    `/api/v1/admin/officer-applications/${encodeURIComponent(applicationId)}/reject`,
    { method: 'POST', body: payload }
  );
}

export function adminRequestApplicationInfo(applicationId, payload) {
  return apiFetchJson(
    `/api/v1/admin/officer-applications/${encodeURIComponent(applicationId)}/request-info`,
    { method: 'POST', body: payload }
  );
}

export function adminSuspendOfficerApplication(applicationId, payload) {
  return apiFetchJson(
    `/api/v1/admin/officer-applications/${encodeURIComponent(applicationId)}/suspend`,
    { method: 'POST', body: payload }
  );
}

export async function fetchAdminOfficerDocumentBlob(applicationId, documentId) {
  const response = await fetch(
    `${API_BASE_URL}/api/v1/admin/officer-applications/${encodeURIComponent(
      applicationId
    )}/documents/${encodeURIComponent(documentId)}`,
    {
      method: 'GET',
      credentials: 'include',
      cache: 'no-store',
    }
  );
  if (!response.ok) {
    let detail = `Unable to retrieve private document (${response.status})`;
    try {
      const data = await response.json();
      if (data?.detail) detail = data.detail;
    } catch {
      // Ignore parse errors on binary/error response
    }
    const err = new Error(detail);
    err.status = response.status;
    throw err;
  }
  const blob = await response.blob();
  const contentType = response.headers.get('content-type') || blob.type || 'application/octet-stream';
  return { blob, contentType };
}

// Administrator Invitations
export function fetchAdminInvitations(params = {}) {
  return apiFetchJson(`/api/v1/admin/invitations${toQuery(params)}`);
}

export function createAdminInvitation(payload) {
  return apiFetchJson('/api/v1/admin/invitations', {
    method: 'POST',
    body: payload,
  });
}

export function revokeAdminInvitation(invitationId, reason) {
  return apiFetchJson(`/api/v1/admin/invitations/${encodeURIComponent(invitationId)}/revoke`, {
    method: 'POST',
    body: { reason },
  });
}

export function verifyAdminInvitationToken(rawToken) {
  return apiFetchJson(`/api/v1/auth/admin-invitations/verify/${encodeURIComponent(rawToken)}`);
}

export function acceptAdminInvitation(payload) {
  return apiFetchJson('/api/v1/auth/admin-invitations/accept', {
    method: 'POST',
    body: payload,
  });
}

// Administrator User Management
export function fetchAdminUsers(params = {}) {
  return apiFetchJson(`/api/v1/admin/users${toQuery(params)}`);
}

export function fetchAdminUserDetail(userId) {
  return apiFetchJson(`/api/v1/admin/users/${encodeURIComponent(userId)}`);
}

export function updateAdminUserStatus(userId, payload) {
  return apiFetchJson(`/api/v1/admin/users/${encodeURIComponent(userId)}/status`, {
    method: 'PATCH',
    body: payload,
  });
}

export function revokeAdminUserSessions(userId, reason) {
  return apiFetchJson(`/api/v1/admin/users/${encodeURIComponent(userId)}/revoke-sessions`, {
    method: 'POST',
    body: { reason },
  });
}

export function adminResetUserMfa(userId, reason) {
  return apiFetchJson(`/api/v1/admin/users/${encodeURIComponent(userId)}/mfa/reset`, {
    method: 'POST',
    body: { reason },
  });
}

// Security Audit Logs (Read-only)
export function fetchAdminAuditLogs(params = {}) {
  return apiFetchJson(`/api/v1/admin/audit-logs${toQuery(params)}`);
}

// Platform Sessions Administration
export function fetchAdminSessions(params = {}) {
  return apiFetchJson(`/api/v1/admin/sessions${toQuery(params)}`);
}

export function revokeAdminSession(sessionId, reason) {
  return apiFetchJson(
    `/api/v1/admin/sessions/${encodeURIComponent(sessionId)}${toQuery({ reason })}`,
    { method: 'DELETE' }
  );
}
