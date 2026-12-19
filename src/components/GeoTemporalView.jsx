import React, { useEffect, useState } from 'react';
import {
  AlertCircle,
  AlertTriangle,
  ArrowRight,
  Calendar,
  CheckCircle2,
  Compass,
  Info,
  Layers,
  MapPin,
  Mountain,
  RefreshCw,
} from './Icons';
import { TerraVerifyPanel } from './TerraVerifyPanel';
import {
  fetchGeoTemporalClusters,
  fetchGeoTemporalDistribution,
  fetchGeoTemporalRegionalComparison,
  fetchGeoTemporalSpatialRisks,
  fetchGeoTemporalSummary,
  fetchGeoTemporalTemporalTrends,
  fetchProjectGeoTemporal,
} from '../api/analyticsClient';

function severityBadgeClass(sev) {
  if (sev === 'CRITICAL' || sev === 'HIGH') return 'status-badge high-risk';
  if (sev === 'MEDIUM' || sev === 'ELEVATED' || sev === 'MODERATE') {
    return 'status-badge attention-required';
  }
  return 'status-badge healthy';
}

export const GeoTemporalView = ({
  projects = [],
  selectedProject,
  setSelectedProject,
  setActiveView,
  authToken,
}) => {
  const [activeTab, setActiveTab] = useState('proximity'); // proximity | clusters | risks | temporal
  const [granularity, setGranularity] = useState('monthly'); // monthly | quarterly
  const [radiusMeters, setRadiusMeters] = useState(2000);
  const [reloadTick, setReloadTick] = useState(0);

  const [isLoading, setIsLoading] = useState(Boolean(authToken));
  const [errorMsg, setErrorMsg] = useState('');

  const [summary, setSummary] = useState(null);
  const [distribution, setDistribution] = useState(null);
  const [clusters, setClusters] = useState(null);
  const [spatialRisks, setSpatialRisks] = useState(null);
  const [temporalTrends, setTemporalTrends] = useState(null);
  const [regionalComparison, setRegionalComparison] = useState(null);
  const [projectGeo, setProjectGeo] = useState(null);

  const selectedDbId = selectedProject?.dbId || projects[0]?.dbId || null;

  useEffect(() => {
    if (!authToken) return;
    let cancelled = false;

    const loadAll = async () => {
      try {
        const [sumRes, distRes, clusRes, riskRes, tempRes, compRes] = await Promise.all([
          fetchGeoTemporalSummary(authToken, { eps_meters: radiusMeters }),
          fetchGeoTemporalDistribution(authToken),
          fetchGeoTemporalClusters(authToken, { eps_meters: radiusMeters }),
          fetchGeoTemporalSpatialRisks(authToken),
          fetchGeoTemporalTemporalTrends(authToken, { granularity }),
          fetchGeoTemporalRegionalComparison(authToken),
        ]);
        if (cancelled) return;
        setSummary(sumRes);
        setDistribution(distRes);
        setClusters(clusRes);
        setSpatialRisks(riskRes);
        setTemporalTrends(tempRes);
        setRegionalComparison(compRes);

        if (selectedDbId) {
          const projRes = await fetchProjectGeoTemporal(authToken, selectedDbId, {
            radius_meters: radiusMeters,
          });
          if (!cancelled) setProjectGeo(projRes);
        } else {
          setProjectGeo(null);
        }
        setErrorMsg('');
      } catch (err) {
        if (!cancelled) {
          setErrorMsg(err.message || 'Unable to load GeoTemporal AI analytics.');
        }
      } finally {
        if (!cancelled) setIsLoading(false);
      }
    };

    loadAll();
    return () => {
      cancelled = true;
    };
  }, [authToken, selectedDbId, radiusMeters, granularity, reloadTick]);

  const handleRefresh = () => {
    setIsLoading(true);
    setErrorMsg('');
    setReloadTick((t) => t + 1);
  };

  const maxTemporalCount = temporalTrends?.buckets?.length
    ? Math.max(
        1,
        ...temporalTrends.buckets.map((b) =>
          Math.max(b.created_count, b.started_count, b.expected_completion_count)
        )
      )
    : 1;

  return (
    <div className="view-container">
      {/* Header */}
      <div className="view-header-section">
        <div className="view-title-group">
          <h2 className="view-heading">GeoTemporal AI Intelligence Engine</h2>
          <p className="view-subheading">
            PostGIS WGS84 spatial clustering, geographic risk concentration, regional correlation, and temporal trends.
          </p>
        </div>

        <div className="view-header-actions" style={{ display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap' }}>
          <select
            className="form-input"
            style={{ width: 'auto', padding: '6px 10px', fontSize: '0.78rem' }}
            value={radiusMeters}
            onChange={(e) => {
              setIsLoading(true);
              setRadiusMeters(Number(e.target.value));
            }}
            aria-label="Spatial proximity radius"
          >
            <option value={500}>Radius: 500 m</option>
            <option value={2000}>Radius: 2 km</option>
            <option value={5000}>Radius: 5 km</option>
            <option value={15000}>Radius: 15 km</option>
          </select>

          <button
            type="button"
            className="action-btn-secondary"
            onClick={handleRefresh}
            disabled={isLoading}
          >
            <RefreshCw size={14} />
            <span>Refresh</span>
          </button>
        </div>
      </div>

      {/* Executive Summary Strip */}
      {summary && (
        <div className="pulse-stat-grid">
          <div className="summary-card cyan">
            <span className="summary-card-title">ACTIVE PROJECTS</span>
            <span className="summary-card-value">{summary.total_projects}</span>
            <span className="summary-card-sub">
              {summary.total_states} State(s) • {summary.total_districts} District(s)
            </span>
          </div>
          <div className="summary-card emerald">
            <span className="summary-card-title">GEOCODED COVERAGE</span>
            <span className="summary-card-value" style={{ color: '#34d399' }}>
              {summary.coordinate_completeness_pct !== null
                ? `${Number(summary.coordinate_completeness_pct).toFixed(1)}%`
                : 'N/A'}
            </span>
            <span className="summary-card-sub">
              {summary.geocoded_projects} of {summary.total_projects} WGS84 points
            </span>
          </div>
          <div className="summary-card blue">
            <span className="summary-card-title">POSTGIS CLUSTERS</span>
            <span className="summary-card-value">{summary.cluster_count}</span>
            <span className="summary-card-sub">
              {summary.clustered_projects} Clustered • {summary.isolated_projects} Isolated
            </span>
          </div>
          <div className="summary-card rose">
            <span className="summary-card-title">ELEVATED RISK REGIONS</span>
            <span className="summary-card-value" style={{ color: '#fb7185' }}>
              {summary.elevated_risk_regions_count}
            </span>
            <span className="summary-card-sub">
              {summary.delayed_or_overdue_projects} Delayed/Overdue Works
            </span>
          </div>
        </div>
      )}

      {/* Analytical Sub-Navigation Tabs */}
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '10px' }}>
        <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
          {[
            { id: 'proximity', label: 'Project Proximity & Distribution', icon: Compass },
            { id: 'clusters', label: 'PostGIS Spatial Clusters', icon: Layers },
            { id: 'risks', label: 'Regional Risks & Comparison', icon: AlertTriangle },
            { id: 'temporal', label: 'Temporal Activity Trends', icon: Calendar },
            { id: 'terraverify', label: 'TerraVerify AI', icon: Mountain },
          ].map((tab) => {
            const Icon = tab.icon;
            return (
              <button
                key={tab.id}
                type="button"
                className={`switcher-pill-btn ${activeTab === tab.id ? 'active' : ''}`}
                onClick={() => setActiveTab(tab.id)}
              >
                <Icon size={14} />
                <span>{tab.label}</span>
              </button>
            );
          })}
        </div>

        {projects.length > 0 && activeTab === 'proximity' && (
          <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap' }}>
            <span style={{ fontSize: '0.72rem', color: 'var(--text-tertiary)', textTransform: 'uppercase' }}>
              Target:
            </span>
            {projects.slice(0, 8).map((proj) => (
              <button
                key={proj.dbId || proj.shortId}
                type="button"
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
      </div>

      {/* Loading / Error / Empty States */}
      {isLoading && (
        <div className="glass-panel" style={{ padding: '28px', textAlign: 'center', color: 'var(--text-secondary)' }}>
          Running PostGIS WGS84 GeoTemporal analysis on PostgreSQL 17...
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
          <button type="button" className="action-btn-secondary" onClick={handleRefresh}>
            Retry
          </button>
        </div>
      )}

      {!isLoading && !errorMsg && summary && summary.total_projects === 0 && (
        <div className="glass-panel" style={{ padding: '28px', textAlign: 'center', color: 'var(--text-tertiary)' }}>
          No active projects exist in PostgreSQL yet. Register projects with WGS84 coordinates in Admin Control to run GeoTemporal AI.
        </div>
      )}

      {/* TAB 1: Project Proximity HUD + Geographic Distribution */}
      {!isLoading && !errorMsg && summary && summary.total_projects > 0 && activeTab === 'proximity' && (
        <div className="geotemporal-grid">
          {/* Left: Spatial HUD & Nearby PostGIS Matches */}
          <div className="glass-panel" style={{ display: 'flex', flexDirection: 'column', gap: '14px', padding: '20px' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '8px' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                <Compass size={16} color="var(--accent-cyan)" />
                <span style={{ fontFamily: 'var(--font-display)', fontWeight: 700, fontSize: '0.95rem', color: '#ffffff' }}>
                  PostGIS WGS84 Proximity Radar ({radiusMeters}m)
                </span>
              </div>
              {projectGeo && (
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.72rem', color: 'var(--accent-cyan)' }}>
                  {projectGeo.has_coordinates
                    ? `${Number(projectGeo.latitude).toFixed(4)}° N, ${Number(projectGeo.longitude).toFixed(4)}° E`
                    : 'NO COORDINATES (INSUFFICIENT_DATA)'}
                </span>
              )}
            </div>

            {projectGeo && !projectGeo.has_coordinates ? (
              <div style={{ padding: '22px', borderRadius: '10px', background: 'rgba(245, 158, 11, 0.1)', border: '1px solid rgba(245, 158, 11, 0.35)', color: '#fbbf24', fontSize: '0.84rem' }}>
                Project {projectGeo.project_code} has NULL latitude/longitude. Spatial proximity search is skipped without inventing coordinates.
              </div>
            ) : projectGeo ? (
              <>
                <div className="hud-map-canvas-container" style={{ minHeight: '220px' }}>
                  <div
                    style={{
                      position: 'absolute',
                      inset: 0,
                      backgroundImage:
                        'linear-gradient(rgba(56, 189, 248, 0.07) 1px, transparent 1px), linear-gradient(90deg, rgba(56, 189, 248, 0.07) 1px, transparent 1px)',
                      backgroundSize: '40px 40px',
                    }}
                  />
                  <div className="map-radar-sweep" />
                  <div
                    style={{
                      position: 'absolute',
                      top: '50%',
                      left: '50%',
                      width: '170px',
                      height: '170px',
                      borderRadius: '50%',
                      border: '1.5px dashed rgba(0, 242, 254, 0.45)',
                      transform: 'translate(-50%, -50%)',
                    }}
                  />
                  {/* Center Target Pin */}
                  <div
                    style={{
                      position: 'absolute',
                      top: '50%',
                      left: '50%',
                      transform: 'translate(-50%, -50%)',
                      display: 'flex',
                      flexDirection: 'column',
                      alignItems: 'center',
                    }}
                  >
                    <div style={{ width: '16px', height: '16px', borderRadius: '50%', background: '#00f2fe', border: '2px solid #ffffff', boxShadow: '0 0 14px #00f2fe' }} />
                    <span style={{ marginTop: '4px', fontFamily: 'var(--font-mono)', fontSize: '0.7rem', color: '#ffffff', background: 'rgba(6, 14, 26, 0.9)', padding: '2px 6px', borderRadius: '4px' }}>
                      {projectGeo.project_code}
                    </span>
                  </div>

                  {/* Nearby Neighbors */}
                  {projectGeo.nearby_projects.slice(0, 6).map((nbr, idx) => {
                    const angle = (idx / Math.max(1, Math.min(6, projectGeo.nearby_projects.length))) * Math.PI * 2;
                    const ratio = Math.min(1, Number(nbr.distance_meters) / Math.max(1, radiusMeters));
                    const px = 50 + Math.cos(angle) * (18 + ratio * 24);
                    const py = 50 + Math.sin(angle) * (18 + ratio * 24);
                    return (
                      <div
                        key={nbr.project_id}
                        style={{
                          position: 'absolute',
                          left: `${px}%`,
                          top: `${py}%`,
                          transform: 'translate(-50%, -50%)',
                          display: 'flex',
                          flexDirection: 'column',
                          alignItems: 'center',
                        }}
                      >
                        <div style={{ width: '12px', height: '12px', borderRadius: '50%', background: nbr.same_category ? '#fb7185' : '#34d399', border: '1.5px solid #ffffff' }} />
                        <span style={{ marginTop: '3px', fontFamily: 'var(--font-mono)', fontSize: '0.66rem', color: '#e2e8f0', background: 'rgba(6, 14, 26, 0.85)', padding: '1px 5px', borderRadius: '4px' }}>
                          {nbr.project_code} ({Number(nbr.distance_meters).toFixed(0)}m)
                        </span>
                      </div>
                    );
                  })}
                </div>

                <p style={{ margin: 0, fontSize: '0.83rem', color: 'var(--text-secondary)', lineHeight: 1.55 }}>
                  {projectGeo.explanation}
                </p>

                {projectGeo.nearby_projects.length === 0 ? (
                  <div style={{ fontSize: '0.8rem', color: 'var(--text-tertiary)' }}>
                    No other active geocoded projects found within {radiusMeters}m.
                  </div>
                ) : (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                    {projectGeo.nearby_projects.slice(0, 5).map((nbr) => (
                      <div
                        key={nbr.project_id}
                        style={{
                          padding: '10px 12px',
                          borderRadius: '8px',
                          background: 'rgba(6, 12, 22, 0.55)',
                          border: '1px solid var(--border-subtle)',
                          display: 'flex',
                          justifyContent: 'space-between',
                          alignItems: 'center',
                          gap: '10px',
                          flexWrap: 'wrap',
                        }}
                      >
                        <div>
                          <div style={{ color: '#ffffff', fontWeight: 700, fontSize: '0.84rem' }}>
                            {nbr.project_code} — {nbr.project_name}
                          </div>
                          <div style={{ color: 'var(--text-tertiary)', fontSize: '0.75rem' }}>
                            {nbr.project_category} • Progress Δ {Number(nbr.progress_difference_pct).toFixed(1)}% • Budget ₹{Number(nbr.sanctioned_amount).toFixed(1)}L
                          </div>
                        </div>
                        <span className={nbr.same_category ? 'status-badge attention-required' : 'status-badge healthy'}>
                          {Number(nbr.distance_meters).toFixed(0)} m
                        </span>
                      </div>
                    ))}
                  </div>
                )}
              </>
            ) : null}
          </div>

          {/* Right: Geographic Distribution by District & State */}
          <div className="glass-panel" style={{ display: 'flex', flexDirection: 'column', gap: '14px', padding: '20px' }}>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                <MapPin size={16} color="var(--accent-cyan)" />
                <span style={{ fontFamily: 'var(--font-display)', fontWeight: 700, fontSize: '0.95rem', color: '#ffffff' }}>
                  Geographic Distribution by District
                </span>
              </div>
              {distribution && (
                <span style={{ fontSize: '0.74rem', color: 'var(--text-tertiary)', fontFamily: 'var(--font-mono)' }}>
                  {distribution.concentration_status}
                </span>
              )}
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
              {(distribution?.by_district || []).map((item) => (
                <div key={`${item.parent_region}-${item.name}`} style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.8rem' }}>
                    <span style={{ color: '#ffffff', fontWeight: 600 }}>
                      {item.name}{' '}
                      <span style={{ color: 'var(--text-tertiary)', fontWeight: 400 }}>({item.parent_region})</span>
                    </span>
                    <span style={{ fontFamily: 'var(--font-mono)', color: 'var(--accent-cyan)' }}>
                      {item.project_count} ({Number(item.share_pct).toFixed(1)}%) • ₹{Number(item.total_sanctioned).toFixed(1)}L
                    </span>
                  </div>
                  <div className="progress-bar-track" style={{ height: '7px' }}>
                    <div className="progress-bar-fill cyan" style={{ width: `${Math.min(100, Number(item.share_pct))}%` }} />
                  </div>
                </div>
              ))}
            </div>

            {setActiveView && (
              <button
                type="button"
                className="action-btn-secondary"
                style={{ marginTop: 'auto', justifyContent: 'center' }}
                onClick={() => setActiveView('map')}
              >
                <span>Open Geospatial Command Map</span>
                <ArrowRight size={14} />
              </button>
            )}
          </div>
        </div>
      )}

      {/* TAB 2: PostGIS Spatial Clusters */}
      {!isLoading && !errorMsg && clusters && activeTab === 'clusters' && (
        <div className="glass-panel" style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
          <div className="glass-panel-header">
            <div className="panel-title">
              <Layers size={18} color="var(--accent-cyan)" />
              <span>PostGIS Geodesic DBSCAN Clusters (eps = {clusters.eps_meters}m, min_points = {clusters.min_points})</span>
            </div>
            <span className={clusters.cluster_status === 'AVAILABLE' ? 'status-badge healthy' : 'status-badge attention-required'}>
              {clusters.cluster_status}
            </span>
          </div>

          {clusters.clusters.length === 0 ? (
            <div style={{ fontSize: '0.84rem', color: 'var(--text-secondary)' }}>
              No multi-project clusters detected within {clusters.eps_meters}m ({clusters.isolated_project_count} isolated geocoded project(s), {clusters.missing_coordinate_count} missing coordinates).
            </div>
          ) : (
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))', gap: '14px' }}>
              {clusters.clusters.map((cl) => (
                <div
                  key={cl.cluster_id}
                  style={{
                    padding: '16px',
                    borderRadius: '10px',
                    background: 'rgba(6, 12, 22, 0.55)',
                    border: '1px solid var(--border-subtle)',
                    display: 'flex',
                    flexDirection: 'column',
                    gap: '8px',
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                    <strong style={{ color: '#ffffff' }}>Cluster #{cl.cluster_id} ({cl.project_count} projects)</strong>
                    <span className={cl.high_risk_count >= 2 ? 'status-badge high-risk' : cl.has_performance_disparity ? 'status-badge attention-required' : 'status-badge healthy'}>
                      {cl.high_risk_count} Elevated Risk
                    </span>
                  </div>
                  <div style={{ fontSize: '0.78rem', color: 'var(--text-secondary)', fontFamily: 'var(--font-mono)' }}>
                    Centroid: {Number(cl.centroid_latitude).toFixed(4)}° N, {Number(cl.centroid_longitude).toFixed(4)}° E • Span: {Number(cl.max_span_meters).toFixed(0)}m
                  </div>
                  <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                    Mean Progress: <strong>{Number(cl.mean_progress_pct).toFixed(1)}%</strong> (spread {Number(cl.progress_spread_pct).toFixed(1)}%) • Mean Budget: <strong>₹{Number(cl.mean_sanctioned_amount).toFixed(1)}L</strong>
                  </div>
                  <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap' }}>
                    {cl.projects.map((p) => (
                      <span key={p.project_id} className="project-id-badge">
                        {p.project_code}
                      </span>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      )}

      {/* TAB 3: Regional Risks & Correlation Comparison */}
      {!isLoading && !errorMsg && spatialRisks && regionalComparison && activeTab === 'risks' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '18px' }}>
          <div className="glass-panel">
            <div className="glass-panel-header">
              <div className="panel-title">
                <AlertTriangle size={18} color="#fbbf24" />
                <span>District Risk Concentration (ProjectPulse + FairCost)</span>
              </div>
              <span style={{ fontSize: '0.75rem', color: 'var(--text-tertiary)' }}>
                {spatialRisks.high_risk_projects_count} / {spatialRisks.total_projects_evaluated} Flagged
              </span>
            </div>

            <div className="project-table-container">
              <table className="intelligence-table">
                <thead>
                  <tr>
                    <th>District / State</th>
                    <th>Projects</th>
                    <th>Delayed / Overdue</th>
                    <th>Overruns</th>
                    <th>Incomplete Data</th>
                    <th>Risk Share</th>
                    <th>Priority</th>
                  </tr>
                </thead>
                <tbody>
                  {spatialRisks.regions.map((r) => (
                    <tr key={`${r.state}-${r.district}`}>
                      <td>
                        <strong style={{ color: '#ffffff' }}>{r.district}</strong>{' '}
                        <span style={{ color: 'var(--text-tertiary)', fontSize: '0.78rem' }}>({r.state})</span>
                      </td>
                      <td>{r.total_projects}</td>
                      <td>{r.delayed_count} / {r.overdue_count}</td>
                      <td>{r.overrun_count}</td>
                      <td>{r.incomplete_data_count}</td>
                      <td style={{ fontFamily: 'var(--font-mono)' }}>{Number(r.risk_concentration_pct).toFixed(1)}%</td>
                      <td>
                        <span className={severityBadgeClass(r.investigation_priority)}>
                          {r.investigation_priority}
                        </span>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          <div className="glass-panel">
            <div className="glass-panel-header">
              <div className="panel-title">
                <Info size={18} color="var(--accent-cyan)" />
                <span>Regional Performance Comparison ({regionalComparison.comparison_status})</span>
              </div>
            </div>
            <p style={{ margin: '0 0 12px', fontSize: '0.8rem', color: 'var(--text-tertiary)' }}>
              {regionalComparison.correlation_note}
            </p>
            <div className="project-table-container">
              <table className="intelligence-table">
                <thead>
                  <tr>
                    <th>District</th>
                    <th>Projects</th>
                    <th>Avg Progress</th>
                    <th>Avg Utilization</th>
                    <th>Delayed Share</th>
                    <th>Overrun Share</th>
                  </tr>
                </thead>
                <tbody>
                  {regionalComparison.regions.map((r) => (
                    <tr key={`comp-${r.state}-${r.district}`}>
                      <td style={{ color: '#ffffff', fontWeight: 600 }}>{r.district}</td>
                      <td>{r.project_count}</td>
                      <td style={{ fontFamily: 'var(--font-mono)' }}>{Number(r.avg_reported_progress).toFixed(1)}%</td>
                      <td style={{ fontFamily: 'var(--font-mono)' }}>
                        {r.avg_budget_utilization_pct !== null ? `${Number(r.avg_budget_utilization_pct).toFixed(1)}%` : 'N/A'}
                      </td>
                      <td style={{ fontFamily: 'var(--font-mono)' }}>{Number(r.delayed_share_pct).toFixed(1)}%</td>
                      <td style={{ fontFamily: 'var(--font-mono)' }}>{Number(r.overrun_share_pct).toFixed(1)}%</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      )}

      {/* TAB 4: Temporal Trends */}
      {!isLoading && !errorMsg && temporalTrends && activeTab === 'temporal' && (
        <div className="glass-panel" style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
          <div className="glass-panel-header">
            <div className="panel-title">
              <Calendar size={18} color="var(--accent-cyan)" />
              <span>Temporal Project Activity ({temporalTrends.granularity.toUpperCase()} • {temporalTrends.trend_status})</span>
            </div>
            <div style={{ display: 'flex', gap: '6px' }}>
              {['monthly', 'quarterly'].map((g) => (
                <button
                  key={g}
                  type="button"
                  className={`switcher-pill-btn ${granularity === g ? 'active' : ''}`}
                  onClick={() => {
                    setIsLoading(true);
                    setGranularity(g);
                  }}
                >
                  {g}
                </button>
              ))}
            </div>
          </div>

          <div style={{ display: 'flex', gap: '16px', flexWrap: 'wrap', fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
            <span>Completed: <strong style={{ color: '#34d399' }}>{temporalTrends.completed_count}</strong></span>
            <span>Ongoing: <strong style={{ color: 'var(--accent-cyan)' }}>{temporalTrends.ongoing_count}</strong></span>
            <span>Not Started: <strong>{temporalTrends.not_started_count}</strong></span>
            <span>Delayed / Overdue: <strong style={{ color: '#fb7185' }}>{temporalTrends.delayed_or_overdue_count}</strong></span>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
            {temporalTrends.buckets.map((b) => (
              <div key={b.period} style={{ display: 'grid', gridTemplateColumns: '90px 1fr 180px', alignItems: 'center', gap: '12px' }}>
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.78rem', color: '#ffffff' }}>{b.period}</span>
                <div className="progress-bar-track" style={{ height: '10px' }}>
                  <div
                    className="progress-bar-fill cyan"
                    style={{
                      width: `${Math.round((Math.max(b.created_count, b.started_count, b.expected_completion_count) / maxTemporalCount) * 100)}%`,
                    }}
                  />
                </div>
                <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.72rem', color: 'var(--text-secondary)', textAlign: 'right' }}>
                  C:{b.created_count} S:{b.started_count} Due:{b.expected_completion_count} Del:{b.delayed_or_overdue_count}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* TAB 5: Phase 8 TerraVerify AI */}
      {activeTab === 'terraverify' && (
        <TerraVerifyPanel authToken={authToken} selectedProject={selectedProject} />
      )}

      {/* Traceable Findings & Disclaimer */}
      {!isLoading && !errorMsg && summary && (
        <div className="glass-panel">
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '12px', color: 'var(--accent-cyan)', fontWeight: 700, fontSize: '0.85rem', textTransform: 'uppercase' }}>
            <CheckCircle2 size={16} />
            <span>Traceable GeoTemporal Findings ({summary.top_findings.length})</span>
          </div>
          {summary.top_findings.length === 0 ? (
            <p style={{ margin: 0, fontSize: '0.83rem', color: '#34d399' }}>
              No elevated spatial or temporal risk concentrations detected in the current dataset.
            </p>
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
              {summary.top_findings.map((f) => (
                <div
                  key={f.finding_id}
                  style={{
                    padding: '12px 14px',
                    borderRadius: '8px',
                    background: 'rgba(6, 12, 22, 0.55)',
                    border: '1px solid var(--border-subtle)',
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '8px', flexWrap: 'wrap', marginBottom: '4px' }}>
                    <strong style={{ color: '#ffffff', fontSize: '0.85rem' }}>
                      {f.finding_id} — {f.classification.replaceAll('_', ' ')}
                    </strong>
                    <span className={severityBadgeClass(f.severity)}>{f.severity}</span>
                  </div>
                  <p style={{ margin: '0 0 4px', fontSize: '0.82rem', color: 'var(--text-secondary)' }}>{f.explanation}</p>
                  <div style={{ fontSize: '0.73rem', color: 'var(--text-tertiary)' }}>
                    Method: {f.methodology}
                  </div>
                </div>
              ))}
            </div>
          )}
          <p style={{ marginTop: '12px', marginBottom: 0, fontSize: '0.74rem', color: 'var(--text-tertiary)', fontStyle: 'italic' }}>
            {summary.analysis_disclaimer}
          </p>
        </div>
      )}
    </div>
  );
};
