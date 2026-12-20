import React, { useState } from 'react';
import { AlertCircle, AlertTriangle } from '../Icons';
import { Button, Dialog } from '../ui';

export function ConfirmActionDialog({
  isOpen,
  onClose,
  title,
  description,
  consequenceNote = '',
  confirmLabel = 'Confirm Action',
  confirmVariant = 'primary',
  requireReason = true,
  reasonLabel = 'Administrative Reason (Audited)',
  reasonPlaceholder = 'Provide a clear audit rationale (minimum 5 characters)...',
  showApplicantMessage = false,
  applicantMessageLabel = 'Message Shown to Applicant (Optional)',
  applicantMessagePlaceholder = 'Applicant-facing explanation (internal reason is never exposed)...',
  onConfirm,
}) {
  const [reason, setReason] = useState('');
  const [applicantMessage, setApplicantMessage] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const handleClose = () => {
    if (submitting) return;
    setError('');
    setReason('');
    setApplicantMessage('');
    onClose();
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    if (requireReason && reason.trim().length < 5) {
      setError('Please enter a meaningful reason of at least 5 characters.');
      return;
    }
    setSubmitting(true);
    try {
      await onConfirm({
        reason: reason.trim(),
        applicantMessage: applicantMessage.trim() || null,
      });
      setReason('');
      setApplicantMessage('');
      onClose();
    } catch (err) {
      setError(err.message || 'Unable to complete this action.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Dialog isOpen={isOpen} onClose={handleClose} title={title} description={description}>
      <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
        {consequenceNote && (
          <div
            role="status"
            style={{
              padding: '10px 12px',
              borderRadius: '10px',
              background: '#fffbeb',
              border: '1px solid #fde68a',
              color: '#92400e',
              fontSize: '0.84rem',
              display: 'flex',
              gap: '8px',
              alignItems: 'flex-start',
            }}
          >
            <AlertTriangle size={16} style={{ flexShrink: 0, marginTop: '2px' }} />
            <span>{consequenceNote}</span>
          </div>
        )}

        {error && (
          <div
            role="alert"
            style={{
              padding: '10px 12px',
              borderRadius: '10px',
              background: '#fef2f2',
              border: '1px solid #fecaca',
              color: '#b91c1c',
              fontSize: '0.84rem',
              display: 'flex',
              gap: '8px',
            }}
          >
            <AlertCircle size={16} style={{ flexShrink: 0, marginTop: '2px' }} />
            <span>{error}</span>
          </div>
        )}

        {requireReason && (
          <div className="us-field">
            <label htmlFor="confirm-reason" className="us-field__label">
              {reasonLabel} <span className="us-field__required">*</span>
            </label>
            <textarea
              id="confirm-reason"
              rows={3}
              required
              className="us-input"
              style={{ height: 'auto', paddingTop: '10px', paddingBottom: '10px' }}
              placeholder={reasonPlaceholder}
              value={reason}
              onChange={(e) => setReason(e.target.value)}
            />
          </div>
        )}

        {showApplicantMessage && (
          <div className="us-field">
            <label htmlFor="confirm-applicant-msg" className="us-field__label">
              {applicantMessageLabel}
            </label>
            <textarea
              id="confirm-applicant-msg"
              rows={2}
              className="us-input"
              style={{ height: 'auto', paddingTop: '10px', paddingBottom: '10px' }}
              placeholder={applicantMessagePlaceholder}
              value={applicantMessage}
              onChange={(e) => setApplicantMessage(e.target.value)}
            />
          </div>
        )}

        <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '10px', paddingTop: '4px' }}>
          <Button type="button" variant="secondary" disabled={submitting} onClick={handleClose}>
            Cancel
          </Button>
          <Button type="submit" variant={confirmVariant} loading={submitting}>
            {confirmLabel}
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
