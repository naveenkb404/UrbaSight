import React, { useEffect, useState } from 'react';
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  Clock,
  Info,
  Lock,
  Printer,
  RefreshCw,
  ShieldCheck,
  UserCheck,
} from './Icons';
import {
  createExplainAuditReview,
  fetchExplainAuditDossier,
  fetchExplainAuditReviews,
  refreshProjectRiskFusion,
} from '../api/riskFusionClient';

const REVIEW_STATUS_OPTIONS = [
  { value: 'PENDING_REVIEW', label: 'Pending Review' },
  { value: 'UNDER_INVESTIGATION', label: 'Under Investigation' },
  { value: 'ADDITIONAL_INFORMATION_REQUIRED', label: 'Additional Info Required' },
  { value: 'REVIEWED', label: 'Reviewed' },
  { value: 'CLOSED', label: 'Closed' },
];

function classStyle(cls) {
  switch (cls) {
    case 'CRITICAL':
    case 'HIGH':
      return { bg: 'rgba(244, 63, 94, 0.16)', color: '#fb7185', border: 'rgba(244, 63, 94, 0.45)' };
    case 'MODERATE':
    case 'MEDIUM':
    case 'UNDER_INVESTIGATION':
    case 'ADDITIONAL_INFORMATION_REQUIRED':
      return { bg: 'rgba(245, 158, 11, 0.16)', color: '#fbbf24', border: 'rgba(245, 158, 11, 0.45)' };
    case 'LOW':
    case 'REVIEWED':
    case 'CLOSED':
      return { bg: 'rgba(16, 185, 129, 0.16)', color: '#34d399', border: 'rgba(16, 185, 129, 0.45)' };
    default:
      return { bg: 'rgba(0, 242, 254, 0.12)', color: '#00f2fe', border: 'rgba(0, 242, 254, 0.35)' };
  }
}

function AuditPill({ label }) {
  const s = classStyle(label);
  return (
    <span
      style={{
        display: 'inline-flex',
        padding: '2px 8px',
        borderRadius: '999px',
        fontSize: '0.69rem',
        fontFamily: 'var(--font-mono)',
        fontWeight: 700,
        background: s.bg,
        color: s.color,
        border: `1px solid ${s.border}`,
        whiteSpace: 'nowrap',
      }}
    >
      {label}
    </span>
  );
}

function formatDateTime(ts) {
  if (!ts) return '—';
  try {
    return new Date(ts).toLocaleString();
  } catch {
    return String(ts);
  }
}

export const ExplainAuditView = ({
  projects = [],
  selectedProject,
  setSelectedProject,
  setActiveView,
  authToken = null,
}) => {
  const liveProjects = projects.filter((p) => Boolean(p?.dbId));
  const activeProject =
    selectedProject?.dbId
      ? selectedProject
      : liveProjects.length > 0
      ? liveProjects[0]
      : null;
  const projectDbId = activeProject?.dbId || null;

  const [reloadTick, setReloadTick] = useState(0);
  const [loading, setLoading] = useState(Boolean(authToken && projectDbId));
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState('');
  const [dossier, setDossier] = useState(null);
  const [reviewsList, setReviewsList] = useState([]);

  // Human review form state
  const [reviewStatus, setReviewStatus] = useState('UNDER_INVESTIGATION');
  const [rationale, setRationale] = useState('');
  const [notes, setNotes] = useState('');
  const [requestedDoc, setRequestedDoc] = useState('');
  const [submittingReview, setSubmittingReview] = useState(false);
  const [reviewMsg, setReviewMsg] = useState({ type: '', text: '' });

  useEffect(() => {
    if (!authToken || !projectDbId) return;
    let cancelled = false;

    Promise.all([
      fetchExplainAuditDossier(authToken, projectDbId),
      fetchExplainAuditReviews(authToken, projectDbId),
    ])
      .then(([dosRes, revRes]) => {
        if (cancelled) return;
        setDossier(dosRes);
        setReviewsList(revRes.items || []);
        setError('');
      })
      .catch((err) => {
        if (cancelled) return;
        setError(err.message || 'Unable to load ExplainAudit AI dossier.');
        setDossier(null);
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [authToken, projectDbId, reloadTick]);

  const handleSelectProject = (proj) => {
    setSelectedProject(proj);
    setDossier(null);
    setReviewsList([]);
    setReviewMsg({ type: '', text: '' });
    setError('');
    setLoading(Boolean(authToken && proj?.dbId));
  };

  const handleRefreshAssessment = async () => {
    if (!authToken || !projectDbId) return;
    setRefreshing(true);
    setError('');
    try {
      await refreshProjectRiskFusion(authToken, projectDbId);
      setLoading(true);
      setReloadTick((t) => t + 1);
    } catch (err) {
      setError(err.message || 'Unable to refresh Risk Fusion assessment.');
    } finally {
      setRefreshing(false);
    }
  };

  const handleRetry = () => {
    setLoading(true);
    setError('');
    setReloadTick((t) => t + 1);
  };

  const handleSubmitReview = async (e) => {
    e.preventDefault();
    if (!authToken || !projectDbId) return;
    if (rationale.trim().length < 10) {
      setReviewMsg({
        type: 'error',
        text: 'Mandatory human review rationale must be at least 10 characters.',
      });
      return;
    }

    setSubmittingReview(true);
    setReviewMsg({ type: '', text: '' });
    try {
      const flaggedIds = (dossier?.explanation?.highest_impact_signals || [])
        .slice(0, 5)
        .map((s) => s.signal_id);
      const saved = await createExplainAuditReview(authToken, projectDbId, {
        review_status: reviewStatus,
        rationale: rationale.trim(),
        investigation_notes: notes.trim() || null,
        flagged_finding_ids: flaggedIds,
        requested_documentation: requestedDoc.trim() || null,
      });
      setRationale('');
      setNotes('');
      setRequestedDoc('');
      setReviewMsg({
        type: 'success',
        text: `Human audit review recorded (${saved.review_status}) by ${saved.reviewer_name}. Automated risk score was preserved unchanged.`,
      });
      setLoading(true);
      setReloadTick((t) => t + 1);
    } catch (err) {
      setReviewMsg({ type: 'error', text: err.message || 'Unable to record audit review.' });
    } finally {
      setSubmittingReview(false);
    }
  };

  const assm = dossier?.assessment || null;
  const expl = dossier?.explanation || null;
  const recs = dossier?.recommendations || [];
  const timeline = dossier?.timeline || null;

  return (
    <div className="view-container">
      {/* Header */}
      <div className="view-header-section">
        <div className="view-title-group">
          <h2 className="view-heading">ExplainAudit AI — Transparent Risk & Investigation Ledger</h2>
          <p className="view-subheading">
            Deterministic, source-traceable Risk Fusion decomposition, evidence attribution, investigation timeline, and human review workflow.
          </p>
        </div>

        <div className="view-header-actions" style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
          <button
            type="button"
            className="action-btn-secondary"
            onClick={handleRefreshAssessment}
            disabled={refreshing || !projectDbId}
          >
            <RefreshCw size={15} />
            <span>{refreshing ? 'Recalculating...' : 'Refresh Risk Fusion'}</span>
          </button>
          <button type="button" className="action-btn-secondary" onClick={() => window.print()}>
            <Printer size={15} />
            <span>Print Ledger</span>
          </button>
          <button
            type="button"
            className="action-btn-primary"
            onClick={() => setActiveView('workflow')}
          >
            <ShieldCheck size={15} />
            <span>Open Evidence Workflow</span>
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
          Select Persisted Project:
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

      {!activeProject ? (
        <div className="glass-panel" style={{ padding: '28px', textAlign: 'center', color: 'var(--text-secondary)' }}>
          Register at least one project in the Admin Panel to generate a live Risk Fusion assessment and ExplainAudit dossier.
        </div>
      ) : loading ? (
        <div className="glass-panel" style={{ padding: '28px', textAlign: 'center', color: 'var(--text-secondary)' }}>
          Fusing signals from ProjectPulse, FairCost, GeoTemporal, VisionVerify, NetworkGuard, and TerraVerify...
        </div>
      ) : error ? (
        <div
          className="glass-panel"
          style={{
            borderColor: 'rgba(244, 63, 94, 0.4)',
            color: '#fda4af',
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
          }}
        >
          <span style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <AlertCircle size={18} />
            {error}
          </span>
          <button type="button" className="action-btn-secondary" onClick={handleRetry}>
            Retry
          </button>
        </div>
      ) : assm && expl ? (
        <div className="audit-certificate-card">
          {/* Certificate Header */}
          <div className="certificate-header-row">
            <div className="cert-seal">
              <div className="cert-stamp">
                <Lock size={18} />
              </div>
              <div>
                <div style={{ fontFamily: 'var(--font-display)', fontSize: '1.2rem', fontWeight: 800, color: '#ffffff' }}>
                  EXPLAINAUDIT RISK & EVIDENCE DOSSIER
                </div>
                <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.74rem', color: 'var(--accent-cyan)' }}>
                  ASSESSMENT: {assm.assessment_uid} • v{assm.version_number} • CONFIG: {assm.scoring_config_version}
                </div>
              </div>
            </div>

            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
              <AuditPill label={assm.risk_classification} />
              <AuditPill label={`CONFIDENCE: ${assm.confidence_level} (${assm.confidence_score}%)`} />
              <AuditPill label={`COVERAGE: ${assm.data_coverage_pct}%`} />
            </div>
          </div>

          {/* Core Separated Metrics Grid (Risk Score vs Confidence vs Coverage vs Evidence Verification) */}
          <div
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(185px, 1fr))',
              gap: '14px',
              padding: '18px',
              background: 'rgba(6, 12, 22, 0.65)',
              borderRadius: '14px',
              border: '1px solid var(--border-subtle)',
            }}
          >
            <div>
              <span className="metric-label">PROJECT</span>
              <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.9rem', color: 'var(--accent-cyan)', fontWeight: 700 }}>
                {assm.project_code}
              </div>
              <div style={{ fontSize: '0.82rem', color: '#ffffff', fontWeight: 600 }}>{assm.project_name}</div>
            </div>

            <div>
              <span className="metric-label">FUSED RISK SCORE</span>
              <div
                style={{
                  fontFamily: 'var(--font-mono)',
                  fontSize: '1.7rem',
                  fontWeight: 900,
                  color:
                    assm.overall_risk_score === null
                      ? '#00f2fe'
                      : assm.overall_risk_score >= 55
                      ? '#fb7185'
                      : assm.overall_risk_score >= 30
                      ? '#fbbf24'
                      : '#34d399',
                }}
              >
                {assm.overall_risk_score !== null ? `${assm.overall_risk_score} / 100` : 'INSUFFICIENT'}
              </div>
            </div>

            <div>
              <span className="metric-label">ASSESSMENT CONFIDENCE</span>
              <div style={{ fontFamily: 'var(--font-mono)', fontSize: '1.25rem', fontWeight: 800, color: '#ffffff', marginTop: '4px' }}>
                {assm.confidence_score}% <span style={{ fontSize: '0.75rem', color: 'var(--accent-cyan)' }}>({assm.confidence_level})</span>
              </div>
              <div style={{ fontSize: '0.71rem', color: 'var(--text-tertiary)' }}>
                Separate from risk severity
              </div>
            </div>

            <div>
              <span className="metric-label">DATA COVERAGE & VERIFICATION</span>
              <div style={{ fontSize: '0.82rem', color: '#ffffff', marginTop: '4px' }}>
                Dimensions: <strong>{assm.available_dimensions.length} / 6</strong> ({assm.data_coverage_pct}%)
              </div>
              <div style={{ fontSize: '0.76rem', color: 'var(--text-secondary)', marginTop: '2px' }}>
                Verified Evidence:{' '}
                <strong>
                  {assm.evidence_verification_pct !== null ? `${assm.evidence_verification_pct}%` : 'No evidence yet'}
                </strong>
              </div>
            </div>
          </div>

          {/* 1. Why Was This Project Flagged? */}
          <div style={{ padding: '16px', borderRadius: '12px', background: 'rgba(9, 18, 33, 0.6)', border: '1px solid var(--border-subtle)' }}>
            <span className="metric-label" style={{ color: 'var(--accent-cyan)', display: 'block', marginBottom: '6px' }}>
              WHY THIS PROJECT RECEIVED THIS ASSESSMENT
            </span>
            <p style={{ fontSize: '0.86rem', color: '#ffffff', lineHeight: 1.6, margin: 0 }}>
              {expl.why_flagged_summary}
            </p>
            <div style={{ fontSize: '0.73rem', color: 'var(--text-tertiary)', marginTop: '8px' }}>
              Contributing Engines: <strong>{expl.contributing_engines.join(', ') || 'None'}</strong> •
              Assessed: {formatDateTime(assm.assessed_at)}
            </div>
          </div>

          {/* 2. Six Risk Dimension Breakdown */}
          <div>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '10px', flexWrap: 'wrap', gap: '8px' }}>
              <span style={{ fontSize: '0.8rem', color: 'var(--accent-cyan)', textTransform: 'uppercase', letterSpacing: '0.08em', fontWeight: 800 }}>
                SIX-DIMENSION RISK DECOMPOSITION & WEIGHTS
              </span>
              {assm.partial_coverage_disclosed && (
                <span style={{ fontSize: '0.73rem', color: '#fbbf24' }}>
                  Partial coverage ({assm.data_coverage_pct}%) — weights renormalized across available dimensions only
                </span>
              )}
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '10px' }}>
              {assm.dimension_scores.map((dim) => (
                <div
                  key={dim.dimension}
                  style={{
                    padding: '12px',
                    borderRadius: '10px',
                    background: 'rgba(6, 13, 24, 0.75)',
                    border: '1px solid var(--border-subtle)',
                    display: 'flex',
                    flexDirection: 'column',
                    gap: '4px',
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '6px' }}>
                    <strong style={{ color: '#ffffff', fontSize: '0.84rem' }}>{dim.label}</strong>
                    <AuditPill label={dim.available ? `${dim.raw_score}/100` : 'UNAVAILABLE'} />
                  </div>
                  <div style={{ fontSize: '0.73rem', color: 'var(--text-secondary)', fontFamily: 'var(--font-mono)' }}>
                    Configured: {dim.configured_weight_pct}%
                    {dim.available && dim.effective_weight_pct !== null && ` • Effective: ${dim.effective_weight_pct}%`}
                    {dim.weighted_contribution !== null && ` • Contrib: +${dim.weighted_contribution}`}
                  </div>
                  <div style={{ fontSize: '0.72rem', color: 'var(--text-tertiary)' }}>
                    Signals: {dim.signal_count} active
                    {dim.excluded_duplicate_count > 0 && ` (${dim.excluded_duplicate_count} duplicate excluded)`}
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* 3. Cross-Engine Correlations & Missing / Uncertain Information */}
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '16px' }}>
            <div style={{ padding: '14px', borderRadius: '12px', background: 'rgba(6, 13, 24, 0.65)', border: '1px solid var(--border-subtle)' }}>
              <span className="metric-label" style={{ color: '#fbbf24', display: 'block', marginBottom: '8px' }}>
                CROSS-ENGINE CORRELATIONS ({expl.correlated_observations.length}) & DEDUPLICATION ({expl.duplicate_signals_excluded.length})
              </span>
              {expl.correlated_observations.length === 0 ? (
                <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                  No cross-engine risk correlations detected across active signals.
                </p>
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                  {expl.correlated_observations.map((c) => (
                    <div key={c.correlation_code} style={{ fontSize: '0.78rem', paddingBottom: '8px', borderBottom: '1px solid var(--border-subtle)' }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', gap: '6px' }}>
                        <strong style={{ color: '#ffffff' }}>{c.title}</strong>
                        <AuditPill label={c.severity} />
                      </div>
                      <div style={{ color: 'var(--text-secondary)', marginTop: '3px' }}>{c.interpretation}</div>
                      <div style={{ color: 'var(--text-tertiary)', fontSize: '0.71rem', marginTop: '2px' }}>
                        Engines: {c.source_engines.join(' + ')}
                      </div>
                    </div>
                  ))}
                </div>
              )}
              {expl.duplicate_signals_excluded.length > 0 && (
                <div style={{ marginTop: '8px', fontSize: '0.73rem', color: 'var(--text-tertiary)' }}>
                  <strong>Excluded from double-counting:</strong>{' '}
                  {expl.duplicate_signals_excluded.map((d) => `${d.source_engine}:${d.finding_type}`).join(', ')}
                </div>
              )}
            </div>

            <div style={{ padding: '14px', borderRadius: '12px', background: 'rgba(6, 13, 24, 0.65)', border: '1px solid var(--border-subtle)' }}>
              <span className="metric-label" style={{ color: '#fb7185', display: 'block', marginBottom: '8px' }}>
                MISSING INFORMATION ({expl.missing_information.length}) & UNCERTAINTY
              </span>
              {expl.missing_information.length === 0 && expl.uncertain_or_unverified_indicators.length === 0 ? (
                <p style={{ fontSize: '0.8rem', color: '#34d399' }}>
                  All baseline metadata and verification inputs are present.
                </p>
              ) : (
                <ul style={{ margin: 0, paddingLeft: '18px', fontSize: '0.78rem', color: 'var(--text-secondary)', lineHeight: 1.55 }}>
                  {expl.missing_information.map((m, idx) => (
                    <li key={`m-${idx}`}>{m}</li>
                  ))}
                  {expl.uncertain_or_unverified_indicators.map((u, idx) => (
                    <li key={`u-${idx}`} style={{ color: '#fde68a' }}>{u}</li>
                  ))}
                </ul>
              )}
            </div>
          </div>

          {/* 4. Prioritized Investigation Recommendations */}
          <div>
            <span className="metric-label" style={{ color: 'var(--accent-cyan)', display: 'block', marginBottom: '8px' }}>
              PRIORITIZED INVESTIGATION RECOMMENDATIONS ({recs.length})
            </span>
            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
              {recs.map((rec) => (
                <div
                  key={rec.recommendation_id}
                  style={{
                    padding: '12px 14px',
                    borderRadius: '10px',
                    background: 'rgba(6, 13, 24, 0.72)',
                    border: '1px solid var(--border-subtle)',
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
                    <strong style={{ color: '#ffffff', fontSize: '0.84rem' }}>{rec.category}</strong>
                    <div style={{ display: 'flex', gap: '6px', alignItems: 'center' }}>
                      <span style={{ fontSize: '0.7rem', fontFamily: 'var(--font-mono)', color: 'var(--text-tertiary)' }}>
                        {rec.source_engines.join(', ')}
                      </span>
                      <AuditPill label={rec.priority} />
                    </div>
                  </div>
                  <div style={{ fontSize: '0.82rem', color: '#e2e8f0', marginTop: '4px' }}>{rec.action}</div>
                  <div style={{ fontSize: '0.73rem', color: 'var(--text-tertiary)', marginTop: '3px' }}>
                    Basis: {rec.rationale}
                  </div>
                </div>
              ))}
            </div>
          </div>

          {/* 5. Investigation Timeline & Controlled Human Review Workflow */}
          <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '18px', borderTop: '1px solid var(--border-medium)', paddingTop: '18px' }}>
            {/* Chronological Investigation Timeline */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span style={{ fontSize: '0.8rem', fontWeight: 700, color: '#ffffff', display: 'flex', alignItems: 'center', gap: '6px' }}>
                  <Clock size={15} color="var(--accent-cyan)" />
                  INVESTIGATION TIMELINE
                </span>
                <AuditPill label={timeline?.history_status || 'INSUFFICIENT_HISTORY'} />
              </div>

              {timeline && timeline.events.length > 0 ? (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', maxHeight: '320px', overflowY: 'auto' }}>
                  {timeline.events.map((ev) => (
                    <div
                      key={ev.event_id}
                      style={{
                        padding: '10px',
                        borderRadius: '8px',
                        background: 'rgba(6, 13, 24, 0.72)',
                        borderLeft:
                          ev.actor_type === 'HUMAN_REVIEWER'
                            ? '3px solid #34d399'
                            : '3px solid #00f2fe',
                        fontSize: '0.76rem',
                      }}
                    >
                      <div style={{ display: 'flex', justifyContent: 'space-between', gap: '6px', flexWrap: 'wrap' }}>
                        <strong style={{ color: '#ffffff' }}>{ev.title}</strong>
                        <span style={{ fontSize: '0.68rem', color: 'var(--text-tertiary)', fontFamily: 'var(--font-mono)' }}>
                          {ev.actor_type === 'HUMAN_REVIEWER' ? 'HUMAN' : 'AUTOMATED'}
                        </span>
                      </div>
                      <p style={{ color: 'var(--text-secondary)', margin: '4px 0 2px', lineHeight: 1.4 }}>{ev.summary}</p>
                      <span style={{ fontSize: '0.69rem', color: 'var(--text-tertiary)' }}>
                        {formatDateTime(ev.timestamp)}
                      </span>
                    </div>
                  ))}
                </div>
              ) : (
                <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                  Insufficient historical timeline events recorded yet.
                </p>
              )}
            </div>

            {/* Controlled Human Review Workflow */}
            <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span style={{ fontSize: '0.8rem', fontWeight: 700, color: '#ffffff', display: 'flex', alignItems: 'center', gap: '6px' }}>
                  <UserCheck size={15} color="#34d399" />
                  CONTROLLED HUMAN AUDIT REVIEW
                </span>
                <AuditPill label={dossier?.latest_review?.review_status || 'PENDING_REVIEW'} />
              </div>

              <p style={{ fontSize: '0.75rem', color: 'var(--text-secondary)', margin: 0 }}>
                Human investigation decisions are stored separately from automated risk scores and preserve reviewer identity and audit history.
              </p>

              <form onSubmit={handleSubmitReview} style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                <select
                  value={reviewStatus}
                  onChange={(e) => setReviewStatus(e.target.value)}
                  style={{
                    padding: '9px 10px',
                    borderRadius: '8px',
                    background: 'rgba(8, 17, 30, 0.9)',
                    border: '1px solid var(--border-medium)',
                    color: '#ffffff',
                    fontSize: '0.82rem',
                  }}
                >
                  {REVIEW_STATUS_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </select>

                <textarea
                  rows={2}
                  value={rationale}
                  onChange={(e) => setRationale(e.target.value)}
                  placeholder="Mandatory audit rationale (minimum 10 characters)..."
                  style={{
                    padding: '9px 10px',
                    borderRadius: '8px',
                    background: 'rgba(8, 17, 30, 0.85)',
                    border: '1px solid var(--border-medium)',
                    color: '#ffffff',
                    fontSize: '0.8rem',
                    fontFamily: 'var(--font-sans)',
                  }}
                />

                <input
                  type="text"
                  value={notes}
                  onChange={(e) => setNotes(e.target.value)}
                  placeholder="Optional investigation notes..."
                  style={{
                    padding: '8px 10px',
                    borderRadius: '8px',
                    background: 'rgba(8, 17, 30, 0.85)',
                    border: '1px solid var(--border-medium)',
                    color: '#ffffff',
                    fontSize: '0.8rem',
                  }}
                />

                <input
                  type="text"
                  value={requestedDoc}
                  onChange={(e) => setRequestedDoc(e.target.value)}
                  placeholder="Optional requested documentation (e.g., MB register, stage photos)..."
                  style={{
                    padding: '8px 10px',
                    borderRadius: '8px',
                    background: 'rgba(8, 17, 30, 0.85)',
                    border: '1px solid var(--border-medium)',
                    color: '#ffffff',
                    fontSize: '0.8rem',
                  }}
                />

                {reviewMsg.text && (
                  <div style={{ fontSize: '0.76rem', color: reviewMsg.type === 'error' ? '#fb7185' : '#34d399' }}>
                    {reviewMsg.text}
                  </div>
                )}

                <button
                  type="submit"
                  className="action-btn-primary"
                  disabled={submittingReview}
                  style={{ justifyContent: 'center' }}
                >
                  <CheckCircle2 size={15} />
                  <span>{submittingReview ? 'Recording Review...' : 'Record Human Audit Review'}</span>
                </button>
              </form>

              {reviewsList.length > 0 && (
                <div style={{ fontSize: '0.74rem', color: 'var(--text-tertiary)', marginTop: '4px' }}>
                  Latest recorded: <strong style={{ color: '#ffffff' }}>{reviewsList[0].review_status}</strong> by{' '}
                  {reviewsList[0].reviewer_name} ({reviewsList[0].reviewer_role}) on {formatDateTime(reviewsList[0].created_at)}
                </div>
              )}
            </div>
          </div>

          {/* Non-Accusatory Governance Disclaimer */}
          <div
            style={{
              display: 'flex',
              alignItems: 'flex-start',
              gap: '8px',
              padding: '10px 12px',
              borderRadius: '8px',
              background: 'rgba(245, 158, 11, 0.08)',
              border: '1px solid rgba(245, 158, 11, 0.25)',
              fontSize: '0.74rem',
              color: '#fde68a',
            }}
          >
            <Info size={15} style={{ flexShrink: 0, marginTop: '2px' }} />
            <span>{assm.disclaimer}</span>
          </div>
        </div>
      ) : (
        <div className="glass-panel" style={{ padding: '24px', textAlign: 'center', color: 'var(--text-secondary)' }}>
          <AlertTriangle size={20} color="#fbbf24" style={{ marginBottom: '6px' }} />
          <div>Sign in as an Administrator or Government Official to inspect ExplainAudit dossiers.</div>
        </div>
      )}
    </div>
  );
};
