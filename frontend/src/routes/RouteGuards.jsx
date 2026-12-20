import React from 'react';
import { Navigate, useLocation } from 'react-router-dom';
import { PageContainer, SkeletonCard } from '../components/ui';
import { useAuth } from '../context/useAuth';

function AuthLoadingShell() {
  return (
    <div className="us-theme-light" style={{ padding: '48px 0' }}>
      <PageContainer style={{ maxWidth: '680px' }}>
        <SkeletonCard lines={4} />
      </PageContainer>
    </div>
  );
}

/**
 * UI Navigation Guard requiring an authenticated session.
 * Backend endpoints still enforce authoritative session + RBAC + MFA checks independently.
 */
export function RequireAuth({ children, loginPath = '/login' }) {
  const { isAuthenticated, isChecking, justLoggedOut } = useAuth();
  const location = useLocation();

  if (isChecking) {
    return <AuthLoadingShell />;
  }

  if (!isAuthenticated) {
    if (justLoggedOut) {
      return <Navigate to="/" replace />;
    }
    return (
      <Navigate
        to={loginPath}
        replace
        state={{
          from: location,
          notice: 'Please sign in to access this page.',
        }}
      />
    );
  }

  return children;
}

/**
 * UI Navigation Guard requiring one of the specified server-verified roles
 * and approved + MFA-completed status for verified government officers.
 */
export function RequireRole({ allowedRoles = [], children }) {
  const { isAuthenticated, isChecking, justLoggedOut, user, pendingMfa } = useAuth();
  const location = useLocation();

  if (isChecking) {
    return <AuthLoadingShell />;
  }

  if (pendingMfa?.status === 'ENROLLMENT_REQUIRED') {
    return <Navigate to="/official/mfa/setup" replace />;
  }
  if (pendingMfa?.status === 'CHALLENGE_REQUIRED') {
    return <Navigate to="/official/mfa/verify" replace />;
  }

  if (!isAuthenticated) {
    if (justLoggedOut) {
      return <Navigate to="/" replace />;
    }
    const isGovRoute = location.pathname.startsWith('/gov');
    return (
      <Navigate
        to={isGovRoute ? '/official/login' : '/login'}
        replace
        state={{
          from: location,
          notice: 'Sign in with an authorized account to access this section.',
        }}
      />
    );
  }

  if (allowedRoles.length > 0 && !allowedRoles.includes(user?.role)) {
    if (user?.officer_status) {
      return <Navigate to="/official/status" replace />;
    }
    const fallback =
      user?.role === 'admin'
        ? '/admin'
        : user?.role === 'official'
          ? '/gov/dashboard'
          : '/citizen';
    return <Navigate to={fallback} replace />;
  }

  if (user?.role === 'official') {
    if (user.officer_status && user.officer_status !== 'APPROVED') {
      return <Navigate to="/official/status" replace />;
    }
    if (user.mfa_required && !user.mfa_enabled) {
      return <Navigate to="/official/login" replace />;
    }
  }

  if (user?.role === 'admin' && user.mfa_required && !user.mfa_enabled) {
    return <Navigate to="/login" replace />;
  }

  return children;
}
