import React, { useEffect, useState } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { CheckCircle2, Plus, UserCheck } from '../../components/Icons';
import {
  Badge,
  Button,
  Card,
  CardBody,
  EmptyState,
  ErrorState,
  Select,
  SkeletonCard,
  StatusIndicator,
} from '../../components/ui';
import { ConfirmActionDialog } from '../../components/admin/ConfirmActionDialog';
import { StepUpModal } from '../../components/admin/StepUpModal';
import {
  fetchAdminInvitations,
  revokeAdminInvitation,
} from '../../api/adminClient';
import {
  formatDateTimeReadable,
  formatEnumLabel,
  getStatusTone,
} from '../../utils/formatters';

export function AdminInvitationsPage() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const statusFilter = searchParams.get('status') || '';
  const page = Math.max(1, Number(searchParams.get('page') || 1) || 1);

  const [data, setData] = useState({ items: [], total: 0, page: 1, page_size: 20 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [banner, setBanner] = useState('');
  const [reloadKey, setReloadKey] = useState(0);

  const [revokeTarget, setRevokeTarget] = useState(null);
  const [stepUpOpen, setStepUpOpen] = useState(false);

  useEffect(() => {
    let cancelled = false;
    fetchAdminInvitations({
      status: statusFilter || undefined,
      page,
      page_size: 20,
    })
      .then((res) => {
        if (cancelled) return;
        setData(res);
        setError('');
      })
      .catch((err) => {
        if (cancelled) return;
        setError(err.message || 'Unable to load administrator invitations.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [statusFilter, page, reloadKey]);

  const handleRevoke = async ({ reason }) => {
    if (!revokeTarget) return;
    try {
      await revokeAdminInvitation(revokeTarget.id, reason);
      setBanner(`Invitation for ${revokeTarget.recipient_email} has been revoked.`);
      setReloadKey((k) => k + 1);
    } catch (err) {
      if (err.status === 403 && String(err.message || '').toLowerCase().includes('step-up')) {
        setRevokeTarget(null);
        setStepUpOpen(true);
        return;
      }
      throw err;
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '12px' }}>
        <div>
          <div className="us-section__eyebrow">Secure Provisioning</div>
          <h1 className="us-section__title" style={{ fontSize: '1.75rem' }}>
            Administrator Invitations
          </h1>
          <p className="us-section__subtitle" style={{ marginTop: '6px' }}>
            Manage single-use, SHA-256-hashed invitations. Token hashes and raw tokens are never
            displayed here.
          </p>
        </div>

        <Button
          variant="primary"
          leftIcon={<Plus size={15} />}
          onClick={() => navigate('/admin/invitations/create')}
        >
          Create Invitation
        </Button>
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

      <div style={{ maxWidth: '280px' }}>
        <Select
          label="Filter by Status"
          value={statusFilter}
          onChange={(e) => {
            const next = new URLSearchParams(searchParams);
            if (!e.target.value) next.delete('status');
            else next.set('status', e.target.value);
            next.delete('page');
            setLoading(true);
            setSearchParams(next);
          }}
          options={[
            { value: '', label: 'All Statuses' },
            { value: 'PENDING', label: 'Pending' },
            { value: 'ACCEPTED', label: 'Accepted' },
            { value: 'REVOKED', label: 'Revoked' },
            { value: 'EXPIRED', label: 'Expired' },
          ]}
        />
      </div>

      {loading ? (
        <SkeletonCard lines={5} />
      ) : error ? (
        <ErrorState
          title="Could not load administrator invitations"
          description={error}
          onRetry={() => {
            setLoading(true);
            setError('');
            setReloadKey((k) => k + 1);
          }}
        />
      ) : data.items.length === 0 ? (
        <EmptyState
          icon={<UserCheck size={22} />}
          title="No administrator invitations recorded"
          description="Create an invitation to onboard an authorized administrator with mandatory TOTP MFA."
          action={
            <Button variant="primary" onClick={() => navigate('/admin/invitations/create')}>
              Create Invitation
            </Button>
          }
        />
      ) : (
        <Card>
          <CardBody style={{ overflowX: 'auto', padding: 0 }}>
            <table className="us-table">
              <thead>
                <tr>
                  <th>Recipient</th>
                  <th>Role</th>
                  <th>Issued By</th>
                  <th>Delivery</th>
                  <th>Expires</th>
                  <th>Status</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((inv) => (
                  <tr key={inv.id}>
                    <td>
                      <div style={{ fontWeight: 700 }}>{inv.recipient_full_name}</div>
                      <div style={{ fontSize: '0.78rem', color: 'var(--us-text-secondary)' }}>
                        {inv.recipient_email}
                      </div>
                    </td>
                    <td>
                      <Badge variant="teal">{inv.intended_role}</Badge>
                    </td>
                    <td style={{ fontSize: '0.82rem' }}>{inv.issuing_admin_email || `Admin #${inv.issuing_admin_id || '—'}`}</td>
                    <td>
                      <Badge variant="neutral">{formatEnumLabel(inv.delivery_status)}</Badge>
                    </td>
                    <td style={{ fontSize: '0.8rem', color: 'var(--us-text-secondary)' }}>
                      {formatDateTimeReadable(inv.expires_at)}
                    </td>
                    <td>
                      <StatusIndicator
                        label={formatEnumLabel(inv.status)}
                        tone={
                          inv.status === 'ACCEPTED'
                            ? 'success'
                            : inv.status === 'PENDING'
                              ? 'warning'
                              : getStatusTone(inv.status)
                        }
                      />
                    </td>
                    <td>
                      {inv.status === 'PENDING' ? (
                        <Button
                          variant="danger"
                          size="sm"
                          onClick={() => setRevokeTarget(inv)}
                        >
                          Revoke
                        </Button>
                      ) : (
                        <span style={{ fontSize: '0.78rem', color: 'var(--us-text-secondary)' }}>
                          {inv.used_at
                            ? `Used ${formatDateTimeReadable(inv.used_at)}`
                            : inv.revoked_at
                              ? `Revoked ${formatDateTimeReadable(inv.revoked_at)}`
                              : 'Closed'}
                        </span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardBody>
        </Card>
      )}

      <ConfirmActionDialog
        isOpen={Boolean(revokeTarget)}
        onClose={() => setRevokeTarget(null)}
        title="Revoke Administrator Invitation"
        description={
          revokeTarget
            ? `Permanently revoke the pending invitation for ${revokeTarget.recipient_email}.`
            : ''
        }
        consequenceNote="Revoking invalidates the token hash immediately so it can never be accepted. Requires recent MFA step-up."
        confirmLabel="Revoke Invitation"
        confirmVariant="danger"
        onConfirm={handleRevoke}
      />

      <StepUpModal
        isOpen={stepUpOpen}
        onClose={() => setStepUpOpen(false)}
        actionDescription="Enter a fresh 6-digit authenticator code to authorize invitation revocation."
        onVerified={() => setBanner('Step-up verified for 10 minutes. You may now revoke the invitation.')}
      />
    </div>
  );
}
