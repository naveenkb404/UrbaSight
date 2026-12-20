import React, { useEffect, useState } from 'react';
import {
  AlertCircle,
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Info,
  RefreshCw,
  Scale,
  TrendingUp,
} from './Icons';
import { fetchFairCostById, fetchFairCostSummary } from '../api/analyticsClient';

function riskBadgeClass(classification) {
  if (classification === 'HIGH_COST_ANOMALY' || classification === 'ELEVATED_RISK') {
    return 'status-badge high-risk';
  }
  if (classification === 'MODERATE_VARIANCE') return 'status-badge attention-required';
  return 'status-badge healthy';
}

function formatLakhs(value) {
  if (value === null || value === undefined) return 'N/A';
  return `₹${Number(value).toFixed(2)} Lakhs`;
}

export const FairCostView = ({
  projects = [],
  selectedProject,
  setSelectedProject,
  setActiveView,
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
        const sumData = await fetchFairCostSummary(authToken);
        if (cancelled) return;
        setSummary(sumData);

        const targetId = selectedDbId || sumData.items?.[0]?.project_id || null;
        if (targetId) {
          const detail = await fetchFairCostById(authToken, targetId);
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
          setErrorMsg(err.message || 'Unable to load FairCost AI analysis.');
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

  const isElevated =
    analysis &&
    (analysis.risk_classification === 'ELEVATED_RISK' ||
      analysis.risk_classification === 'HIGH_COST_ANOMALY');

  return (
    <div className="view-container">
      {/* Header */}
      <div className="view-header-section">
        <div className="view-title-group">
          <h2 className="view-heading">FairCost AI Expenditure Intelligence</h2>
          <p className="view-subheading">
            Deterministic budget utilization tracking, overrun detection, and category peer cost benchmarking.
          </p>
        </div>

        <div className="view-header-actions" style={{ display: 'flex', gap: '10px', alignItems: 'center' }}>
          {analysis && (
            <div className={riskBadgeClass(analysis.risk_classification)}>
              <Scale size={14} />
              <span>{analysis.risk_classification.replaceAll('_', ' ')}</span>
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

      {/* Portfolio FairCost Summary Strip */}
      {summary && (
        <div className="pulse-stat-grid">
          <div className="summary-card cyan">
            <span className="summary-card-title">TOTAL SANCTIONED</span>
            <span className="summary-card-value">{formatLakhs(summary.total_sanctioned_amount)}</span>
            <span className="summary-card-sub">{summary.total_projects_analyzed} Active Projects</span>
          </div>
          <div className="summary-card emerald">
            <span className="summary-card-title">TOTAL EXPENDITURE</span>
            <span className="summary-card-value" style={{ color: '#34d399' }}>
              {formatLakhs(summary.total_expenditure_amount)}
            </span>
            <span className="summary-card-sub">
              Portfolio Utilization:{' '}
              {summary.portfolio_utilization_pct !== null
                ? `${Number(summary.portfolio_utilization_pct).toFixed(1)}%`
                : 'N/A'}
            </span>
          </div>
          <div className="summary-card rose">
            <span className="summary-card-title">OVERRUN PROJECTS</span>
            <span className="summary-card-value" style={{ color: '#fb7185' }}>
              {summary.overrun_project_count}
            </span>
            <span className="summary-card-sub">Expenditure &gt; Sanctioned</span>
          </div>
          <div className="summary-card amber">
            <span className="summary-card-title">ELEVATED / HIGH SIGNALS</span>
            <span className="summary-card-value" style={{ color: '#fbbf24' }}>
              {summary.elevated_or_high_risk_count}
            </span>
            <span className="summary-card-sub">Flagged for Audit Review</span>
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
            Benchmark Project:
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
          Running deterministic FairCost AI financial analysis on live PostgreSQL data...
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
          No active projects exist in PostgreSQL yet. Create a project in Admin Control to view live FairCost AI analytics.
        </div>
      )}

      {/* Live FairCost Analysis */}
      {!isLoading && !errorMsg && analysis && (
        <>
          {/* Hero Comparison: Sanctioned Budget vs Recorded Expenditure */}
          <div className="faircost-comparison-container">
            <div className="cost-hero-box expected">
              <span style={{ fontSize: '0.72rem', color: 'var(--text-tertiary)', letterSpacing: '0.12em', textTransform: 'uppercase', fontWeight: 700 }}>
                SANCTIONED BUDGET
              </span>
              <div className="cost-huge-figure" style={{ color: '#34d399' }}>
                {formatLakhs(analysis.sanctioned_amount)}
              </div>
              <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                {analysis.project_code} • {analysis.project_category} ({analysis.district}, {analysis.state})
              </div>
            </div>

            <div className="cost-hero-box reported">
              <span style={{ fontSize: '0.72rem', color: 'var(--text-tertiary)', letterSpacing: '0.12em', textTransform: 'uppercase', fontWeight: 700 }}>
                RECORDED EXPENDITURE
              </span>
              <div className="cost-huge-figure" style={{ color: isElevated ? '#fb7185' : '#38bdf8' }}>
                {formatLakhs(analysis.expenditure_amount)}
              </div>
              <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                Utilization:{' '}
                <strong>
                  {analysis.expenditure_utilization_pct !== null
                    ? `${Number(analysis.expenditure_utilization_pct).toFixed(1)}%`
                    : 'N/A'}
                </strong>{' '}
                • Remaining: <strong>{formatLakhs(analysis.remaining_budget)}</strong>
              </div>
            </div>
          </div>

          {/* Financial Signal Banner */}
          <div className="cost-anomaly-indicator-banner">
            <div style={{ display: 'flex', alignItems: 'center', gap: '14px' }}>
              <div
                style={{
                  width: '42px',
                  height: '42px',
                  borderRadius: '10px',
                  background: isElevated ? 'rgba(244, 63, 94, 0.2)' : 'rgba(16, 185, 129, 0.2)',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  color: isElevated ? '#fb7185' : '#34d399',
                }}
              >
                {isElevated ? <AlertTriangle size={22} /> : <CheckCircle2 size={22} />}
              </div>
              <div>
                <div style={{ fontFamily: 'var(--font-display)', fontSize: '1.05rem', fontWeight: 800, color: '#ffffff' }}>
                  FINANCIAL RISK CLASSIFICATION: {analysis.risk_classification.replaceAll('_', ' ')}
                </div>
                <div style={{ fontSize: '0.82rem', color: 'var(--text-secondary)' }}>
                  Budget Variance:{' '}
                  <strong style={{ color: Number(analysis.budget_variance) > 0 ? '#fb7185' : '#34d399' }}>
                    {Number(analysis.budget_variance) > 0 ? '+' : ''}
                    {formatLakhs(analysis.budget_variance)}
                  </strong>{' '}
                  ({analysis.budget_variance_pct !== null ? `${Number(analysis.budget_variance_pct).toFixed(1)}%` : 'N/A'})
                </div>
              </div>
            </div>

            {setActiveView && (
              <button
                type="button"
                className="action-btn-primary"
                onClick={() => setActiveView('intelligence')}
              >
                <span>Open Project Dossier</span>
                <ArrowRight size={14} />
              </button>
            )}
          </div>

          {/* Category Peer Benchmark */}
          <div className="glass-panel">
            <div className="glass-panel-header">
              <div className="panel-title">
                <TrendingUp size={18} color="var(--accent-cyan)" />
                <span>Category Peer Benchmark ({analysis.category_benchmark.category})</span>
              </div>
              <span style={{ fontSize: '0.75rem', color: 'var(--text-tertiary)', fontFamily: 'var(--font-mono)' }}>
                PEERS: {analysis.category_benchmark.peer_count} • {analysis.category_benchmark.peer_comparison_status}
              </span>
            </div>

            {analysis.category_benchmark.peer_comparison_status === 'INSUFFICIENT_PEERS' ? (
              <p style={{ margin: 0, fontSize: '0.83rem', color: 'var(--text-secondary)' }}>
                At least 2 active projects in category &ldquo;{analysis.category_benchmark.category}&rdquo; are required for peer benchmarking. No synthetic benchmark was fabricated.
              </p>
            ) : (
              <div className="pulse-stat-grid">
                <div className="summary-card cyan">
                  <span className="summary-card-title">CATEGORY MEDIAN</span>
                  <span className="summary-card-value">
                    {formatLakhs(analysis.category_benchmark.category_median_sanctioned)}
                  </span>
                  <span className="summary-card-sub">Across {analysis.category_benchmark.peer_count} Active Works</span>
                </div>
                <div className="summary-card blue">
                  <span className="summary-card-title">CATEGORY MEAN</span>
                  <span className="summary-card-value">
                    {formatLakhs(analysis.category_benchmark.category_mean_sanctioned)}
                  </span>
                  <span className="summary-card-sub">Average Sanctioned Budget</span>
                </div>
                <div className="summary-card amber">
                  <span className="summary-card-title">ALLOCATION VARIANCE</span>
                  <span className="summary-card-value" style={{ color: '#fbbf24' }}>
                    {analysis.category_benchmark.allocation_variance_vs_median_pct !== null
                      ? `${Number(analysis.category_benchmark.allocation_variance_vs_median_pct) > 0 ? '+' : ''}${Number(analysis.category_benchmark.allocation_variance_vs_median_pct).toFixed(1)}%`
                      : 'N/A'}
                  </span>
                  <span className="summary-card-sub">Vs Category Median</span>
                </div>
                <div className="summary-card emerald">
                  <span className="summary-card-title">AVG PEER UTILIZATION</span>
                  <span className="summary-card-value" style={{ color: '#34d399' }}>
                    {analysis.category_benchmark.category_mean_utilization_pct !== null
                      ? `${Number(analysis.category_benchmark.category_mean_utilization_pct).toFixed(1)}%`
                      : 'N/A'}
                  </span>
                  <span className="summary-card-sub">Category Spend Average</span>
                </div>
              </div>
            )}
          </div>

          {/* Risk Indicators */}
          <div className="glass-panel">
            <h4 style={{ fontSize: '0.9rem', color: '#ffffff', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.08em', marginBottom: '14px' }}>
              Traceable Financial Signals ({analysis.risk_indicators.length})
            </h4>
            {analysis.risk_indicators.length === 0 ? (
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px', color: '#34d399', fontSize: '0.86rem' }}>
                <CheckCircle2 size={16} />
                <span>Expenditure and allocation fall within normal deterministic thresholds.</span>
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
                        <span className={riskBadgeClass(ind.severity === 'CRITICAL' ? 'HIGH_COST_ANOMALY' : ind.severity === 'HIGH' ? 'ELEVATED_RISK' : 'MODERATE_VARIANCE')} style={{ padding: '2px 8px', fontSize: '0.68rem' }}>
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

          {/* Explanation & Audit Recommendations */}
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))', gap: '18px' }}>
            <div className="glass-panel">
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '10px', color: 'var(--accent-cyan)', fontWeight: 700, fontSize: '0.85rem', textTransform: 'uppercase' }}>
                <Info size={16} />
                <span>Explainable Financial Analysis</span>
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
                <span>Recommended Audit Examination Steps</span>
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
