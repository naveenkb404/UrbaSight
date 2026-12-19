import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Lock, LogOut, Radio, ShieldCheck } from '../../components/Icons';
import {
  Badge,
  Button,
  Card,
  CardBody,
  CardHeader,
  CardTitle,
  EmptyState,
  ErrorState,
  Input,
  SkeletonCard,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableHeaderCell,
  TableRow,
} from '../../components/ui';
import { GovPageHeader } from '../../components/government/GovernmentPrimitives';
import {
  fetchMySessionsRequest,
  logoutAllSessionsRequest,
  revokeSessionRequest,
} from '../../api/authClient';
import { regenerateMfaRecoveryCodesRequest } from '../../api/officerClient';
import { useAuth } from '../../context/useAuth';
import { formatDateTimeReadable } from '../../utils/formatters';

export function GovSecurityPage() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const [sessions, setSessions] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [reloadKey, setReloadKey] = useState(0);
  const [revokingId, setRevokingId] = useState(null);
  const [actionMessage, setActionMessage] = useState('');

  // Recovery code regeneration (requires fresh 6-digit TOTP code)
  const [totpCode, setTotpCode] = useState('');
  const [regenLoading, setRegenLoading] = useState(false);
  const [newRecoveryCodes, setNewRecoveryCodes] = useState([]);
  const [regenError, setRegenError] = useState('');

  useEffect(() => {
    let cancelled = false;
    fetchMySessionsRequest()
      .then((res) => {
        if (!cancelled) {
          setSessions(res.items || []);
          setError('');
        }
      })
      .catch((err) => {
        if (!cancelled) setError(err.message || 'Unable to load active sessions.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [reloadKey]);

  const handleRevokeSession = async (sessionId, isCurrent) => {
    setRevokingId(sessionId);
    setActionMessage('');
    try {
      await revokeSessionRequest(sessionId);
      if (isCurrent) {
        navigate('/', { replace: true });
        void logout();
        return;
      }
      setActionMessage('Session revoked immediately on the server.');
      setReloadKey((k) => k + 1);
    } catch (err) {
      setActionMessage(err.message || 'Unable to revoke session.');
    } finally {
      setRevokingId(null);
    }
  };

  const handleLogoutAll = async () => {
    try {
      await logoutAllSessionsRequest();
      navigate('/', { replace: true });
      void logout();
    } catch (err) {
      setActionMessage(err.message || 'Unable to sign out all devices.');
    }
  };

  const handleRegenerateCodes = async (e) => {
    e.preventDefault();
    if (!totpCode.trim()) return;
    setRegenLoading(true);
    setRegenError('');
    setNewRecoveryCodes([]);
    try {
      const res = await regenerateMfaRecoveryCodesRequest(totpCode.trim());
      setNewRecoveryCodes(res.recovery_codes || []);
      setTotpCode('');
    } catch (err) {
      setRegenError(err.message || 'Unable to regenerate recovery codes.');
    } finally {
      setRegenLoading(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
      <GovPageHeader
        eyebrow="Account Security & Session Control"
        title="Security & Active Sessions"
        subtitle="Manage TOTP multi-factor authentication recovery codes and revoke server-side authentication sessions."
        actions={
          <Button
            variant="danger"
            size="sm"
            leftIcon={<LogOut size={14} />}
            onClick={handleLogoutAll}
          >
            Sign Out All Devices
          </Button>
        }
      />

      <div className="us-grid-2">
        <Card>
          <CardHeader>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <ShieldCheck size={16} />
              <CardTitle>Multi-Factor Authentication (TOTP)</CardTitle>
            </div>
          </CardHeader>
          <CardBody style={{ display: 'flex', flexDirection: 'column', gap: '10px', fontSize: '0.86rem' }}>
            <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
              <Badge variant={user?.mfa_enabled ? 'success' : 'warning'}>
                {user?.mfa_enabled ? 'TOTP MFA Active' : 'MFA Not Enrolled'}
              </Badge>
              {user?.mfa_required && <Badge variant="teal">Mandatory for Role</Badge>}
            </div>
            <p style={{ margin: 0, color: 'var(--us-text-secondary)' }}>
              Your authenticator secret is encrypted at rest and recovery codes are stored only as
              Argon2id hashes. Neither secrets nor hashes are ever displayed here.
            </p>
            <p style={{ margin: 0, fontSize: '0.8rem', color: 'var(--us-text-secondary)' }}>
              Session authentication uses server-managed HttpOnly cookies with double-submit CSRF
              validation — no tokens are stored in browser localStorage or sessionStorage.
            </p>
          </CardBody>
        </Card>

        <Card>
          <CardHeader>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <Lock size={16} />
              <CardTitle>Regenerate Single-Use Recovery Codes</CardTitle>
            </div>
          </CardHeader>
          <CardBody>
            <form onSubmit={handleRegenerateCodes} style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
              <Input
                id="sec-totp-code"
                label="Enter current 6-digit TOTP authenticator code"
                placeholder="123456"
                inputMode="numeric"
                maxLength={6}
                value={totpCode}
                onChange={(e) => setTotpCode(e.target.value.replace(/\D/g, '').slice(0, 6))}
              />
              {regenError && (
                <div style={{ fontSize: '0.78rem', color: 'var(--us-status-danger-text)' }}>
                  {regenError}
                </div>
              )}
              <Button
                type="submit"
                variant="secondary"
                size="sm"
                disabled={regenLoading || totpCode.length !== 6 || !user?.mfa_enabled}
              >
                {regenLoading ? 'Generating…' : 'Generate Fresh Recovery Codes'}
              </Button>
            </form>

            {newRecoveryCodes.length > 0 && (
              <div
                style={{
                  marginTop: '12px',
                  padding: '12px',
                  borderRadius: '10px',
                  background: 'var(--us-color-soft-mint)',
                  border: '1px solid var(--us-color-mint-accent)',
                }}
              >
                <div style={{ fontWeight: 700, fontSize: '0.8rem', color: 'var(--us-color-deep-teal)' }}>
                  Save these one-time recovery codes now (shown once):
                </div>
                <div
                  style={{
                    display: 'grid',
                    gridTemplateColumns: 'repeat(2, minmax(0, 1fr))',
                    gap: '6px',
                    marginTop: '8px',
                    fontFamily: 'var(--us-font-mono)',
                    fontSize: '0.8rem',
                  }}
                >
                  {newRecoveryCodes.map((code) => (
                    <span key={code}>{code}</span>
                  ))}
                </div>
              </div>
            )}
          </CardBody>
        </Card>
      </div>

      <Card>
        <CardHeader>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <Radio size={16} />
            <CardTitle>Your Authentication Sessions</CardTitle>
          </div>
        </CardHeader>
        <CardBody style={{ padding: 0 }}>
          {actionMessage && (
            <div style={{ padding: '10px 16px', fontSize: '0.82rem', color: 'var(--us-color-deep-teal)' }}>
              {actionMessage}
            </div>
          )}
          {loading ? (
            <div style={{ padding: '16px' }}>
              <SkeletonCard lines={4} />
            </div>
          ) : error ? (
            <div style={{ padding: '16px' }}>
              <ErrorState title="Sessions Unavailable" description={error} />
            </div>
          ) : sessions.length === 0 ? (
            <div style={{ padding: '16px' }}>
              <EmptyState
                icon={<Radio size={18} />}
                title="No recorded sessions"
                description="Active browser sessions will appear here."
              />
            </div>
          ) : (
            <TableContainer>
              <Table>
                <TableHead>
                  <TableRow>
                    <TableHeaderCell>Session Prefix</TableHeaderCell>
                    <TableHeaderCell>MFA & Status</TableHeaderCell>
                    <TableHeaderCell>IP & Client</TableHeaderCell>
                    <TableHeaderCell>Last Activity</TableHeaderCell>
                    <TableHeaderCell>Action</TableHeaderCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {sessions.map((s) => (
                    <TableRow key={s.id}>
                      <TableCell style={{ fontFamily: 'var(--us-font-mono)', fontSize: '0.78rem' }}>
                        {s.jti_prefix}… {s.is_current && <Badge variant="teal">Current</Badge>}
                      </TableCell>
                      <TableCell>
                        <Badge variant={s.is_active ? 'success' : 'neutral'}>
                          {s.is_active ? 'Active' : 'Revoked / Expired'}
                        </Badge>{' '}
                        {s.mfa_verified && <Badge variant="mint">MFA</Badge>}
                      </TableCell>
                      <TableCell style={{ fontSize: '0.78rem', maxWidth: '240px', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                        <div>{s.ip_address || 'Local'}</div>
                        <div style={{ color: 'var(--us-text-secondary)', fontSize: '0.72rem' }}>
                          {s.user_agent || 'Browser session'}
                        </div>
                      </TableCell>
                      <TableCell style={{ fontSize: '0.78rem' }}>
                        {formatDateTimeReadable(s.last_activity_at)}
                      </TableCell>
                      <TableCell>
                        {s.is_active ? (
                          <Button
                            variant="secondary"
                            size="sm"
                            disabled={revokingId === s.id}
                            onClick={() => handleRevokeSession(s.id, s.is_current)}
                          >
                            {revokingId === s.id ? 'Revoking…' : 'Revoke'}
                          </Button>
                        ) : (
                          <span style={{ fontSize: '0.76rem', color: 'var(--us-text-muted)' }}>
                            Ended
                          </span>
                        )}
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </TableContainer>
          )}
        </CardBody>
      </Card>
    </div>
  );
}
