import React, { useState } from 'react';
import { ShieldCheck, X, Lock, UserCheck, AlertCircle, CheckCircle2, ArrowRight } from './Icons';
import { loginRequest, registerCitizenRequest } from '../api/authClient';

export const AuthModal = ({
  isOpen,
  onClose,
  initialMode = 'login',
  noticeMessage = '',
  onAuthSuccess,
}) => {
  const [mode, setMode] = useState(initialMode); // 'login' | 'register'
  const [fullName, setFullName] = useState('');
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState('');
  const [successMsg, setSuccessMsg] = useState('');

  if (!isOpen) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    setErrorMsg('');
    setSuccessMsg('');
    setIsSubmitting(true);

    try {
      if (mode === 'register') {
        await registerCitizenRequest(fullName, email, password);
        setSuccessMsg('Citizen account created. Please sign in with your credentials.');
        setMode('login');
        setPassword('');
      } else {
        const result = await loginRequest(email, password);
        if (onAuthSuccess) {
          onAuthSuccess(result);
        }
        onClose();
      }
    } catch (err) {
      setErrorMsg(err.message || 'Authentication failed. Please try again.');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="modal-backdrop-blur" style={{ zIndex: 1100 }}>
      <div
        className="onboarding-modal-container"
        style={{ maxWidth: '480px', padding: '28px' }}
      >
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            marginBottom: '18px',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            <div className="brand-symbol" style={{ width: '34px', height: '34px' }}>
              <ShieldCheck size={18} />
            </div>
            <div>
              <div style={{ fontSize: '0.72rem', color: 'var(--accent-cyan)', fontWeight: 700, letterSpacing: '0.08em' }}>
                URBASIGHT ACCESS CONTROL
              </div>
              <h3 style={{ margin: 0, fontSize: '1.15rem', color: '#ffffff', fontWeight: 800 }}>
                {mode === 'login' ? 'Sign In to UrbaSight' : 'Public Citizen Registration'}
              </h3>
            </div>
          </div>

          <button
            className="modal-close-btn"
            onClick={onClose}
            aria-label="Close authentication modal"
          >
            <X size={18} />
          </button>
        </div>

        {/* Mode Switch Tabs */}
        <div style={{ display: 'flex', gap: '8px', marginBottom: '18px' }}>
          <button
            type="button"
            className={`switcher-pill-btn ${mode === 'login' ? 'active' : ''}`}
            style={{ flex: 1, justifyContent: 'center' }}
            onClick={() => {
              setMode('login');
              setErrorMsg('');
              setSuccessMsg('');
            }}
          >
            <Lock size={14} />
            <span>Sign In</span>
          </button>
          <button
            type="button"
            className={`switcher-pill-btn ${mode === 'register' ? 'active' : ''}`}
            style={{ flex: 1, justifyContent: 'center' }}
            onClick={() => {
              setMode('register');
              setErrorMsg('');
              setSuccessMsg('');
            }}
          >
            <UserCheck size={14} />
            <span>Citizen Sign Up</span>
          </button>
        </div>

        {noticeMessage && !errorMsg && (
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '8px',
              padding: '10px 12px',
              borderRadius: '8px',
              background: 'rgba(245, 158, 11, 0.12)',
              border: '1px solid rgba(245, 158, 11, 0.35)',
              color: '#fbbf24',
              fontSize: '0.8rem',
              marginBottom: '14px',
            }}
          >
            <AlertCircle size={15} />
            <span>{noticeMessage}</span>
          </div>
        )}

        {errorMsg && (
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '8px',
              padding: '10px 12px',
              borderRadius: '8px',
              background: 'rgba(244, 63, 94, 0.14)',
              border: '1px solid rgba(244, 63, 94, 0.35)',
              color: '#fb7185',
              fontSize: '0.8rem',
              marginBottom: '14px',
            }}
          >
            <AlertCircle size={15} />
            <span>{errorMsg}</span>
          </div>
        )}

        {successMsg && (
          <div
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '8px',
              padding: '10px 12px',
              borderRadius: '8px',
              background: 'rgba(16, 185, 129, 0.14)',
              border: '1px solid rgba(16, 185, 129, 0.35)',
              color: '#34d399',
              fontSize: '0.8rem',
              marginBottom: '14px',
            }}
          >
            <CheckCircle2 size={15} />
            <span>{successMsg}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
          {mode === 'register' && (
            <div className="form-group">
              <label className="form-label">Full Name</label>
              <input
                type="text"
                className="form-input"
                placeholder="e.g., Priya Natarajan"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                required
                minLength={2}
              />
            </div>
          )}

          <div className="form-group">
            <label className="form-label">Email Address</label>
            <input
              type="email"
              className="form-input"
              placeholder="name@example.com"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              required
            />
          </div>

          <div className="form-group">
            <label className="form-label">Password</label>
            <input
              type="password"
              className="form-input"
              placeholder={
                mode === 'register'
                  ? 'Min 8 chars, upper, lower, and digit'
                  : 'Enter your password'
              }
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              minLength={mode === 'register' ? 8 : 1}
            />
          </div>

          {mode === 'register' && (
            <div style={{ fontSize: '0.75rem', color: 'var(--text-tertiary)', lineHeight: 1.5 }}>
              Public self-registration creates a <strong>Public Citizen</strong> account.
              Government Official accounts are provisioned by an authorized Administrator.
            </div>
          )}

          <button
            type="submit"
            className="action-btn-primary"
            disabled={isSubmitting}
            style={{ justifyContent: 'center', marginTop: '4px' }}
          >
            <span>
              {isSubmitting
                ? 'Authenticating...'
                : mode === 'login'
                ? 'Sign In'
                : 'Create Citizen Account'}
            </span>
            <ArrowRight size={15} />
          </button>
        </form>
      </div>
    </div>
  );
};
