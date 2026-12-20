import React, { useEffect, useState } from 'react';
import { CheckCircle2, Radio } from '../../components/Icons';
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
  fetchAdminSessions,
  revokeAdminSession,
} from '../../api/adminClient';
import { formatDateTimeReadable } from '../../utils/formatters';

export function AdminSessionsPage() {
  const [activeOnly, setActiveOnly] = useState('true');
  const [page, setPage] = useState(1);
  const [data, setData] = useState({ items: [], total: 0, page: 1, page_size: 25 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [banner, setBanner] = useState('');
  const [reloadKey, setReloadKey] = useState(0);

  const [revokeTarget, setRevokeTarget] = useState(null);
  const [stepUpOpen, setStepUpOpen] = useState(false);

  useEffect(() => {
    let cancelled = false;
    fetchAdminSessions({
      active_only: activeOnly === 'true',
      page,
      page_size: 25,
    })
      .then((res) => {
        if (cancelled) return;
        setData(res);
        setError('');
      })
      .catch((err) => {
        if (cancelled) return;
        setError(err.message || 'Unable to load platform sessions.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [activeOnly, page, reloadKey]);

  const handleRevoke = async ({ reason }) => {
    if (!revokeTarget) return;
    try {
      const res = await revokeAdminSession(revokeTarget.id, reason);
      setBanner(res.message);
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

  const totalPages = Math.max(1, Math.ceil((data.total || 0) / (data.page_size || 25)));

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '12px' }}>
        <div>
          <div className="us-section__eyebrow">Session Control</div>
          <h1 className="us-section__title" style={{ fontSize: '1.75rem' }}>
            Platform Session Management
          </h1>
          <p className="us-section__subtitle" style={{ marginTop: '6px' }}>
            Inspect and revoke active server-tracked authentication sessions. Raw tokens and full
            JTIs are never exposed.
          </p>
        </div>
        <Badge variant="mint">{data.total} Sessions</Badge>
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

      <div style={{ maxWidth: '260px' }}>
        <Select
          label="Session Filter"
          value={activeOnly}
          onChange={(e) => {
            setActiveOnly(e.target.value);
            setPage(1);
            setLoading(true);
          }}
          options={[
            { value: 'true', label: 'Active Sessions Only' },
            { value: 'false', label: 'All Recent Sessions' },
          ]}
        />
      </div>

      {loading ? (
        <SkeletonCard lines={6} />
      ) : error ? (
        <ErrorState
          title="Unable to load sessions"
          description={error}
          onRetry={() => {
            setLoading(true);
            setError('');
            setReloadKey((k) => k + 1);
          }}
        />
      ) : data.items.length === 0 ? (
        <EmptyState
          icon={<Radio size={22} />}
          title="No sessions match this filter"
          description="Active authentication sessions will appear here."
        />
      ) : (
        <Card>
          <CardBody style={{ overflowX: 'auto', padding: 0 }}>
            <table className="us-table">
              <thead>
                <tr>
                  <th>Session</th>
                  <th>User</th>
                  <th>MFA</th>
                  <th>Last Activity</th>
                  <th>Expires</th>
                  <th>Status</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((sess) => (
                  <tr key={sess.id}>
                    <td style={{ fontFamily: 'var(--us-font-mono)', fontSize: '0.8rem' }}>
                      #{sess.id}{' '}
                      {sess.is_current && <Badge variant="teal">Current</Badge>}
                    </td>
                    <td>
                      <div style={{ fontWeight: 700 }}>{sess.user_full_name}</div>
                      <div style={{ fontSize: '0.76rem', color: 'var(--us-text-secondary)' }}>
                        {sess.user_email} · {sess.user_role}
                      </div>
                    </td>
                    <td>
                      <Badge variant={sess.mfa_verified ? 'success' : 'neutral'}>
                        {sess.mfa_verified ? 'Verified' : 'Standard'}
                      </Badge>
                    </td>
                    <td style={{ fontSize: '0.78rem', color: 'var(--us-text-secondary)' }}>
                      <div>{formatDateTimeReadable(sess.last_activity_at)}</div>
                      {sess.ip_address && <div>IP: {sess.ip_address}</div>}
                    </td>
                    <td style={{ fontSize: '0.78rem', color: 'var(--us-text-secondary)' }}>
                      {formatDateTimeReadable(sess.expires_at)}
                    </td>
                    <td>
                      <StatusIndicator
                        label={sess.is_active ? 'Active' : sess.revoked_at ? 'Revoked' : 'Expired'}
                        tone={sess.is_active ? 'success' : 'neutral'}
                      />
                    </td>
                    <td>
                      {sess.is_active ? (
                        <Button
                          variant="danger"
                          size="sm"
                          onClick={() => setRevokeTarget(sess)}
                        >
                          Revoke
                        </Button>
                      ) : (
                        <span style={{ fontSize: '0.76rem', color: 'var(--us-text-secondary)' }}>
                          {sess.revocation_reason || 'Closed'}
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

      {totalPages > 1 && (
        <div style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', gap: '12px' }}>
          <Button
            variant="secondary"
            size="sm"
            disabled={page <= 1}
            onClick={() => {
              setLoading(true);
              setPage((p) => p - 1);
            }}
          >
            Previous
          </Button>
          <span style={{ fontSize: '0.86rem', color: 'var(--us-text-secondary)' }}>
            Page {page} of {totalPages}
          </span>
          <Button
            variant="secondary"
            size="sm"
            disabled={page >= totalPages}
            onClick={() => {
              setLoading(true);
              setPage((p) => p + 1);
            }}
          >
            Next
          </Button>
        </div>
      )}

      <ConfirmActionDialog
        isOpen={Boolean(revokeTarget)}
        onClose={() => setRevokeTarget(null)}
        title="Revoke Active Session"
        description={
          revokeTarget
            ? `Immediately terminate Session #${revokeTarget.id} belonging to ${revokeTarget.user_email}.`
            : ''
        }
        consequenceNote="The session token will immediately fail verification on the next request. Requires recent MFA step-up."
        confirmLabel="Revoke Session"
        confirmVariant="danger"
        onConfirm={handleRevoke}
      />

      <StepUpModal
        isOpen={stepUpOpen}
        onClose={() => setStepUpOpen(false)}
        actionDescription="Enter a fresh 6-digit authenticator code to authorize platform session revocation."
        onVerified={() => setBanner('Step-up verified for 10 minutes. You may now revoke the session.')}
      />
    </div>
  );
}
