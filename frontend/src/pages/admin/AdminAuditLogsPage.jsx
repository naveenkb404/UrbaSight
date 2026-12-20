import React, { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Activity, Lock } from '../../components/Icons';
import {
  Badge,
  Button,
  Card,
  CardBody,
  EmptyState,
  ErrorState,
  Input,
  SearchField,
  Select,
  SkeletonCard,
} from '../../components/ui';
import { fetchAdminAuditLogs } from '../../api/adminClient';
import { formatDateTimeReadable, formatEnumLabel } from '../../utils/formatters';

export function AdminAuditLogsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const searchQuery = searchParams.get('search') || '';
  const eventType = searchParams.get('event_type') || '';
  const outcome = searchParams.get('outcome') || '';
  const actorId = searchParams.get('actor_user_id') || '';
  const page = Math.max(1, Number(searchParams.get('page') || 1) || 1);

  const [searchInput, setSearchInput] = useState(searchQuery);
  const [actorInput, setActorInput] = useState(actorId);
  const [data, setData] = useState({ items: [], total: 0, page: 1, page_size: 25 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let cancelled = false;
    fetchAdminAuditLogs({
      search: searchQuery || undefined,
      event_type: eventType || undefined,
      outcome: outcome || undefined,
      actor_user_id: actorId ? Number(actorId) : undefined,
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
        setError(err.message || 'Unable to load security audit logs.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [searchQuery, eventType, outcome, actorId, page, reloadKey]);

  const updateFilter = (patch, resetPage = true) => {
    const next = new URLSearchParams(searchParams);
    Object.entries(patch).forEach(([k, v]) => {
      if (!v) next.delete(k);
      else next.set(k, String(v));
    });
    if (resetPage) next.delete('page');
    setLoading(true);
    setSearchParams(next);
  };

  useEffect(() => {
    const timer = window.setTimeout(() => {
      if (searchInput !== searchQuery || actorInput !== actorId) {
        const next = new URLSearchParams(searchParams);
        if (searchInput.trim()) next.set('search', searchInput.trim());
        else next.delete('search');
        if (actorInput.trim() && /^\d+$/.test(actorInput.trim())) {
          next.set('actor_user_id', actorInput.trim());
        } else {
          next.delete('actor_user_id');
        }
        next.delete('page');
        setLoading(true);
        setSearchParams(next, { replace: true });
      }
    }, 300);
    return () => window.clearTimeout(timer);
  }, [searchInput, actorInput, searchQuery, actorId, searchParams, setSearchParams]);

  const totalPages = Math.max(1, Math.ceil((data.total || 0) / (data.page_size || 25)));

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '12px' }}>
        <div>
          <div className="us-section__eyebrow">Immutable Security Trail</div>
          <h1 className="us-section__title" style={{ fontSize: '1.75rem' }}>
            Security Audit Logs
          </h1>
          <p className="us-section__subtitle" style={{ marginTop: '6px' }}>
            Read-only, append-only log of authentication, MFA, invitation, review, and session
            events.
          </p>
        </div>
        <Badge variant="mint" style={{ display: 'inline-flex', alignItems: 'center', gap: '6px' }}>
          <Lock size={12} />
          <span>Read-Only · {data.total} Events</span>
        </Badge>
      </div>

      <Card>
        <CardBody
          style={{
            display: 'grid',
            gridTemplateColumns: 'minmax(0, 2fr) minmax(0, 1fr) minmax(0, 1fr) minmax(0, 0.8fr)',
            gap: '12px',
            alignItems: 'end',
          }}
        >
          <div className="us-field">
            <label htmlFor="audit-search" className="us-field__label">
              Search Event / Reason / Request ID
            </label>
            <SearchField
              id="audit-search"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              onClear={() => setSearchInput('')}
              placeholder="Search event type, reason, or correlation ID..."
            />
          </div>

          <Select
            label="Event Category"
            value={eventType}
            onChange={(e) => updateFilter({ event_type: e.target.value })}
            options={[
              { value: '', label: 'All Events' },
              { value: 'LOGIN_SUCCESS', label: 'Login Success' },
              { value: 'LOGIN_FAILURE', label: 'Login Failure' },
              { value: 'MFA_ENROLLMENT_COMPLETED', label: 'MFA Enrolled' },
              { value: 'MFA_VERIFICATION_SUCCESS', label: 'MFA Verified' },
              { value: 'ADMIN_STEP_UP_VERIFIED', label: 'Step-Up Verified' },
              { value: 'ADMIN_INVITATION_CREATED', label: 'Invitation Created' },
              { value: 'ADMIN_INVITATION_ACCEPTED', label: 'Invitation Accepted' },
              { value: 'ADMIN_INVITATION_REVOKED', label: 'Invitation Revoked' },
              { value: 'OFFICER_APPLICATION_APPROVED', label: 'Officer Approved' },
              { value: 'OFFICER_APPLICATION_REJECTED', label: 'Officer Rejected' },
              { value: 'OFFICER_SUSPENDED', label: 'Officer Suspended' },
              { value: 'OFFICER_DOCUMENT_ACCESSED', label: 'Document Accessed' },
              { value: 'UNAUTHORIZED_PRIVILEGED_ACCESS', label: 'Unauthorized Access' },
            ]}
          />

          <Select
            label="Outcome"
            value={outcome}
            onChange={(e) => updateFilter({ outcome: e.target.value })}
            options={[
              { value: '', label: 'All Outcomes' },
              { value: 'SUCCESS', label: 'Success' },
              { value: 'FAILURE', label: 'Failure' },
              { value: 'DENIED', label: 'Denied' },
            ]}
          />

          <Input
            label="Actor User ID"
            placeholder="e.g. 1"
            value={actorInput}
            onChange={(e) => setActorInput(e.target.value.replace(/\D/g, ''))}
          />
        </CardBody>
      </Card>

      {loading ? (
        <SkeletonCard lines={6} />
      ) : error ? (
        <ErrorState
          title="Could not load security audit logs"
          description={error}
          onRetry={() => {
            setLoading(true);
            setError('');
            setReloadKey((k) => k + 1);
          }}
        />
      ) : data.items.length === 0 ? (
        <EmptyState
          icon={<Activity size={22} />}
          title="No security audit events match these filters"
          description="Try widening your filter criteria."
        />
      ) : (
        <Card>
          <CardBody style={{ overflowX: 'auto', padding: 0 }}>
            <table className="us-table">
              <thead>
                <tr>
                  <th>Timestamp</th>
                  <th>Event</th>
                  <th>Outcome</th>
                  <th>Actor / Target</th>
                  <th>Reason & Safe Metadata</th>
                  <th>Request ID</th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((evt) => (
                  <tr key={evt.id}>
                    <td style={{ fontSize: '0.78rem', whiteSpace: 'nowrap', color: 'var(--us-text-secondary)' }}>
                      {formatDateTimeReadable(evt.created_at)}
                    </td>
                    <td>
                      <div style={{ fontWeight: 700, fontSize: '0.84rem' }}>
                        {formatEnumLabel(evt.event_type)}
                      </div>
                      <div style={{ fontFamily: 'var(--us-font-mono)', fontSize: '0.7rem', color: 'var(--us-text-secondary)' }}>
                        {evt.event_type}
                      </div>
                    </td>
                    <td>
                      <Badge
                        variant={
                          evt.outcome === 'SUCCESS'
                            ? 'success'
                            : evt.outcome === 'DENIED'
                              ? 'warning'
                              : 'danger'
                        }
                      >
                        {evt.outcome}
                      </Badge>
                    </td>
                    <td style={{ fontSize: '0.8rem' }}>
                      <div>Actor: {evt.actor_user_id ? `#${evt.actor_user_id}` : 'Anonymous'}</div>
                      {evt.target_user_id && <div>Target User: #{evt.target_user_id}</div>}
                      {evt.target_application_id && <div>App: #{evt.target_application_id}</div>}
                    </td>
                    <td style={{ fontSize: '0.8rem', maxWidth: '320px' }}>
                      {evt.reason && <div style={{ fontWeight: 600 }}>{evt.reason}</div>}
                      {evt.metadata_json && Object.keys(evt.metadata_json).length > 0 && (
                        <div style={{ fontFamily: 'var(--us-font-mono)', fontSize: '0.72rem', color: 'var(--us-text-secondary)', wordBreak: 'break-word' }}>
                          {JSON.stringify(evt.metadata_json)}
                        </div>
                      )}
                    </td>
                    <td style={{ fontFamily: 'var(--us-font-mono)', fontSize: '0.74rem', color: 'var(--us-text-secondary)' }}>
                      {evt.request_id || '—'}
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
            onClick={() => updateFilter({ page: page - 1 }, false)}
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
            onClick={() => updateFilter({ page: page + 1 }, false)}
          >
            Next
          </Button>
        </div>
      )}
    </div>
  );
}
