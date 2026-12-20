import React, { useState } from 'react';
import { Link, useLocation, useNavigate } from 'react-router-dom';
import { AlertCircle, Lock, ShieldCheck } from '../../components/Icons';
import { Button, Input } from '../../components/ui';
import { useAuth } from '../../context/useAuth';

export function LoginPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const { login } = useAuth();

  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const notice = location.state?.notice || '';
  const returnTarget = location.state?.from?.pathname
    ? `${location.state.from.pathname}${location.state.from.search || ''}`
    : null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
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
      if (returnTarget && returnTarget !== '/login' && returnTarget !== '/register') {
        navigate(returnTarget, { replace: true });
        return;
      }
      if (user.role === 'admin') {
        navigate('/admin', { replace: true });
      } else if (user.role === 'official') {
        navigate('/gov/dashboard', { replace: true });
      } else if (user.officer_status) {
        navigate('/official/status', { replace: true });
      } else {
        navigate('/citizen', { replace: true });
      }
    } catch (err) {
      setError(err.message || 'Sign in failed. Please check your credentials.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="us-auth-page">
      <div className="us-auth-card">
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '20px' }}>
          <span className="us-brand__mark" aria-hidden="true">
            <ShieldCheck size={18} />
          </span>
          <div>
            <div style={{ fontWeight: 800, fontSize: '1.05rem', lineHeight: 1.2 }}>Sign in to UrbaSight</div>
            <div style={{ fontSize: '0.8rem', color: 'var(--us-text-secondary)' }}>
              Citizens, Government Officials, and Administrators
            </div>
          </div>
        </div>

        {notice && (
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
            }}
          >
            {notice}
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
              alignItems: 'flex-start',
              gap: '8px',
            }}
          >
            <AlertCircle size={16} style={{ flexShrink: 0, marginTop: '2px' }} />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
          <Input
            label="Email Address"
            type="email"
            required
            autoComplete="email"
            placeholder="name@example.com"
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
            Sign In
          </Button>
        </form>

        <div
          style={{
            marginTop: '20px',
            paddingTop: '16px',
            borderTop: '1px solid var(--us-border)',
            fontSize: '0.86rem',
            color: 'var(--us-text-secondary)',
            textAlign: 'center',
          }}
        >
          New to UrbaSight?{' '}
          <Link to="/register" style={{ color: 'var(--us-color-deep-teal)', fontWeight: 600 }}>
            Create a free Citizen account
          </Link>
        </div>

        <div
          style={{
            marginTop: '14px',
            fontSize: '0.78rem',
            color: 'var(--us-text-secondary)',
            textAlign: 'center',
            display: 'flex',
            flexDirection: 'column',
            gap: '6px',
          }}
        >
          <div>
            Government Officer?{' '}
            <Link to="/official/login" style={{ color: 'var(--us-color-deep-teal)', fontWeight: 600 }}>
              Officer Sign In
            </Link>{' '}
            ·{' '}
            <Link to="/official/apply" style={{ color: 'var(--us-color-deep-teal)', fontWeight: 600 }}>
              Apply for Verification
            </Link>
          </div>
          <div>
            Browsing public projects does not require an account.{' '}
            <Link to="/projects" style={{ color: 'var(--us-text-primary)', fontWeight: 600 }}>
              Explore publicly
            </Link>
          </div>
        </div>
      </div>
    </div>
  );
}
