import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  AlertCircle,
  CheckCircle2,
  FileText,
  Info,
  ShieldCheck,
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
  PageContainer,
  SkeletonCard,
  StatusIndicator,
} from '../../components/ui';
import {
  fetchMyOfficerApplicationRequest,
  submitOfficerAdditionalInfoRequest,
} from '../../api/officerClient';
import { useAuth } from '../../context/useAuth';
import {
  formatDateTimeReadable,
  formatEnumLabel,
  getStatusTone,
} from '../../utils/formatters';

export function OfficerStatusPage() {
  const navigate = useNavigate();
  const { user, logout } = useAuth();

  const [application, setApplication] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notFound, setNotFound] = useState(false);
  const [reloadKey, setReloadKey] = useState(0);

  // Additional info resubmission state
  const [clarificationNotes, setClarificationNotes] = useState('');
  const [supportingFile, setSupportingFile] = useState(null);
  const [resubmitting, setResubmitting] = useState(false);
  const [resubmitMessage, setResubmitMessage] = useState('');
  const [resubmitError, setResubmitError] = useState('');

  useEffect(() => {
    if (!user) return;
    let cancelled = false;
    fetchMyOfficerApplicationRequest()
      .then((res) => {
        if (cancelled) return;
        setApplication(res);
        setError('');
        setNotFound(false);
      })
      .catch((err) => {
        if (cancelled) return;
        if (err.status === 404) {
          setNotFound(true);
          setError('');
        } else {
          setError(err.message || 'Unable to load your officer application status.');
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [user, reloadKey]);

  const handleResubmit = async (e) => {
    e.preventDefault();
    setResubmitError('');
    setResubmitMessage('');
    if (!clarificationNotes.trim() && !supportingFile) {
      setResubmitError('Provide clarification notes or attach a supporting verification document.');
      return;
    }

    const formData = new FormData();
    if (clarificationNotes.trim()) formData.append('clarification_notes', clarificationNotes.trim());
    if (supportingFile) formData.append('supporting_document', supportingFile);

    setResubmitting(true);
    try {
      const updated = await submitOfficerAdditionalInfoRequest(formData);
      setApplication(updated);
      setClarificationNotes('');
      setSupportingFile(null);
      setResubmitMessage('Additional information submitted. Your application is back under administrator review.');
    } catch (err) {
      setResubmitError(err.message || 'Unable to submit additional information.');
    } finally {
      setResubmitting(false);
    }
  };

  if (loading) {
    return (
      <PageContainer style={{ paddingTop: '40px', paddingBottom: '64px', maxWidth: '860px' }}>
        <SkeletonCard lines={5} />
      </PageContainer>
    );
  }

  if (notFound) {
    return (
      <PageContainer style={{ paddingTop: '48px', paddingBottom: '64px', maxWidth: '720px' }}>
        <EmptyState
          icon={<ShieldCheck size={22} />}
          title="No officer verification application found"
          description="Your account does not currently have a submitted Government Officer verification application."
          action={
            <Button variant="primary" onClick={() => navigate('/official/apply')}>
              Submit Officer Application
            </Button>
          }
        />
      </PageContainer>
    );
  }

  if (error || !application) {
    return (
      <PageContainer style={{ paddingTop: '48px', paddingBottom: '64px', maxWidth: '720px' }}>
        <ErrorState
          title="Unable to load application status"
          description={error || 'Could not retrieve application status.'}
          onRetry={() => {
            setLoading(true);
            setError('');
            setReloadKey((k) => k + 1);
          }}
        />
      </PageContainer>
    );
  }

  return (
    <div style={{ padding: '40px 0 64px' }}>
      <PageContainer style={{ maxWidth: '880px' }}>
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'flex-start',
            gap: '16px',
            flexWrap: 'wrap',
            marginBottom: '24px',
          }}
        >
          <div>
            <div className="us-section__eyebrow">Officer Verification Tracking</div>
            <h1 className="us-section__title">Application Status</h1>
            <p className="us-section__subtitle" style={{ marginTop: '6px' }}>
              Reference:{' '}
              <strong style={{ fontFamily: 'var(--us-font-mono)' }}>
                {application.application_reference}
              </strong>
            </p>
          </div>

          <StatusIndicator
            label={formatEnumLabel(application.status)}
            tone={getStatusTone(application.status)}
          />
        </div>

        {/* Status Explanation Banner */}
        <Card elevated style={{ marginBottom: '24px' }}>
          <CardBody style={{ padding: '24px' }}>
            <div style={{ display: 'flex', gap: '12px', alignItems: 'flex-start' }}>
              <Info size={20} style={{ color: 'var(--us-color-deep-teal)', flexShrink: 0, marginTop: '2px' }} />
              <div style={{ flex: 1 }}>
                <div style={{ fontWeight: 700, fontSize: '1rem', marginBottom: '4px' }}>
                  Current Status: {formatEnumLabel(application.status)}
                </div>
                <p style={{ margin: 0, color: 'var(--us-text-secondary)', fontSize: '0.92rem' }}>
                  {application.public_status_message ||
                    'Your application is being tracked by the UrbaSight verification team.'}
                </p>

                {application.status === 'APPROVED' && (
                  <div style={{ marginTop: '16px', display: 'flex', gap: '10px', flexWrap: 'wrap' }}>
                    <Button
                      variant="primary"
                      onClick={async () => {
                        await logout();
                        navigate('/official/login');
                      }}
                    >
                      Proceed to Officer Login & MFA Setup
                    </Button>
                  </div>
                )}
              </div>
            </div>
          </CardBody>
        </Card>

        {/* Additional Info Resubmission Box */}
        {application.status === 'ADDITIONAL_INFORMATION_REQUIRED' && (
          <Card style={{ marginBottom: '24px', borderColor: '#f59e0b' }}>
            <CardHeader>
              <CardTitle>Additional Information Requested</CardTitle>
            </CardHeader>
            <CardBody>
              {application.additional_info_request && (
                <div
                  style={{
                    padding: '12px 14px',
                    borderRadius: '10px',
                    background: '#fffbeb',
                    border: '1px solid #fde68a',
                    color: '#92400e',
                    fontSize: '0.88rem',
                    marginBottom: '16px',
                  }}
                >
                  {application.additional_info_request}
                </div>
              )}

              {resubmitError && (
                <div
                  role="alert"
                  style={{
                    padding: '10px 14px',
                    borderRadius: '10px',
                    background: '#fef2f2',
                    border: '1px solid #fecaca',
                    color: '#b91c1c',
                    fontSize: '0.86rem',
                    marginBottom: '14px',
                    display: 'flex',
                    gap: '8px',
                  }}
                >
                  <AlertCircle size={16} />
                  <span>{resubmitError}</span>
                </div>
              )}

              <form onSubmit={handleResubmit} style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
                <div className="us-field">
                  <label htmlFor="clarification-notes" className="us-field__label">
                    Clarification Notes
                  </label>
                  <textarea
                    id="clarification-notes"
                    rows={3}
                    className="us-input"
                    style={{ height: 'auto', paddingTop: '10px', paddingBottom: '10px' }}
                    placeholder="Provide requested verification details..."
                    value={clarificationNotes}
                    onChange={(e) => setClarificationNotes(e.target.value)}
                  />
                </div>

                <div className="us-field">
                  <label htmlFor="supporting-doc" className="us-field__label">
                    Supporting Document (Optional — PDF, JPEG, PNG, WebP, max 5 MB)
                  </label>
                  <input
                    id="supporting-doc"
                    type="file"
                    accept=".pdf,.jpg,.jpeg,.png,.webp"
                    className="us-input"
                    style={{ paddingTop: '8px' }}
                    onChange={(e) => setSupportingFile(e.target.files?.[0] || null)}
                  />
                </div>

                <div>
                  <Button type="submit" variant="primary" loading={resubmitting}>
                    Submit Additional Information
                  </Button>
                </div>
              </form>
            </CardBody>
          </Card>
        )}

        {resubmitMessage && (
          <div
            role="status"
            style={{
              padding: '12px 16px',
              borderRadius: '10px',
              background: 'var(--us-color-soft-mint)',
              border: '1px solid var(--us-color-mint-accent)',
              color: 'var(--us-color-deep-teal)',
              fontSize: '0.88rem',
              marginBottom: '20px',
              display: 'flex',
              alignItems: 'center',
              gap: '8px',
            }}
          >
            <CheckCircle2 size={16} />
            <span>{resubmitMessage}</span>
          </div>
        )}

        {/* Application Details & Documents */}
        <div className="us-grid-2">
          <Card>
            <CardHeader>
              <CardTitle>Submitted Details</CardTitle>
            </CardHeader>
            <CardBody>
              <dl
                style={{
                  display: 'grid',
                  gridTemplateColumns: '1fr',
                  gap: '12px',
                  margin: 0,
                  fontSize: '0.88rem',
                }}
              >
                <div>
                  <dt className="us-metric-label">Applicant Name</dt>
                  <dd style={{ margin: '2px 0 0', fontWeight: 600 }}>{application.full_name}</dd>
                </div>
                <div>
                  <dt className="us-metric-label">Official Email</dt>
                  <dd style={{ margin: '2px 0 0', fontWeight: 600 }}>{application.official_email}</dd>
                </div>
                <div>
                  <dt className="us-metric-label">Designation & Department</dt>
                  <dd style={{ margin: '2px 0 0', fontWeight: 600 }}>
                    {application.designation} · {application.department}
                  </dd>
                </div>
                <div>
                  <dt className="us-metric-label">Jurisdiction</dt>
                  <dd style={{ margin: '2px 0 0', fontWeight: 600 }}>
                    {application.jurisdiction_area} ({application.district}, {application.state})
                  </dd>
                </div>
                <div>
                  <dt className="us-metric-label">Submitted / Updated</dt>
                  <dd style={{ margin: '2px 0 0', color: 'var(--us-text-secondary)' }}>
                    {formatDateTimeReadable(application.submitted_at)} · Updated{' '}
                    {formatDateTimeReadable(application.updated_at)}
                  </dd>
                </div>
              </dl>
            </CardBody>
          </Card>

          <Card>
            <CardHeader>
              <CardTitle>Submitted Verification Documents</CardTitle>
            </CardHeader>
            <CardBody style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
              {application.documents.map((doc) => (
                <div
                  key={doc.id}
                  style={{
                    padding: '12px',
                    borderRadius: '10px',
                    background: 'var(--us-color-bg)',
                    border: '1px solid var(--us-border)',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    gap: '10px',
                  }}
                >
                  <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                    <FileText size={16} style={{ color: 'var(--us-color-deep-teal)' }} />
                    <div>
                      <div style={{ fontWeight: 600, fontSize: '0.86rem' }}>{doc.original_filename}</div>
                      <div style={{ fontSize: '0.76rem', color: 'var(--us-text-secondary)' }}>
                        {formatEnumLabel(doc.document_type)} · {(doc.file_size_bytes / 1024).toFixed(1)} KB
                      </div>
                    </div>
                  </div>
                  <Badge variant="mint">Private</Badge>
                </div>
              ))}
              <p style={{ margin: '6px 0 0', fontSize: '0.78rem', color: 'var(--us-text-secondary)' }}>
                For security, raw verification documents can only be retrieved by authorized
                administrators during review.
              </p>
            </CardBody>
          </Card>
        </div>

        <div style={{ marginTop: '24px' }}>
          <Link to="/" className="us-btn us-btn--secondary us-btn--sm">
            Return to Public Portal
          </Link>
        </div>
      </PageContainer>
    </div>
  );
}
