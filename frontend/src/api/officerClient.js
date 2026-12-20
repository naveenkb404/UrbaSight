import { apiFetchJson } from './httpClient';

// Officer Verification Applications
export function submitOfficerApplicationRequest(formData) {
  return apiFetchJson('/api/v1/officer-applications', {
    method: 'POST',
    body: formData,
  });
}

export function fetchMyOfficerApplicationRequest() {
  return apiFetchJson('/api/v1/officer-applications/me', {
    method: 'GET',
  });
}

export function submitOfficerAdditionalInfoRequest(formData) {
  return apiFetchJson('/api/v1/officer-applications/me/additional-info', {
    method: 'POST',
    body: formData,
  });
}

// RFC 6238 TOTP MFA Flow (uses short-lived in-memory mfaToken)
export function startMfaEnrollmentRequest(mfaToken) {
  return apiFetchJson('/api/v1/auth/mfa/enroll', {
    method: 'POST',
    token: mfaToken,
  });
}

export function confirmMfaEnrollmentRequest(mfaToken, code) {
  return apiFetchJson('/api/v1/auth/mfa/confirm', {
    method: 'POST',
    token: mfaToken,
    body: { code },
  });
}

export function verifyMfaChallengeRequest(mfaToken, code) {
  return apiFetchJson('/api/v1/auth/mfa/verify', {
    method: 'POST',
    token: mfaToken,
    body: { code },
  });
}

export function verifyMfaRecoveryRequest(mfaToken, recoveryCode) {
  return apiFetchJson('/api/v1/auth/mfa/recovery', {
    method: 'POST',
    token: mfaToken,
    body: { recovery_code: recoveryCode },
  });
}

export function regenerateMfaRecoveryCodesRequest(totpCode) {
  return apiFetchJson('/api/v1/auth/mfa/recovery-codes/regenerate', {
    method: 'POST',
    body: { code: totpCode },
  });
}
