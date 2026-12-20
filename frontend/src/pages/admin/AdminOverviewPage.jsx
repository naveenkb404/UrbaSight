import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Activity,
  ArrowRight,
  FileCheck,
  Plus,
  Radio,
  ShieldAlert,
  UserCheck,
  Users,
} from '../../components/Icons';
import {
  Badge,
  Button,
  Card,
  CardBody,
  CardHeader,
  CardTitle,
  EmptyState,
  ErrorState,
  SkeletonCard,
  StatusIndicator,
} from '../../components/ui';
import { fetchAdminOverview } from '../../api/adminClient';
import {
  formatDateTimeReadable,
  formatEnumLabel,
  getStatusTone,
} from '../../utils/formatters';

export function AdminOverviewPage() {
  const navigate = useNavigate();
  const [overview, setOverview] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let cancelled = false;
    fetchAdminOverview()
      .then((res) => {
        if (cancelled) return;
        setOverview(res);
        setError('');
      })
      .catch((err) => {
        if (cancelled) return;
        setError(err.message || 'Unable to load administrator overview metrics.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [reloadKey]);

  if (loading) {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
        <SkeletonCard lines={3} />
        <SkeletonCard lines={5} />
      </div>
    );
  }

  if (error || !overview) {
    return (
      <ErrorState
        title="Unable to load Administrator Overview"
        description={error || 'Could not retrieve live metrics from PostgreSQL.'}
        onRetry={() => {
          setLoading(true);
          setError('');
          setReloadKey((k) => k + 1);
        }}
      />
    );
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '28px' }}>
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'flex-start',
          gap: '16px',
          flexWrap: 'wrap',
        }}
      >
        <div style={{ minWidth: 0, maxWidth: '100%' }}>
          <div className="us-section__eyebrow">Administrator Workspace</div>
          <h1 className="us-section__title" style={{ fontSize: 'clamp(1.3rem, 4.5vw, 1.8rem)' }}>
            Governance & Security Overview
          </h1>
          <p className="us-section__subtitle" style={{ marginTop: '6px' }}>
            Live metrics queried directly from PostgreSQL across officer verification, user
            accounts, administrator invitations, sessions, and security audit logs.
          </p>
        </div>

        <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap' }}>
          <Button
            variant="secondary"
            size="sm"
            leftIcon={<FileCheck size={15} />}
            onClick={() => navigate('/admin/applications')}
          >
            Review Applications
          </Button>
          <Button
            variant="primary"
            size="sm"
            leftIcon={<Plus size={15} />}
            onClick={() => navigate('/admin/invitations/create')}
          >
            Invite Administrator
          </Button>
        </div>
      </div>

      {/* Primary KPI Grid */}
      <div className="us-stat-grid">
        <Card>
          <CardBody style={{ padding: '18px' }}>
            <div className="us-metric-label">Pending Applications</div>
            <div style={{ fontSize: '1.7rem', fontWeight: 800, marginTop: '4px' }}>
              {overview.pending_applications}
            </div>
            <div style={{ fontSize: '0.78rem', color: 'var(--us-text-secondary)' }}>
              {overview.under_review_applications} under review · {overview.additional_info_applications} awaiting info
            </div>
          </CardBody>
        </Card>

        <Card>
          <CardBody style={{ padding: '18px' }}>
            <div className="us-metric-label">Verified Officers</div>
            <div style={{ fontSize: '1.7rem', fontWeight: 800, marginTop: '4px' }}>
              {overview.approved_officers}
            </div>
            <div style={{ fontSize: '0.78rem', color: 'var(--us-text-secondary)' }}>
              {overview.suspended_officers} suspended · {overview.rejected_applications} rejected
            </div>
          </CardBody>
        </Card>

        <Card>
          <CardBody style={{ padding: '18px' }}>
            <div className="us-metric-label">Active Admin Invitations</div>
            <div style={{ fontSize: '1.7rem', fontWeight: 800, marginTop: '4px' }}>
              {overview.active_admin_invitations}
            </div>
            <Link
              to="/admin/invitations"
              style={{ fontSize: '0.78rem', color: 'var(--us-color-deep-teal)', fontWeight: 600 }}
            >
              Manage invitations →
            </Link>
          </CardBody>
        </Card>

        <Card>
          <CardBody style={{ padding: '18px' }}>
            <div className="us-metric-label">Active Sessions / Users</div>
            <div style={{ fontSize: '1.7rem', fontWeight: 800, marginTop: '4px' }}>
              {overview.active_sessions} / {overview.total_users}
            </div>
            <Link
              to="/admin/sessions"
              style={{ fontSize: '0.78rem', color: 'var(--us-color-deep-teal)', fontWeight: 600 }}
            >
              Inspect sessions →
            </Link>
          </CardBody>
        </Card>
      </div>

      {/* 24-Hour Security Telemetry */}
      <div className="us-grid-3">
        <Card>
          <CardBody style={{ padding: '18px', display: 'flex', alignItems: 'center', gap: '14px' }}>
            <span className="us-feature-icon" style={{ marginBottom: 0 }}>
              <ShieldAlert size={18} />
            </span>
            <div>
              <div className="us-metric-label">Auth Failures / Denials (24h)</div>
              <div style={{ fontSize: '1.35rem', fontWeight: 800 }}>{overview.auth_failures_24h}</div>
            </div>
          </CardBody>
        </Card>

        <Card>
          <CardBody style={{ padding: '18px', display: 'flex', alignItems: 'center', gap: '14px' }}>
            <span className="us-feature-icon" style={{ marginBottom: 0 }}>
              <UserCheck size={18} />
            </span>
            <div>
              <div className="us-metric-label">MFA Security Events (24h)</div>
              <div style={{ fontSize: '1.35rem', fontWeight: 800 }}>{overview.mfa_events_24h}</div>
            </div>
          </CardBody>
        </Card>

        <Card>
          <CardBody style={{ padding: '18px', display: 'flex', alignItems: 'center', gap: '14px' }}>
            <span className="us-feature-icon" style={{ marginBottom: 0 }}>
              <Radio size={18} />
            </span>
            <div>
              <div className="us-metric-label">Session Revocations (24h)</div>
              <div style={{ fontSize: '1.35rem', fontWeight: 800 }}>{overview.session_revocations_24h}</div>
            </div>
          </CardBody>
        </Card>
      </div>

      {/* Quick Actions */}
      <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap' }}>
        <Button variant="secondary" size="sm" leftIcon={<FileCheck size={14} />} onClick={() => navigate('/admin/applications')}>
          Officer Review Queue
        </Button>
        <Button variant="secondary" size="sm" leftIcon={<Users size={14} />} onClick={() => navigate('/admin/users')}>
          Manage Users
        </Button>
        <Button variant="secondary" size="sm" leftIcon={<UserCheck size={14} />} onClick={() => navigate('/admin/invitations/create')}>
          Create Admin Invitation
        </Button>
        <Button variant="secondary" size="sm" leftIcon={<Activity size={14} />} onClick={() => navigate('/admin/audit-logs')}>
          Security Audit Logs
        </Button>
      </div>

      {/* Recent Officer Applications & Recent Security Events */}
      <div className="us-grid-2">
        <Card>
          <CardHeader>
            <div style={{ width: '100%', display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '12px', flexWrap: 'wrap' }}>
              <CardTitle>Recent Officer Applications</CardTitle>
              <Link
                to="/admin/applications"
                style={{ fontSize: '0.82rem', fontWeight: 600, color: 'var(--us-color-deep-teal)' }}
              >
                View queue
              </Link>
            </div>
          </CardHeader>
          <CardBody>
            {overview.recent_applications.length === 0 ? (
              <EmptyState
                icon={<FileCheck size={18} />}
                title="No officer applications submitted yet"
                description="Submitted Government Officer verification applications will appear here for administrator review."
              />
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                {overview.recent_applications.map((app) => (
                  <Link
                    key={app.id}
                    to={`/admin/applications/${app.id}`}
                    style={{
                      padding: '12px 14px',
                      borderRadius: '10px',
                      border: '1px solid var(--us-border)',
                      background: 'var(--us-color-bg)',
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'center',
                      gap: '12px',
                      flexWrap: 'wrap',
                    }}
                  >
                    <div style={{ minWidth: 0, flex: '1 1 180px' }}>
                      <div style={{ fontWeight: 700, fontSize: '0.9rem' }}>
                        {app.full_name}{' '}
                        <span style={{ fontFamily: 'var(--us-font-mono)', fontSize: '0.76rem', color: 'var(--us-text-secondary)' }}>
                          ({app.application_reference})
                        </span>
                      </div>
                      <div style={{ fontSize: '0.78rem', color: 'var(--us-text-secondary)' }}>
                        {app.designation} · {app.department} · {app.district}, {app.state}
                      </div>
                    </div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                      <StatusIndicator
                        label={formatEnumLabel(app.status)}
                        tone={getStatusTone(app.status)}
                      />
                      <ArrowRight size={14} />
                    </div>
                  </Link>
                ))}
              </div>
            )}
          </CardBody>
        </Card>

        <Card>
          <CardHeader>
            <div style={{ width: '100%', display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '12px', flexWrap: 'wrap' }}>
              <CardTitle>Recent Security Audit Activity</CardTitle>
              <Link
                to="/admin/audit-logs"
                style={{ fontSize: '0.82rem', fontWeight: 600, color: 'var(--us-color-deep-teal)' }}
              >
                Full audit log
              </Link>
            </div>
          </CardHeader>
          <CardBody>
            {overview.recent_security_events.length === 0 ? (
              <EmptyState
                icon={<Activity size={18} />}
                title="No recorded security events yet"
                description="Authentication, MFA, invitation, and review events are appended automatically."
              />
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                {overview.recent_security_events.map((evt) => (
                  <div
                    key={evt.id}
                    style={{
                      padding: '10px 12px',
                      borderRadius: '10px',
                      border: '1px solid var(--us-border)',
                      background: '#ffffff',
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'center',
                      gap: '10px',
                      flexWrap: 'wrap',
                      fontSize: '0.82rem',
                    }}
                  >
                    <div style={{ minWidth: 0, flex: '1 1 160px' }}>
                      <div style={{ fontWeight: 700 }}>{formatEnumLabel(evt.event_type)}</div>
                      <div style={{ fontSize: '0.74rem', color: 'var(--us-text-secondary)' }}>
                        {formatDateTimeReadable(evt.created_at)}
                        {evt.actor_user_id ? ` · Actor #${evt.actor_user_id}` : ''}
                      </div>
                    </div>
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
                  </div>
                ))}
              </div>
            )}
          </CardBody>
        </Card>
      </div>
    </div>
  );
}
