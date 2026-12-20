import React, { useState } from 'react';
import { Navigate, useNavigate } from 'react-router-dom';
import { AlertCircle, Lock, ShieldCheck } from '../../components/Icons';
import { Button, Input } from '../../components/ui';
import {
  verifyMfaChallengeRequest,
  verifyMfaRecoveryRequest,
} from '../../api/officerClient';
import { useAuth } from '../../context/useAuth';

export function OfficerMfaVerifyPage() {
  const navigate = useNavigate();
  const { isAuthenticated, user, pendingMfa, completeMfaSession, clearPendingMfa } = useAuth();

  const [useRecovery, setUseRecovery] = useState(false);
  const [totpCode, setTotpCode] = useState('');
  const [recoveryCode, setRecoveryCode] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  if (isAuthenticated && user) {
    const dest = user.role === 'admin' ? '/admin/overview' : '/gov/dashboard';
    return <Navigate to={dest} replace />;
  }

  if (!pendingMfa || pendingMfa.status !== 'CHALLENGE_REQUIRED') {
    return (
      <Navigate
        to="/official/login"
        replace
        state={{ notice: 'Please sign in first to complete multi-factor authentication.' }}
      />
    );
  }

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);

    try {
      const res = useRecovery
        ? await verifyMfaRecoveryRequest(pendingMfa.token, recoveryCode.trim())
        : await verifyMfaChallengeRequest(pendingMfa.token, totpCode.trim());

      const user = completeMfaSession(res);
      if (user.role === 'admin') {
        navigate('/admin/overview', { replace: true });
      } else {
        navigate('/gov/dashboard', { replace: true });
      }
    } catch (err) {
      if (err.status === 429) {
        setError(err.message || 'Too many verification attempts. Please wait and try again.');
      } else {
        setError(err.message || 'Verification failed. Please check your code and try again.');
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="us-auth-page">
      <div className="us-auth-card" style={{ maxWidth: '460px' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '18px' }}>
          <span className="us-brand__mark" aria-hidden="true">
            <ShieldCheck size={18} />
          </span>
          <div>
            <div style={{ fontWeight: 800, fontSize: '1.08rem', lineHeight: 1.2 }}>
              Two-Factor Verification
            </div>
            <div style={{ fontSize: '0.8rem', color: 'var(--us-text-secondary)' }}>
              {pendingMfa.user?.email}
            </div>
          </div>
        </div>

        <p style={{ fontSize: '0.88rem', color: 'var(--us-text-secondary)', margin: '0 0 18px' }}>
          {useRecovery
            ? 'Enter one of your single-use backup recovery codes (format XXXXX-XXXXX).'
            : 'Enter the current 6-digit code from your authenticator app to access the Government Workspace.'}
        </p>

        {error && (
          <div
            role="alert"
            style={{
              padding: '10px 12px',
              borderRadius: '10px',
              background: '#fef2f2',
              border: '1px solid #fecaca',
              color: '#b91c1c',
              fontSize: '0.84rem',
              marginBottom: '16px',
              display: 'flex',
              gap: '8px',
            }}
          >
            <AlertCircle size={16} style={{ flexShrink: 0, marginTop: '2px' }} />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
          {useRecovery ? (
            <Input
              label="Single-Use Recovery Code"
              type="text"
              required
              autoComplete="off"
              placeholder="ABCDE-12345"
              value={recoveryCode}
              onChange={(e) => setRecoveryCode(e.target.value.toUpperCase())}
            />
          ) : (
            <Input
              label="6-Digit Authenticator Code"
              type="text"
              inputMode="numeric"
              autoComplete="one-time-code"
              maxLength={6}
              required
              placeholder="123456"
              value={totpCode}
              onChange={(e) => setTotpCode(e.target.value.replace(/\D/g, '').slice(0, 6))}
            />
          )}

          <Button
            type="submit"
            variant="primary"
            size="lg"
            fullWidth
            loading={submitting}
            leftIcon={<Lock size={16} />}
          >
            {useRecovery ? 'Verify Recovery Code' : 'Verify & Enter Workspace'}
          </Button>
        </form>

        <div
          style={{
            marginTop: '18px',
            paddingTop: '14px',
            borderTop: '1px solid var(--us-border)',
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            gap: '10px',
            fontSize: '0.82rem',
          }}
        >
          <button
            type="button"
            onClick={() => {
              setError('');
              setUseRecovery((prev) => !prev);
            }}
            style={{
              background: 'transparent',
              border: 'none',
              color: 'var(--us-color-deep-teal)',
              fontWeight: 600,
              cursor: 'pointer',
              padding: 0,
            }}
          >
            {useRecovery ? 'Use 6-digit authenticator code' : 'Use a recovery code instead'}
          </button>

          <button
            type="button"
            onClick={() => {
              clearPendingMfa();
              navigate('/official/login', { replace: true });
            }}
            style={{
              background: 'transparent',
              border: 'none',
              color: 'var(--us-text-secondary)',
              cursor: 'pointer',
              padding: 0,
            }}
          >
            Cancel
          </button>
        </div>
      </div>
    </div>
  );
}
