import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Lock, ShieldCheck, User } from '../../components/Icons';
import {
  Badge,
  Button,
  Card,
  CardBody,
  CardHeader,
  CardTitle,
  SkeletonCard,
  StatusIndicator,
} from '../../components/ui';
import { GovPageHeader } from '../../components/government/GovernmentPrimitives';
import { fetchMyOfficerApplicationRequest } from '../../api/officerClient';
import { useAuth } from '../../context/useAuth';
import { formatDateTimeReadable, formatEnumLabel, getStatusTone } from '../../utils/formatters';

export function GovProfilePage() {
  const { user } = useAuth();
  const [application, setApplication] = useState(null);
  const [loading, setLoading] = useState(() => user?.role === 'official');

  useEffect(() => {
    if (user?.role !== 'official') return;
    let cancelled = false;
    fetchMyOfficerApplicationRequest()
      .then((res) => {
        if (!cancelled) setApplication(res);
      })
      .catch(() => {
        if (!cancelled) setApplication(null);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [user?.role]);

  if (loading) return <SkeletonCard lines={5} />;

  const jurisdiction =
    [user?.jurisdiction_district, user?.jurisdiction_state].filter(Boolean).join(', ') ||
    (user?.role === 'admin' ? 'All Jurisdictions (Administrator)' : 'Not restricted');

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
      <GovPageHeader
        eyebrow="Verified Official Identity"
        title="Official Profile & Jurisdiction"
        subtitle="Government role, approval status, and authorized jurisdiction are enforced by backend security records and cannot be self-modified."
        actions={
          <Link to="/gov/security">
            <Button variant="secondary" size="sm" leftIcon={<Lock size={14} />}>
              Security & Sessions
            </Button>
          </Link>
        }
      />

      <div className="us-grid-2">
        <Card>
          <CardHeader>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <User size={16} />
              <CardTitle>Account Identity</CardTitle>
            </div>
          </CardHeader>
          <CardBody style={{ display: 'flex', flexDirection: 'column', gap: '12px', fontSize: '0.88rem' }}>
            <div>
              <div className="us-metric-label">Full Name</div>
              <div style={{ fontWeight: 700, marginTop: '2px' }}>{user?.full_name}</div>
            </div>
            <div>
              <div className="us-metric-label">Official Email</div>
              <div style={{ fontWeight: 600, marginTop: '2px' }}>{user?.email}</div>
            </div>
            <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap', alignItems: 'center' }}>
              <Badge variant="teal">Role: {formatEnumLabel(user?.role)}</Badge>
              {user?.officer_status && (
                <StatusIndicator
                  label={formatEnumLabel(user.officer_status)}
                  tone={getStatusTone(user.officer_status)}
                />
              )}
              <Badge variant={user?.mfa_enabled ? 'success' : 'warning'}>
                {user?.mfa_enabled ? 'TOTP MFA Enabled' : 'MFA Pending'}
              </Badge>
            </div>
            <div>
              <div className="us-metric-label">Authorized Jurisdiction</div>
              <div style={{ fontWeight: 700, marginTop: '2px' }}>{jurisdiction}</div>
            </div>
            <div style={{ fontSize: '0.78rem', color: 'var(--us-text-secondary)' }}>
              Account Created: {formatDateTimeReadable(user?.created_at)} · Last Login:{' '}
              {formatDateTimeReadable(user?.last_login)}
            </div>
          </CardBody>
        </Card>

        <Card>
          <CardHeader>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <ShieldCheck size={16} />
              <CardTitle>Verification Record</CardTitle>
            </div>
          </CardHeader>
          <CardBody style={{ display: 'flex', flexDirection: 'column', gap: '10px', fontSize: '0.86rem' }}>
            {application ? (
              <>
                <div>
                  <div className="us-metric-label">Application Reference</div>
                  <div style={{ fontFamily: 'var(--us-font-mono)', fontWeight: 700 }}>
                    {application.application_reference}
                  </div>
                </div>
                <div>
                  <div className="us-metric-label">Designation & Department</div>
                  <div style={{ fontWeight: 700 }}>
                    {application.designation} · {application.department}
                  </div>
                </div>
                <div>
                  <div className="us-metric-label">Jurisdiction Area / Office</div>
                  <div>
                    {application.jurisdiction_area} ({application.district}, {application.state})
                  </div>
                </div>
                <div>
                  <div className="us-metric-label">Employee ID</div>
                  <div style={{ fontFamily: 'var(--us-font-mono)' }}>{application.employee_id}</div>
                </div>
                {application.reviewed_at && (
                  <div style={{ fontSize: '0.78rem', color: 'var(--us-text-secondary)' }}>
                    Verified On: {formatDateTimeReadable(application.reviewed_at)}
                  </div>
                )}
              </>
            ) : (
              <div style={{ color: 'var(--us-text-secondary)' }}>
                {user?.role === 'admin'
                  ? 'Signed in with Administrator governance privileges. No separate officer verification application is attached.'
                  : 'No officer application metadata available for this account.'}
              </div>
            )}
          </CardBody>
        </Card>
      </div>
    </div>
  );
}
