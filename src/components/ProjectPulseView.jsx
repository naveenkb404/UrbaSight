import React, { useEffect, useState } from 'react';
import {
  Activity,
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  Clock,
  Info,
  RefreshCw,
} from './Icons';
import { fetchProjectPulseById, fetchProjectPulseSummary } from '../api/analyticsClient';

function severityBadgeClass(severity) {
  if (severity === 'CRITICAL' || severity === 'HIGH') return 'status-badge high-risk';
  if (severity === 'MEDIUM') return 'status-badge attention-required';
  return 'status-badge healthy';
}

function formatNumber(value, suffix = '') {
  if (value === null || value === undefined) return 'N/A';
  return `${Number(value).toFixed(1)}${suffix}`;
}

export const ProjectPulseView = ({
  projects = [],
  selectedProject,
  setSelectedProject,
  authToken,
}) => {
  const [summary, setSummary] = useState(null);
  const [analysis, setAnalysis] = useState(null);
  const [isLoading, setIsLoading] = useState(Boolean(authToken));
  const [errorMsg, setErrorMsg] = useState('');
  const [reloadTick, setReloadTick] = useState(0);

  const selectedDbId = selectedProject?.dbId || projects[0]?.dbId || null;

  useEffect(() => {
    if (!authToken) return;
    let cancelled = false;

    const loadData = async () => {
      try {
        const sumData = await fetchProjectPulseSummary(authToken);
        if (cancelled) return;
        setSummary(sumData);

        const targetId = selectedDbId || sumData.items?.[0]?.project_id || null;
        if (targetId) {
          const detail = await fetchProjectPulseById(authToken, targetId);
          if (!cancelled) {
            setAnalysis(detail);
            setErrorMsg('');
          }
        } else {
          setAnalysis(null);
          setErrorMsg('');
        }
      } catch (err) {
        if (!cancelled) {
          setErrorMsg(err.message || 'Unable to load ProjectPulse AI analysis.');
        }
      } finally {
        if (!cancelled) setIsLoading(false);
      }
    };

    loadData();
    return () => {
      cancelled = true;
    };
  }, [authToken, selectedDbId, reloadTick]);

  const handleRetry = () => {
    setIsLoading(true);
    setErrorMsg('');
    setReloadTick((t) => t + 1);
  };

  const reportedPct = analysis ? Math.min(100, Math.max(0, Number(analysis.reported_progress))) : 0;
  const expectedPct =
    analysis && analysis.expected_progress !== null
      ? Math.min(100, Math.max(0, Number(analysis.expected_progress)))
      : null;

  const actualY = 220 - Math.round((reportedPct / 100) * 185);
  const expectedY = expectedPct !== null ? 220 - Math.round((expectedPct / 100) * 185) : null;

  return (
    <div className="view-container">
      {/* Header */}
      <div className="view-header-section">
        <div className="view-title-group">
          <h2 className="view-heading">ProjectPulse AI Progress &amp; Trajectory</h2>
          <p className="view-subheading">
            Deterministic timeline monitoring, schedule variance detection, and explainable project health intelligence.
          </p>
        </div>

        <div className="view-header-actions" style={{ display: 'flex', gap: '10px', alignItems: 'center' }}>
          {analysis && (
            <div className={severityBadgeClass(analysis.risk_severity)}>
              <Clock size={14} />
              <span>
                {analysis.timeline_condition.replaceAll('_', ' ')} • {analysis.risk_severity}
              </span>
            </div>
          )}
          <button
            type="button"
            className="action-btn-secondary"
            onClick={handleRetry}
            disabled={isLoading}
          >
            <RefreshCw size={14} />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      {/* Portfolio Pulse Summary Strip */}
      {summary && (
        <div className="pulse-stat-grid">
          <div className="summary-card cyan">
            <span className="summary-card-title">ANALYZED PROJECTS</span>
            <span className="summary-card-value">{summary.total_projects_analyzed}</span>
            <span className="summary-card-sub">Active PostgreSQL Records</span>
          </div>
          <div className="summary-card emerald">
            <span className="summary-card-title">ON TRACK</span>
            <span className="summary-card-value" style={{ color: '#34d399' }}>
              {summary.on_track_count}
            </span>
            <span className="summary-card-sub">Healthy Schedule Baseline</span>
          </div>
          <div className="summary-card amber">
            <span className="summary-card-title">DELAYED / APPROACHING</span>
            <span className="summary-card-value" style={{ color: '#fbbf24' }}>
              {summary.delayed_count}
            </span>
            <span className="summary-card-sub">Schedule Variance Flagged</span>
          </div>
          <div className="summary-card rose">
            <span className="summary-card-title">OVERDUE</span>
            <span className="summary-card-value" style={{ color: '#fb7185' }}>
              {summary.overdue_count}
            </span>
            <span className="summary-card-sub">Past Target Completion</span>
          </div>
          <div className="summary-card purple">
            <span className="summary-card-title">STALLED / INSUFFICIENT DATA</span>
            <span className="summary-card-value" style={{ color: '#c084fc' }}>
              {summary.stalled_count + summary.insufficient_data_count}
            </span>
            <span className="summary-card-sub">
              {summary.stalled_count} Stalled • {summary.insufficient_data_count} Missing Dates
            </span>
          </div>
        </div>
      )}

      {/* Project Selector Bar */}
      {projects.length > 0 && (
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
            Select Project:
          </span>
          {projects.map((proj) => (
            <button
              key={proj.dbId || proj.shortId}
              className={`switcher-pill-btn ${selectedProject?.shortId === proj.shortId ? 'active' : ''}`}
              onClick={() => {
                setIsLoading(true);
                setSelectedProject(proj);
              }}
            >
              {proj.shortId}
            </button>
          ))}
        </div>
      )}

      {/* Loading / Error / Empty States */}
      {isLoading && (
        <div className="glass-panel" style={{ padding: '28px', textAlign: 'center', color: 'var(--text-secondary)' }}>
          Running deterministic ProjectPulse AI analysis on live PostgreSQL data...
        </div>
      )}

      {errorMsg && !isLoading && (
        <div
          className="glass-panel"
          style={{
            padding: '20px',
            borderColor: 'rgba(244, 63, 94, 0.4)',
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            gap: '12px',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px', color: '#fb7185' }}>
            <AlertCircle size={18} />
            <span>{errorMsg}</span>
          </div>
          <button type="button" className="action-btn-secondary" onClick={handleRetry}>
            Retry
          </button>
        </div>
      )}

      {!isLoading && !errorMsg && !analysis && (
        <div className="glass-panel" style={{ padding: '28px', textAlign: 'center', color: 'var(--text-tertiary)' }}>
          No active projects exist in PostgreSQL yet. Create a project in Admin Control to view live ProjectPulse AI analytics.
        </div>
      )}

      {/* Live ProjectPulse Analysis */}
      {!isLoading && !errorMsg && analysis && (
        <>
          {/* Trajectory Curve Panel */}
          <div className="glass-panel" style={{ padding: '28px' }}>
            <div className="glass-panel-header">
              <div className="panel-title">
                <Activity size={20} color="var(--accent-teal)" />
                <span>
                  {analysis.project_code} — {analysis.project_name}
                </span>
              </div>
              <div style={{ display: 'flex', gap: '16px', fontSize: '0.75rem', fontFamily: 'var(--font-mono)', flexWrap: 'wrap' }}>
                <span style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                  <span style={{ width: '10px', height: '10px', background: '#10b981', borderRadius: '50%' }} />
                  Reported ({formatNumber(analysis.reported_progress, '%')})
                </span>
                <span style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                  <span style={{ width: '10px', height: '10px', background: '#38bdf8', borderRadius: '50%' }} />
                  Expected Baseline ({expectedPct !== null ? `${expectedPct.toFixed(1)}%` : 'Insufficient Dates'})
                </span>
              </div>
            </div>

            <div style={{ position: 'relative', width: '100%', height: '240px', marginTop: '10px' }}>
              <svg style={{ width: '100%', height: '100%', overflow: 'visible' }} viewBox="0 0 800 240">
                <line x1="0" y1="35" x2="800" y2="35" stroke="rgba(255,255,255,0.06)" strokeDasharray="3 3" />
                <line x1="0" y1="100" x2="800" y2="100" stroke="rgba(255,255,255,0.06)" strokeDasharray="3 3" />
                <line x1="0" y1="160" x2="800" y2="160" stroke="rgba(255,255,255,0.06)" strokeDasharray="3 3" />
                <line x1="0" y1="220" x2="800" y2="220" stroke="rgba(255,255,255,0.12)" />

                {expectedY !== null && (
                  <>
                    <path
                      d={`M 20 220 Q 260 ${Math.min(220, expectedY + 45)}, 480 ${expectedY} T 780 35`}
                      fill="none"
                      stroke="#38bdf8"
                      strokeWidth="3"
                      strokeOpacity="0.8"
                    />
                    <circle cx="480" cy={expectedY} r="5" fill="#38bdf8" />
                    <text x="495" y={Math.max(22, expectedY - 4)} fill="#38bdf8" fontFamily="var(--font-mono)" fontSize="12">
                      Expected: {expectedPct.toFixed(1)}%
                    </text>
                  </>
                )}

                <path
                  d={`M 20 220 Q 240 ${Math.min(220, actualY + 35)}, 480 ${actualY}`}
                  fill="none"
                  stroke="#10b981"
                  strokeWidth="4"
                />
                <circle cx="480" cy={actualY} r="7" fill="#10b981" />
                <circle cx="480" cy={actualY} r="14" fill="none" stroke="#10b981" strokeOpacity="0.4" />
                <text x="495" y={Math.min(215, actualY + 14)} fill="#ffffff" fontFamily="var(--font-mono)" fontSize="12" fontWeight="700">
                  Reported: {reportedPct.toFixed(1)}%
                </text>
              </svg>
            </div>

            <div style={{ marginTop: '18px', display: 'flex', flexDirection: 'column', gap: '8px' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                <span>
                  Schedule: {analysis.start_date || 'Unset'} → {analysis.expected_completion_date || 'Unset'}
                </span>
                <span style={{ fontFamily: 'var(--font-mono)', color: 'var(--accent-cyan)' }}>
                  Completion: <strong>{reportedPct.toFixed(1)}%</strong>
                </span>
              </div>
              <div className="progress-bar-track" style={{ height: '10px' }}>
                <div className="progress-bar-fill cyan" style={{ width: `${reportedPct}%` }} />
              </div>
            </div>
          </div>

          {/* Core Metrics Grid */}
          <div className="pulse-stat-grid">
            <div className="summary-card emerald">
              <span className="summary-card-title">REPORTED PROGRESS</span>
              <span className="summary-card-value" style={{ color: '#34d399' }}>
                {formatNumber(analysis.reported_progress, '%')}
              </span>
              <span className="summary-card-sub">Status: {analysis.project_status}</span>
            </div>

            <div className="summary-card cyan">
              <span className="summary-card-title">EXPECTED PROGRESS</span>
              <span className="summary-card-value">
                {analysis.expected_progress !== null ? formatNumber(analysis.expected_progress, '%') : 'N/A'}
              </span>
              <span className="summary-card-sub">
                {analysis.expected_progress !== null ? 'Linear Schedule Baseline' : 'Missing Schedule Dates'}
              </span>
            </div>

            <div className="summary-card rose">
              <span className="summary-card-title">PROGRESS VARIANCE</span>
              <span className="summary-card-value" style={{ color: analysis.progress_gap !== null && Number(analysis.progress_gap) < 0 ? '#fb7185' : '#34d399' }}>
                {analysis.progress_gap !== null
                  ? `${Number(analysis.progress_gap) > 0 ? '+' : ''}${Number(analysis.progress_gap).toFixed(1)}%`
                  : 'N/A'}
              </span>
              <span className="summary-card-sub">Reported vs Expected</span>
            </div>

            <div className="summary-card amber">
              <span className="summary-card-title">DAYS REMAINING</span>
              <span className="summary-card-value" style={{ color: '#fbbf24' }}>
                {analysis.days_remaining !== null ? `${analysis.days_remaining}d` : 'N/A'}
              </span>
              <span className="summary-card-sub">Updated {analysis.days_since_last_update}d ago</span>
            </div>

            <div className="summary-card blue">
              <span className="summary-card-title">HEALTH SCORE</span>
              <span className="summary-card-value">
                {analysis.health_score !== null ? `${analysis.health_score}/100` : 'N/A'}
              </span>
              <span className="summary-card-sub">{analysis.health_indicator.replaceAll('_', ' ')}</span>
            </div>

            <div className="summary-card purple">
              <span className="summary-card-title">BUDGET UTILIZATION</span>
              <span className="summary-card-value" style={{ color: '#c084fc' }}>
                {formatNumber(analysis.budget_utilization_pct, '%')}
              </span>
              <span className="summary-card-sub">Expenditure / Sanctioned</span>
            </div>
          </div>

          {/* Risk Indicators */}
          <div className="glass-panel">
            <h4 style={{ fontSize: '0.9rem', color: '#ffffff', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.08em', marginBottom: '14px' }}>
              Traceable Schedule &amp; Progress Risk Indicators ({analysis.risk_indicators.length})
            </h4>

            {analysis.risk_indicators.length === 0 ? (
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px', color: '#34d399', fontSize: '0.86rem' }}>
                <CheckCircle2 size={16} />
                <span>No schedule or progress anomalies detected.</span>
              </div>
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                {analysis.risk_indicators.map((ind, idx) => (
                  <div
                    key={`${ind.code}-${idx}`}
                    style={{
                      padding: '14px 16px',
                      background: 'rgba(6, 12, 22, 0.55)',
                      borderRadius: '10px',
                      border: '1px solid var(--border-subtle)',
                      display: 'flex',
                      flexDirection: 'column',
                      gap: '6px',
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '8px' }}>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '8px', color: '#ffffff', fontWeight: 700, fontSize: '0.88rem' }}>
                        <AlertTriangle size={15} color="#fbbf24" />
                        <span>{ind.title}</span>
                      </div>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                        <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.76rem', color: 'var(--accent-cyan)' }}>
                          {ind.metric}
                        </span>
                        <span className={severityBadgeClass(ind.severity)} style={{ padding: '2px 8px', fontSize: '0.68rem' }}>
                          {ind.severity}
                        </span>
                      </div>
                    </div>
                    <p style={{ margin: 0, fontSize: '0.82rem', color: 'var(--text-secondary)', lineHeight: 1.5 }}>
                      {ind.detail}
                    </p>
                  </div>
                ))}
              </div>
            )}
          </div>

          {/* Explanation & Recommended Actions */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: '18px' }}>
            <div className="glass-panel">
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '10px', color: 'var(--accent-cyan)', fontWeight: 700, fontSize: '0.85rem', textTransform: 'uppercase' }}>
                <Info size={16} />
                <span>Explainable Assessment</span>
              </div>
              <p style={{ margin: 0, fontSize: '0.84rem', color: 'var(--text-secondary)', lineHeight: 1.6 }}>
                {analysis.explanation}
              </p>
              <p style={{ marginTop: '12px', marginBottom: 0, fontSize: '0.74rem', color: 'var(--text-tertiary)', fontStyle: 'italic' }}>
                {analysis.analysis_disclaimer}
              </p>
            </div>

            <div className="glass-panel">
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '10px', color: '#34d399', fontWeight: 700, fontSize: '0.85rem', textTransform: 'uppercase' }}>
                <CheckCircle2 size={16} />
                <span>Recommended Monitoring Actions</span>
              </div>
              <ul style={{ margin: 0, paddingLeft: '18px', display: 'flex', flexDirection: 'column', gap: '8px', fontSize: '0.83rem', color: 'var(--text-secondary)', lineHeight: 1.5 }}>
                {analysis.recommended_actions.map((action, idx) => (
                  <li key={idx}>{action}</li>
                ))}
              </ul>
            </div>
          </div>
        </>
      )}
    </div>
  );
};
