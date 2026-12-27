import React, { useEffect, useState } from 'react';
import { Navigate, useNavigate } from 'react-router-dom';
import {
  AlertCircle,
  AlertTriangle,
  Check,
  Eye,
  Lock,
  ShieldCheck,
} from '../../components/Icons';
import {
  Badge,
  Button,
  Card,
  CardBody,
  Input,
  PageContainer,
  SkeletonCard,
} from '../../components/ui';
import {
  confirmMfaEnrollmentRequest,
  startMfaEnrollmentRequest,
} from '../../api/officerClient';
import { useAuth } from '../../context/useAuth';

export function OfficerMfaSetupPage() {
  const navigate = useNavigate();
  const { user, pendingMfa, completeMfaSession } = useAuth();

  const [enrollData, setEnrollData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [showManualKey, setShowManualKey] = useState(false);

  const [code, setCode] = useState('');
  const [confirming, setConfirming] = useState(false);
  const [recoveryCodes, setRecoveryCodes] = useState(null);
  const [copied, setCopied] = useState(false);

  const mfaToken = pendingMfa?.token || null;
  const mfaStatus = pendingMfa?.status || null;

  useEffect(() => {
    if (!mfaToken || mfaStatus !== 'ENROLLMENT_REQUIRED') return;
    let cancelled = false;
    startMfaEnrollmentRequest(mfaToken)
      .then((res) => {
        if (cancelled) return;
        setEnrollData(res);
        setError('');
      })
      .catch((err) => {
        if (cancelled) return;
        setError(err.message || 'Unable to initialize MFA enrollment.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [mfaToken, mfaStatus]);

  if (!recoveryCodes && (!pendingMfa || pendingMfa.status !== 'ENROLLMENT_REQUIRED')) {
    return (
      <Navigate
        to="/official/login"
        replace
        state={{ notice: 'Sign in with your approved officer account to enroll in TOTP MFA.' }}
      />
    );
  }

  const handleConfirm = async (e) => {
    e.preventDefault();
    setError('');
    const cleaned = code.replace(/\s+/g, '');
    if (!/^\d{6}$/.test(cleaned)) {
      setError('Enter the 6-digit numeric verification code from your authenticator app.');
      return;
    }

    setConfirming(true);
    try {
      const res = await confirmMfaEnrollmentRequest(mfaToken, cleaned);
      setRecoveryCodes(res.recovery_codes || []);
      completeMfaSession(res);
    } catch (err) {
      setError(err.message || 'Verification failed. Please enter a valid 6-digit code.');
    } finally {
      setConfirming(false);
    }
  };

  const handleCopyRecoveryCodes = async () => {
    if (!recoveryCodes) return;
    try {
      await navigator.clipboard.writeText(recoveryCodes.join('\n'));
      setCopied(true);
    } catch {
      setCopied(false);
    }
  };

  // One-time Recovery Codes Screen
  if (recoveryCodes) {
    return (
      <PageContainer style={{ paddingTop: '48px', paddingBottom: '64px', maxWidth: '640px' }}>
        <Card elevated>
          <CardBody style={{ padding: '32px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '12px', marginBottom: '16px' }}>
              <span className="us-brand__mark" aria-hidden="true">
                <ShieldCheck size={18} />
              </span>
              <div>
                <Badge variant="success">MFA Active</Badge>
                <h1 style={{ margin: '4px 0 0', fontSize: '1.45rem', fontWeight: 800 }}>
                  Save Your One-Time Recovery Codes
                </h1>
              </div>
            </div>

            <div
              role="alert"
              style={{
                padding: '12px 14px',
                borderRadius: '10px',
                background: '#fffbeb',
                border: '1px solid #fde68a',
                color: '#92400e',
                fontSize: '0.86rem',
                marginBottom: '20px',
                display: 'flex',
                gap: '10px',
                alignItems: 'flex-start',
              }}
            >
              <AlertTriangle size={18} style={{ flexShrink: 0, marginTop: '2px' }} />
              <span>
                <strong>Shown only once:</strong> Store these 8 single-use recovery codes in a
                secure offline location. Only salted hashes are stored on the server; they cannot
                be retrieved again.
              </span>
            </div>

            <div
              style={{
                display: 'grid',
                gridTemplateColumns: 'repeat(2, minmax(0, 1fr))',
                gap: '10px',
                padding: '16px',
                borderRadius: '12px',
                background: 'var(--us-color-bg)',
                border: '1px solid var(--us-border)',
                fontFamily: 'var(--us-font-mono)',
                fontSize: '0.95rem',
                fontWeight: 700,
                textAlign: 'center',
                marginBottom: '20px',
              }}
            >
              {recoveryCodes.map((rc) => (
                <div
                  key={rc}
                  style={{
                    padding: '8px',
                    background: '#ffffff',
                    borderRadius: '8px',
                    border: '1px solid var(--us-border)',
                  }}
                >
                  {rc}
                </div>
              ))}
            </div>

            <div style={{ display: 'flex', gap: '12px', flexWrap: 'wrap', justifyContent: 'space-between' }}>
              <Button variant="secondary" onClick={handleCopyRecoveryCodes} leftIcon={<Check size={15} />}>
                {copied ? 'Copied to Clipboard' : 'Copy Recovery Codes'}
              </Button>
              <Button
                variant="primary"
                onClick={() =>
                  navigate(user?.role === 'admin' ? '/admin/overview' : '/gov/dashboard', {
                    replace: true,
                  })
                }
              >
                I Saved My Codes — Enter Workspace
              </Button>
            </div>
          </CardBody>
        </Card>
      </PageContainer>
    );
  }

  return (
    <PageContainer style={{ paddingTop: '44px', paddingBottom: '64px', maxWidth: '620px' }}>
      <Card elevated style={{ borderTop: '4px solid #7fd5ca' }}>
        <CardBody style={{ padding: '32px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '16px' }}>
            <span className="us-brand__mark" aria-hidden="true">
              <ShieldCheck size={18} />
            </span>
            <div>
              <Badge variant="mint">Mandatory Officer Security</Badge>
              <h1 style={{ margin: '4px 0 0', fontSize: '1.45rem', fontWeight: 800 }}>
                Set Up Authenticator App (TOTP MFA)
              </h1>
            </div>
          </div>

          <p style={{ color: 'var(--us-text-secondary)', fontSize: '0.9rem', marginBottom: '20px' }}>
            Scan this locally generated QR code using Google Authenticator, Microsoft Authenticator,
            or any RFC 6238 TOTP app, then enter the 6-digit verification code to activate MFA.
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

          {loading ? (
            <SkeletonCard lines={5} />
          ) : enrollData ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
              <div
                style={{
                  display: 'flex',
                  flexDirection: 'column',
                  alignItems: 'center',
                  padding: '20px',
                  borderRadius: '14px',
                  background: 'var(--us-color-bg)',
                  border: '1px solid var(--us-border)',
                  gap: '12px',
                }}
              >
                <img
                  src={enrollData.qr_code_data_uri}
                  alt="TOTP Authenticator Enrollment QR Code"
                  style={{
                    width: '200px',
                    height: '200px',
                    background: '#ffffff',
                    padding: '10px',
                    borderRadius: '10px',
                    border: '1px solid var(--us-border)',
                  }}
                />
                <Button
                  type="button"
                  variant="ghost"
                  size="sm"
                  leftIcon={<Eye size={14} />}
                  onClick={() => setShowManualKey((prev) => !prev)}
                >
                  {showManualKey ? 'Hide Manual Setup Key' : 'Reveal Manual Setup Key'}
                </Button>
                {showManualKey && (
                  <div
                    style={{
                      fontFamily: 'var(--us-font-mono)',
                      fontSize: '0.88rem',
                      fontWeight: 700,
                      background: '#ffffff',
                      padding: '8px 14px',
                      borderRadius: '8px',
                      border: '1px solid var(--us-border)',
                      letterSpacing: '0.08em',
                      wordBreak: 'break-all',
                    }}
                  >
                    {enrollData.manual_setup_key}
                  </div>
                )}
              </div>

              <form onSubmit={handleConfirm} style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
                <Input
                  label="6-Digit Verification Code"
                  type="text"
                  inputMode="numeric"
                  autoComplete="one-time-code"
                  maxLength={6}
                  required
                  placeholder="123456"
                  value={code}
                  onChange={(e) => setCode(e.target.value.replace(/\D/g, '').slice(0, 6))}
                />
                <Button
                  type="submit"
                  variant="primary"
                  size="lg"
                  fullWidth
                  loading={confirming}
                  leftIcon={<Lock size={16} />}
                >
                  Verify & Complete MFA Enrollment
                </Button>
              </form>
            </div>
          ) : null}
        </CardBody>
      </Card>
    </PageContainer>
  );
}
