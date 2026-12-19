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
 * Backend endpoints still enforce authoritative JWT + RBAC checks independently.
 */
export function RequireAuth({ children }) {
  const { isAuthenticated, isChecking } = useAuth();
  const location = useLocation();

  if (isChecking) {
    return <AuthLoadingShell />;
  }

  if (!isAuthenticated) {
    return (
      <Navigate
        to="/login"
        replace
        state={{
          from: location,
          notice: 'Please sign in to access your workspace.',
        }}
      />
    );
  }

  return children;
}

/**
 * UI Navigation Guard requiring one of the specified server-verified roles.
 */
export function RequireRole({ allowedRoles = [], children }) {
  const { isAuthenticated, isChecking, user } = useAuth();
  const location = useLocation();

  if (isChecking) {
    return <AuthLoadingShell />;
  }

  if (!isAuthenticated) {
    return (
      <Navigate
        to="/login"
        replace
        state={{
          from: location,
          notice: 'Sign in with an authorized account to access this section.',
        }}
      />
    );
  }

  if (allowedRoles.length > 0 && !allowedRoles.includes(user?.role)) {
    const fallback =
      user?.role === 'admin'
        ? '/admin'
        : user?.role === 'official'
          ? '/gov/dashboard'
          : '/citizen';
    return <Navigate to={fallback} replace />;
  }

  return children;
}
