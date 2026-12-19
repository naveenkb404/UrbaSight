import React, { useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import {
  CheckCircle2,
  Eye,
  FileText,
  Lock,
  ShieldAlert,
} from '../../components/Icons';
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
import { DocumentPreviewDrawer } from '../../components/admin/DocumentPreviewDrawer';
import {
  adminApproveApplication,
  adminRejectApplication,
  adminRequestApplicationInfo,
  adminStartApplicationReview,
  adminSuspendOfficerApplication,
  fetchAdminApplicationDetail,
} from '../../api/adminClient';
import {
  formatDateTimeReadable,
  formatEnumLabel,
  getStatusTone,
} from '../../utils/formatters';

export function AdminApplicationDetailPage() {
  const { applicationId } = useParams();
  const navigate = useNavigate();

  const [appData, setAppData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [actionBanner, setActionBanner] = useState('');
  const [reloadKey, setReloadKey] = useState(0);

  const [activeDoc, setActiveDoc] = useState(null);
  const [dialogAction, setDialogAction] = useState(null);

  useEffect(() => {
    let cancelled = false;
    fetchAdminApplicationDetail(applicationId)
      .then((res) => {
        if (cancelled) return;
        setAppData(res);
        setError('');
      })
      .catch((err) => {
        if (cancelled) return;
        setError(err.message || 'Unable to load officer application detail.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [applicationId, reloadKey]);

  const executeDecision = async ({ reason, applicantMessage }) => {
    if (!appData || !dialogAction) return;
    const payload = { reason, applicant_message: applicantMessage };
    let updated = null;
    if (dialogAction === 'start_review') {
      updated = await adminStartApplicationReview(appData.id, payload);
      setActionBanner('Application moved to UNDER_REVIEW.');
    } else if (dialogAction === 'approve') {
      updated = await adminApproveApplication(appData.id, payload);
      setActionBanner('Application APPROVED. Officer role assigned and TOTP MFA enrollment required on next sign in.');
    } else if (dialogAction === 'reject') {
      updated = await adminRejectApplication(appData.id, payload);
      setActionBanner('Application REJECTED. Review decision recorded in the audit log.');
    } else if (dialogAction === 'request_info') {
      updated = await adminRequestApplicationInfo(appData.id, payload);
      setActionBanner('Additional information requested from applicant.');
    } else if (dialogAction === 'suspend') {
      updated = await adminSuspendOfficerApplication(appData.id, payload);
      setActionBanner('Officer SUSPENDED and all active sessions immediately revoked.');
    }
    if (updated) {
      setAppData(updated);
    }
  };

  if (loading) {
    return <SkeletonCard lines={6} />;
  }

  if (error || !appData) {
    return (
      <ErrorState
        title="Unable to load officer application"
        description={error || 'Application not found.'}
        onRetry={() => {
          setLoading(true);
          setError('');
          setReloadKey((k) => k + 1);
        }}
      />
    );
  }

  const st = appData.status;
  const dialogConfigs = {
    start_review: {
      title: 'Begin Administrator Review',
      description: `Transition ${appData.application_reference} to UNDER_REVIEW.`,
      confirmLabel: 'Start Review',
      confirmVariant: 'primary',
      consequenceNote: 'This records your administrator identity as the active reviewer.',
      showApplicantMessage: false,
    },
    approve: {
      title: 'Approve Government Officer Application',
      description: `Grant verified Government Official privileges to ${appData.full_name} (${appData.district}, ${appData.state}).`,
      confirmLabel: 'Approve Officer',
      confirmVariant: 'primary',
      consequenceNote:
        'Approval upgrades the user to role="official" scoped to their submitted jurisdiction, revokes pre-approval sessions, and enforces mandatory TOTP MFA before workspace entry.',
      showApplicantMessage: true,
    },
    reject: {
      title: 'Reject Officer Application',
      description: `Reject ${appData.application_reference} for ${appData.full_name}.`,
      confirmLabel: 'Reject Application',
      confirmVariant: 'danger',
      consequenceNote: 'Rejection is terminal for this application and denies all government workspace access.',
      showApplicantMessage: true,
    },
    request_info: {
      title: 'Request Additional Information',
      description: `Ask ${appData.full_name} for clarification or supplementary proof.`,
      confirmLabel: 'Send Information Request',
      confirmVariant: 'primary',
      consequenceNote: 'The applicant will see your applicant-facing message (never your internal audit reason) and can submit a follow-up.',
      showApplicantMessage: true,
    },
    suspend: {
      title: 'Suspend Approved Officer',
      description: `Suspend ${appData.full_name} (${appData.official_email}) immediately.`,
      confirmLabel: 'Suspend Officer',
      confirmVariant: 'danger',
      consequenceNote: 'Suspending this officer deactivates their account and immediately revokes every active authentication session.',
      showApplicantMessage: true,
    },
  };

  const activeDialog = dialogAction ? dialogConfigs[dialogAction] : null;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
      <Breadcrumbs
        items={[
          { id: 'overview', label: 'Admin Overview', onClick: () => navigate('/admin/overview') },
          { id: 'apps', label: 'Officer Applications', onClick: () => navigate('/admin/applications') },
          { id: 'current', label: appData.application_reference },
        ]}
      />

      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '16px' }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px', marginBottom: '6px', flexWrap: 'wrap' }}>
            <Badge variant="neutral">{appData.application_reference}</Badge>
            <StatusIndicator label={formatEnumLabel(st)} tone={getStatusTone(st)} />
          </div>
          <h1 className="us-section__title" style={{ fontSize: '1.75rem' }}>
            {appData.full_name}
          </h1>
          <p className="us-section__subtitle" style={{ marginTop: '4px' }}>
            {appData.designation} · {appData.department} · {appData.district}, {appData.state}
          </p>
        </div>

        {/* Authoritative State-Machine Action Bar */}
        <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
          {(st === 'PENDING_APPROVAL' || st === 'SUSPENDED') && (
            <Button variant="primary" onClick={() => setDialogAction('start_review')}>
              Start Review
            </Button>
          )}
          {st === 'UNDER_REVIEW' && (
            <>
              <Button variant="primary" onClick={() => setDialogAction('approve')}>
                Approve Officer
              </Button>
              <Button variant="secondary" onClick={() => setDialogAction('request_info')}>
                Request Info
              </Button>
              <Button variant="danger" onClick={() => setDialogAction('reject')}>
                Reject
              </Button>
            </>
          )}
          {st === 'APPROVED' && (
            <Button
              variant="danger"
              leftIcon={<ShieldAlert size={15} />}
              onClick={() => setDialogAction('suspend')}
            >
              Suspend Officer
            </Button>
          )}
        </div>
      </div>

      {actionBanner && (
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
          <span>{actionBanner}</span>
        </div>
      )}

      <div className="us-grid-2">
        {/* Applicant & Employment Details */}
        <Card>
          <CardHeader>
            <CardTitle>Applicant & Jurisdiction Details</CardTitle>
          </CardHeader>
          <CardBody>
            <dl style={{ display: 'grid', gridTemplateColumns: 'repeat(2, minmax(0, 1fr))', gap: '14px', margin: 0, fontSize: '0.86rem' }}>
              <div>
                <dt className="us-metric-label">Official Email</dt>
                <dd style={{ margin: '2px 0 0', fontWeight: 600 }}>{appData.official_email}</dd>
              </div>
              <div>
                <dt className="us-metric-label">Contact Number</dt>
                <dd style={{ margin: '2px 0 0', fontWeight: 600 }}>{appData.contact_number}</dd>
              </div>
              <div>
                <dt className="us-metric-label">Designation</dt>
                <dd style={{ margin: '2px 0 0', fontWeight: 600 }}>{appData.designation}</dd>
              </div>
              <div>
                <dt className="us-metric-label">Department</dt>
                <dd style={{ margin: '2px 0 0', fontWeight: 600 }}>{appData.department}</dd>
              </div>
              <div>
                <dt className="us-metric-label">Office Location</dt>
                <dd style={{ margin: '2px 0 0', fontWeight: 600 }}>{appData.office_location}</dd>
              </div>
              <div>
                <dt className="us-metric-label">Assigned Jurisdiction</dt>
                <dd style={{ margin: '2px 0 0', fontWeight: 600 }}>
                  {appData.jurisdiction_area} ({appData.district}, {appData.state})
                </dd>
              </div>
              <div>
                <dt className="us-metric-label">Employee ID</dt>
                <dd style={{ margin: '2px 0 0', fontWeight: 600 }}>{appData.employee_id || 'Not provided'}</dd>
              </div>
              <div>
                <dt className="us-metric-label">Submitted At</dt>
                <dd style={{ margin: '2px 0 0', fontWeight: 600 }}>{formatDateTimeReadable(appData.submitted_at)}</dd>
              </div>
            </dl>
            {appData.applicant_notes && (
              <div
                style={{
                  marginTop: '16px',
                  padding: '12px',
                  borderRadius: '10px',
                  background: 'var(--us-color-bg)',
                  border: '1px solid var(--us-border)',
                  fontSize: '0.84rem',
                  whiteSpace: 'pre-wrap',
                }}
              >
                <div className="us-metric-label" style={{ marginBottom: '4px' }}>
                  Applicant Notes
                </div>
                {appData.applicant_notes}
              </div>
            )}
          </CardBody>
        </Card>

        {/* Private Verification Documents */}
        <Card>
          <CardHeader>
            <CardTitle>Private Verification Documents ({appData.documents.length})</CardTitle>
          </CardHeader>
          <CardBody style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
            <div
              style={{
                padding: '10px 12px',
                borderRadius: '10px',
                background: 'var(--us-color-soft-mint)',
                border: '1px solid var(--us-color-mint-accent)',
                color: 'var(--us-color-deep-teal)',
                fontSize: '0.8rem',
                display: 'flex',
                alignItems: 'center',
                gap: '8px',
              }}
            >
              <Lock size={14} />
              <span>Opening any document streams private bytes directly and records an audit event.</span>
            </div>

            {appData.documents.map((doc) => (
              <div
                key={doc.id}
                style={{
                  padding: '12px 14px',
                  borderRadius: '10px',
                  background: 'var(--us-color-bg)',
                  border: '1px solid var(--us-border)',
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  gap: '12px',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                  <FileText size={16} style={{ color: 'var(--us-color-deep-teal)' }} />
                  <div>
                    <div style={{ fontWeight: 700, fontSize: '0.86rem' }}>{doc.original_filename}</div>
                    <div style={{ fontSize: '0.76rem', color: 'var(--us-text-secondary)' }}>
                      {formatEnumLabel(doc.document_type)} · {(doc.file_size_bytes / 1024).toFixed(1)} KB
                    </div>
                  </div>
                </div>
                <Button
                  variant="secondary"
                  size="sm"
                  leftIcon={<Eye size={14} />}
                  onClick={() => setActiveDoc(doc)}
                >
                  Inspect
                </Button>
              </div>
            ))}
          </CardBody>
        </Card>
      </div>

      {/* Immutable Review History Timeline */}
      <Card>
        <CardHeader>
          <CardTitle>Immutable Review Decision History</CardTitle>
        </CardHeader>
        <CardBody>
          {appData.reviews.length === 0 ? (
            <p style={{ margin: 0, fontSize: '0.88rem', color: 'var(--us-text-secondary)' }}>
              No administrator review decisions recorded yet. Start review above to inspect and
              process this application.
            </p>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
              {appData.reviews.map((rev) => (
                <div
                  key={rev.id}
                  style={{
                    padding: '14px',
                    borderRadius: '10px',
                    background: 'var(--us-color-bg)',
                    border: '1px solid var(--us-border)',
                    fontSize: '0.86rem',
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', flexWrap: 'wrap', gap: '8px', marginBottom: '6px' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                      <Badge variant="neutral">{formatEnumLabel(rev.previous_status)}</Badge>
                      <span>→</span>
                      <StatusIndicator
                        label={formatEnumLabel(rev.new_status)}
                        tone={getStatusTone(rev.new_status)}
                      />
                    </div>
                    <span style={{ fontSize: '0.78rem', color: 'var(--us-text-secondary)' }}>
                      Admin #{rev.acting_admin_id || 'System'} · {formatDateTimeReadable(rev.created_at)}
                    </span>
                  </div>
                  <div style={{ fontWeight: 600 }}>Internal Rationale: {rev.reason}</div>
                  {rev.applicant_message && (
                    <div style={{ marginTop: '4px', color: 'var(--us-text-secondary)' }}>
                      Applicant Message: {rev.applicant_message}
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </CardBody>
      </Card>

      <DocumentPreviewDrawer
        isOpen={Boolean(activeDoc)}
        onClose={() => setActiveDoc(null)}
        applicationId={appData.id}
        documentMeta={activeDoc}
      />

      {activeDialog && (
        <ConfirmActionDialog
          isOpen={Boolean(dialogAction)}
          onClose={() => setDialogAction(null)}
          title={activeDialog.title}
          description={activeDialog.description}
          consequenceNote={activeDialog.consequenceNote}
          confirmLabel={activeDialog.confirmLabel}
          confirmVariant={activeDialog.confirmVariant}
          showApplicantMessage={activeDialog.showApplicantMessage}
          onConfirm={executeDecision}
        />
      )}
    </div>
  );
}
