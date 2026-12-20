import React, { useEffect, useState } from 'react';
import {
  AlertCircle,
  AlertTriangle,
  Info,
  MapPin,
  Mountain,
  RefreshCw,
  ShieldCheck,
} from './Icons';
import {
  fetchProjectTerraVerify,
  fetchTerraDataSources,
  fetchTerraFindings,
  fetchTerraLocationConsistency,
  fetchTerraTerrainAnalysis,
  fetchTerraVerifySummary,
} from '../api/analyticsClient';

function badgeStyle(status) {
  switch (status) {
    case 'CONSISTENT_BASIC_CHECKS':
    case 'PRELIMINARY_FAVORABLE':
    case 'AVAILABLE':
    case 'LOW':
      return { bg: 'rgba(16, 185, 129, 0.16)', color: '#34d399', border: 'rgba(16, 185, 129, 0.4)' };
    case 'REQUIRES_VERIFICATION':
    case 'SUITABILITY_REQUIRES_EXPERT_REVIEW':
    case 'MEDIUM':
      return { bg: 'rgba(245, 158, 11, 0.16)', color: '#fbbf24', border: 'rgba(245, 158, 11, 0.4)' };
    case 'POTENTIAL_INCONSISTENCY':
    case 'HIGH':
      return { bg: 'rgba(244, 63, 94, 0.16)', color: '#fb7185', border: 'rgba(244, 63, 94, 0.4)' };
    default:
      return { bg: 'rgba(0, 242, 254, 0.12)', color: '#00f2fe', border: 'rgba(0, 242, 254, 0.35)' };
  }
}

function TerraPill({ label }) {
  const s = badgeStyle(label);
  return (
    <span
      style={{
        display: 'inline-flex',
        padding: '2px 8px',
        borderRadius: '999px',
        fontSize: '0.68rem',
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

export const TerraVerifyPanel = ({ authToken, selectedProject }) => {
  const projectDbId = selectedProject?.dbId || null;
  const [reloadTick, setReloadTick] = useState(0);
  const [loading, setLoading] = useState(Boolean(authToken));
  const [error, setError] = useState('');

  const [summary, setSummary] = useState(null);
  const [consistency, setConsistency] = useState(null);
  const [terrain, setTerrain] = useState(null);
  const [findings, setFindings] = useState(null);
  const [sources, setSources] = useState(null);
  const [projectTerra, setProjectTerra] = useState(null);

  useEffect(() => {
    if (!authToken) return;
    let cancelled = false;

    Promise.all([
      fetchTerraVerifySummary(authToken),
      fetchTerraLocationConsistency(authToken, { page_size: 25 }),
      fetchTerraTerrainAnalysis(authToken, { page_size: 25 }),
      fetchTerraFindings(authToken, { page_size: 25 }),
      fetchTerraDataSources(authToken),
    ])
      .then(([sumRes, conRes, terRes, fndRes, srcRes]) => {
        if (cancelled) return;
        setSummary(sumRes);
        setConsistency(conRes);
        setTerrain(terRes);
        setFindings(fndRes);
        setSources(srcRes);
        setError('');
      })
      .catch((err) => {
        if (cancelled) return;
        setError(err.message || 'Unable to load TerraVerify AI analytics.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [authToken, reloadTick]);

  useEffect(() => {
    if (!authToken || !projectDbId) return;
    let cancelled = false;
    fetchProjectTerraVerify(authToken, projectDbId)
      .then((res) => {
        if (!cancelled) setProjectTerra(res);
      })
      .catch(() => {
        if (!cancelled) setProjectTerra(null);
      });
    return () => {
      cancelled = true;
    };
  }, [authToken, projectDbId, reloadTick]);

  const handleRefresh = () => {
    setLoading(true);
    setError('');
    setReloadTick((t) => t + 1);
  };

  if (!authToken) return null;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
      {/* Header & Controls */}
      <div className="glass-panel" style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
        <div className="glass-panel-header" style={{ flexWrap: 'wrap', gap: '10px' }}>
          <div className="panel-title">
            <Mountain size={18} color="var(--accent-emerald)" />
            <span>TerraVerify AI — Geographical Consistency, Spatial Anomalies & Terrain Context</span>
          </div>
          <button type="button" className="action-btn-secondary" onClick={handleRefresh} disabled={loading}>
            <RefreshCw size={14} />
            <span>Sync TerraVerify</span>
          </button>
        </div>

        {loading && (
          <div style={{ padding: '20px', textAlign: 'center', color: 'var(--text-secondary)', fontSize: '0.84rem' }}>
            Running PostGIS coordinate verification and terrain dataset checks...
          </div>
        )}

        {error && (
          <div
            style={{
              padding: '12px 14px',
              borderRadius: '8px',
              background: 'rgba(244, 63, 94, 0.12)',
              border: '1px solid rgba(244, 63, 94, 0.35)',
              color: '#fda4af',
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              fontSize: '0.82rem',
            }}
          >
            <span style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <AlertCircle size={15} />
              {error}
            </span>
            <button type="button" className="action-btn-secondary" onClick={handleRefresh}>
              Retry
            </button>
          </div>
        )}

        {!loading && !error && summary && (
          <>
            {/* KPI Strip */}
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(155px, 1fr))', gap: '12px' }}>
              <div style={{ padding: '12px', borderRadius: '10px', background: 'rgba(6, 13, 24, 0.7)' }}>
                <span className="metric-label">GEOCODED COVERAGE</span>
                <div style={{ fontSize: '1.3rem', fontWeight: 700, color: '#00f2fe' }}>
                  {summary.coordinate_coverage_pct !== null ? `${summary.coordinate_coverage_pct}%` : '—'}
                </div>
                <span style={{ fontSize: '0.71rem', color: 'var(--text-tertiary)' }}>
                  {summary.geocoded_projects} / {summary.total_projects} project(s)
                </span>
              </div>

              <div style={{ padding: '12px', borderRadius: '10px', background: 'rgba(6, 13, 24, 0.7)' }}>
                <span className="metric-label">DUPLICATE LOCATIONS</span>
                <div style={{ fontSize: '1.3rem', fontWeight: 700, color: summary.duplicate_location_projects_count > 0 ? '#fb7185' : '#34d399' }}>
                  {summary.duplicate_location_projects_count}
                </div>
                <span style={{ fontSize: '0.71rem', color: 'var(--text-tertiary)' }}>
                  Within {summary.thresholds.duplicate_location_radius_meters}m
                </span>
              </div>

              <div style={{ padding: '12px', borderRadius: '10px', background: 'rgba(6, 13, 24, 0.7)' }}>
                <span className="metric-label">TERRAIN DEM STATUS</span>
                <div style={{ marginTop: '6px' }}>
                  <TerraPill label={summary.terrain_data_available ? 'AVAILABLE' : 'INSUFFICIENT_TERRAIN_DATA'} />
                </div>
              </div>

              <div style={{ padding: '12px', borderRadius: '10px', background: 'rgba(6, 13, 24, 0.7)' }}>
                <span className="metric-label">BOUNDARY DATASET</span>
                <div style={{ marginTop: '6px' }}>
                  <TerraPill label={summary.boundary_data_available ? 'AVAILABLE' : 'INSUFFICIENT_BOUNDARY_DATA'} />
                </div>
              </div>
            </div>

            {/* Selected Project TerraVerify Card */}
            {projectTerra && (
              <div
                style={{
                  padding: '14px',
                  borderRadius: '10px',
                  background: 'rgba(6, 13, 24, 0.8)',
                  border: '1px solid rgba(52, 211, 153, 0.3)',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: '8px',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '8px' }}>
                  <strong style={{ color: '#ffffff', fontSize: '0.88rem', display: 'flex', alignItems: 'center', gap: '6px' }}>
                    <MapPin size={15} color="#34d399" />
                    Selected Project Verification: {projectTerra.project_code}
                  </strong>
                  <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap' }}>
                    <TerraPill label={projectTerra.location_consistency.consistency_status} />
                    <TerraPill label={projectTerra.terrain_analysis.suitability_status} />
                  </div>
                </div>
                <div style={{ fontSize: '0.78rem', color: 'var(--text-secondary)' }}>
                  Boundary check: <strong>{projectTerra.location_consistency.boundary_verification_status}</strong> •
                  Near-duplicate matches: <strong>{projectTerra.location_consistency.near_duplicate_count}</strong> •
                  Terrain data: <strong>{projectTerra.terrain_analysis.terrain_data_status}</strong>
                </div>
                <div style={{ fontSize: '0.76rem', color: 'var(--text-tertiary)' }}>
                  {projectTerra.terrain_analysis.suitability_explanation}
                </div>
              </div>
            )}

            {/* Two-Column Details: Location Consistency & Findings */}
            <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '16px' }}>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                <div style={{ fontSize: '0.8rem', fontWeight: 700, color: '#ffffff', textTransform: 'uppercase' }}>
                  Location Consistency & Terrain Screening ({consistency?.total ?? 0})
                </div>
                {consistency && consistency.items.length > 0 ? (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                    {consistency.items.slice(0, 8).map((item) => {
                      const tItem = terrain?.items?.find((t) => t.project_id === item.project_id);
                      return (
                        <div
                          key={item.project_id}
                          style={{
                            padding: '10px 12px',
                            borderRadius: '8px',
                            background: 'rgba(6, 13, 24, 0.7)',
                            border: '1px solid var(--border-subtle)',
                            fontSize: '0.77rem',
                          }}
                        >
                          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '6px', flexWrap: 'wrap' }}>
                            <strong style={{ color: '#ffffff' }}>{item.project_code}</strong>
                            <TerraPill label={item.consistency_status} />
                          </div>
                          <div style={{ color: 'var(--text-secondary)', marginTop: '4px' }}>
                            {item.district}, {item.state} •{' '}
                            {item.has_coordinates
                              ? `${item.latitude.toFixed(4)}°, ${item.longitude.toFixed(4)}°`
                              : 'Missing WGS84 coordinates'}
                          </div>
                          {tItem && (
                            <div style={{ color: 'var(--text-tertiary)', marginTop: '3px', fontSize: '0.73rem' }}>
                              Terrain: {tItem.suitability_status}
                              {tItem.elevation_meters !== null && ` • Elev: ${tItem.elevation_meters}m`}
                              {tItem.slope_degrees !== null && ` • Slope: ${tItem.slope_degrees}°`}
                            </div>
                          )}
                        </div>
                      );
                    })}
                  </div>
                ) : (
                  <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                    No active projects available for geographical consistency checks.
                  </p>
                )}
              </div>

              <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                <div style={{ fontSize: '0.8rem', fontWeight: 700, color: '#ffffff', textTransform: 'uppercase' }}>
                  TerraVerify Findings ({findings?.total ?? 0})
                </div>
                {findings && findings.items.length > 0 ? (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                    {findings.items.slice(0, 8).map((f) => (
                      <div
                        key={f.finding_id}
                        style={{
                          padding: '10px 12px',
                          borderRadius: '8px',
                          background: 'rgba(6, 13, 24, 0.7)',
                          border: '1px solid var(--border-subtle)',
                          fontSize: '0.77rem',
                        }}
                      >
                        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '6px', flexWrap: 'wrap' }}>
                          <strong style={{ color: '#ffffff', display: 'flex', alignItems: 'center', gap: '5px' }}>
                            <AlertTriangle size={13} color={f.severity === 'HIGH' ? '#fb7185' : '#fbbf24'} />
                            {f.title}
                          </strong>
                          <TerraPill label={f.severity} />
                        </div>
                        <p style={{ color: 'var(--text-secondary)', margin: '4px 0', lineHeight: 1.45 }}>
                          {f.explanation}
                        </p>
                        <div style={{ fontSize: '0.71rem', color: 'var(--text-tertiary)' }}>
                          Method: {f.methodology}
                        </div>
                      </div>
                    ))}
                  </div>
                ) : (
                  <p style={{ fontSize: '0.8rem', color: '#34d399' }}>
                    No geographical anomalies flagged across current project records.
                  </p>
                )}
              </div>
            </div>

            {/* Dataset Provenance */}
            {sources && (
              <div style={{ borderTop: '1px solid var(--border-subtle)', paddingTop: '12px' }}>
                <div style={{ fontSize: '0.76rem', fontWeight: 700, color: '#ffffff', marginBottom: '6px', display: 'flex', alignItems: 'center', gap: '6px' }}>
                  <ShieldCheck size={14} color="#34d399" />
                  <span>Geographical & Terrain Dataset Provenance ({sources.postgis_engine})</span>
                </div>
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '10px' }}>
                  {sources.active_provider_sources.map((src) => (
                    <div
                      key={src.dataset_identifier}
                      style={{
                        padding: '10px',
                        borderRadius: '8px',
                        background: 'rgba(6, 13, 24, 0.65)',
                        border: '1px solid var(--border-subtle)',
                        fontSize: '0.74rem',
                        color: 'var(--text-secondary)',
                      }}
                    >
                      <div style={{ display: 'flex', justifyContent: 'space-between', gap: '6px' }}>
                        <strong style={{ color: '#ffffff' }}>{src.data_category}</strong>
                        <TerraPill label={src.source_reliability} />
                      </div>
                      <div style={{ marginTop: '4px' }}>{src.provider_name}</div>
                      <div style={{ color: 'var(--text-tertiary)', marginTop: '2px' }}>
                        CRS: {src.coordinate_reference_system} • {src.coverage}
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            <div
              style={{
                display: 'flex',
                alignItems: 'flex-start',
                gap: '8px',
                padding: '10px 12px',
                borderRadius: '8px',
                background: 'rgba(16, 185, 129, 0.07)',
                border: '1px solid rgba(16, 185, 129, 0.25)',
                fontSize: '0.73rem',
                color: 'var(--text-secondary)',
              }}
            >
              <Info size={14} color="#34d399" style={{ flexShrink: 0, marginTop: '2px' }} />
              <span>{summary.disclaimer}</span>
            </div>
          </>
        )}
      </div>
    </div>
  );
};
