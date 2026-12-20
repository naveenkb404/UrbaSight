import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { AuthContext } from './useAuth';
import { getCsrfCookie, SESSION_EXPIRED_EVENT } from '../api/httpClient';
import {
  fetchCurrentUserRequest,
  loginRequest,
  logoutRequest,
  registerCitizenRequest,
} from '../api/authClient';
import {
  fetchCitizenSavedProjects,
  removeCitizenSavedProject,
  saveCitizenProject,
} from '../api/citizenClient';

/**
 * AuthProvider backed by server-managed HttpOnly cookie sessions + double-submit CSRF.
 * Never persists JWT bearer tokens or MFA tokens in localStorage or sessionStorage.
 */
export function AuthProvider({ children }) {
  const [authState, setAuthState] = useState(() => ({
    token: null, // In-memory only (optional fallback for legacy views; cookies are primary)
    user: null,
    isChecking: Boolean(getCsrfCookie()),
  }));
  const [pendingMfa, setPendingMfa] = useState(null); // { status, token, user } in memory only
  const [savedProjectIds, setSavedProjectIds] = useState(() => new Set());
  const [authNotice, setAuthNotice] = useState('');
  const [justLoggedOut, setJustLoggedOut] = useState(false);

  const syncSavedIds = useCallback(async () => {
    try {
      const res = await fetchCitizenSavedProjects(null);
      setSavedProjectIds(new Set((res.items || []).map((item) => item.project_id)));
    } catch {
      setSavedProjectIds(new Set());
    }
  }, []);

  // Hydrate authenticated session via HttpOnly cookie on initial load / refresh
  // Skip probe when no CSRF session companion cookie exists to avoid 401 console noise for anonymous visitors
  useEffect(() => {
    if (!getCsrfCookie()) return;
    let cancelled = false;
    fetchCurrentUserRequest(null)
      .then((user) => {
        if (cancelled) return;
        setAuthState({ token: null, user, isChecking: false });
        syncSavedIds();
      })
      .catch(() => {
        if (cancelled) return;
        setAuthState({ token: null, user: null, isChecking: false });
        setSavedProjectIds(new Set());
      });

    return () => {
      cancelled = true;
    };
  }, [syncSavedIds]);

  // Gracefully handle mid-session 401 expiry without redirect loops
  useEffect(() => {
    const handleSessionExpired = () => {
      setAuthState((prev) => {
        if (!prev.user) return prev;
        setAuthNotice('Your session expired or was revoked. Please sign in again.');
        setPendingMfa(null);
        setSavedProjectIds(new Set());
        return { token: null, user: null, isChecking: false };
      });
    };
    window.addEventListener(SESSION_EXPIRED_EVENT, handleSessionExpired);
    return () => {
      window.removeEventListener(SESSION_EXPIRED_EVENT, handleSessionExpired);
    };
  }, []);

  const establishAuthenticatedSession = useCallback(
    (user, inMemoryToken = null) => {
      setJustLoggedOut(false);
      setPendingMfa(null);
      setAuthState({ token: inMemoryToken, user, isChecking: false });
      setAuthNotice('');
      syncSavedIds();
      return user;
    },
    [syncSavedIds]
  );

  const login = useCallback(
    async (email, password) => {
      const res = await loginRequest(email, password);
      if (res.mfa_status === 'ENROLLMENT_REQUIRED' || res.mfa_status === 'CHALLENGE_REQUIRED') {
        setAuthState({ token: null, user: null, isChecking: false });
        setPendingMfa({
          status: res.mfa_status,
          token: res.mfa_token,
          user: res.user,
        });
        return { mfaStatus: res.mfa_status, user: res.user };
      }
      establishAuthenticatedSession(res.user, res.access_token || null);
      return { mfaStatus: 'NONE', user: res.user };
    },
    [establishAuthenticatedSession]
  );

  const beginPendingMfa = useCallback((mfaPayload) => {
    setJustLoggedOut(false);
    setAuthState({ token: null, user: null, isChecking: false });
    setPendingMfa(mfaPayload);
  }, []);

  const completeMfaSession = useCallback(
    (mfaResponse) => {
      return establishAuthenticatedSession(mfaResponse.user, mfaResponse.access_token || null);
    },
    [establishAuthenticatedSession]
  );

  const registerCitizen = useCallback(
    async (fullName, email, password) => {
      await registerCitizenRequest(fullName, email, password);
      const tokenResponse = await loginRequest(email, password);
      establishAuthenticatedSession(tokenResponse.user, tokenResponse.access_token || null);
      return tokenResponse.user;
    },
    [establishAuthenticatedSession]
  );

  const logout = useCallback(async () => {
    setJustLoggedOut(true);
    try {
      await logoutRequest(authState.token);
    } catch {
      // Clear client state even if session already expired
    }
    setPendingMfa(null);
    setAuthState({ token: null, user: null, isChecking: false });
    setSavedProjectIds(new Set());
    setAuthNotice('');
  }, [authState.token]);

  const toggleSaveProject = useCallback(
    async (projectId) => {
      if (!authState.user) {
        const err = new Error('Sign in to save projects to your watchlist.');
        err.code = 'AUTH_REQUIRED';
        throw err;
      }
      const isCurrentlySaved = savedProjectIds.has(projectId);
      if (isCurrentlySaved) {
        await removeCitizenSavedProject(authState.token, projectId);
        setSavedProjectIds((prev) => {
          const next = new Set(prev);
          next.delete(projectId);
          return next;
        });
        return false;
      }
      await saveCitizenProject(authState.token, projectId);
      setSavedProjectIds((prev) => {
        const next = new Set(prev);
        next.add(projectId);
        return next;
      });
      return true;
    },
    [authState.token, authState.user, savedProjectIds]
  );

  const value = useMemo(
    () => ({
      token: authState.token,
      user: authState.user,
      isChecking: authState.isChecking,
      isAuthenticated: Boolean(authState.user),
      justLoggedOut,
      pendingMfa,
      beginPendingMfa,
      clearPendingMfa: () => setPendingMfa(null),
      authNotice,
      clearAuthNotice: () => setAuthNotice(''),
      login,
      completeMfaSession,
      registerCitizen,
      logout,
      savedProjectIds,
      toggleSaveProject,
      refreshSavedProjects: syncSavedIds,
    }),
    [
      authState.token,
      authState.user,
      authState.isChecking,
      justLoggedOut,
      pendingMfa,
      beginPendingMfa,
      authNotice,
      login,
      completeMfaSession,
      registerCitizen,
      logout,
      savedProjectIds,
      toggleSaveProject,
      syncSavedIds,
    ]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
