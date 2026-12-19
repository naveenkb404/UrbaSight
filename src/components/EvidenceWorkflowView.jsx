import React, { useEffect, useState } from 'react';
import {
  AlertCircle,
  AlertTriangle,
  Camera,
  Check,
  CheckCircle2,
  Eye,
  FileCheck,
  FileText,
  GitCompare,
  Info,
  RefreshCw,
  ShieldCheck,
  Sparkles,
} from './Icons';
import { INVESTIGATION_WORKFLOW_STEPS } from '../data/mockData';
import {
  analyzeEvidenceItem,
  archiveEvidenceItem,
  fetchEvidenceAnalysis,
  fetchEvidenceFileBlobUrl,
  fetchEvidenceReviewHistory,
  fetchProjectProgressComparison,
  fetchProjectVisionSummary,
  submitEvidenceReview,
  uploadProjectEvidence,
} from '../api/evidenceClient';

const EVIDENCE_TYPES = [
  { value: 'progress_photo', label: 'Progress Photo' },
  { value: 'construction_photo', label: 'Construction Photo' },
  { value: 'infrastructure_photo', label: 'Infrastructure Photo' },
  { value: 'before_photo', label: 'Before Photo' },
  { value: 'after_photo', label: 'After Photo' },
  { value: 'completion_photo', label: 'Completion Photo' },
  { value: 'supporting_document', label: 'Supporting Document (PDF)' },
];

const REVIEW_DECISIONS = [
  { value: 'VERIFIED', label: 'Verified (Human Approved)', color: '#34d399' },
  { value: 'NEEDS_FOLLOW_UP', label: 'Needs Follow-Up Inspection', color: '#fbbf24' },
  { value: 'REJECTED', label: 'Rejected / Unacceptable', color: '#fb7185' },
];

function formatBytes(bytes) {
  if (!bytes && bytes !== 0) return '—';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

function formatDateTime(value) {
  if (!value) return '—';
  try {
    return new Date(value).toLocaleString();
  } catch {
    return String(value);
  }
}

function getStatusColor(status) {
  switch (status) {
    case 'VERIFIED':
    case 'GOOD':
    case 'ANALYZED':
    case 'CONSISTENT_WITH_REPORTED_PROGRESS':
      return { bg: 'rgba(16, 185, 129, 0.16)', border: 'rgba(16, 185, 129, 0.4)', text: '#34d399' };
    case 'ACCEPTABLE':
    case 'NEEDS_FOLLOW_UP':
    case 'REQUIRES_HUMAN_REVIEW':
    case 'PENDING_REVIEW':
    case 'VALIDATED':
    case 'PROCESSING':
      return { bg: 'rgba(245, 158, 11, 0.16)', border: 'rgba(245, 158, 11, 0.4)', text: '#fbbf24' };
    case 'REJECTED':
    case 'LOW_QUALITY':
    case 'UNUSABLE':
    case 'FAILED':
    case 'POTENTIAL_INCONSISTENCY':
    case 'HIGH':
      return { bg: 'rgba(244, 63, 94, 0.16)', border: 'rgba(244, 63, 94, 0.4)', text: '#fb7185' };
    default:
      return { bg: 'rgba(0, 242, 254, 0.12)', border: 'rgba(0, 242, 254, 0.35)', text: '#00f2fe' };
  }
}

function StatusPill({ label }) {
  const style = getStatusColor(label);
  return (
    <span
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        padding: '2px 8px',
        borderRadius: '999px',
        fontSize: '0.68rem',
        fontFamily: 'var(--font-mono)',
        fontWeight: 700,
        background: style.bg,
        border: `1px solid ${style.border}`,
        color: style.text,
        whiteSpace: 'nowrap',
      }}
    >
      {label}
    </span>
  );
}

export const EvidenceWorkflowView = ({
  projects = [],
  selectedProject,
  setSelectedProject,
  setActiveView,
  authToken = null,
  authUser = null,
}) => {
  const liveProjects = projects.filter((p) => Boolean(p?.dbId));
  const activeProject =
    selectedProject?.dbId
      ? selectedProject
      : liveProjects.length > 0
      ? liveProjects[0]
      : null;

  const projectDbId = activeProject?.dbId || null;

  const [currentStep, setCurrentStep] = useState(1);
  const [reloadKey, setReloadKey] = useState(0);

  // Project-level VisionVerify state
  const [summary, setSummary] = useState(null);
  const [comparison, setComparison] = useState(null);
  const [loadingProjectData, setLoadingProjectData] = useState(Boolean(authToken && projectDbId));
  const [projectError, setProjectError] = useState('');

  // Selected evidence item state
  const [selectedEvidenceId, setSelectedEvidenceId] = useState(null);
  const [analysis, setAnalysis] = useState(null);
  const [analysisLoading, setAnalysisLoading] = useState(false);
  const [analysisError, setAnalysisError] = useState('');
  const [reviewHistory, setReviewHistory] = useState([]);

  // Secure authenticated preview blob state
  const [previewState, setPreviewState] = useState({
    evidenceId: null,
    url: null,
    mimeType: null,
    loading: false,
    error: '',
  });

  // Upload form state
  const [uploadFile, setUploadFile] = useState(null);
  const [uploadType, setUploadType] = useState('progress_photo');
  const [uploadTitle, setUploadTitle] = useState('');
  const [uploadNotes, setUploadNotes] = useState('');
  const [uploading, setUploading] = useState(false);
  const [uploadError, setUploadError] = useState('');
  const [uploadSuccess, setUploadSuccess] = useState('');

  // Action states (analyze / archive / review)
  const [analyzingId, setAnalyzingId] = useState(null);
  const [archivingId, setArchivingId] = useState(null);
  const [reviewDecision, setReviewDecision] = useState('VERIFIED');
  const [reviewNotes, setReviewNotes] = useState('');
  const [submittingReview, setSubmittingReview] = useState(false);
  const [reviewFeedback, setReviewFeedback] = useState({ type: '', message: '' });

  // Fetch project vision summary + progress comparison
  useEffect(() => {
    if (!authToken || !projectDbId) return;
    let cancelled = false;

    Promise.all([
      fetchProjectVisionSummary(authToken, projectDbId),
      fetchProjectProgressComparison(authToken, projectDbId),
    ])
      .then(([summaryRes, comparisonRes]) => {
        if (cancelled) return;
        setSummary(summaryRes);
        setComparison(comparisonRes);
        setProjectError('');

        const items = summaryRes.evidence_items || [];
        setSelectedEvidenceId((prev) => {
          if (prev && items.some((item) => item.id === prev)) return prev;
          return items.length > 0 ? items[0].id : null;
        });

        if (summaryRes.verified_count > 0) setCurrentStep(5);
        else if (summaryRes.analyzed_count > 0) setCurrentStep(4);
        else if (summaryRes.total_evidence > 0) setCurrentStep(3);
        else setCurrentStep(1);
      })
      .catch((err) => {
        if (cancelled) return;
        setProjectError(err.message || 'Unable to load project evidence data.');
        setSummary(null);
        setComparison(null);
      })
      .finally(() => {
        if (!cancelled) setLoadingProjectData(false);
      });

    return () => {
      cancelled = true;
    };
  }, [authToken, projectDbId, reloadKey]);

  // Fetch analysis + review history when selected evidence changes
  useEffect(() => {
    if (!authToken || !selectedEvidenceId) return;
    let cancelled = false;

    Promise.allSettled([
      fetchEvidenceAnalysis(authToken, selectedEvidenceId),
      fetchEvidenceReviewHistory(authToken, selectedEvidenceId),
    ])
      .then(([analysisResult, reviewsResult]) => {
        if (cancelled) return;

        if (analysisResult.status === 'fulfilled') {
          setAnalysis(analysisResult.value);
          setAnalysisError('');
        } else {
          setAnalysis(null);
          const err = analysisResult.reason;
          if (err?.status !== 404) {
            setAnalysisError(err?.message || 'Unable to fetch analysis.');
          } else {
            setAnalysisError('');
          }
        }

        if (reviewsResult.status === 'fulfilled') {
          setReviewHistory(reviewsResult.value || []);
        } else {
          setReviewHistory([]);
        }
      })
      .finally(() => {
        if (!cancelled) setAnalysisLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [authToken, selectedEvidenceId, reloadKey]);

  // Cleanup object URL on unmount or replacement
  useEffect(() => {
    return () => {
      if (previewState.url) {
        URL.revokeObjectURL(previewState.url);
      }
    };
  }, [previewState.url]);

  const evidenceItems = summary?.evidence_items || [];
  const selectedEvidence =
    evidenceItems.find((item) => item.id === selectedEvidenceId) || null;

  const triggerReload = () => {
    setLoadingProjectData(true);
    setReloadKey((k) => k + 1);
  };

  const handleSelectProject = (proj) => {
    if (previewState.url) URL.revokeObjectURL(previewState.url);
    setPreviewState({ evidenceId: null, url: null, mimeType: null, loading: false, error: '' });
    setSelectedProject(proj);
    setSelectedEvidenceId(null);
    setAnalysis(null);
    setReviewHistory([]);
    setReviewFeedback({ type: '', message: '' });
    setUploadSuccess('');
    setUploadError('');
    setLoadingProjectData(Boolean(authToken && proj?.dbId));
  };

  const handleSelectEvidence = (item) => {
    if (item.id === selectedEvidenceId) return;
    if (previewState.url) URL.revokeObjectURL(previewState.url);
    setPreviewState({ evidenceId: null, url: null, mimeType: null, loading: false, error: '' });
    setSelectedEvidenceId(item.id);
    setAnalysis(null);
    setAnalysisError('');
    setAnalysisLoading(true);
    setReviewFeedback({ type: '', message: '' });
  };

  const handleUploadSubmit = async (e) => {
    e.preventDefault();
    if (!authToken || !projectDbId) return;
    if (!uploadFile) {
      setUploadError('Please select a JPEG, PNG, WEBP image or PDF document to upload.');
      return;
    }
    if (uploadFile.size > 10 * 1024 * 1024) {
      setUploadError('File exceeds the 10 MB upload limit.');
      return;
    }

    setUploading(true);
    setUploadError('');
    setUploadSuccess('');

    try {
      const created = await uploadProjectEvidence(authToken, projectDbId, {
        file: uploadFile,
        evidenceType: uploadType,
        title: uploadTitle,
        notes: uploadNotes,
      });
      setUploadFile(null);
      setUploadTitle('');
      setUploadNotes('');
      setUploadSuccess(
        `Uploaded "${created.title || created.original_filename}" (${created.evidence_uid}). Run VisionVerify AI to analyze.`
      );
      setSelectedEvidenceId(created.id);
      setAnalysis(null);
      setAnalysisLoading(true);
      setLoadingProjectData(true);
      setReloadKey((k) => k + 1);
    } catch (err) {
      setUploadError(err.message || 'Evidence upload failed.');
    } finally {
      setUploading(false);
    }
  };

  const handleRunAnalysis = async (evidenceId) => {
    if (!authToken) return;
    setAnalyzingId(evidenceId);
    setAnalysisError('');
    setReviewFeedback({ type: '', message: '' });

    try {
      const result = await analyzeEvidenceItem(authToken, evidenceId);
      setSelectedEvidenceId(evidenceId);
      setAnalysis(result);
      setLoadingProjectData(true);
      setReloadKey((k) => k + 1);
    } catch (err) {
      setAnalysisError(err.message || 'VisionVerify analysis failed.');
    } finally {
      setAnalyzingId(null);
    }
  };

  const handleLoadPreview = async (evidenceId) => {
    if (!authToken) return;
    if (previewState.url) URL.revokeObjectURL(previewState.url);
    setPreviewState({ evidenceId, url: null, mimeType: null, loading: true, error: '' });
    try {
      const result = await fetchEvidenceFileBlobUrl(authToken, evidenceId);
      setPreviewState({
        evidenceId,
        url: result.url,
        mimeType: result.mimeType,
        loading: false,
        error: '',
      });
    } catch (err) {
      setPreviewState({
        evidenceId,
        url: null,
        mimeType: null,
        loading: false,
        error: err.message || 'Failed to load secure evidence preview.',
      });
    }
  };

  const handleArchiveEvidence = async (item) => {
    if (!authToken) return;
    setArchivingId(item.id);
    try {
      await archiveEvidenceItem(authToken, item.id);
      if (selectedEvidenceId === item.id) {
        setSelectedEvidenceId(null);
        setAnalysis(null);
        setReviewHistory([]);
      }
      setLoadingProjectData(true);
      setReloadKey((k) => k + 1);
    } catch (err) {
      setProjectError(err.message || 'Unable to archive evidence item.');
    } finally {
      setArchivingId(null);
    }
  };

  const handleSubmitReview = async (e) => {
    e.preventDefault();
    if (!authToken || !selectedEvidence) return;
    if (reviewNotes.trim().length < 5) {
      setReviewFeedback({
        type: 'error',
        message: 'Please enter at least 5 characters of human verification notes.',
      });
      return;
    }

    setSubmittingReview(true);
    setReviewFeedback({ type: '', message: '' });
    try {
      const saved = await submitEvidenceReview(authToken, selectedEvidence.id, {
        decision: reviewDecision,
        reviewNotes: reviewNotes.trim(),
      });
      setReviewNotes('');
      setReviewFeedback({
        type: 'success',
        message: `Human review recorded: ${saved.decision} (${formatDateTime(saved.reviewed_at)}).`,
      });
      setLoadingProjectData(true);
      setReloadKey((k) => k + 1);
    } catch (err) {
      setReviewFeedback({
        type: 'error',
        message: err.message || 'Unable to submit review.',
      });
    } finally {
      setSubmittingReview(false);
    }
  };

  const canArchive = (item) => {
    if (!authUser) return false;
    return authUser.role === 'admin' || item.submitted_by_user_id === authUser.id;
  };

  return (
    <div className="view-container">
      {/* Header */}
      <div className="view-header-section">
        <div className="view-title-group">
          <h2 className="view-heading">VisionVerify AI & Evidence Governance Workflow</h2>
          <p className="view-subheading">
            Authenticated evidence submission, deterministic image quality & EXIF inspection, ProjectPulse comparison, and human auditor sign-off.
          </p>
        </div>

        <div className="view-header-actions">
          <button
            type="button"
            className="action-btn-secondary"
            onClick={triggerReload}
            disabled={loadingProjectData || !projectDbId}
          >
            <RefreshCw size={15} />
            <span>Refresh Evidence</span>
          </button>
          <button
            type="button"
            className="action-btn-secondary"
            onClick={() => setActiveView('projectpulse')}
          >
            <FileText size={15} />
            <span>Open ProjectPulse AI</span>
          </button>
        </div>
      </div>

      {/* Project Selector Bar */}
      <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
        <span
          style={{
            fontSize: '0.75rem',
            color: 'var(--text-tertiary)',
            textTransform: 'uppercase',
            letterSpacing: '0.08em',
            fontWeight: 600,
          }}
        >
          Inspection Target:
        </span>
        {liveProjects.length === 0 ? (
          <span style={{ fontSize: '0.82rem', color: 'var(--text-secondary)' }}>
            No persisted PostgreSQL projects available yet.
          </span>
        ) : (
          liveProjects.map((proj) => (
            <button
              type="button"
              key={proj.dbId}
              className={`switcher-pill-btn ${activeProject?.dbId === proj.dbId ? 'active' : ''}`}
              onClick={() => handleSelectProject(proj)}
            >
              {proj.shortId}
            </button>
          ))
        )}
      </div>

      {/* 5-Step Workflow Pipeline Tracker */}
      <div className="workflow-stepper-track">
        {INVESTIGATION_WORKFLOW_STEPS.map((step) => {
          const isActive = step.stepNumber === currentStep;
          const isDone = step.stepNumber < currentStep;

          return (
            <div
              key={step.stepNumber}
              className={`stepper-step-card ${isActive ? 'active' : ''}`}
              style={{ cursor: 'pointer' }}
              onClick={() => setCurrentStep(step.stepNumber)}
            >
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                <div className="stepper-step-num">
                  {isDone ? <Check size={13} color="#ffffff" /> : step.stepNumber}
                </div>
                <span
                  style={{
                    fontSize: '0.68rem',
                    color: isActive ? 'var(--accent-cyan)' : 'var(--text-tertiary)',
                    fontFamily: 'var(--font-mono)',
                    fontWeight: 700,
                  }}
                >
                  {step.badge}
                </span>
              </div>

              <div
                style={{
                  fontSize: '0.88rem',
                  fontWeight: 700,
                  color: isActive ? '#ffffff' : 'var(--text-secondary)',
                  marginTop: '4px',
                }}
              >
                {step.title}
              </div>

              <p style={{ fontSize: '0.74rem', color: 'var(--text-tertiary)', lineHeight: 1.4 }}>
                {step.description}
              </p>
            </div>
          );
        })}
      </div>

      {/* Guard: No Live Project */}
      {!activeProject ? (
        <div className="glass-panel" style={{ padding: '28px', textAlign: 'center' }}>
          <AlertCircle size={28} color="var(--accent-amber)" style={{ marginBottom: '10px' }} />
          <h3 style={{ color: '#ffffff', marginBottom: '8px' }}>No Persisted Project Selected</h3>
          <p style={{ fontSize: '0.86rem', color: 'var(--text-secondary)', maxWidth: '540px', margin: '0 auto 16px' }}>
            Evidence records are bound to persistent PostgreSQL projects. Create or select a project in the Admin Panel first to upload photographs and run VisionVerify AI.
          </p>
          {authUser?.role === 'admin' && (
            <button
              type="button"
              className="action-btn-primary"
              onClick={() => setActiveView('admin_panel')}
            >
              <span>Open Admin Panel</span>
            </button>
          )}
        </div>
      ) : (
        <>
          {/* Error Banner */}
          {projectError && (
            <div
              className="glass-panel"
              style={{
                borderColor: 'rgba(244, 63, 94, 0.45)',
                background: 'rgba(244, 63, 94, 0.1)',
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
                gap: '12px',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: '10px', color: '#fda4af' }}>
                <AlertTriangle size={18} />
                <span style={{ fontSize: '0.84rem' }}>{projectError}</span>
              </div>
              <button type="button" className="action-btn-secondary" onClick={triggerReload}>
                Retry
              </button>
            </div>
          )}

          {/* Top KPI Summary Strip */}
          {summary && (
            <div
              style={{
                display: 'grid',
                gridTemplateColumns: 'repeat(auto-fit, minmax(175px, 1fr))',
                gap: '14px',
              }}
            >
              <div className="glass-panel" style={{ padding: '14px 16px' }}>
                <span className="metric-label">TOTAL EVIDENCE</span>
                <div style={{ fontSize: '1.5rem', fontWeight: 700, color: '#ffffff', marginTop: '4px' }}>
                  {summary.total_evidence}
                </div>
                <span style={{ fontSize: '0.72rem', color: 'var(--text-tertiary)' }}>
                  Analyzed: {summary.analyzed_count}
                </span>
              </div>

              <div className="glass-panel" style={{ padding: '14px 16px' }}>
                <span className="metric-label">HUMAN VERIFIED</span>
                <div style={{ fontSize: '1.5rem', fontWeight: 700, color: '#34d399', marginTop: '4px' }}>
                  {summary.verified_count}
                </div>
                <span style={{ fontSize: '0.72rem', color: 'var(--text-tertiary)' }}>
                  Pending Review: {summary.pending_review_count}
                </span>
              </div>

              <div className="glass-panel" style={{ padding: '14px 16px' }}>
                <span className="metric-label">QUALITY / SIMILARITY FLAGS</span>
                <div style={{ fontSize: '1.5rem', fontWeight: 700, color: '#fbbf24', marginTop: '4px' }}>
                  {summary.low_quality_or_unusable_count + summary.duplicate_or_similar_count}
                </div>
                <span style={{ fontSize: '0.72rem', color: 'var(--text-tertiary)' }}>
                  Low Quality: {summary.low_quality_or_unusable_count} • Similar: {summary.duplicate_or_similar_count}
                </span>
              </div>

              <div className="glass-panel" style={{ padding: '14px 16px' }}>
                <span className="metric-label">PROGRESS CONSISTENCY</span>
                <div style={{ marginTop: '8px' }}>
                  <StatusPill label={comparison?.consistency_status || 'INSUFFICIENT_EVIDENCE'} />
                </div>
                <span style={{ fontSize: '0.72rem', color: 'var(--text-tertiary)', display: 'block', marginTop: '6px' }}>
                  Reported: {comparison ? `${Number(comparison.reported_progress).toFixed(0)}%` : '—'}
                </span>
              </div>
            </div>
          )}

          {/* Main 2-Column Workspace */}
          <div style={{ display: 'grid', gridTemplateColumns: '1.15fr 1fr', gap: '24px', alignItems: 'start' }}>
            {/* LEFT COLUMN: Upload Form + Evidence Vault + Progress Comparison */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: '18px' }}>
              {/* Evidence Upload Panel */}
              <div className="glass-panel">
                <div className="glass-panel-header">
                  <div className="panel-title">
                    <Camera size={18} color="var(--accent-cyan)" />
                    <span>Submit Project Evidence ({activeProject.shortId})</span>
                  </div>
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.7rem', color: 'var(--text-tertiary)' }}>
                    JPEG / PNG / WEBP / PDF • MAX 10 MB
                  </span>
                </div>

                <form onSubmit={handleUploadSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '12px' }}>
                    <label style={{ display: 'flex', flexDirection: 'column', gap: '6px', fontSize: '0.78rem', color: 'var(--text-secondary)' }}>
                      <span>Evidence File *</span>
                      <input
                        type="file"
                        accept=".jpg,.jpeg,.png,.webp,.pdf,image/jpeg,image/png,image/webp,application/pdf"
                        onChange={(e) => {
                          setUploadFile(e.target.files?.[0] || null);
                          setUploadError('');
                        }}
                        style={{
                          padding: '8px',
                          borderRadius: '8px',
                          background: 'rgba(8, 17, 30, 0.85)',
                          border: '1px solid var(--border-medium)',
                          color: '#ffffff',
                          fontSize: '0.78rem',
                        }}
                      />
                    </label>

                    <label style={{ display: 'flex', flexDirection: 'column', gap: '6px', fontSize: '0.78rem', color: 'var(--text-secondary)' }}>
                      <span>Evidence Type</span>
                      <select
                        value={uploadType}
                        onChange={(e) => setUploadType(e.target.value)}
                        style={{
                          padding: '9px 10px',
                          borderRadius: '8px',
                          background: 'rgba(8, 17, 30, 0.9)',
                          border: '1px solid var(--border-medium)',
                          color: '#ffffff',
                          fontSize: '0.82rem',
                        }}
                      >
                        {EVIDENCE_TYPES.map((t) => (
                          <option key={t.value} value={t.value}>
                            {t.label}
                          </option>
                        ))}
                      </select>
                    </label>
                  </div>

                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '12px' }}>
                    <label style={{ display: 'flex', flexDirection: 'column', gap: '6px', fontSize: '0.78rem', color: 'var(--text-secondary)' }}>
                      <span>Title (Optional)</span>
                      <input
                        type="text"
                        value={uploadTitle}
                        onChange={(e) => setUploadTitle(e.target.value)}
                        placeholder="e.g., Chainage 0+400 Sub-Base Laying"
                        maxLength={255}
                        style={{
                          padding: '9px 10px',
                          borderRadius: '8px',
                          background: 'rgba(8, 17, 30, 0.85)',
                          border: '1px solid var(--border-medium)',
                          color: '#ffffff',
                          fontSize: '0.82rem',
                        }}
                      />
                    </label>

                    <label style={{ display: 'flex', flexDirection: 'column', gap: '6px', fontSize: '0.78rem', color: 'var(--text-secondary)' }}>
                      <span>Field Inspector Notes (Optional)</span>
                      <input
                        type="text"
                        value={uploadNotes}
                        onChange={(e) => setUploadNotes(e.target.value)}
                        placeholder="Capture angle, site observations, milestone reference"
                        maxLength={500}
                        style={{
                          padding: '9px 10px',
                          borderRadius: '8px',
                          background: 'rgba(8, 17, 30, 0.85)',
                          border: '1px solid var(--border-medium)',
                          color: '#ffffff',
                          fontSize: '0.82rem',
                        }}
                      />
                    </label>
                  </div>

                  {uploadError && (
                    <div style={{ fontSize: '0.8rem', color: '#fb7185' }}>{uploadError}</div>
                  )}
                  {uploadSuccess && (
                    <div style={{ fontSize: '0.8rem', color: '#34d399' }}>{uploadSuccess}</div>
                  )}

                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '12px' }}>
                    <span style={{ fontSize: '0.72rem', color: 'var(--text-tertiary)' }}>
                      Files are SHA-256 hashed and stored in isolated server storage. Automated processing never auto-verifies evidence.
                    </span>
                    <button
                      type="submit"
                      className="action-btn-primary"
                      disabled={uploading}
                      style={{ whiteSpace: 'nowrap' }}
                    >
                      <Camera size={15} />
                      <span>{uploading ? 'Uploading...' : 'Upload Evidence'}</span>
                    </button>
                  </div>
                </form>
              </div>

              {/* Evidence Vault List */}
              <div className="glass-panel" style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
                <div className="glass-panel-header">
                  <div className="panel-title">
                    <FileCheck size={18} color="var(--accent-cyan)" />
                    <span>Project Evidence Vault</span>
                  </div>
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.72rem', color: 'var(--accent-cyan)' }}>
                    {evidenceItems.length} ACTIVE ASSETS
                  </span>
                </div>

                {loadingProjectData ? (
                  <div style={{ padding: '20px', textAlign: 'center', color: 'var(--text-secondary)', fontSize: '0.85rem' }}>
                    Loading persisted evidence records...
                  </div>
                ) : evidenceItems.length === 0 ? (
                  <div
                    style={{
                      padding: '24px',
                      textAlign: 'center',
                      borderRadius: '10px',
                      border: '1px dashed var(--border-medium)',
                      color: 'var(--text-secondary)',
                      fontSize: '0.84rem',
                    }}
                  >
                    No evidence uploaded for {activeProject.shortId} yet. Use the form above to submit site photos or supporting documents.
                  </div>
                ) : (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                    {evidenceItems.map((item) => {
                      const isSelected = item.id === selectedEvidenceId;
                      return (
                        <div
                          key={item.id}
                          onClick={() => handleSelectEvidence(item)}
                          style={{
                            background: isSelected ? 'rgba(0, 242, 254, 0.08)' : 'rgba(8, 17, 30, 0.75)',
                            border: isSelected
                              ? '1px solid var(--accent-cyan)'
                              : '1px solid var(--border-medium)',
                            borderRadius: '12px',
                            padding: '14px',
                            cursor: 'pointer',
                            display: 'flex',
                            flexDirection: 'column',
                            gap: '8px',
                          }}
                        >
                          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
                            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
                              <span
                                style={{
                                  fontFamily: 'var(--font-mono)',
                                  fontSize: '0.72rem',
                                  color: 'var(--accent-cyan)',
                                  background: 'rgba(0, 242, 254, 0.1)',
                                  padding: '2px 6px',
                                  borderRadius: '4px',
                                }}
                              >
                                {item.evidence_uid}
                              </span>
                              <span style={{ fontSize: '0.9rem', fontWeight: 700, color: '#ffffff' }}>
                                {item.title || item.original_filename}
                              </span>
                            </div>

                            <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap' }}>
                              <StatusPill label={item.processing_status} />
                              <StatusPill label={item.verification_status} />
                            </div>
                          </div>

                          <div
                            style={{
                              display: 'flex',
                              flexWrap: 'wrap',
                              gap: '12px',
                              fontSize: '0.74rem',
                              color: 'var(--text-secondary)',
                            }}
                          >
                            <span>Type: <strong>{item.evidence_type}</strong></span>
                            <span>Size: {formatBytes(item.file_size_bytes)}</span>
                            <span>SHA-256: <code style={{ color: 'var(--accent-cyan)' }}>{item.sha256_checksum.slice(0, 12)}...</code></span>
                          </div>

                          <div
                            style={{
                              display: 'flex',
                              justifyContent: 'space-between',
                              alignItems: 'center',
                              flexWrap: 'wrap',
                              gap: '8px',
                              fontSize: '0.72rem',
                              color: 'var(--text-tertiary)',
                              borderTop: '1px solid var(--border-subtle)',
                              paddingTop: '8px',
                            }}
                          >
                            <div>
                              <span>Uploaded: {formatDateTime(item.uploaded_at)}</span>
                              {' • '}
                              <span>
                                Capture (EXIF unverified):{' '}
                                {item.capture_timestamp ? formatDateTime(item.capture_timestamp) : 'Not present'}
                              </span>
                            </div>

                            <div style={{ display: 'flex', gap: '8px' }} onClick={(e) => e.stopPropagation()}>
                              <button
                                type="button"
                                className="action-btn-secondary"
                                style={{ padding: '4px 10px', fontSize: '0.74rem' }}
                                disabled={analyzingId === item.id}
                                onClick={() => handleRunAnalysis(item.id)}
                              >
                                <Sparkles size={13} />
                                <span>{analyzingId === item.id ? 'Analyzing...' : 'Run VisionVerify'}</span>
                              </button>

                              <button
                                type="button"
                                className="action-btn-secondary"
                                style={{ padding: '4px 10px', fontSize: '0.74rem' }}
                                onClick={() => {
                                  handleSelectEvidence(item);
                                  handleLoadPreview(item.id);
                                }}
                              >
                                <Eye size={13} />
                                <span>Preview</span>
                              </button>

                              {canArchive(item) && (
                                <button
                                  type="button"
                                  className="action-btn-secondary"
                                  style={{
                                    padding: '4px 10px',
                                    fontSize: '0.74rem',
                                    borderColor: 'rgba(244, 63, 94, 0.4)',
                                    color: '#fda4af',
                                  }}
                                  disabled={archivingId === item.id}
                                  onClick={() => handleArchiveEvidence(item)}
                                >
                                  <span>{archivingId === item.id ? 'Archiving...' : 'Archive'}</span>
                                </button>
                              )}
                            </div>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>

              {/* Reported-vs-Observed Progress Comparison Panel */}
              {comparison && (
                <div className="glass-panel" style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                  <div className="glass-panel-header">
                    <div className="panel-title">
                      <GitCompare size={18} color="var(--accent-amber)" />
                      <span>Reported vs. Observed Progress Comparison</span>
                    </div>
                    <StatusPill label={comparison.consistency_status} />
                  </div>

                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '10px', fontSize: '0.8rem' }}>
                    <div style={{ padding: '10px', borderRadius: '8px', background: 'rgba(8, 17, 30, 0.7)' }}>
                      <span className="metric-label">REPORTED PROGRESS</span>
                      <div style={{ color: '#ffffff', fontWeight: 700, fontSize: '1rem', marginTop: '2px' }}>
                        {Number(comparison.reported_progress).toFixed(1)}%
                      </div>
                    </div>
                    <div style={{ padding: '10px', borderRadius: '8px', background: 'rgba(8, 17, 30, 0.7)' }}>
                      <span className="metric-label">PROJECTPULSE TIMELINE</span>
                      <div style={{ color: 'var(--accent-cyan)', fontWeight: 700, fontSize: '0.88rem', marginTop: '4px' }}>
                        {comparison.pulse_timeline_condition}
                      </div>
                    </div>
                    <div style={{ padding: '10px', borderRadius: '8px', background: 'rgba(8, 17, 30, 0.7)' }}>
                      <span className="metric-label">VERIFIED EVIDENCE</span>
                      <div style={{ color: '#34d399', fontWeight: 700, fontSize: '1rem', marginTop: '2px' }}>
                        {comparison.verified_evidence_count} / {comparison.total_active_evidence}
                      </div>
                    </div>
                  </div>

                  <p style={{ fontSize: '0.82rem', color: 'var(--text-secondary)', lineHeight: 1.55 }}>
                    {comparison.explanation}
                  </p>

                  {summary?.before_after_available && summary?.before_after_comparison && (
                    <div
                      style={{
                        padding: '10px 12px',
                        borderRadius: '8px',
                        background: 'rgba(0, 242, 254, 0.08)',
                        border: '1px solid rgba(0, 242, 254, 0.25)',
                        fontSize: '0.78rem',
                        color: '#e2e8f0',
                      }}
                    >
                      <strong>Before/After Visual Comparison:</strong>{' '}
                      Visual change {summary.before_after_comparison.visual_change_indicator_pct}% (similarity:{' '}
                      {summary.before_after_comparison.perceptual_similarity_pct}%).{' '}
                      {summary.before_after_comparison.interpretation}{' '}
                      <span style={{ color: 'var(--text-tertiary)' }}>
                        ({summary.before_after_comparison.caveat})
                      </span>
                    </div>
                  )}

                  {comparison.recommended_actions?.length > 0 && (
                    <div>
                      <span className="metric-label" style={{ display: 'block', marginBottom: '6px' }}>
                        RECOMMENDED FOLLOW-UP ACTIONS
                      </span>
                      <ul style={{ margin: 0, paddingLeft: '18px', fontSize: '0.8rem', color: 'var(--text-secondary)', lineHeight: 1.55 }}>
                        {comparison.recommended_actions.map((action, idx) => (
                          <li key={idx}>{action}</li>
                        ))}
                      </ul>
                    </div>
                  )}

                  <div
                    style={{
                      display: 'flex',
                      alignItems: 'flex-start',
                      gap: '8px',
                      padding: '10px',
                      borderRadius: '8px',
                      background: 'rgba(245, 158, 11, 0.08)',
                      border: '1px solid rgba(245, 158, 11, 0.25)',
                      fontSize: '0.74rem',
                      color: '#fde68a',
                    }}
                  >
                    <Info size={15} style={{ flexShrink: 0, marginTop: '2px' }} />
                    <span>{comparison.reliability_note}</span>
                  </div>
                </div>
              )}
            </div>

            {/* RIGHT COLUMN: VisionVerify Inspector + Explicit Human Review */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: '18px' }}>
              {/* VisionVerify AI Analysis Inspector */}
              <div className="glass-panel" style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
                <div className="glass-panel-header">
                  <div className="panel-title">
                    <Sparkles size={18} color="var(--accent-cyan)" />
                    <span>VisionVerify AI Inspection</span>
                  </div>
                  {selectedEvidence && (
                    <span className="project-id-badge">{selectedEvidence.evidence_uid}</span>
                  )}
                </div>

                {!selectedEvidence ? (
                  <p style={{ fontSize: '0.84rem', color: 'var(--text-secondary)' }}>
                    Select an evidence item from the vault to view VisionVerify analysis results, EXIF metadata, and human verification controls.
                  </p>
                ) : (
                  <>
                    {/* Authenticated Preview Box */}
                    {previewState.evidenceId === selectedEvidence.id && (
                      <div
                        style={{
                          borderRadius: '10px',
                          border: '1px solid var(--border-medium)',
                          background: 'rgba(5, 12, 24, 0.9)',
                          padding: '12px',
                          textAlign: 'center',
                        }}
                      >
                        {previewState.loading && (
                          <span style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                            Fetching authenticated preview...
                          </span>
                        )}
                        {previewState.error && (
                          <span style={{ fontSize: '0.8rem', color: '#fb7185' }}>{previewState.error}</span>
                        )}
                        {previewState.url && previewState.mimeType?.startsWith('image/') && (
                          <img
                            src={previewState.url}
                            alt={selectedEvidence.title || selectedEvidence.original_filename}
                            style={{ maxWidth: '100%', maxHeight: '220px', borderRadius: '6px', objectFit: 'contain' }}
                          />
                        )}
                        {previewState.url && previewState.mimeType === 'application/pdf' && (
                          <a
                            href={previewState.url}
                            target="_blank"
                            rel="noreferrer"
                            className="action-btn-secondary"
                            style={{ display: 'inline-flex' }}
                          >
                            <FileText size={15} />
                            <span>Open PDF Document</span>
                          </a>
                        )}
                      </div>
                    )}

                    {analysisLoading ? (
                      <p style={{ fontSize: '0.84rem', color: 'var(--text-secondary)' }}>
                        Loading VisionVerify analysis...
                      </p>
                    ) : analysisError ? (
                      <p style={{ fontSize: '0.82rem', color: '#fb7185' }}>{analysisError}</p>
                    ) : !analysis ? (
                      <div
                        style={{
                          padding: '16px',
                          borderRadius: '10px',
                          border: '1px dashed var(--border-medium)',
                          textAlign: 'center',
                        }}
                      >
                        <p style={{ fontSize: '0.82rem', color: 'var(--text-secondary)', marginBottom: '12px' }}>
                          This evidence item has not been analyzed by VisionVerify AI yet.
                        </p>
                        <button
                          type="button"
                          className="action-btn-primary"
                          disabled={analyzingId === selectedEvidence.id}
                          onClick={() => handleRunAnalysis(selectedEvidence.id)}
                        >
                          <Sparkles size={15} />
                          <span>
                            {analyzingId === selectedEvidence.id
                              ? 'Running VisionVerify AI...'
                              : 'Run VisionVerify AI Analysis'}
                          </span>
                        </button>
                      </div>
                    ) : (
                      <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                        {/* Quality Summary */}
                        <div style={{ paddingBottom: '10px', borderBottom: '1px solid var(--border-subtle)' }}>
                          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                            <span className="metric-label">IMAGE QUALITY</span>
                            <StatusPill label={analysis.image_quality || 'NOT_APPLICABLE'} />
                          </div>
                          {analysis.image_width && analysis.image_height && (
                            <div style={{ fontSize: '0.78rem', color: '#ffffff', marginTop: '6px' }}>
                              {analysis.image_width}×{analysis.image_height}px • Quality Score:{' '}
                              <strong>{analysis.quality_score ?? '—'}</strong> • Blur: {analysis.blur_score ?? '—'} • Brightness:{' '}
                              {analysis.brightness_mean ?? '—'}
                            </div>
                          )}
                          <p style={{ fontSize: '0.78rem', color: 'var(--text-secondary)', marginTop: '4px', lineHeight: 1.45 }}>
                            {analysis.quality_explanation}
                          </p>
                        </div>

                        {/* Classification */}
                        <div style={{ paddingBottom: '10px', borderBottom: '1px solid var(--border-subtle)' }}>
                          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                            <span className="metric-label">INFRASTRUCTURE CLASSIFICATION</span>
                            <StatusPill label={analysis.predicted_category || 'UNKNOWN'} />
                          </div>
                          <div style={{ fontSize: '0.74rem', color: 'var(--text-tertiary)', marginTop: '4px' }}>
                            Model: {analysis.model_info || 'deterministic-baseline'} • Confidence:{' '}
                            {analysis.classification_confidence !== null && analysis.classification_confidence !== undefined
                              ? `${(Number(analysis.classification_confidence) * 100).toFixed(1)}%`
                              : '0.0%'}
                          </div>
                          <p style={{ fontSize: '0.78rem', color: 'var(--text-secondary)', marginTop: '4px', lineHeight: 1.45 }}>
                            {analysis.classification_explanation}
                          </p>
                        </div>

                        {/* EXIF Metadata */}
                        <div style={{ paddingBottom: '10px', borderBottom: '1px solid var(--border-subtle)' }}>
                          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                            <span className="metric-label">EXIF METADATA (UNVERIFIED)</span>
                            <span style={{ fontSize: '0.7rem', color: '#fbbf24', fontFamily: 'var(--font-mono)' }}>
                              {analysis.exif_metadata?.has_exif ? 'PRESENT' : 'ABSENT'}
                            </span>
                          </div>
                          <div style={{ fontSize: '0.76rem', color: 'var(--text-secondary)', marginTop: '4px', lineHeight: 1.45 }}>
                            {analysis.exif_metadata?.camera_make || analysis.exif_metadata?.camera_model
                              ? `Camera: ${[analysis.exif_metadata.camera_make, analysis.exif_metadata.camera_model].filter(Boolean).join(' ')}`
                              : 'No camera make/model metadata embedded.'}
                            {analysis.exif_metadata?.raw_capture_timestamp && (
                              <div>EXIF Capture Time: {analysis.exif_metadata.raw_capture_timestamp}</div>
                            )}
                            {analysis.exif_metadata?.gps_latitude !== null &&
                              analysis.exif_metadata?.gps_latitude !== undefined && (
                                <div>
                                  EXIF GPS: {analysis.exif_metadata.gps_latitude}, {analysis.exif_metadata.gps_longitude}
                                </div>
                              )}
                          </div>
                          <div style={{ fontSize: '0.71rem', color: 'var(--text-tertiary)', marginTop: '4px' }}>
                            {analysis.exif_metadata?.trust_notice ||
                              'EXIF metadata is treated as unverified device metadata and not proof of capture time or location.'}
                          </div>
                        </div>

                        {/* Findings List */}
                        <div>
                          <span className="metric-label" style={{ display: 'block', marginBottom: '6px' }}>
                            TRACEABLE FINDINGS ({analysis.findings?.length || 0})
                          </span>
                          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                            {(analysis.findings || []).map((finding) => (
                              <div
                                key={finding.id}
                                style={{
                                  padding: '10px',
                                  borderRadius: '8px',
                                  background: 'rgba(8, 17, 30, 0.8)',
                                  border: '1px solid var(--border-subtle)',
                                }}
                              >
                                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '6px' }}>
                                  <span style={{ fontSize: '0.8rem', fontWeight: 700, color: '#ffffff' }}>
                                    {finding.title}
                                  </span>
                                  <StatusPill label={finding.severity} />
                                </div>
                                <p style={{ fontSize: '0.76rem', color: 'var(--text-secondary)', marginTop: '4px', lineHeight: 1.45 }}>
                                  {finding.explanation}
                                </p>
                              </div>
                            ))}
                          </div>
                        </div>

                        <div style={{ fontSize: '0.72rem', color: 'var(--text-tertiary)', fontStyle: 'italic' }}>
                          {analysis.analysis_disclaimer}
                        </div>
                      </div>
                    )}
                  </>
                )}
              </div>

              {/* Explicit Human Verification Panel */}
              {selectedEvidence && (
                <div className="glass-panel" style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                  <div className="glass-panel-header">
                    <div className="panel-title">
                      <ShieldCheck size={18} color="var(--accent-emerald)" />
                      <span>Human Verification Decision</span>
                    </div>
                    <StatusPill label={selectedEvidence.verification_status} />
                  </div>

                  <p style={{ fontSize: '0.78rem', color: 'var(--text-secondary)', lineHeight: 1.45 }}>
                    Automated VisionVerify outputs are advisory. An authorized Official or Administrator must record an explicit human decision below.
                  </p>

                  <form onSubmit={handleSubmitReview} style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
                      {REVIEW_DECISIONS.map((opt) => (
                        <button
                          key={opt.value}
                          type="button"
                          onClick={() => setReviewDecision(opt.value)}
                          style={{
                            display: 'flex',
                            alignItems: 'center',
                            justifyContent: 'space-between',
                            padding: '9px 12px',
                            borderRadius: '8px',
                            border:
                              reviewDecision === opt.value
                                ? `1px solid ${opt.color}`
                                : '1px solid var(--border-subtle)',
                            background:
                              reviewDecision === opt.value
                                ? 'rgba(0, 242, 254, 0.1)'
                                : 'rgba(255, 255, 255, 0.03)',
                            color: reviewDecision === opt.value ? '#ffffff' : 'var(--text-secondary)',
                            cursor: 'pointer',
                            fontSize: '0.82rem',
                            fontWeight: 600,
                          }}
                        >
                          <span>{opt.label}</span>
                          {reviewDecision === opt.value && <CheckCircle2 size={15} color={opt.color} />}
                        </button>
                      ))}
                    </div>

                    <textarea
                      rows={3}
                      value={reviewNotes}
                      onChange={(e) => setReviewNotes(e.target.value)}
                      placeholder="Enter mandatory human verification rationale (min 5 characters)..."
                      style={{
                        padding: '10px',
                        borderRadius: '8px',
                        background: 'rgba(8, 17, 30, 0.85)',
                        border: '1px solid var(--border-medium)',
                        color: '#ffffff',
                        fontSize: '0.82rem',
                        resize: 'vertical',
                        fontFamily: 'var(--font-sans)',
                      }}
                    />

                    {reviewFeedback.message && (
                      <div
                        style={{
                          fontSize: '0.78rem',
                          color: reviewFeedback.type === 'error' ? '#fb7185' : '#34d399',
                        }}
                      >
                        {reviewFeedback.message}
                      </div>
                    )}

                    <button
                      type="submit"
                      className="action-btn-primary"
                      disabled={submittingReview}
                      style={{ width: '100%', justifyContent: 'center' }}
                    >
                      <ShieldCheck size={16} />
                      <span>{submittingReview ? 'Recording Decision...' : 'Record Human Verification Decision'}</span>
                    </button>
                  </form>

                  {/* Review History */}
                  {reviewHistory.length > 0 && (
                    <div style={{ borderTop: '1px solid var(--border-subtle)', paddingTop: '10px' }}>
                      <span className="metric-label" style={{ display: 'block', marginBottom: '6px' }}>
                        AUDIT REVIEW HISTORY ({reviewHistory.length})
                      </span>
                      <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                        {reviewHistory.map((rev) => (
                          <div
                            key={rev.id}
                            style={{
                              padding: '8px 10px',
                              borderRadius: '8px',
                              background: 'rgba(8, 17, 30, 0.7)',
                              fontSize: '0.76rem',
                            }}
                          >
                            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                              <StatusPill label={rev.decision} />
                              <span style={{ color: 'var(--text-tertiary)', fontSize: '0.7rem' }}>
                                {formatDateTime(rev.reviewed_at)}
                              </span>
                            </div>
                            <p style={{ color: 'var(--text-secondary)', marginTop: '4px', lineHeight: 1.4 }}>
                              {rev.review_notes}
                            </p>
                          </div>
                        ))}
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        </>
      )}
    </div>
  );
};
