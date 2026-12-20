/**
 * Shared HTTP helper supporting same-origin HttpOnly cookie sessions + double-submit CSRF,
 * standardized HTTP status error normalization, AbortController cancellation, and safe
 * session-expiry signaling without leaking backend internals.
 */

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/+$/, '') || '';

export const SESSION_EXPIRED_EVENT = 'urbasight:session-expired';

const MUTATING_METHODS = new Set(['POST', 'PUT', 'PATCH', 'DELETE']);
const AUTH_PATHS_WITHOUT_EXPIRY_EVENT = [
  '/api/v1/auth/login',
  '/api/v1/auth/me',
  '/api/v1/auth/mfa/',
  '/api/v1/auth/register',
  '/api/v1/auth/admin-invitations/',
];

export function isAbortError(err) {
  return Boolean(
    err &&
      (err.name === 'AbortError' ||
        err.code === 'ERR_ABORTED' ||
        (typeof DOMException !== 'undefined' &&
          err instanceof DOMException &&
          err.name === 'AbortError'))
  );
}

export function getCsrfCookie() {
  if (typeof document === 'undefined') return '';
  const pairs = document.cookie ? document.cookie.split('; ') : [];
  for (const pair of pairs) {
    const idx = pair.indexOf('=');
    if (idx > 0 && pair.slice(0, idx) === 'urbasight_csrf') {
      return decodeURIComponent(pair.slice(idx + 1));
    }
  }
  return '';
}

function normalizeServerDetail(status, data) {
  // Never expose raw server tracebacks or unhandled 5xx internals to users
  if (status >= 500) {
    if (status === 503 && data && typeof data.detail === 'string' && !data.detail.includes('Traceback')) {
      return data.detail;
    }
    return 'The server encountered an unexpected error. Please try again in a moment.';
  }

  if (status === 429) {
    return (
      (data && typeof data.detail === 'string' && data.detail) ||
      'Too many requests in a short period. Please wait briefly and try again.'
    );
  }

  if (data && data.detail) {
    if (typeof data.detail === 'string') {
      return data.detail;
    }
    if (Array.isArray(data.detail) && data.detail.length > 0) {
      const first = data.detail[0];
      const field = Array.isArray(first?.loc) ? first.loc[first.loc.length - 1] : '';
      const msg = first?.msg || 'Validation error.';
      return field ? `${String(field).replace(/_/g, ' ')}: ${msg}` : msg;
    }
  }

  switch (status) {
    case 401:
      return 'Your session has expired or requires authentication. Please sign in again.';
    case 403:
      return 'You do not have permission to access this resource.';
    case 404:
      return 'The requested record could not be found.';
    case 409:
      return 'This action conflicts with an existing record.';
    case 422:
      return 'Please review the submitted fields and correct any validation errors.';
    default:
      return `Request could not be completed (HTTP ${status}).`;
  }
}

export async function apiFetchJson(
  path,
  { token = null, method = 'GET', body = undefined, headers = {}, signal = undefined, ...rest } = {}
) {
  const upperMethod = method.toUpperCase();
  const isFormData = typeof FormData !== 'undefined' && body instanceof FormData;
  const requestHeaders = { ...headers };

  if (body !== undefined && !isFormData && !requestHeaders['Content-Type']) {
    requestHeaders['Content-Type'] = 'application/json';
  }
  if (token) {
    requestHeaders.Authorization = `Bearer ${token}`;
  }
  if (MUTATING_METHODS.has(upperMethod)) {
    const csrf = getCsrfCookie();
    if (csrf && !requestHeaders['X-CSRF-Token']) {
      requestHeaders['X-CSRF-Token'] = csrf;
    }
  }

  let response;
  try {
    response = await fetch(`${API_BASE_URL}${path}`, {
      method: upperMethod,
      credentials: 'include',
      headers: requestHeaders,
      body: body === undefined ? undefined : isFormData ? body : JSON.stringify(body),
      signal,
      ...rest,
    });
  } catch (err) {
    if (isAbortError(err)) {
      throw err;
    }
    const netError = new Error(
      'Unable to reach the UrbaSight service. Check your connection and try again.'
    );
    netError.status = 0;
    netError.isNetworkError = true;
    throw netError;
  }

  let data = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }

  if (!response.ok) {
    if (
      response.status === 401 &&
      typeof window !== 'undefined' &&
      !AUTH_PATHS_WITHOUT_EXPIRY_EVENT.some((prefix) => path.startsWith(prefix))
    ) {
      window.dispatchEvent(
        new CustomEvent(SESSION_EXPIRED_EVENT, {
          detail: { path, status: 401 },
        })
      );
    }

    const message = normalizeServerDetail(response.status, data);
    const error = new Error(message);
    error.status = response.status;
    error.data = data;
    error.stepUpRequired = response.headers.get('X-Step-Up-Required') === 'true';
    throw error;
  }

  return data;
}
