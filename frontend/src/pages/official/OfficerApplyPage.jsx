import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  AlertCircle,
  CheckCircle2,
  FileCheck,
  Info,
  Lock,
  ShieldCheck,
} from '../../components/Icons';
import {
  Badge,
  Button,
  Card,
  CardBody,
  CardHeader,
  CardTitle,
  Input,
  PageContainer,
} from '../../components/ui';
import { submitOfficerApplicationRequest } from '../../api/officerClient';
import { useAuth } from '../../context/useAuth';

const MAX_FILE_BYTES = 5 * 1024 * 1024;
const ALLOWED_MIME_TYPES = new Set([
  'application/pdf',
  'image/jpeg',
  'image/jpg',
  'image/png',
  'image/webp',
]);

export function OfficerApplyPage() {
  const navigate = useNavigate();
  const { isAuthenticated, user } = useAuth();

  const [fullName, setFullName] = useState(user?.full_name || '');
  const [officialEmail, setOfficialEmail] = useState(user?.email || '');
  const [password, setPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [contactNumber, setContactNumber] = useState('');
  const [designation, setDesignation] = useState('');
  const [department, setDepartment] = useState('');
  const [officeLocation, setOfficeLocation] = useState('');
  const [stateVal, setStateVal] = useState('');
  const [districtVal, setDistrictVal] = useState('');
  const [jurisdictionArea, setJurisdictionArea] = useState('');
  const [employeeId, setEmployeeId] = useState('');
  const [applicantNotes, setApplicantNotes] = useState('');

  const [officialIdCard, setOfficialIdCard] = useState(null);
  const [employmentProof, setEmploymentProof] = useState(null);
  const [authorizationLetter, setAuthorizationLetter] = useState(null);
  const [consentChecked, setConsentChecked] = useState(false);

  const [submitting, setSubmitting] = useState(false);
  const [uploadStage, setUploadStage] = useState('');
  const [error, setError] = useState('');
  const [submittedApp, setSubmittedApp] = useState(null);

  const validateFile = (file, label) => {
    if (!file) return `${label} is required.`;
    if (file.size > MAX_FILE_BYTES) {
      return `${label} exceeds the 5 MB maximum limit.`;
    }
    if (file.type && !ALLOWED_MIME_TYPES.has(file.type.toLowerCase())) {
      return `${label} must be a PDF, JPEG, PNG, or WebP file.`;
    }
    return '';
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');

    if (!consentChecked) {
      setError('You must confirm the official declaration and document verification consent.');
      return;
    }

    if (!isAuthenticated) {
      if (password.length < 8) {
        setError('Password must be at least 8 characters with uppercase, lowercase, and a number.');
        return;
      }
      if (password !== confirmPassword) {
        setError('Passwords do not match.');
        return;
      }
    }

    const idErr = validateFile(officialIdCard, 'Official ID card');
    if (idErr) {
      setError(idErr);
      return;
    }
    const empErr = validateFile(employmentProof, 'Government employment / appointment proof');
    if (empErr) {
      setError(empErr);
      return;
    }
    if (authorizationLetter) {
      const authErr = validateFile(authorizationLetter, 'Authorization letter');
      if (authErr) {
        setError(authErr);
        return;
      }
    }

    const formData = new FormData();
    formData.append('full_name', fullName.trim());
    formData.append('official_email', officialEmail.trim());
    if (!isAuthenticated) {
      formData.append('password', password);
    }
    formData.append('contact_number', contactNumber.trim());
    formData.append('designation', designation.trim());
    formData.append('department', department.trim());
    formData.append('office_location', officeLocation.trim());
    formData.append('state', stateVal.trim());
    formData.append('district', districtVal.trim());
    formData.append('jurisdiction_area', jurisdictionArea.trim());
    if (employeeId.trim()) formData.append('employee_id', employeeId.trim());
    if (applicantNotes.trim()) formData.append('applicant_notes', applicantNotes.trim());
    formData.append('official_id_card', officialIdCard);
    formData.append('employment_proof', employmentProof);
    if (authorizationLetter) {
      formData.append('authorization_letter', authorizationLetter);
    }

    setSubmitting(true);
    setUploadStage('Validating and securely uploading verification documents...');
    try {
      const res = await submitOfficerApplicationRequest(formData);
      setSubmittedApp(res);
      setUploadStage('');
    } catch (err) {
      setError(err.message || 'Unable to submit officer verification application.');
      setUploadStage('');
    } finally {
      setSubmitting(false);
    }
  };

  if (submittedApp) {
    return (
      <PageContainer style={{ paddingTop: '48px', paddingBottom: '64px', maxWidth: '720px' }}>
        <Card elevated>
          <CardBody style={{ padding: '36px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '12px', marginBottom: '16px' }}>
              <span
                style={{
                  width: '44px',
                  height: '44px',
                  borderRadius: '12px',
                  background: 'var(--us-color-soft-mint)',
                  color: 'var(--us-color-deep-teal)',
                  display: 'inline-flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                }}
              >
                <CheckCircle2 size={22} />
              </span>
              <div>
                <Badge variant="warning">Pending Administrator Approval</Badge>
                <h1 style={{ margin: '4px 0 0', fontSize: '1.5rem', fontWeight: 800 }}>
                  Officer Verification Application Received
                </h1>
              </div>
            </div>

            <p style={{ color: 'var(--us-text-secondary)', fontSize: '0.94rem', marginBottom: '20px' }}>
              Your verification documents have been stored privately for administrator review.
              Government workspace privileges are <strong>not granted</strong> until an authorized
              administrator reviews and approves your application and you complete TOTP MFA setup.
            </p>

            <div
              style={{
                padding: '18px',
                borderRadius: '12px',
                background: 'var(--us-color-bg)',
                border: '1px solid var(--us-border)',
                display: 'grid',
                gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))',
                gap: '14px',
                marginBottom: '24px',
              }}
            >
              <div>
                <div className="us-metric-label">Application Reference</div>
                <div style={{ fontFamily: 'var(--us-font-mono)', fontWeight: 700, fontSize: '1rem', marginTop: '4px' }}>
                  {submittedApp.application_reference}
                </div>
              </div>
              <div>
                <div className="us-metric-label">Current Status</div>
                <div style={{ fontWeight: 700, marginTop: '4px' }}>{submittedApp.status}</div>
              </div>
              <div>
                <div className="us-metric-label">Jurisdiction</div>
                <div style={{ fontWeight: 600, marginTop: '4px' }}>
                  {submittedApp.district}, {submittedApp.state}
                </div>
              </div>
            </div>

            <div style={{ display: 'flex', gap: '12px', flexWrap: 'wrap' }}>
              <Button variant="primary" onClick={() => navigate('/official/login')}>
                Sign In to Track Status
              </Button>
              <Button variant="secondary" onClick={() => navigate('/')}>
                Return to Public Portal
              </Button>
            </div>
          </CardBody>
        </Card>
      </PageContainer>
    );
  }

  return (
    <div style={{ padding: '40px 0 64px' }}>
      <PageContainer style={{ maxWidth: '880px' }}>
        <div className="us-page-banner" style={{ marginBottom: '28px' }}>
          <div>
            <div className="us-section__eyebrow">Government Officer Verification</div>
            <h1 className="us-section__title">Apply for Government Official Access</h1>
            <p className="us-section__subtitle">
              Authorized public infrastructure officers may submit official employment credentials
              for human administrator review. Public citizens do not need an officer account to
              explore projects.
            </p>
          </div>
        </div>

        {/* Document handling notice */}
        <div
          style={{
            display: 'flex',
            gap: '12px',
            padding: '14px 18px',
            borderRadius: '12px',
            background: 'var(--us-color-soft-mint)',
            border: '1px solid var(--us-color-mint-accent)',
            color: 'var(--us-color-deep-teal)',
            fontSize: '0.86rem',
            marginBottom: '24px',
          }}
        >
          <Info size={18} style={{ flexShrink: 0, marginTop: '2px' }} />
          <div>
            <strong>How verification works:</strong> Submitted identity documents are stored in an
            isolated private directory inaccessible to public APIs and viewable only by authorized
            administrators. Upon approval, mandatory TOTP multi-factor authentication is required
            before entering the government workspace.
          </div>
        </div>

        {error && (
          <div
            role="alert"
            style={{
              padding: '12px 16px',
              borderRadius: '12px',
              background: '#fef2f2',
              border: '1px solid #fecaca',
              color: '#b91c1c',
              fontSize: '0.88rem',
              marginBottom: '20px',
              display: 'flex',
              gap: '10px',
              alignItems: 'flex-start',
            }}
          >
            <AlertCircle size={18} style={{ flexShrink: 0, marginTop: '2px' }} />
            <span>{error}</span>
          </div>
        )}

        <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
          {/* Section 1: Personal & Account Information */}
          <Card>
            <CardHeader>
              <CardTitle>1. Personal & Official Account Details</CardTitle>
            </CardHeader>
            <CardBody style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
              <div className="us-grid-2">
                <Input
                  label="Full Legal Name"
                  required
                  placeholder="e.g. Rajesh Kumar Sharma"
                  value={fullName}
                  onChange={(e) => setFullName(e.target.value)}
                />
                <Input
                  label="Official Email Address"
                  type="email"
                  required
                  placeholder="officer.name@gov.in"
                  value={officialEmail}
                  onChange={(e) => setOfficialEmail(e.target.value)}
                />
                <Input
                  label="Official Contact Number"
                  type="tel"
                  required
                  placeholder="+91 98XXXXXXXX"
                  value={contactNumber}
                  onChange={(e) => setContactNumber(e.target.value)}
                />
                <Input
                  label="Employee / Officer Identifier (Optional)"
                  placeholder="e.g. PWD-MH-4082"
                  value={employeeId}
                  onChange={(e) => setEmployeeId(e.target.value)}
                />
              </div>

              {!isAuthenticated && (
                <div className="us-grid-2" style={{ paddingTop: '8px', borderTop: '1px solid var(--us-border)' }}>
                  <Input
                    label="Account Password"
                    type="password"
                    required
                    autoComplete="new-password"
                    placeholder="Minimum 8 chars (upper, lower, digit)"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                  />
                  <Input
                    label="Confirm Password"
                    type="password"
                    required
                    autoComplete="new-password"
                    placeholder="Re-enter password"
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                  />
                </div>
              )}
            </CardBody>
          </Card>

          {/* Section 2: Department & Jurisdiction */}
          <Card>
            <CardHeader>
              <CardTitle>2. Department & Administrative Jurisdiction</CardTitle>
            </CardHeader>
            <CardBody style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
              <div className="us-grid-2">
                <Input
                  label="Designation"
                  required
                  placeholder="e.g. Executive Engineer"
                  value={designation}
                  onChange={(e) => setDesignation(e.target.value)}
                />
                <Input
                  label="Department / Government Organization"
                  required
                  placeholder="e.g. Public Works Department"
                  value={department}
                  onChange={(e) => setDepartment(e.target.value)}
                />
                <Input
                  label="Office Location"
                  required
                  placeholder="e.g. Collectorate Complex, Civil Lines"
                  value={officeLocation}
                  onChange={(e) => setOfficeLocation(e.target.value)}
                />
                <Input
                  label="Assigned Jurisdiction Area"
                  required
                  placeholder="e.g. Pune Urban Subdivision"
                  value={jurisdictionArea}
                  onChange={(e) => setJurisdictionArea(e.target.value)}
                />
                <Input
                  label="State"
                  required
                  placeholder="e.g. Maharashtra"
                  value={stateVal}
                  onChange={(e) => setStateVal(e.target.value)}
                />
                <Input
                  label="District"
                  required
                  placeholder="e.g. Pune"
                  value={districtVal}
                  onChange={(e) => setDistrictVal(e.target.value)}
                />
              </div>

              <div className="us-field">
                <label htmlFor="applicant-notes" className="us-field__label">
                  Additional Verification Context (Optional)
                </label>
                <textarea
                  id="applicant-notes"
                  rows={3}
                  className="us-input"
                  style={{ height: 'auto', paddingTop: '10px', paddingBottom: '10px' }}
                  placeholder="Optional reference to MPLADS or public works oversight responsibilities..."
                  value={applicantNotes}
                  onChange={(e) => setApplicantNotes(e.target.value)}
                />
              </div>
            </CardBody>
          </Card>

          {/* Section 3: Private Verification Documents */}
          <Card>
            <CardHeader>
              <CardTitle>3. Private Verification Documents (PDF, JPEG, PNG, or WebP — Max 5 MB each)</CardTitle>
            </CardHeader>
            <CardBody style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
              <div className="us-field">
                <label htmlFor="doc-id-card" className="us-field__label">
                  Official Government Identity Card <span className="us-field__required">*</span>
                </label>
                <input
                  id="doc-id-card"
                  type="file"
                  required
                  accept=".pdf,.jpg,.jpeg,.png,.webp"
                  className="us-input"
                  style={{ paddingTop: '8px' }}
                  onChange={(e) => setOfficialIdCard(e.target.files?.[0] || null)}
                />
              </div>

              <div className="us-field">
                <label htmlFor="doc-employment" className="us-field__label">
                  Government Employment or Appointment Proof <span className="us-field__required">*</span>
                </label>
                <input
                  id="doc-employment"
                  type="file"
                  required
                  accept=".pdf,.jpg,.jpeg,.png,.webp"
                  className="us-input"
                  style={{ paddingTop: '8px' }}
                  onChange={(e) => setEmploymentProof(e.target.files?.[0] || null)}
                />
              </div>

              <div className="us-field">
                <label htmlFor="doc-auth-letter" className="us-field__label">
                  Department Authorization Letter (Optional)
                </label>
                <input
                  id="doc-auth-letter"
                  type="file"
                  accept=".pdf,.jpg,.jpeg,.png,.webp"
                  className="us-input"
                  style={{ paddingTop: '8px' }}
                  onChange={(e) => setAuthorizationLetter(e.target.files?.[0] || null)}
                />
              </div>
            </CardBody>
          </Card>

          {/* Section 4: Declaration & Submit */}
          <Card>
            <CardBody style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
              <label
                style={{
                  display: 'flex',
                  alignItems: 'flex-start',
                  gap: '10px',
                  fontSize: '0.88rem',
                  color: 'var(--us-text-primary)',
                  cursor: 'pointer',
                }}
              >
                <input
                  type="checkbox"
                  checked={consentChecked}
                  onChange={(e) => setConsentChecked(e.target.checked)}
                  style={{ marginTop: '4px' }}
                />
                <span>
                  I declare that the submitted information and documents are authentic official
                  records. I understand my application requires human administrator review, that my
                  verification documents are stored privately for review and audit purposes, and
                  that government workspace access is subject to approval and mandatory TOTP MFA.
                </span>
              </label>

              {uploadStage && (
                <div
                  role="status"
                  style={{
                    fontSize: '0.84rem',
                    color: 'var(--us-color-deep-teal)',
                    display: 'flex',
                    alignItems: 'center',
                    gap: '8px',
                  }}
                >
                  <FileCheck size={16} />
                  <span>{uploadStage}</span>
                </div>
              )}

              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '12px' }}>
                <div style={{ fontSize: '0.84rem', color: 'var(--us-text-secondary)' }}>
                  Already submitted an application?{' '}
                  <Link to="/official/login" style={{ color: 'var(--us-color-deep-teal)', fontWeight: 600 }}>
                    Sign in to check status
                  </Link>
                </div>
                <Button
                  type="submit"
                  variant="primary"
                  size="lg"
                  loading={submitting}
                  leftIcon={<ShieldCheck size={17} />}
                >
                  Submit Verification Application
                </Button>
              </div>
            </CardBody>
          </Card>
        </form>

        <div style={{ marginTop: '16px', textAlign: 'center', fontSize: '0.82rem', color: 'var(--us-text-secondary)' }}>
          <Lock size={13} style={{ verticalAlign: 'middle', marginRight: '5px' }} />
          Looking to browse as a citizen instead?{' '}
          <Link to="/projects" style={{ color: 'var(--us-color-deep-teal)', fontWeight: 600 }}>
            Explore Public Projects without an account
          </Link>
        </div>
      </PageContainer>
    </div>
  );
}
