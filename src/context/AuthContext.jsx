import React, { useCallback, useEffect, useMemo, useState } from 'react';
import { AuthContext } from './useAuth';
import {
  fetchCurrentUserRequest,
  getStoredToken,
  loginRequest,
  logoutRequest,
  registerCitizenRequest,
  setStoredToken,
} from '../api/authClient';
import {
  fetchCitizenSavedProjects,
  removeCitizenSavedProject,
  saveCitizenProject,
} from '../api/citizenClient';

export function AuthProvider({ children }) {
  const [authState, setAuthState] = useState(() => {
    const initialToken = getStoredToken();
    return {
      token: initialToken,
      user: null,
      isChecking: Boolean(initialToken),
    };
  });
  const [savedProjectIds, setSavedProjectIds] = useState(() => new Set());
  const [authNotice, setAuthNotice] = useState('');

  const syncSavedIds = useCallback(async (token) => {
    if (!token) {
      setSavedProjectIds(new Set());
      return;
    }
    try {
      const res = await fetchCitizenSavedProjects(token);
      setSavedProjectIds(new Set((res.items || []).map((item) => item.project_id)));
    } catch {
      setSavedProjectIds(new Set());
    }
  }, []);

  useEffect(() => {
    const initialToken = getStoredToken();
    if (!initialToken) return;

    let cancelled = false;
    fetchCurrentUserRequest(initialToken)
      .then((user) => {
        if (cancelled) return;
        setAuthState({ token: initialToken, user, isChecking: false });
        syncSavedIds(initialToken);
      })
      .catch(() => {
        if (cancelled) return;
        setStoredToken(null);
        setAuthState({ token: null, user: null, isChecking: false });
        setSavedProjectIds(new Set());
        setAuthNotice('Your previous session expired. Please sign in again.');
      });

    return () => {
      cancelled = true;
    };
  }, [syncSavedIds]);

  const applyTokenResponse = useCallback(
    (tokenResponse) => {
      const { access_token: token, user } = tokenResponse;
      setStoredToken(token);
      setAuthState({ token, user, isChecking: false });
      setAuthNotice('');
      syncSavedIds(token);
      return user;
    },
    [syncSavedIds]
  );

  const login = useCallback(
    async (email, password) => {
      const res = await loginRequest(email, password);
      return applyTokenResponse(res);
    },
    [applyTokenResponse]
  );

  const registerCitizen = useCallback(
    async (fullName, email, password) => {
      await registerCitizenRequest(fullName, email, password);
      const tokenResponse = await loginRequest(email, password);
      return applyTokenResponse(tokenResponse);
    },
    [applyTokenResponse]
  );

  const logout = useCallback(async () => {
    const activeToken = authState.token;
    setStoredToken(null);
    setAuthState({ token: null, user: null, isChecking: false });
    setSavedProjectIds(new Set());
    setAuthNotice('');
    if (activeToken) {
      try {
        await logoutRequest(activeToken);
      } catch {
        // Stateless JWT logout already cleared local session token
      }
    }
  }, [authState.token]);

  const toggleSaveProject = useCallback(
    async (projectId) => {
      if (!authState.token || !authState.user) {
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
      isAuthenticated: Boolean(authState.token && authState.user),
      authNotice,
      clearAuthNotice: () => setAuthNotice(''),
      login,
      registerCitizen,
      logout,
      savedProjectIds,
      toggleSaveProject,
      refreshSavedProjects: () => syncSavedIds(authState.token),
    }),
    [
      authState.token,
      authState.user,
      authState.isChecking,
      authNotice,
      login,
      registerCitizen,
      logout,
      savedProjectIds,
      toggleSaveProject,
      syncSavedIds,
    ]
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
