import React, { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { AlertCircle, Info, Lock, ShieldCheck } from '../../components/Icons';
import { Button, Input } from '../../components/ui';
import { useAuth } from '../../context/useAuth';
import { formatEnumLabel } from '../../utils/formatters';

export function OfficerLoginPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const { login } = useAuth();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [statusNotice, setStatusNotice] = useState(location.state?.notice || '');

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setStatusNotice('');
    setSubmitting(true);

    try {
      const { mfaStatus, user } = await login(email.trim(), password);

      if (mfaStatus === 'ENROLLMENT_REQUIRED') {
        navigate('/official/mfa/setup', { replace: true });
        return;
      }
      if (mfaStatus === 'CHALLENGE_REQUIRED') {
        navigate('/official/mfa/verify', { replace: true });
        return;
      }

      if (user.role === 'admin') {
        navigate('/admin', { replace: true });
        return;
      }

      if (user.role === 'official') {
        if (user.officer_status && user.officer_status !== 'APPROVED') {
          setStatusNotice(
            `Your officer account status is currently "${formatEnumLabel(user.officer_status)}". Government workspace access is not yet enabled.`
          );
          navigate('/official/status', { replace: true });
          return;
        }
        navigate('/gov/dashboard', { replace: true });
        return;
      }

      // Applicant still in pending / under_review / rejected / info-required state
      if (user.officer_status) {
        navigate('/official/status', { replace: true });
        return;
      }

      setStatusNotice(
        'This account is registered as a Public Citizen without an officer verification application.'
      );
    } catch (err) {
      if (err.status === 429) {
        setError('Too many authentication attempts. Please wait a minute and try again.');
      } else {
        setError(err.message || 'Sign in failed. Please check your credentials.');
      }
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="us-auth-page">
      <div className="us-auth-card" style={{ maxWidth: '460px' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '20px' }}>
          <span className="us-brand__mark" aria-hidden="true">
            <ShieldCheck size={18} />
          </span>
          <div>
            <div style={{ fontWeight: 800, fontSize: '1.08rem', lineHeight: 1.2 }}>
              Government Officer Sign In
            </div>
            <div style={{ fontSize: '0.8rem', color: 'var(--us-text-secondary)' }}>
              Verified Officials & Applicants · Mandatory TOTP MFA
            </div>
          </div>
        </div>

        {statusNotice && (
          <div
            role="status"
            style={{
              padding: '10px 12px',
              borderRadius: '10px',
              background: 'var(--us-color-soft-mint)',
              border: '1px solid var(--us-color-mint-accent)',
              color: 'var(--us-color-deep-teal)',
              fontSize: '0.84rem',
              marginBottom: '16px',
              display: 'flex',
              gap: '8px',
            }}
          >
            <Info size={16} style={{ flexShrink: 0, marginTop: '2px' }} />
            <span>{statusNotice}</span>
          </div>
        )}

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
          <Input
            label="Official Email Address"
            type="email"
            required
            autoComplete="email"
            placeholder="officer.name@gov.in"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
          />

          <Input
            label="Password"
            type="password"
            required
            autoComplete="current-password"
            placeholder="Enter your password"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />

          <Button
            type="submit"
            variant="primary"
            size="lg"
            fullWidth
            loading={submitting}
            leftIcon={<Lock size={16} />}
          >
            Continue to Verification
          </Button>
        </form>

        <div
          style={{
            marginTop: '20px',
            paddingTop: '16px',
            borderTop: '1px solid var(--us-border)',
            fontSize: '0.85rem',
            color: 'var(--us-text-secondary)',
            display: 'flex',
            flexDirection: 'column',
            gap: '8px',
            textAlign: 'center',
          }}
        >
          <div>
            Need to apply for Government Officer access?{' '}
            <Link to="/official/apply" style={{ color: 'var(--us-color-deep-teal)', fontWeight: 600 }}>
              Submit Verification Application
            </Link>
          </div>
          <div>
            Citizen member?{' '}
            <Link to="/login" style={{ color: 'var(--us-text-primary)', fontWeight: 600 }}>
              Use Citizen Sign In
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
