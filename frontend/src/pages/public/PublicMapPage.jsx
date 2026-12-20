import React, { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowRight, Compass, MapIcon, MapPin, ShieldCheck } from '../../components/Icons';
import {
  Badge,
  Button,
  Card,
  CardBody,
  CardHeader,
  CardTitle,
  EmptyState,
  ErrorState,
  PageContainer,
  Select,
  SkeletonCard,
  StatusIndicator,
} from '../../components/ui';
import { fetchPublicProjectsRequest } from '../../api/projectsClient';
import {
  fetchPublicGeoDistribution,
  fetchPublicTerraLocationSummary,
} from '../../api/analyticsClient';
import {
  COMMON_PROJECT_CATEGORIES,
  formatCurrencyINR,
  getStatusTone,
} from '../../utils/formatters';

// Compute normalized plot coordinates (10%-90%) across actual project lat/lng extents
function computeMarkerPositions(geocodedProjects) {
  if (geocodedProjects.length === 0) return [];
  const lats = geocodedProjects.map((p) => Number(p.latitude));
  const lngs = geocodedProjects.map((p) => Number(p.longitude));
  const minLat = Math.min(...lats);
  const maxLat = Math.max(...lats);
  const minLng = Math.min(...lngs);
  const maxLng = Math.max(...lngs);

  const latSpan = maxLat - minLat;
  const lngSpan = maxLng - minLng;

  return geocodedProjects.map((project, index) => {
    const lat = Number(project.latitude);
    const lng = Number(project.longitude);
    const x =
      lngSpan > 0.0001
        ? 12 + ((lng - minLng) / lngSpan) * 76
        : 20 + ((index * 19) % 60);
    const y =
      latSpan > 0.0001
        ? 88 - ((lat - minLat) / latSpan) * 76
        : 25 + ((index * 23) % 50);
    return { project, x, y };
  });
}

export function PublicMapPage() {
  const navigate = useNavigate();

  const [projects, setProjects] = useState([]);
  const [geoDist, setGeoDist] = useState(null);
  const [terraSummary, setTerraSummary] = useState(null);
  const [selectedCategory, setSelectedCategory] = useState('');
  const [selectedState, setSelectedState] = useState('');
  const [selectedProjectId, setSelectedProjectId] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let cancelled = false;

    Promise.all([
      fetchPublicProjectsRequest({ page: 1, pageSize: 100, sortBy: 'updated_at', sortOrder: 'desc' }),
      fetchPublicGeoDistribution().catch(() => null),
      fetchPublicTerraLocationSummary().catch(() => null),
    ])
      .then(([projRes, geoRes, terraRes]) => {
        if (cancelled) return;
        const list = projRes.items || [];
        setProjects(list);
        setGeoDist(geoRes);
        setTerraSummary(terraRes);
        setError('');
        const firstGeo = list.find((p) => p.latitude !== null && p.longitude !== null);
        if (firstGeo) {
          setSelectedProjectId((prev) => prev ?? firstGeo.id);
        }
      })
      .catch((err) => {
        if (cancelled) return;
        setError(err.message || 'Unable to load public geospatial project data.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [reloadKey]);

  const availableStates = useMemo(() => {
    const unique = Array.from(new Set(projects.map((p) => p.state).filter(Boolean))).sort();
    return unique;
  }, [projects]);

  const filteredProjects = useMemo(() => {
    return projects.filter((p) => {
      if (selectedCategory && p.project_category !== selectedCategory) return false;
      if (selectedState && p.state !== selectedState) return false;
      return true;
    });
  }, [projects, selectedCategory, selectedState]);

  const geocodedProjects = useMemo(
    () => filteredProjects.filter((p) => p.latitude !== null && p.longitude !== null),
    [filteredProjects]
  );

  const nonGeocodedProjects = useMemo(
    () => filteredProjects.filter((p) => p.latitude === null || p.longitude === null),
    [filteredProjects]
  );

  const markers = useMemo(() => computeMarkerPositions(geocodedProjects), [geocodedProjects]);

  const selectedProject =
    filteredProjects.find((p) => p.id === selectedProjectId) || geocodedProjects[0] || null;

  return (
    <div style={{ padding: '40px 0 64px' }}>
      <PageContainer>
        <div className="us-section__header" style={{ marginBottom: '24px' }}>
          <div>
            <div className="us-section__eyebrow">PostGIS Public Transparency Map</div>
            <h1 className="us-section__title">Public Infrastructure Map</h1>
            <p className="us-section__subtitle">
              Inspect geocoded public projects, state and district distribution, and coordinate
              completeness directly from the public transparency APIs.
            </p>
          </div>
          <Button variant="secondary" onClick={() => navigate('/projects')}>
            Open Full Directory
          </Button>
        </div>

        {/* Coverage Stat Strip */}
        <div className="us-stat-grid" style={{ marginBottom: '24px' }}>
          <Card>
            <CardBody style={{ padding: '18px' }}>
              <div className="us-metric-label">Active Public Projects</div>
              <div style={{ fontSize: '1.5rem', fontWeight: 800, marginTop: '4px' }}>
                {terraSummary?.total_active_projects ?? geoDist?.total_projects ?? projects.length}
              </div>
            </CardBody>
          </Card>
          <Card>
            <CardBody style={{ padding: '18px' }}>
              <div className="us-metric-label">Geocoded Sites</div>
              <div style={{ fontSize: '1.5rem', fontWeight: 800, marginTop: '4px' }}>
                {terraSummary?.geocoded_projects ?? geoDist?.geocoded_projects ?? geocodedProjects.length}
              </div>
            </CardBody>
          </Card>
          <Card>
            <CardBody style={{ padding: '18px' }}>
              <div className="us-metric-label">Coordinate Coverage</div>
              <div style={{ fontSize: '1.5rem', fontWeight: 800, marginTop: '4px' }}>
                {terraSummary?.coordinate_coverage_pct !== null &&
                terraSummary?.coordinate_coverage_pct !== undefined
                  ? `${Number(terraSummary.coordinate_coverage_pct).toFixed(0)}%`
                  : 'N/A'}
              </div>
            </CardBody>
          </Card>
          <Card>
            <CardBody style={{ padding: '18px' }}>
              <div className="us-metric-label">States / Districts</div>
              <div style={{ fontSize: '1.5rem', fontWeight: 800, marginTop: '4px' }}>
                {terraSummary
                  ? `${terraSummary.states_covered} / ${terraSummary.districts_covered}`
                  : `${availableStates.length} / ${geoDist?.by_district?.length ?? 0}`}
              </div>
            </CardBody>
          </Card>
        </div>

        {/* Map Filter Controls */}
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))',
            gap: '12px',
            marginBottom: '24px',
            background: '#ffffff',
            border: '1px solid var(--us-border)',
            borderRadius: '14px',
            padding: '16px',
          }}
        >
          <Select
            label="Filter by State"
            value={selectedState}
            onChange={(e) => setSelectedState(e.target.value)}
            options={[
              { value: '', label: 'All States' },
              ...availableStates.map((st) => ({ value: st, label: st })),
            ]}
          />
          <Select
            label="Filter by Category"
            value={selectedCategory}
            onChange={(e) => setSelectedCategory(e.target.value)}
            options={[
              { value: '', label: 'All Categories' },
              ...COMMON_PROJECT_CATEGORIES.map((c) => ({ value: c, label: c })),
            ]}
          />
        </div>

        {loading ? (
          <SkeletonCard lines={6} />
        ) : error ? (
          <ErrorState
            title="Unable to load public infrastructure map"
            description={error}
            onRetry={() => {
              setLoading(true);
              setError('');
              setReloadKey((k) => k + 1);
            }}
          />
        ) : filteredProjects.length === 0 ? (
          <EmptyState
            icon={<MapIcon size={22} />}
            title="No public projects available to map"
            description="No active public projects match the current filter criteria in PostgreSQL."
            action={
              selectedCategory || selectedState ? (
                <Button
                  variant="secondary"
                  onClick={() => {
                    setSelectedCategory('');
                    setSelectedState('');
                  }}
                >
                  Clear Map Filters
                </Button>
              ) : null
            }
          />
        ) : (
          <div className="us-map-layout">
            {/* Coordinate Plot Canvas */}
            <Card elevated>
              <CardHeader>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '12px' }}>
                  <CardTitle>Geocoded Project Plot (EPSG:4326)</CardTitle>
                  <Badge variant="mint">{geocodedProjects.length} Plotted</Badge>
                </div>
              </CardHeader>
              <CardBody>
                {geocodedProjects.length === 0 ? (
                  <EmptyState
                    icon={<Compass size={20} />}
                    title="No WGS84 coordinates recorded for these projects"
                    description="The matched public projects do not yet contain latitude/longitude coordinates. Inspect them in the list below."
                  />
                ) : (
                  <div
                    className="us-map-canvas"
                    role="region"
                    aria-label="Interactive public project coordinate plot"
                  >
                    {markers.map(({ project, x, y }) => {
                      const isSelected = selectedProject?.id === project.id;
                      return (
                        <button
                          key={project.id}
                          type="button"
                          className={`us-map-pin ${isSelected ? 'us-map-pin--selected' : ''}`}
                          style={{ left: `${x}%`, top: `${y}%` }}
                          onClick={() => setSelectedProjectId(project.id)}
                          aria-label={`${project.project_name} in ${project.district}, ${project.state}`}
                          title={`${project.project_code} — ${project.project_name}`}
                        >
                          <MapPin size={14} />
                        </button>
                      );
                    })}

                    <div
                      style={{
                        position: 'absolute',
                        left: '14px',
                        bottom: '14px',
                        background: 'rgba(255,255,255,0.92)',
                        border: '1px solid var(--us-border)',
                        borderRadius: '8px',
                        padding: '6px 10px',
                        fontSize: '0.75rem',
                        color: 'var(--us-text-secondary)',
                        display: 'inline-flex',
                        alignItems: 'center',
                        gap: '6px',
                      }}
                    >
                      <ShieldCheck size={14} />
                      <span>Relative WGS84 coordinate projection from live PostGIS records</span>
                    </div>
                  </div>
                )}
              </CardBody>
            </Card>

            {/* Selected Marker Detail Panel */}
            <Card>
              <CardHeader>
                <CardTitle>Selected Project Inspector</CardTitle>
              </CardHeader>
              <CardBody>
                {selectedProject ? (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
                    <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
                      <Badge variant="mint">{selectedProject.project_category}</Badge>
                      <StatusIndicator
                        label={selectedProject.project_status}
                        tone={getStatusTone(selectedProject.project_status)}
                      />
                    </div>
                    <div>
                      <div className="us-project-card__code">{selectedProject.project_code}</div>
                      <h3 style={{ margin: '2px 0 4px', fontSize: '1.1rem', fontWeight: 700 }}>
                        {selectedProject.project_name}
                      </h3>
                      <div style={{ fontSize: '0.85rem', color: 'var(--us-text-secondary)' }}>
                        {[selectedProject.project_location, selectedProject.district, selectedProject.state]
                          .filter(Boolean)
                          .join(', ')}
                      </div>
                    </div>

                    <div className="us-project-card__metrics">
                      <div>
                        <div className="us-metric-label">Sanctioned</div>
                        <div className="us-metric-value">
                          {formatCurrencyINR(selectedProject.sanctioned_amount)}
                        </div>
                      </div>
                      <div>
                        <div className="us-metric-label">Progress</div>
                        <div className="us-metric-value">
                          {Number(selectedProject.reported_progress || 0).toFixed(0)}%
                        </div>
                      </div>
                    </div>

                    {selectedProject.latitude !== null && selectedProject.longitude !== null && (
                      <div
                        style={{
                          fontFamily: 'var(--us-font-mono)',
                          fontSize: '0.78rem',
                          color: 'var(--us-text-secondary)',
                        }}
                      >
                        Coordinates: {Number(selectedProject.latitude).toFixed(5)},{' '}
                        {Number(selectedProject.longitude).toFixed(5)}
                      </div>
                    )}

                    <Button
                      variant="primary"
                      fullWidth
                      rightIcon={<ArrowRight size={15} />}
                      onClick={() => navigate(`/projects/${selectedProject.id}`)}
                    >
                      Open Public Project Dossier
                    </Button>
                  </div>
                ) : (
                  <p style={{ margin: 0, fontSize: '0.88rem', color: 'var(--us-text-secondary)' }}>
                    Select a marker on the map or choose a project from the accessible table below.
                  </p>
                )}
              </CardBody>
            </Card>
          </div>
        )}

        {/* Accessible Project List & Regional Breakdown */}
        {!loading && !error && filteredProjects.length > 0 && (
          <div style={{ marginTop: '32px' }}>
            <Card>
              <CardHeader>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <CardTitle>Accessible Project Coordinate Index</CardTitle>
                  {nonGeocodedProjects.length > 0 && (
                    <Badge variant="neutral">
                      {nonGeocodedProjects.length} without coordinates
                    </Badge>
                  )}
                </div>
              </CardHeader>
              <CardBody style={{ overflowX: 'auto' }}>
                <table className="us-table">
                  <thead>
                    <tr>
                      <th>Code</th>
                      <th>Project Name</th>
                      <th>Location</th>
                      <th>Coordinates</th>
                      <th>Status</th>
                      <th>Action</th>
                    </tr>
                  </thead>
                  <tbody>
                    {filteredProjects.map((proj) => (
                      <tr key={proj.id}>
                        <td style={{ fontFamily: 'var(--us-font-mono)', fontSize: '0.8rem' }}>
                          {proj.project_code}
                        </td>
                        <td style={{ fontWeight: 600 }}>{proj.project_name}</td>
                        <td>
                          {proj.district}, {proj.state}
                        </td>
                        <td style={{ fontFamily: 'var(--us-font-mono)', fontSize: '0.78rem' }}>
                          {proj.latitude !== null && proj.longitude !== null
                            ? `${Number(proj.latitude).toFixed(4)}, ${Number(proj.longitude).toFixed(4)}`
                            : 'Not recorded'}
                        </td>
                        <td>
                          <StatusIndicator
                            label={proj.project_status}
                            tone={getStatusTone(proj.project_status)}
                          />
                        </td>
                        <td>
                          <Link
                            to={`/projects/${proj.id}`}
                            style={{ color: 'var(--us-color-deep-teal)', fontWeight: 600, fontSize: '0.84rem' }}
                          >
                            View
                          </Link>
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </CardBody>
            </Card>
          </div>
        )}
      </PageContainer>
    </div>
  );
}
