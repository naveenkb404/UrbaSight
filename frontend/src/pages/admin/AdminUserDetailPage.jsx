import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { CheckCircle2, Lock, Radio, ShieldAlert } from '../../components/Icons';
import {
  Badge,
  Breadcrumbs,
  Button,
  Card,
  CardBody,
  CardHeader,
  CardTitle,
  ErrorState,
  SkeletonCard,
  StatusIndicator,
} from '../../components/ui';
import { ConfirmActionDialog } from '../../components/admin/ConfirmActionDialog';
import { StepUpModal } from '../../components/admin/StepUpModal';
import {
  adminResetUserMfa,
  fetchAdminUserDetail,
  revokeAdminUserSessions,
  updateAdminUserStatus,
} from '../../api/adminClient';
import { formatDateTimeReadable, formatEnumLabel } from '../../utils/formatters';

export function AdminUserDetailPage() {
  const { userId } = useParams();
  const navigate = useNavigate();

  const [detail, setDetail] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [banner, setBanner] = useState('');
  const [reloadKey, setReloadKey] = useState(0);

  const [actionType, setActionType] = useState(null);
  const [stepUpOpen, setStepUpOpen] = useState(false);

  useEffect(() => {
    let cancelled = false;
    fetchAdminUserDetail(userId)
      .then((res) => {
        if (cancelled) return;
        setDetail(res);
        setError('');
      })
      .catch((err) => {
        if (cancelled) return;
        setError(err.message || 'Unable to load user account details.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [userId, reloadKey]);

  const handleConfirmAction = async ({ reason }) => {
    if (!detail || !actionType) return;
    try {
      if (actionType === 'deactivate' || actionType === 'activate') {
        await updateAdminUserStatus(detail.id, {
          is_active: actionType === 'activate',
          reason,
        });
        setBanner(
          actionType === 'activate'
            ? 'User account activated.'
            : 'User account deactivated and active sessions revoked.'
        );
      } else if (actionType === 'revoke_sessions') {
        const res = await revokeAdminUserSessions(detail.id, reason);
        setBanner(res.message);
      } else if (actionType === 'reset_mfa') {
        const res = await adminResetUserMfa(detail.id, reason);
        setBanner(res.message);
      }
      setReloadKey((k) => k + 1);
    } catch (err) {
      if (err.status === 403 && String(err.message || '').toLowerCase().includes('step-up')) {
        setActionType(null);
        setStepUpOpen(true);
        return;
      }
      throw err;
    }
  };

  if (loading) return <SkeletonCard lines={6} />;
  if (error || !detail) {
    return (
      <ErrorState
        title="Unable to load user account"
        description={error || 'Account not found.'}
        onRetry={() => {
          setLoading(true);
          setError('');
          setReloadKey((k) => k + 1);
        }}
      />
    );
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
      <Breadcrumbs
        items={[
          { id: 'overview', label: 'Admin Overview', onClick: () => navigate('/admin/overview') },
          { id: 'users', label: 'Users', onClick: () => navigate('/admin/users') },
          { id: 'current', label: `User #${detail.id}` },
        ]}
      />

      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '16px' }}>
        <div>
          <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap', marginBottom: '6px' }}>
            <Badge variant={detail.role === 'admin' ? 'teal' : 'mint'}>{detail.role}</Badge>
            <StatusIndicator
              label={detail.is_active ? 'Active' : 'Deactivated'}
              tone={detail.is_active ? 'success' : 'danger'}
            />
            {detail.is_permanent_admin && <Badge variant="warning">Permanent Admin</Badge>}
          </div>
          <h1 className="us-section__title" style={{ fontSize: '1.75rem' }}>
            {detail.full_name}
          </h1>
          <p className="us-section__subtitle" style={{ marginTop: '4px' }}>
            {detail.email}
          </p>
        </div>

        <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
          <Button
            variant="secondary"
            size="sm"
            leftIcon={<Radio size={14} />}
            onClick={() => setActionType('revoke_sessions')}
          >
            Revoke Sessions
          </Button>
          <Button
            variant="secondary"
            size="sm"
            leftIcon={<Lock size={14} />}
            onClick={() => setActionType('reset_mfa')}
          >
            Reset MFA
          </Button>
          {!detail.is_permanent_admin && (
            <Button
              variant={detail.is_active ? 'danger' : 'primary'}
              size="sm"
              leftIcon={<ShieldAlert size={14} />}
              onClick={() => setActionType(detail.is_active ? 'deactivate' : 'activate')}
            >
              {detail.is_active ? 'Deactivate Account' : 'Activate Account'}
            </Button>
          )}
        </div>
      </div>

      {banner && (
        <div
          role="status"
          style={{
            padding: '12px 16px',
            borderRadius: '10px',
            background: 'var(--us-color-soft-mint)',
            border: '1px solid var(--us-color-mint-accent)',
            color: 'var(--us-color-deep-teal)',
            fontSize: '0.88rem',
            display: 'flex',
            alignItems: 'center',
            gap: '8px',
          }}
        >
          <CheckCircle2 size={16} />
          <span>{banner}</span>
        </div>
      )}

      <div className="us-grid-2">
        <Card>
          <CardHeader>
            <CardTitle>Account & Security State</CardTitle>
          </CardHeader>
          <CardBody>
            <dl style={{ display: 'grid', gridTemplateColumns: 'repeat(2, minmax(0, 1fr))', gap: '14px', margin: 0, fontSize: '0.86rem' }}>
              <div>
                <dt className="us-metric-label">MFA Status</dt>
                <dd style={{ margin: '2px 0 0', fontWeight: 600 }}>
                  {detail.mfa_enabled ? 'Enrolled (Active)' : detail.mfa_required ? 'Required (Not Enrolled)' : 'Not Required'}
                </dd>
              </div>
              <div>
                <dt className="us-metric-label">Active Sessions</dt>
                <dd style={{ margin: '2px 0 0', fontWeight: 600 }}>{detail.active_sessions_count}</dd>
              </div>
              <div>
                <dt className="us-metric-label">Officer Status</dt>
                <dd style={{ margin: '2px 0 0', fontWeight: 600 }}>
                  {detail.officer_status ? formatEnumLabel(detail.officer_status) : 'N/A'}
                </dd>
              </div>
              <div>
                <dt className="us-metric-label">Jurisdiction</dt>
                <dd style={{ margin: '2px 0 0', fontWeight: 600 }}>
                  {[detail.jurisdiction_district, detail.jurisdiction_state].filter(Boolean).join(', ') || 'None assigned'}
                </dd>
              </div>
              <div>
                <dt className="us-metric-label">Created</dt>
                <dd style={{ margin: '2px 0 0', fontWeight: 600 }}>{formatDateTimeReadable(detail.created_at)}</dd>
              </div>
              <div>
                <dt className="us-metric-label">Last Login</dt>
                <dd style={{ margin: '2px 0 0', fontWeight: 600 }}>{formatDateTimeReadable(detail.last_login)}</dd>
              </div>
            </dl>

            {detail.latest_officer_application && (
              <div style={{ marginTop: '16px', paddingTop: '14px', borderTop: '1px solid var(--us-border)' }}>
                <Link
                  to={`/admin/applications/${detail.latest_officer_application.id}`}
                  className="us-btn us-btn--secondary us-btn--sm"
                >
                  Inspect Officer Application ({detail.latest_officer_application.application_reference})
                </Link>
              </div>
            )}
          </CardBody>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Recent Account Audit Events</CardTitle>
          </CardHeader>
          <CardBody>
            {detail.recent_audit_events.length === 0 ? (
              <p style={{ margin: 0, fontSize: '0.86rem', color: 'var(--us-text-secondary)' }}>
                No recorded audit events for this user yet.
              </p>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                {detail.recent_audit_events.map((evt) => (
                  <div
                    key={evt.id}
                    style={{
                      padding: '10px 12px',
                      borderRadius: '8px',
                      border: '1px solid var(--us-border)',
                      background: 'var(--us-color-bg)',
                      fontSize: '0.82rem',
                      display: 'flex',
                      justifyContent: 'space-between',
                      gap: '10px',
                    }}
                  >
                    <div>
                      <div style={{ fontWeight: 700 }}>{formatEnumLabel(evt.event_type)}</div>
                      <div style={{ fontSize: '0.74rem', color: 'var(--us-text-secondary)' }}>
                        {formatDateTimeReadable(evt.created_at)}
                      </div>
                    </div>
                    <Badge variant={evt.outcome === 'SUCCESS' ? 'success' : 'warning'}>{evt.outcome}</Badge>
                  </div>
                ))}
              </div>
            )}
          </CardBody>
        </Card>
      </div>

      <ConfirmActionDialog
        isOpen={Boolean(actionType)}
        onClose={() => setActionType(null)}
        title={
          actionType === 'deactivate'
            ? 'Deactivate User Account'
            : actionType === 'activate'
              ? 'Activate User Account'
              : actionType === 'reset_mfa'
                ? 'Reset User MFA Configuration'
                : 'Revoke All Active Sessions'
        }
        description={`Target account: ${detail.full_name} (${detail.email})`}
        consequenceNote={
          actionType === 'reset_mfa'
            ? 'Clears stored TOTP secret & recovery codes and revokes all active sessions. Requires recent MFA step-up.'
            : 'High-impact administrative action. Requires recent MFA step-up verification and is permanently audited.'
        }
        confirmLabel="Confirm Action"
        confirmVariant={actionType === 'activate' ? 'primary' : 'danger'}
        onConfirm={handleConfirmAction}
      />

      <StepUpModal
        isOpen={stepUpOpen}
        onClose={() => setStepUpOpen(false)}
        actionDescription="Enter a fresh 6-digit TOTP code to unlock sensitive user administration actions for 10 minutes."
        onVerified={() => setBanner('Step-up MFA verified for 10 minutes. You may now retry your administrative action.')}
      />
    </div>
  );
}
