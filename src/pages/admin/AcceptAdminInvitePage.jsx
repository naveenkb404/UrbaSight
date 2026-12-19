import React, { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { AlertCircle, Lock, ShieldCheck } from '../../components/Icons';
import {
  Badge,
  Button,
  Card,
  CardBody,
  ErrorState,
  Input,
  PageContainer,
  SkeletonCard,
} from '../../components/ui';
import {
  acceptAdminInvitation,
  verifyAdminInvitationToken,
} from '../../api/adminClient';
import { useAuth } from '../../context/useAuth';
import { formatDateTimeReadable } from '../../utils/formatters';

export function AcceptAdminInvitePage() {
  const { token } = useParams();
  const navigate = useNavigate();
  const { beginPendingMfa } = useAuth();

  const [inviteInfo, setInviteInfo] = useState(null);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');

  const [fullName, setFullName] = useState('');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!token) return;
    let cancelled = false;
    verifyAdminInvitationToken(token)
      .then((res) => {
        if (cancelled) return;
        setInviteInfo(res);
        setFullName(res.recipient_full_name || '');
        setLoadError('');
      })
      .catch((err) => {
        if (cancelled) return;
        setLoadError(err.message || 'This administrator invitation link is invalid or expired.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [token]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    if (!inviteInfo) return;
    if (password.length < 8) {
      setError('Password must be at least 8 characters with uppercase, lowercase, and a digit.');
      return;
    }
    if (password !== confirmPassword) {
      setError('Passwords do not match.');
      return;
    }

    setSubmitting(true);
    try {
      const res = await acceptAdminInvitation({
        token,
        recipient_email: inviteInfo.recipient_email,
        full_name: fullName.trim(),
        password,
      });
      beginPendingMfa({
        status: res.mfa_status,
        token: res.mfa_token,
        user: res.user,
      });
      navigate('/official/mfa/setup', { replace: true });
    } catch (err) {
      setError(err.message || 'Unable to accept administrator invitation.');
    } finally {
      setSubmitting(false);
    }
  };

  if (loading) {
    return (
      <PageContainer style={{ paddingTop: '48px', maxWidth: '520px' }}>
        <SkeletonCard lines={5} />
      </PageContainer>
    );
  }

  if (loadError || !inviteInfo) {
    return (
      <PageContainer style={{ paddingTop: '56px', maxWidth: '560px' }}>
        <ErrorState
          title="Invitation Unavailable"
          description={loadError || 'This invitation link is invalid, expired, revoked, or already used.'}
        />
        <div style={{ textAlign: 'center', marginTop: '20px' }}>
          <Button variant="secondary" onClick={() => navigate('/')}>
            Return to Public Portal
          </Button>
        </div>
      </PageContainer>
    );
  }

  return (
    <div className="us-auth-page">
      <div className="us-auth-card" style={{ maxWidth: '480px' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '18px' }}>
          <span className="us-brand__mark" aria-hidden="true">
            <ShieldCheck size={18} />
          </span>
          <div>
            <Badge variant="teal">Administrator Onboarding</Badge>
            <div style={{ fontWeight: 800, fontSize: '1.1rem', marginTop: '4px' }}>
              Accept Administrator Invitation
            </div>
          </div>
        </div>

        <Card style={{ marginBottom: '18px', background: 'var(--us-color-bg)' }}>
          <CardBody style={{ padding: '12px 14px', fontSize: '0.84rem' }}>
            <div>
              <strong>Invited Email:</strong> {inviteInfo.recipient_email}
            </div>
            <div>
              <strong>Assigned Role:</strong> Administrator ({inviteInfo.intended_role})
            </div>
            <div style={{ color: 'var(--us-text-secondary)', fontSize: '0.78rem', marginTop: '4px' }}>
              Expires: {formatDateTimeReadable(inviteInfo.expires_at)}
            </div>
          </CardBody>
        </Card>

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

        <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
          <Input
            label="Bound Recipient Email"
            value={inviteInfo.recipient_email}
            disabled
          />
          <Input
            label="Full Name"
            required
            value={fullName}
            onChange={(e) => setFullName(e.target.value)}
          />
          <Input
            label="Set Strong Password"
            type="password"
            required
            autoComplete="new-password"
            placeholder="Minimum 8 chars (upper, lower, digit)"
            value={password}
            onChange={(e) => setPassword(e.target.value)}
          />
          <Input
            label="Confirm Password"
            type="password"
            required
            autoComplete="new-password"
            placeholder="Re-enter password"
            value={confirmPassword}
            onChange={(e) => setConfirmPassword(e.target.value)}
          />

          <Button
            type="submit"
            variant="primary"
            size="lg"
            fullWidth
            loading={submitting}
            leftIcon={<Lock size={16} />}
          >
            Activate Account & Set Up MFA
          </Button>
        </form>
      </div>
    </div>
  );
}
