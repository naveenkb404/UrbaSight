import React, { useEffect, useState } from 'react';
import {
  AlertCircle,
  ArrowRight,
  Compass,
  Layers,
  MapPin,
  RefreshCw,
} from './Icons';
import {
  fetchGeoTemporalClusters,
  fetchGeoTemporalSpatialRisks,
  fetchProjectTerraVerify,
  fetchPublicGeoDistribution,
  fetchPublicTerraLocationSummary,
  fetchTerraVerifySummary,
} from '../api/analyticsClient';

export const ProjectMapView = ({
  projects = [],
  selectedProject,
  setSelectedProject,
  setActiveView,
  authToken,
  authUser,
}) => {
  const [activeFilter, setActiveFilter] = useState('ALL');
  const [activeLayer, setActiveLayer] = useState('RISK_OVERLAY'); // RISK_OVERLAY | CLUSTERS | DISTRIBUTION
  const [isLoadingGeo, setIsLoadingGeo] = useState(true);
  const [geoError, setGeoError] = useState('');
  const [reloadTick, setReloadTick] = useState(0);

  const [publicDist, setPublicDist] = useState(null);
  const [clusterData, setClusterData] = useState(null);
  const [riskData, setRiskData] = useState(null);
  const [publicTerra, setPublicTerra] = useState(null);
  const [terraSummary, setTerraSummary] = useState(null);
  const [selectedTerra, setSelectedTerra] = useState(null);

  const isPrivileged = Boolean(
    authToken && (authUser?.role === 'admin' || authUser?.role === 'official')
  );

  useEffect(() => {
    let cancelled = false;
    const loadGeo = async () => {
      try {
        const [distRes, pubTerraRes] = await Promise.all([
          fetchPublicGeoDistribution(),
          fetchPublicTerraLocationSummary(),
        ]);
        if (cancelled) return;
        setPublicDist(distRes);
        setPublicTerra(pubTerraRes);

        if (isPrivileged) {
          const [clusRes, rskRes, tvSumRes] = await Promise.all([
            fetchGeoTemporalClusters(authToken, { eps_meters: 2000 }),
            fetchGeoTemporalSpatialRisks(authToken),
            fetchTerraVerifySummary(authToken),
          ]);
          if (!cancelled) {
            setClusterData(clusRes);
            setRiskData(rskRes);
            setTerraSummary(tvSumRes);
          }
        } else {
          setClusterData(null);
          setRiskData(null);
          setTerraSummary(null);
        }
        setGeoError('');
      } catch (err) {
        if (!cancelled) {
          setGeoError(err.message || 'Unable to load geospatial overlays.');
        }
      } finally {
        if (!cancelled) setIsLoadingGeo(false);
      }
    };

    loadGeo();
    return () => {
      cancelled = true;
    };
  }, [authToken, isPrivileged, reloadTick]);

  const filteredProjects = projects.filter((p) => {
    if (activeFilter === 'ALL') return true;
    if (activeFilter === 'HEALTHY') return p.riskLevel === 'Healthy';
    if (activeFilter === 'ATTENTION') return p.riskLevel === 'Attention Required';
    if (activeFilter === 'HIGH_RISK') return p.riskLevel === 'High Risk';
    return true;
  });

  const activeSelection = selectedProject || filteredProjects[0] || projects[0] || null;
  const activeSelectionDbId = activeSelection?.dbId || null;

  useEffect(() => {
    if (!isPrivileged || !activeSelectionDbId) return;
    let cancelled = false;
    fetchProjectTerraVerify(authToken, activeSelectionDbId)
      .then((res) => {
        if (!cancelled) setSelectedTerra(res);
      })
      .catch(() => {
        if (!cancelled) setSelectedTerra(null);
      });
    return () => {
      cancelled = true;
    };
  }, [authToken, isPrivileged, activeSelectionDbId, reloadTick]);

  const getMarkerColor = (riskLevel) => {
    switch (riskLevel) {
      case 'Healthy':
        return '#10b981';
      case 'Attention Required':
        return '#f59e0b';
      case 'High Risk':
        return '#f43f5e';
      default:
        return '#38bdf8';
    }
  };

  const handleRefresh = () => {
    setIsLoadingGeo(true);
    setGeoError('');
    setReloadTick((t) => t + 1);
  };

  return (
    <div className="view-container">
      {/* Header */}
      <div className="view-header-section">
        <div className="view-title-group">
          <h2 className="view-heading">Geospatial Project Command Map</h2>
          <p className="view-subheading">
            Dark-mode spatial intelligence grid backed by PostgreSQL + PostGIS WGS84 project coordinates.
          </p>
        </div>

        <div className="view-header-actions" style={{ display: 'flex', gap: '8px', flexWrap: 'wrap', alignItems: 'center' }}>
          <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap' }}>
            {['ALL', 'HIGH_RISK', 'ATTENTION', 'HEALTHY'].map((f) => (
              <button
                key={f}
                className={`switcher-pill-btn ${activeFilter === f ? 'active' : ''}`}
                onClick={() => setActiveFilter(f)}
              >
                {f.replace('_', ' ')}
              </button>
            ))}
          </div>
          <button type="button" className="action-btn-secondary" onClick={handleRefresh} disabled={isLoadingGeo}>
            <RefreshCw size={14} />
            <span>Sync GIS</span>
          </button>
        </div>
      </div>

      {/* GeoTemporal Live Status Strip */}
      {publicDist && (
        <div className="pulse-stat-grid">
          <div className="summary-card cyan">
            <span className="summary-card-title">MAPPED PROJECTS</span>
            <span className="summary-card-value">{publicDist.geocoded_projects}</span>
            <span className="summary-card-sub">
              {publicDist.coordinate_completeness_pct !== null
                ? `${Number(publicDist.coordinate_completeness_pct).toFixed(1)}% Coordinate Coverage`
                : 'No Active Projects Yet'}
            </span>
          </div>
          <div className="summary-card emerald">
            <span className="summary-card-title">DISTRICTS COVERED</span>
            <span className="summary-card-value" style={{ color: '#34d399' }}>
              {publicDist.by_district.length}
            </span>
            <span className="summary-card-sub">{publicDist.by_state.length} State(s)</span>
          </div>
          {isPrivileged && clusterData && (
            <div className="summary-card blue">
              <span className="summary-card-title">POSTGIS CLUSTERS</span>
              <span className="summary-card-value">{clusterData.clusters.length}</span>
              <span className="summary-card-sub">
                {clusterData.clustered_project_count} Clustered • {clusterData.isolated_project_count} Isolated
              </span>
            </div>
          )}
          {isPrivileged && riskData && (
            <div className="summary-card rose">
              <span className="summary-card-title">FLAGGED PROJECTS</span>
              <span className="summary-card-value" style={{ color: '#fb7185' }}>
                {riskData.high_risk_projects_count}
              </span>
              <span className="summary-card-sub">ProjectPulse + FairCost Signals</span>
            </div>
          )}
        </div>
      )}

      {geoError && (
        <div className="glass-panel" style={{ padding: '14px 18px', borderColor: 'rgba(244, 63, 94, 0.4)', color: '#fb7185', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <AlertCircle size={16} />
            <span>{geoError}</span>
          </div>
          <button type="button" className="action-btn-secondary" onClick={handleRefresh}>
            Retry
          </button>
        </div>
      )}

      {/* Map Command Layout */}
      <div className="map-command-layout">
        {/* Interactive Map Viewport */}
        <div className="interactive-project-map-viewport">
          <div
            style={{
              position: 'absolute',
              inset: 0,
              backgroundImage: `
                radial-gradient(circle at 50% 50%, #0d1e33 0%, #040812 100%),
                linear-gradient(rgba(56, 189, 248, 0.05) 1px, transparent 1px),
                linear-gradient(90deg, rgba(56, 189, 248, 0.05) 1px, transparent 1px)
              `,
              backgroundSize: '100% 100%, 50px 50px, 50px 50px',
            }}
          />

          <svg style={{ position: 'absolute', inset: 0, width: '100%', height: '100%', pointerEvents: 'none' }}>
            <path d="M 50 120 Q 280 200, 520 220 T 900 380" fill="none" stroke="rgba(56, 189, 248, 0.2)" strokeWidth="4" />
            <path d="M 200 40 Q 320 260, 680 360 T 950 480" fill="none" stroke="rgba(56, 189, 248, 0.15)" strokeWidth="3" />
            <path d="M 700 80 Q 550 240, 340 400" fill="none" stroke="rgba(244, 63, 94, 0.25)" strokeWidth="2.5" strokeDasharray="6 4" />
          </svg>

          {filteredProjects.length === 0 ? (
            <div
              style={{
                position: 'absolute',
                inset: 0,
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                color: 'var(--text-tertiary)',
                fontSize: '0.86rem',
                padding: '24px',
                textAlign: 'center',
              }}
            >
              {isLoadingGeo
                ? 'Loading geospatial project markers...'
                : 'No active projects match the current filter.'}
            </div>
          ) : (
            filteredProjects.map((proj) => {
              const isSelected = activeSelection?.shortId === proj.shortId;
              const color = getMarkerColor(proj.riskLevel);
              const x = proj.coordinates.x;
              const y = proj.coordinates.y;

              return (
                <div
                  key={proj.dbId || proj.shortId}
                  className="map-marker-pin"
                  style={{ top: `${y}%`, left: `${x}%`, color }}
                  onClick={() => setSelectedProject(proj)}
                >
                  <div className="map-pin-pulse-ring" />
                  <div
                    className="map-pin-core"
                    style={{
                      transform: isSelected ? 'scale(1.4)' : 'scale(1)',
                      background: isSelected ? color : '#071220',
                      color: isSelected ? '#040914' : color,
                    }}
                  >
                    {proj.progress}
                  </div>
                  <div
                    style={{
                      position: 'absolute',
                      top: '26px',
                      background: 'rgba(6, 13, 24, 0.9)',
                      border: `1px solid ${isSelected ? color : 'var(--border-subtle)'}`,
                      borderRadius: '6px',
                      padding: '3px 8px',
                      fontFamily: 'var(--font-mono)',
                      fontSize: '0.68rem',
                      color: '#ffffff',
                      whiteSpace: 'nowrap',
                      boxShadow: '0 4px 12px rgba(0,0,0,0.6)',
                    }}
                  >
                    {proj.shortId}
                  </div>
                </div>
              );
            })
          )}

          {/* Map Layer Controls */}
          <div
            style={{
              position: 'absolute',
              top: '16px',
              left: '16px',
              display: 'flex',
              flexDirection: 'column',
              gap: '6px',
              background: 'rgba(6, 12, 22, 0.85)',
              border: '1px solid var(--border-subtle)',
              borderRadius: '10px',
              padding: '8px 12px',
              backdropFilter: 'blur(10px)',
            }}
          >
            <span style={{ fontSize: '0.68rem', color: 'var(--text-tertiary)', textTransform: 'uppercase', letterSpacing: '0.08em', fontWeight: 700 }}>
              MAP INTELLIGENCE LAYERS
            </span>
            <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap' }}>
              <button
                className={`switcher-pill-btn ${activeLayer === 'RISK_OVERLAY' ? 'active' : ''}`}
                onClick={() => setActiveLayer('RISK_OVERLAY')}
              >
                Risk Overlay
              </button>
              {isPrivileged && (
                <button
                  className={`switcher-pill-btn ${activeLayer === 'CLUSTERS' ? 'active' : ''}`}
                  onClick={() => setActiveLayer('CLUSTERS')}
                >
                  <Layers size={12} />
                  <span>PostGIS Clusters</span>
                </button>
              )}
              <button
                className={`switcher-pill-btn ${activeLayer === 'DISTRIBUTION' ? 'active' : ''}`}
                onClick={() => setActiveLayer('DISTRIBUTION')}
              >
                <MapPin size={12} />
                <span>District Density</span>
              </button>
            </div>
          </div>

          {/* Map Legend */}
          <div
            style={{
              position: 'absolute',
              bottom: '16px',
              left: '16px',
              display: 'flex',
              alignItems: 'center',
              gap: '14px',
              background: 'rgba(6, 12, 22, 0.85)',
              border: '1px solid var(--border-subtle)',
              borderRadius: '10px',
              padding: '8px 14px',
              backdropFilter: 'blur(10px)',
              fontSize: '0.72rem',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
              <span style={{ width: '8px', height: '8px', borderRadius: '50%', background: '#10b981' }} />
              <span style={{ color: 'var(--text-secondary)' }}>Healthy</span>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
              <span style={{ width: '8px', height: '8px', borderRadius: '50%', background: '#f59e0b' }} />
              <span style={{ color: 'var(--text-secondary)' }}>Attention Required</span>
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
              <span style={{ width: '8px', height: '8px', borderRadius: '50%', background: '#f43f5e' }} />
              <span style={{ color: 'var(--text-secondary)' }}>High Risk</span>
            </div>
          </div>
        </div>

        {/* Selected Project Telemetry Dossier Card */}
        <div className="glass-panel" style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
          <div className="glass-panel-header">
            <div className="panel-title">
              <Compass size={18} color="var(--accent-cyan)" />
              <span>Selected Project GIS Card</span>
            </div>
            {activeSelection && <span className="project-id-badge">{activeSelection.id}</span>}
          </div>

          {!activeSelection ? (
            <div style={{ color: 'var(--text-tertiary)', fontSize: '0.84rem' }}>
              Select a mapped project or create one in Admin Control to inspect geospatial details.
            </div>
          ) : (
            <>
              <h3 style={{ fontSize: '1.15rem', color: '#ffffff', lineHeight: 1.3, margin: 0 }}>
                {activeSelection.name}
              </h3>

              <div style={{ display: 'flex', flexDirection: 'column', gap: '4px', fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                <div>
                  Location: <strong style={{ color: '#ffffff' }}>{activeSelection.location}</strong>
                </div>
                <div>
                  District / State: <strong style={{ color: '#ffffff' }}>{activeSelection.district}, {activeSelection.state}</strong>
                </div>
                <div>
                  Coordinates:{' '}
                  <span style={{ fontFamily: 'var(--font-mono)', color: 'var(--accent-cyan)' }}>
                    {activeSelection.coordinates.lat}° N, {activeSelection.coordinates.lng}° E
                  </span>
                </div>
              </div>

              <div
                style={{
                  display: 'grid',
                  gridTemplateColumns: '1fr 1fr',
                  gap: '12px',
                  padding: '14px',
                  background: 'rgba(6, 12, 22, 0.6)',
                  borderRadius: '12px',
                  border: '1px solid var(--border-subtle)',
                }}
              >
                <div>
                  <span className="metric-label">Reported Progress</span>
                  <div style={{ fontFamily: 'var(--font-mono)', fontSize: '1.15rem', fontWeight: 800, color: 'var(--accent-teal)' }}>
                    {activeSelection.progress}%
                  </div>
                </div>
                <div>
                  <span className="metric-label">Status</span>
                  <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.85rem', fontWeight: 700, color: 'var(--accent-cyan)' }}>
                    {activeSelection.publicStatus}
                  </div>
                </div>
                <div>
                  <span className="metric-label">Sanctioned</span>
                  <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.92rem', fontWeight: 700, color: '#ffffff' }}>
                    {activeSelection.budget}
                  </div>
                </div>
                <div>
                  <span className="metric-label">Expenditure</span>
                  <div style={{ fontFamily: 'var(--font-mono)', fontSize: '0.92rem', fontWeight: 700, color: '#ffffff' }}>
                    {activeSelection.expenditure}
                  </div>
                </div>
              </div>

              {/* Layer-Specific Live Summary */}
              {activeLayer === 'DISTRIBUTION' && publicDist && (
                <div style={{ fontSize: '0.78rem', color: 'var(--text-secondary)', borderTop: '1px solid var(--border-subtle)', paddingTop: '10px' }}>
                  <strong style={{ color: '#ffffff' }}>District Breakdown:</strong>
                  <div style={{ marginTop: '6px', display: 'flex', flexDirection: 'column', gap: '4px' }}>
                    {publicDist.by_district.slice(0, 4).map((d) => (
                      <div key={d.name} style={{ display: 'flex', justifyContent: 'space-between' }}>
                        <span>{d.name}</span>
                        <span style={{ fontFamily: 'var(--font-mono)', color: 'var(--accent-cyan)' }}>
                          {d.project_count} ({Number(d.share_pct).toFixed(0)}%)
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}

              {activeLayer === 'CLUSTERS' && isPrivileged && clusterData && (
                <div style={{ fontSize: '0.78rem', color: 'var(--text-secondary)', borderTop: '1px solid var(--border-subtle)', paddingTop: '10px' }}>
                  <strong style={{ color: '#ffffff' }}>PostGIS Clusters (2km):</strong>{' '}
                  {clusterData.clusters.length} cluster(s), {clusterData.isolated_project_count} isolated.
                </div>
              )}

              {/* Phase 8 — TerraVerify AI Location & Terrain Indicator */}
              {(publicTerra || terraSummary || selectedTerra) && (
                <div
                  style={{
                    fontSize: '0.76rem',
                    color: 'var(--text-secondary)',
                    borderTop: '1px solid var(--border-subtle)',
                    paddingTop: '10px',
                    display: 'flex',
                    flexDirection: 'column',
                    gap: '4px',
                  }}
                >
                  <strong style={{ color: '#34d399' }}>TerraVerify AI Verification</strong>
                  {isPrivileged && selectedTerra && selectedTerra.project_id === activeSelectionDbId ? (
                    <>
                      <div>
                        Location Check: <strong style={{ color: '#ffffff' }}>{selectedTerra.location_consistency.consistency_status}</strong>
                      </div>
                      <div>
                        Terrain Status: <strong style={{ color: '#fbbf24' }}>{selectedTerra.terrain_analysis.suitability_status}</strong>
                      </div>
                      <div>
                        Near-Duplicate Matches: <strong>{selectedTerra.location_consistency.near_duplicate_count}</strong>
                      </div>
                    </>
                  ) : (
                    publicTerra && (
                      <>
                        <div>
                          Terrain Dataset: <strong style={{ color: '#fbbf24' }}>{publicTerra.terrain_dataset_status}</strong>
                        </div>
                        <div>
                          Boundary Dataset: <strong style={{ color: '#00f2fe' }}>{publicTerra.boundary_dataset_status}</strong>
                        </div>
                      </>
                    )
                  )}
                  {isPrivileged && terraSummary && (
                    <div style={{ color: 'var(--text-tertiary)', fontSize: '0.72rem' }}>
                      Portfolio Anomalies: {terraSummary.duplicate_location_projects_count} near-duplicate • {terraSummary.findings_count} finding(s)
                    </div>
                  )}
                </div>
              )}

              <div style={{ marginTop: 'auto', display: 'flex', flexDirection: 'column', gap: '10px' }}>
                {isPrivileged && (
                  <>
                    <button
                      className="action-btn-primary"
                      style={{ width: '100%', justifyContent: 'center' }}
                      onClick={() => setActiveView('intelligence')}
                    >
                      <span>Open Project Dossier</span>
                      <ArrowRight size={15} />
                    </button>
                    <button
                      className="action-btn-secondary"
                      style={{ width: '100%', justifyContent: 'center' }}
                      onClick={() => setActiveView('geotemporal')}
                    >
                      <Compass size={15} />
                      <span>Open GeoTemporal AI</span>
                    </button>
                  </>
                )}
              </div>
            </>
          )}
        </div>
      </div>
    </div>
  );
};
