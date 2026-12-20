import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { AlertCircle, ShieldCheck, UserCheck } from '../../components/Icons';
import { Button, Input } from '../../components/ui';
import { useAuth } from '../../context/useAuth';

export function RegisterPage() {
  const navigate = useNavigate();
  const { registerCitizen } = useAuth();

  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');

    if (password.length < 8) {
      setError('Password must be at least 8 characters long.');
      return;
    }
    if (password !== confirmPassword) {
      setError('Passwords do not match.');
      return;
    }

    setSubmitting(true);
    try {
      await registerCitizen(fullName.trim(), email.trim(), password);
      navigate('/citizen', { replace: true });
    } catch (err) {
      setError(err.message || 'Registration failed. Please verify your details.');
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
            <div style={{ fontWeight: 800, fontSize: '1.05rem', lineHeight: 1.2 }}>
              Create Citizen Account
            </div>
            <div style={{ fontSize: '0.8rem', color: 'var(--us-text-secondary)' }}>
              Save public projects & track locality updates
            </div>
          </div>
        </div>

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

        <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
          <Input
            label="Full Name"
            type="text"
            required
            autoComplete="name"
            placeholder="e.g. Ananya Deshmukh"
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
          />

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
            autoComplete="new-password"
            placeholder="Minimum 8 characters with letters and digits"
            hint="Use at least 8 characters including uppercase, lowercase, and a number."
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />

          <Input
            label="Confirm Password"
            type="password"
            required
            autoComplete="new-password"
            placeholder="Re-enter your password"
            value={confirmPassword}
            onChange={(e) => setConfirmPassword(e.target.value)}
          />

          <Button
            type="submit"
            variant="primary"
            size="lg"
            fullWidth
            loading={submitting}
            leftIcon={<UserCheck size={16} />}
          >
            Create Citizen Account
          </Button>
        </form>

        <div
          style={{
            marginTop: '18px',
            padding: '12px',
            borderRadius: '10px',
            background: 'var(--us-color-bg)',
            border: '1px solid var(--us-border)',
            fontSize: '0.78rem',
            color: 'var(--us-text-secondary)',
          }}
        >
          Self-registration creates a <strong>Public Citizen</strong> account only. Government
          Official and Administrator accounts are provisioned separately through authorized
          channels.
        </div>

        <div
          style={{
            marginTop: '16px',
            fontSize: '0.86rem',
            color: 'var(--us-text-secondary)',
            textAlign: 'center',
          }}
        >
          Already have an account?{' '}
          <Link to="/login" style={{ color: 'var(--us-color-deep-teal)', fontWeight: 600 }}>
            Sign in
          </Link>
        </div>
      </div>
    </div>
  );
}
