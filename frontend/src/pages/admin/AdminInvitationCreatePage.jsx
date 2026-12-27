import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  AlertCircle,
  AlertTriangle,
  Check,
  CheckCircle2,
  Lock,
  UserCheck,
} from '../../components/Icons';
import {
  Badge,
  Breadcrumbs,
  Button,
  Card,
  CardBody,
  CardHeader,
  CardTitle,
  Input,
  Select,
} from '../../components/ui';
import { StepUpModal } from '../../components/admin/StepUpModal';
import { createAdminInvitation } from '../../api/adminClient';
import { formatDateTimeReadable, formatEnumLabel } from '../../utils/formatters';

export function AdminInvitationCreatePage() {
  const navigate = useNavigate();

  const [recipientEmail, setRecipientEmail] = useState('');
  const [recipientFullName, setRecipientFullName] = useState('');
  const [expiresInHours, setExpiresInHours] = useState('24');
  const [notes, setNotes] = useState('');

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [createdResult, setCreatedResult] = useState(null);
  const [copied, setCopied] = useState(false);
  const [stepUpOpen, setStepUpOpen] = useState(false);

  const submitInvitation = async () => {
    setError('');
    setSubmitting(true);
    try {
      const res = await createAdminInvitation({
        recipient_email: recipientEmail.trim(),
        recipient_full_name: recipientFullName.trim(),
        intended_role: 'admin',
        expires_in_hours: Number(expiresInHours),
        notes: notes.trim() || null,
      });
      setCreatedResult(res);
    } catch (err) {
      if (err.status === 403 && String(err.message || '').toLowerCase().includes('step-up')) {
        setStepUpOpen(true);
      } else {
        setError(err.message || 'Unable to create administrator invitation.');
      }
    } finally {
      setSubmitting(false);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    await submitInvitation();
  };

  const handleCopyLink = async () => {
    if (!createdResult?.dev_acceptance_url) return;
    try {
      await navigator.clipboard.writeText(createdResult.dev_acceptance_url);
      setCopied(true);
    } catch {
      setCopied(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px', maxWidth: '760px' }}>
      <Breadcrumbs
        items={[
          { id: 'overview', label: 'Admin Overview', onClick: () => navigate('/admin/overview') },
          { id: 'invitations', label: 'Invitations', onClick: () => navigate('/admin/invitations') },
          { id: 'create', label: 'Create Invitation' },
        ]}
      />

      <div className="us-page-banner">
        <div>
          <div className="us-section__eyebrow">Step-Up Protected Provisioning</div>
          <h1 className="us-section__title" style={{ fontSize: '1.75rem' }}>
            Invite New Administrator
          </h1>
          <p className="us-section__subtitle" style={{ marginTop: '6px' }}>
            Issue a cryptographically random, recipient-bound, single-use administrator invitation.
            The invitee must complete mandatory TOTP MFA enrollment upon acceptance.
          </p>
        </div>
      </div>

      {createdResult ? (
        <Card elevated>
          <CardBody style={{ padding: '28px', display: 'flex', flexDirection: 'column', gap: '16px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
              <CheckCircle2 size={22} style={{ color: 'var(--us-color-deep-teal)' }} />
              <div>
                <Badge variant="success">{formatEnumLabel(createdResult.delivery_status)}</Badge>
                <h2 style={{ margin: '4px 0 0', fontSize: '1.25rem', fontWeight: 800 }}>
                  Administrator Invitation Created
                </h2>
              </div>
            </div>

            <p style={{ margin: 0, fontSize: '0.9rem', color: 'var(--us-text-secondary)' }}>
              {createdResult.delivery_note}
            </p>

            <div
              style={{
                padding: '14px',
                borderRadius: '10px',
                background: 'var(--us-color-bg)',
                border: '1px solid var(--us-border)',
                fontSize: '0.86rem',
                display: 'grid',
                gridTemplateColumns: 'repeat(2, minmax(0, 1fr))',
                gap: '10px',
              }}
            >
              <div>
                <div className="us-metric-label">Recipient</div>
                <div style={{ fontWeight: 700 }}>{createdResult.invitation.recipient_email}</div>
              </div>
              <div>
                <div className="us-metric-label">Expires</div>
                <div style={{ fontWeight: 700 }}>
                  {formatDateTimeReadable(createdResult.invitation.expires_at)}
                </div>
              </div>
            </div>

            {createdResult.dev_acceptance_url && (
              <div
                style={{
                  padding: '14px',
                  borderRadius: '10px',
                  background: '#fffbeb',
                  border: '1px solid #fde68a',
                  color: '#92400e',
                  fontSize: '0.84rem',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: '10px',
                }}
              >
                <div style={{ display: 'flex', gap: '8px', alignItems: 'flex-start' }}>
                  <AlertTriangle size={16} style={{ flexShrink: 0, marginTop: '2px' }} />
                  <span>
                    <strong>Development-only one-time link:</strong> Copy this link now. Only its
                    SHA-256 hash is stored on the server; it cannot be retrieved again.
                  </span>
                </div>
                <code
                  style={{
                    display: 'block',
                    padding: '10px',
                    borderRadius: '8px',
                    background: '#ffffff',
                    border: '1px solid #fde68a',
                    wordBreak: 'break-all',
                    fontSize: '0.8rem',
                    color: '#111827',
                  }}
                >
                  {createdResult.dev_acceptance_url}
                </code>
                <div>
                  <Button
                    variant="secondary"
                    size="sm"
                    leftIcon={<Check size={14} />}
                    onClick={handleCopyLink}
                  >
                    {copied ? 'Copied Link' : 'Copy One-Time Link'}
                  </Button>
                </div>
              </div>
            )}

            <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap' }}>
              <Button variant="primary" onClick={() => navigate('/admin/invitations')}>
                View All Invitations
              </Button>
              <Button
                variant="secondary"
                onClick={() => {
                  setCreatedResult(null);
                  setRecipientEmail('');
                  setRecipientFullName('');
                  setNotes('');
                  setCopied(false);
                }}
              >
                Create Another
              </Button>
            </div>
          </CardBody>
        </Card>
      ) : (
        <Card elevated>
          <CardHeader>
            <CardTitle>Invitation Details</CardTitle>
          </CardHeader>
          <CardBody>
            {error && (
              <div
                role="alert"
                style={{
                  padding: '10px 14px',
                  borderRadius: '10px',
                  background: '#fef2f2',
                  border: '1px solid #fecaca',
                  color: '#b91c1c',
                  fontSize: '0.86rem',
                  marginBottom: '16px',
                  display: 'flex',
                  gap: '8px',
                }}
              >
                <AlertCircle size={16} style={{ flexShrink: 0, marginTop: '2px' }} />
                <span>{error}</span>
              </div>
            )}

            <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
              <Input
                label="Recipient Full Name"
                required
                placeholder="e.g. Meera Iyer"
                value={recipientFullName}
                onChange={(e) => setRecipientFullName(e.target.value)}
              />
              <Input
                label="Recipient Official Email"
                type="email"
                required
                placeholder="meera.iyer@urbasight.gov.in"
                value={recipientEmail}
                onChange={(e) => setRecipientEmail(e.target.value)}
              />

              <div className="us-grid-2">
                <Input label="Assigned Role" value="Administrator (admin)" disabled />
                <Select
                  label="Expiration Window"
                  value={expiresInHours}
                  onChange={(e) => setExpiresInHours(e.target.value)}
                  options={[
                    { value: '12', label: '12 Hours' },
                    { value: '24', label: '24 Hours (Recommended)' },
                    { value: '48', label: '48 Hours' },
                    { value: '72', label: '72 Hours (Maximum)' },
                  ]}
                />
              </div>

              <div className="us-field">
                <label htmlFor="invite-notes" className="us-field__label">
                  Administrative Purpose / Notes (Optional)
                </label>
                <textarea
                  id="invite-notes"
                  rows={2}
                  className="us-input"
                  style={{ height: 'auto', paddingTop: '10px', paddingBottom: '10px' }}
                  placeholder="Optional internal note for audit records..."
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                />
              </div>

              <div
                style={{
                  padding: '10px 12px',
                  borderRadius: '10px',
                  background: 'var(--us-color-soft-mint)',
                  border: '1px solid var(--us-color-mint-accent)',
                  color: 'var(--us-color-deep-teal)',
                  fontSize: '0.82rem',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '8px',
                }}
              >
                <Lock size={14} />
                <span>Creating an administrator invitation requires recent MFA step-up verification.</span>
              </div>

              <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '10px' }}>
                <Button
                  type="button"
                  variant="secondary"
                  onClick={() => navigate('/admin/invitations')}
                >
                  Cancel
                </Button>
                <Button
                  type="submit"
                  variant="primary"
                  loading={submitting}
                  leftIcon={<UserCheck size={15} />}
                >
                  Issue Invitation
                </Button>
              </div>
            </form>
          </CardBody>
        </Card>
      )}

      <StepUpModal
        isOpen={stepUpOpen}
        onClose={() => setStepUpOpen(false)}
        actionDescription="Enter a fresh 6-digit authenticator code to issue a new Administrator invitation."
        onVerified={() => {
          void submitInvitation();
        }}
      />
    </div>
  );
}
