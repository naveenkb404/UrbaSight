import React, { useEffect, useState } from 'react';
import { 
  AlertTriangle,
  AlertCircle,
  Search, 
  ArrowUpRight,
  MapPin,
  Layers,
  RefreshCw,
  ShieldCheck
} from './Icons';
import { PROJECTS_DATA, SYSTEM_METRICS } from '../data/mockData';
import { fetchRiskFusionSummary } from '../api/riskFusionClient';

export const DashboardView = ({
  projects = PROJECTS_DATA,
  selectedProject,
  setSelectedProject,
  setActiveView,
  userState,
  authToken = null,
  authUser = null,
  onChangeLocation,
}) => {
  const [filterCategory, setFilterCategory] = useState('ALL');
  const [searchQuery, setSearchQuery] = useState('');
  const isAuthorized = Boolean(
    authToken && (authUser?.role === 'admin' || authUser?.role === 'official')
  );
  const [fusionSummary, setFusionSummary] = useState(null);
  const [fusionLoading, setFusionLoading] = useState(isAuthorized);
  const [fusionError, setFusionError] = useState('');
  const [reloadTick, setReloadTick] = useState(0);

  useEffect(() => {
    if (!isAuthorized) return;
    let cancelled = false;
    fetchRiskFusionSummary(authToken)
      .then((res) => {
        if (cancelled) return;
        setFusionSummary(res);
        setFusionError('');
      })
      .catch((err) => {
        if (cancelled) return;
        setFusionError(err.message || 'Unable to load Risk Fusion portfolio intelligence.');
      })
      .finally(() => {
        if (!cancelled) setFusionLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [authToken, isAuthorized, reloadTick]);

  const handleRefreshFusion = () => {
    setFusionLoading(true);
    setFusionError('');
    setReloadTick((t) => t + 1);
  };

  const filteredProjects = projects.filter((proj) => {
    const matchesCat = filterCategory === 'ALL' || proj.riskLevel.toUpperCase().includes(filterCategory);
    const matchesSearch = proj.name.toLowerCase().includes(searchQuery.toLowerCase()) ||
                          proj.id.toLowerCase().includes(searchQuery.toLowerCase()) ||
                          proj.contractor.toLowerCase().includes(searchQuery.toLowerCase());
    return matchesCat && matchesSearch;
  });

  const getRiskBadgeClass = (riskLevel) => {
    switch (riskLevel) {
      case 'Healthy': return 'status-badge healthy';
      case 'High Risk': return 'status-badge high-risk';
      case 'Investigation Required': return 'status-badge investigation-required';
      default: return 'status-badge attention-required';
    }
  };

  return (
    <div className="view-container">
      {/* Government Official Jurisdiction Banner (Section 9) */}
      <div className="summary-area-card" style={{ padding: '14px 20px', background: 'rgba(10, 22, 38, 0.75)' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '10px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            <MapPin size={16} color="var(--accent-cyan)" />
            <span style={{ fontSize: '0.78rem', color: 'var(--text-tertiary)', textTransform: 'uppercase', letterSpacing: '0.08em', fontWeight: 700 }}>
              GOVERNMENT JURISDICTION:
            </span>
            <span style={{ color: '#ffffff', fontWeight: 700, fontSize: '0.92rem' }}>
              {userState?.location?.district || 'Coimbatore'} District, {userState?.location?.state || 'Tamil Nadu'}
            </span>
            <span style={{ fontSize: '0.75rem', color: 'var(--accent-cyan)' }}>
              ({userState?.location?.city || 'Coimbatore'} Municipal Area)
            </span>
          </div>

          <button 
            className="secondary-ghost-btn" 
            style={{ padding: '4px 10px', fontSize: '0.75rem' }}
            onClick={onChangeLocation}
          >
            Change Jurisdiction
          </button>
        </div>
      </div>

      {/* Top Header Section */}
      <div className="view-header-section">
        <div className="view-title-group">
          <h2 className="view-heading">Project Intelligence</h2>
          <p className="view-subheading">
            Monitor public projects, understand risk, and prioritize investigation within your jurisdiction.
          </p>
        </div>

        <div className="view-header-actions">
          <button 
            className="action-btn-primary"
            onClick={() => setActiveView('risk')}
          >
            <AlertTriangle size={15} />
            <span>Open Risk Console</span>
          </button>
        </div>
      </div>

      {/* 6 Summary Cards (Backed by live Risk Fusion summary when authenticated) */}
      <div className="summary-cards-grid">
        <div className="summary-card cyan">
          <span className="summary-card-title">ASSESSED PROJECTS</span>
          <span className="summary-card-value">
            {fusionSummary ? fusionSummary.assessed_projects : projects.length || SYSTEM_METRICS.totalProjects}
          </span>
          <span className="summary-card-sub">
            {fusionSummary
              ? `of ${fusionSummary.total_projects} Active (${fusionSummary.insufficient_data_count} Insufficient Data)`
              : 'Active Municipal Works'}
          </span>
        </div>

        <div className="summary-card blue">
          <span className="summary-card-title">AVG CONFIDENCE & COVERAGE</span>
          <span className="summary-card-value">
            {fusionSummary && fusionSummary.avg_confidence_score !== null
              ? `${fusionSummary.avg_confidence_score}%`
              : SYSTEM_METRICS.totalExpenditure}
          </span>
          <span className="summary-card-sub">
            {fusionSummary && fusionSummary.avg_data_coverage_pct !== null
              ? `Data Coverage: ${fusionSummary.avg_data_coverage_pct}%`
              : 'Sanctioned Capital Base'}
          </span>
        </div>

        <div className="summary-card emerald">
          <span className="summary-card-title">LOW RISK</span>
          <span className="summary-card-value" style={{ color: '#34d399' }}>
            {fusionSummary ? fusionSummary.low_risk_count : SYSTEM_METRICS.healthyProjects}
          </span>
          <span className="summary-card-sub">Within Baseline Tolerances</span>
        </div>

        <div className="summary-card amber">
          <span className="summary-card-title">MODERATE / INFO NEEDED</span>
          <span className="summary-card-value" style={{ color: '#fbbf24' }}>
            {fusionSummary ? fusionSummary.moderate_risk_count : SYSTEM_METRICS.attentionRequired}
          </span>
          <span className="summary-card-sub">
            {fusionSummary
              ? `${fusionSummary.projects_requiring_info_count} Project(s) Missing Data`
              : 'Minor Variance / Lag'}
          </span>
        </div>

        <div className="summary-card rose">
          <span className="summary-card-title">HIGH / CRITICAL PRIORITY</span>
          <span className="summary-card-value" style={{ color: '#fb7185' }}>
            {fusionSummary ? fusionSummary.high_priority_count : SYSTEM_METRICS.highRisk}
          </span>
          <span className="summary-card-sub">
            {fusionSummary
              ? `High: ${fusionSummary.high_risk_count} • Critical: ${fusionSummary.critical_risk_count}`
              : 'Cost / Schedule Anomaly'}
          </span>
        </div>

        <div className="summary-card purple">
          <span className="summary-card-title">INSUFFICIENT DATA</span>
          <span className="summary-card-value" style={{ color: '#c084fc' }}>
            {fusionSummary ? fusionSummary.insufficient_data_count : SYSTEM_METRICS.priorityInvestigations}
          </span>
          <span className="summary-card-sub">Distinguished From Low Risk</span>
        </div>
      </div>

      {/* Phase 9 Unified Risk Fusion Dimension Averages & Investigation Priority Queue */}
      {isAuthorized && (
        <div className="glass-panel" style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
          <div className="glass-panel-header" style={{ flexWrap: 'wrap', gap: '8px' }}>
            <div className="panel-title">
              <ShieldCheck size={18} color="var(--accent-cyan)" />
              <span>Unified Risk Fusion Intelligence (Six-Engine Portfolio Summary)</span>
            </div>
            <button
              type="button"
              className="action-btn-secondary"
              onClick={handleRefreshFusion}
              disabled={fusionLoading}
            >
              <RefreshCw size={14} />
              <span>{fusionLoading ? 'Syncing...' : 'Sync Risk Fusion'}</span>
            </button>
          </div>

          {fusionError && (
            <div style={{ fontSize: '0.8rem', color: '#fb7185', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span>{fusionError}</span>
              <button type="button" className="action-btn-secondary" onClick={handleRefreshFusion}>Retry</button>
            </div>
          )}

          {fusionSummary && (
            <>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: '10px' }}>
                {Object.entries(fusionSummary.dimension_averages || {}).map(([dimKey, avgVal]) => (
                  <div key={dimKey} style={{ padding: '10px', borderRadius: '8px', background: 'rgba(6, 13, 24, 0.7)' }}>
                    <span className="metric-label" style={{ fontSize: '0.66rem' }}>{dimKey.replaceAll('_', ' ')}</span>
                    <div style={{ fontFamily: 'var(--font-mono)', fontSize: '1.05rem', fontWeight: 700, color: avgVal === null ? 'var(--text-tertiary)' : '#00f2fe', marginTop: '2px' }}>
                      {avgVal !== null ? `${avgVal}/100` : 'N/A'}
                    </div>
                  </div>
                ))}
              </div>

              {fusionSummary.priority_projects.length > 0 && (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
                  <span className="metric-label">INVESTIGATION PRIORITY QUEUE</span>
                  {fusionSummary.priority_projects.slice(0, 4).map((item) => (
                    <div
                      key={item.project_id}
                      style={{
                        display: 'flex',
                        justifyContent: 'space-between',
                        alignItems: 'center',
                        padding: '8px 12px',
                        borderRadius: '8px',
                        background: 'rgba(6, 13, 24, 0.65)',
                        fontSize: '0.78rem',
                        flexWrap: 'wrap',
                        gap: '8px',
                      }}
                    >
                      <span style={{ color: '#ffffff', fontWeight: 600 }}>
                        <code style={{ color: 'var(--accent-cyan)', marginRight: '8px' }}>{item.project_code}</code>
                        {item.project_name}
                      </span>
                      <div style={{ display: 'flex', gap: '10px', alignItems: 'center', fontFamily: 'var(--font-mono)' }}>
                        <span style={{ color: item.risk_classification === 'CRITICAL' || item.risk_classification === 'HIGH' ? '#fb7185' : '#fbbf24' }}>
                          {item.risk_classification} {item.overall_risk_score !== null ? `(${item.overall_risk_score})` : ''}
                        </span>
                        <span style={{ color: 'var(--text-tertiary)', fontSize: '0.72rem' }}>
                          Conf: {item.confidence_score}% • Cov: {item.data_coverage_pct}%
                        </span>
                        <button
                          type="button"
                          className="secondary-ghost-btn"
                          style={{ padding: '3px 8px', fontSize: '0.72rem' }}
                          onClick={() => {
                            const match = projects.find((p) => p.dbId === item.project_id);
                            if (match) setSelectedProject(match);
                            setActiveView('explainaudit');
                          }}
                        >
                          ExplainAudit
                        </button>
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </>
          )}
        </div>
      )}

      {/* Main Project Dossier Portfolio Table */}
      <div className="glass-panel">
        <div className="glass-panel-header">
          <div className="panel-title">
            <Layers size={18} color="var(--accent-cyan)" />
            <span>Active Public Infrastructure Portfolio</span>
          </div>

          <div style={{ display: 'flex', gap: '12px', alignItems: 'center' }}>
            <div style={{
              display: 'flex',
              alignItems: 'center',
              background: 'rgba(6, 12, 22, 0.6)',
              border: '1px solid var(--border-subtle)',
              borderRadius: '8px',
              padding: '6px 12px',
              gap: '8px'
            }}>
              <Search size={14} color="var(--text-tertiary)" />
              <input
                type="text"
                placeholder="Filter by ID, contractor, or title..."
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                style={{
                  background: 'transparent',
                  border: 'none',
                  outline: 'none',
                  color: '#ffffff',
                  fontSize: '0.8rem',
                  width: '210px'
                }}
              />
            </div>

            <div style={{ display: 'flex', gap: '4px' }}>
              {['ALL', 'HEALTHY', 'ATTENTION', 'HIGH RISK'].map((cat) => (
                <button
                  key={cat}
                  className={`switcher-pill-btn ${filterCategory === cat ? 'active' : ''}`}
                  onClick={() => setFilterCategory(cat)}
                >
                  {cat}
                </button>
              ))}
            </div>
          </div>
        </div>

        <div className="project-table-container">
          <table className="intelligence-table">
            <thead>
              <tr>
                <th>Project Identifier</th>
                <th>Location / Sector</th>
                <th>Contractor & Entity</th>
                <th>Budget / Spend</th>
                <th>Physical Progress</th>
                <th>Health / Risk</th>
                <th>Status State</th>
                <th>Action</th>
              </tr>
            </thead>
            <tbody>
              {filteredProjects.map((proj) => {
                const isSelected = selectedProject.shortId === proj.shortId;
                return (
                  <tr 
                    key={proj.id}
                    style={{ background: isSelected ? 'rgba(0, 242, 254, 0.06)' : 'transparent' }}
                  >
                    <td>
                      <div className="project-name-cell">
                        <span className="project-id-sub">{proj.id}</span>
                        <span className="project-name-title">{proj.name}</span>
                      </div>
                    </td>

                    <td>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '5px', fontSize: '0.8rem' }}>
                        <MapPin size={13} color="var(--text-tertiary)" />
                        <span>{proj.location}</span>
                      </div>
                    </td>

                    <td>
                      <span style={{ fontSize: '0.82rem', color: 'var(--text-secondary)' }}>
                        {proj.contractor}
                      </span>
                    </td>

                    <td>
                      <div style={{ display: 'flex', flexDirection: 'column', gap: '2px', fontFamily: 'var(--font-mono)' }}>
                        <span style={{ fontWeight: 600, color: '#ffffff' }}>{proj.expenditure}</span>
                        <span style={{ fontSize: '0.7rem', color: 'var(--text-tertiary)' }}>of {proj.budget}</span>
                      </div>
                    </td>

                    <td style={{ minWidth: '140px' }}>
                      <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
                        <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.75rem', fontFamily: 'var(--font-mono)' }}>
                          <span>{proj.progress}%</span>
                          <span style={{ color: 'var(--text-tertiary)' }}>Plan: {proj.plannedProgress}%</span>
                        </div>
                        <div className="progress-bar-track">
                          <div 
                            className={`progress-bar-fill ${proj.riskLevel === 'Healthy' ? 'emerald' : proj.riskLevel === 'High Risk' ? 'rose' : 'amber'}`}
                            style={{ width: `${proj.progress}%` }}
                          />
                        </div>
                      </div>
                    </td>

                    <td>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                        <span style={{ fontFamily: 'var(--font-mono)', fontWeight: 700, color: 'var(--accent-cyan)' }}>
                          {proj.healthScore} <span style={{ fontSize: '0.7rem', color: 'var(--text-tertiary)' }}>/100</span>
                        </span>
                      </div>
                    </td>

                    <td>
                      <div className={getRiskBadgeClass(proj.riskLevel)}>
                        <AlertCircle size={12} />
                        <span>{proj.riskLevel}</span>
                      </div>
                    </td>

                    <td>
                      <button
                        className="secondary-ghost-btn"
                        style={{ padding: '6px 12px', fontSize: '0.75rem' }}
                        onClick={() => {
                          setSelectedProject(proj);
                          setActiveView('intelligence');
                        }}
                      >
                        <span>Inspect</span>
                        <ArrowUpRight size={13} />
                      </button>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
};
