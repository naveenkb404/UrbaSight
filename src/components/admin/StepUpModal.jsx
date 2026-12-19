import React, { useState } from 'react';
import { AlertCircle, Lock, ShieldCheck } from '../Icons';
import { Button, Dialog, Input } from '../ui';
import { verifyStepUpCode } from '../../api/adminClient';

export function StepUpModal({ isOpen, onClose, onVerified, actionDescription = '' }) {
  const [code, setCode] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const handleClose = () => {
    if (submitting) return;
    setCode('');
    setError('');
    onClose();
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    const cleaned = code.replace(/\D/g, '');
    if (cleaned.length !== 6) {
      setError('Enter the current 6-digit code from your authenticator app.');
      return;
    }

    setSubmitting(true);
    try {
      const statusResp = await verifyStepUpCode(cleaned);
      setCode('');
      if (onVerified) onVerified(statusResp);
      onClose();
    } catch (err) {
      setError(err.message || 'Step-up verification failed. Check your authenticator code.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <Dialog
      isOpen={isOpen}
      onClose={handleClose}
      title="Step-Up MFA Verification Required"
      description={
        actionDescription ||
        'Enter a fresh 6-digit authenticator code to authorize this sensitive administrative action.'
      }
    >
      <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
        <div
          style={{
            padding: '10px 12px',
            borderRadius: '10px',
            background: 'var(--us-color-soft-mint)',
            border: '1px solid var(--us-color-mint-accent)',
            color: 'var(--us-color-deep-teal)',
            fontSize: '0.82rem',
            display: 'flex',
            gap: '8px',
            alignItems: 'center',
          }}
        >
          <ShieldCheck size={16} />
          <span>Step-up verification is validated server-side and expires automatically after 10 minutes.</span>
        </div>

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

        <Input
          label="6-Digit Authenticator Code"
          type="text"
          inputMode="numeric"
          autoComplete="one-time-code"
          maxLength={6}
          required
          placeholder="123456"
          value={code}
          onChange={(e) => setCode(e.target.value.replace(/\D/g, '').slice(0, 6))}
        />

        <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '10px' }}>
          <Button type="button" variant="secondary" disabled={submitting} onClick={handleClose}>
            Cancel
          </Button>
          <Button type="submit" variant="primary" loading={submitting} leftIcon={<Lock size={15} />}>
            Verify & Authorize
          </Button>
        </div>
      </form>
    </Dialog>
  );
}
