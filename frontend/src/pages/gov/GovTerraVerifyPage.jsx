import React, { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Layers, MapPin } from '../../components/Icons';
import {
  Badge,
  Button,
  Card,
  CardBody,
  CardHeader,
  CardTitle,
  EmptyState,
  ErrorState,
  SkeletonCard,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableHeaderCell,
  TableRow,
} from '../../components/ui';
import {
  GovDisclaimerBanner,
  GovPageHeader,
  GovProjectSelectorBar,
  GovRiskBadge,
} from '../../components/government/GovernmentPrimitives';
import { useAuthorizedProjects } from '../../components/government/govHelpers';
import {
  fetchProjectTerraVerify,
  fetchTerraDataSources,
  fetchTerraLocationConsistency,
  fetchTerraVerifySummary,
} from '../../api/analyticsClient';
import { formatEnumLabel } from '../../utils/formatters';

export function GovTerraVerifyPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const urlProjectId = searchParams.get('projectId') || '';

  const { projects, selectedId, setSelectedId, loading: projLoading } =
    useAuthorizedProjects(urlProjectId);

  const [summary, setSummary] = useState(null);
  const [consistencyList, setConsistencyList] = useState([]);
  const [dataSources, setDataSources] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const [projectTerra, setProjectTerra] = useState(null);
  const [projectTerraLoading, setProjectTerraLoading] = useState(false);

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      fetchTerraVerifySummary(),
      fetchTerraLocationConsistency(null, { page: 1, page_size: 25 }),
      fetchTerraDataSources(),
    ])
      .then(([sumRes, locRes, dsRes]) => {
        if (cancelled) return;
        setSummary(sumRes);
        setConsistencyList(locRes.items || []);
        setDataSources(dsRes);
        setError('');
      })
      .catch((err) => {
        if (!cancelled) setError(err.message || 'Unable to load TerraVerify AI.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!selectedId) return;
    let cancelled = false;
    fetchProjectTerraVerify(null, selectedId)
      .then((res) => {
        if (!cancelled) setProjectTerra(res);
      })
      .catch(() => {
        if (!cancelled) setProjectTerra(null);
      })
      .finally(() => {
        if (!cancelled) setProjectTerraLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedId]);

  const handleSelectProject = (nextId) => {
    setProjectTerraLoading(Boolean(nextId));
    setSelectedId(nextId);
    if (nextId) setSearchParams({ projectId: nextId });
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
      <GovPageHeader
        eyebrow="Intelligence Engine 6 · Geographic & Terrain Verification"
        title="TerraVerify AI"
        subtitle="WGS84 coordinate plausibility, PostGIS near-duplicate site detection, and external terrain provider provenance."
        actions={
          <Link to="/gov/map">
            <Button variant="secondary" size="sm" leftIcon={<MapPin size={14} />}>
              Inspect on Map
            </Button>
          </Link>
        }
      />

      <GovDisclaimerBanner
        text={
          summary?.disclaimer ||
          'TerraVerify assessments are preliminary deterministic checks for field verification. Unavailable external terrain datasets are explicitly disclosed and never treated as verification failures.'
        }
      />

      {loading ? (
        <SkeletonCard lines={4} />
      ) : error ? (
        <ErrorState title="TerraVerify Unavailable" description={error} />
      ) : (
        <>
          <div className="us-stat-grid">
            <Card>
              <CardBody style={{ padding: '16px' }}>
                <div className="us-metric-label">Geocoded Projects</div>
                <div style={{ fontSize: '1.5rem', fontWeight: 800 }}>
                  {summary?.geocoded_projects ?? 0} / {summary?.total_projects ?? 0}
                </div>
                <div style={{ fontSize: '0.74rem', color: 'var(--us-text-secondary)' }}>
                  {summary?.missing_coordinates_count ?? 0} missing coordinates
                </div>
              </CardBody>
            </Card>
            <Card>
              <CardBody style={{ padding: '16px' }}>
                <div className="us-metric-label">Duplicate / High-Concentration</div>
                <div style={{ fontSize: '1.5rem', fontWeight: 800 }}>
                  {(summary?.duplicate_location_projects_count ?? 0) +
                    (summary?.high_concentration_projects_count ?? 0)}
                </div>
                <div style={{ fontSize: '0.74rem', color: 'var(--us-text-secondary)' }}>
                  {summary?.implausible_coordinates_count ?? 0} implausible coords
                </div>
              </CardBody>
            </Card>
            <Card>
              <CardBody style={{ padding: '16px' }}>
                <div className="us-metric-label">External Terrain Provider</div>
                <div style={{ marginTop: '6px' }}>
                  <Badge variant={summary?.terrain_data_available ? 'success' : 'neutral'}>
                    {summary?.terrain_data_available ? 'Provider Available' : 'External Data Unavailable'}
                  </Badge>
                </div>
                <div style={{ fontSize: '0.74rem', color: 'var(--us-text-secondary)', marginTop: '6px' }}>
                  Boundary data: {summary?.boundary_data_available ? 'Available' : 'Unavailable'}
                </div>
              </CardBody>
            </Card>
            <Card>
              <CardBody style={{ padding: '16px' }}>
                <div className="us-metric-label">Spatial Engine</div>
                <div style={{ fontFamily: 'var(--us-font-mono)', fontSize: '0.84rem', fontWeight: 700, marginTop: '6px' }}>
                  {dataSources?.postgis_engine || 'PostGIS'}
                </div>
                <div style={{ fontSize: '0.74rem', color: 'var(--us-text-secondary)', marginTop: '4px' }}>
                  Findings: {summary?.findings_count ?? 0}
                </div>
              </CardBody>
            </Card>
          </div>

          <GovProjectSelectorBar
            projects={projects}
            selectedProjectId={selectedId}
            onSelectProject={handleSelectProject}
            loading={projLoading}
            label="Inspect Project Location & Terrain Assessment"
          />

          {projectTerraLoading ? (
            <SkeletonCard lines={4} />
          ) : projectTerra ? (
            <div className="us-grid-2">
              <Card>
                <CardHeader>
                  <div style={{ width: '100%', display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
                    <CardTitle>Location Consistency — {projectTerra.project_code}</CardTitle>
                    <GovRiskBadge value={projectTerra.location_consistency?.consistency_status} />
                  </div>
                </CardHeader>
                <CardBody style={{ display: 'flex', flexDirection: 'column', gap: '10px', fontSize: '0.84rem' }}>
                  <div>
                    <strong>WGS84 Coordinates:</strong>{' '}
                    <span style={{ fontFamily: 'var(--us-font-mono)' }}>
                      {projectTerra.latitude !== null && projectTerra.longitude !== null
                        ? `${projectTerra.latitude}, ${projectTerra.longitude}`
                        : 'Missing'}
                    </span>
                  </div>
                  <div>
                    <strong>Boundary Verification:</strong>{' '}
                    {formatEnumLabel(projectTerra.location_consistency?.boundary_verification_status)}
                  </div>
                  <div>
                    <strong>Near-Duplicate Sites:</strong>{' '}
                    {projectTerra.location_consistency?.near_duplicate_count ?? 0} ·{' '}
                    <strong>Concentrated Nearby:</strong>{' '}
                    {projectTerra.location_consistency?.concentration_nearby_count ?? 0}
                  </div>
                  {projectTerra.location_consistency?.notes?.length > 0 && (
                    <ul style={{ margin: 0, paddingLeft: '18px', color: 'var(--us-text-secondary)' }}>
                      {projectTerra.location_consistency.notes.map((n, idx) => (
                        <li key={idx}>{n}</li>
                      ))}
                    </ul>
                  )}
                </CardBody>
              </Card>

              <Card>
                <CardHeader>
                  <div style={{ width: '100%', display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
                    <CardTitle>Terrain Suitability & Provenance</CardTitle>
                    <GovRiskBadge value={projectTerra.terrain_analysis?.suitability_status} />
                  </div>
                </CardHeader>
                <CardBody style={{ display: 'flex', flexDirection: 'column', gap: '10px', fontSize: '0.84rem' }}>
                  <div>
                    <strong>Terrain Data Status:</strong>{' '}
                    <Badge
                      variant={
                        projectTerra.terrain_analysis?.terrain_data_status === 'AVAILABLE'
                          ? 'success'
                          : 'neutral'
                      }
                    >
                      {formatEnumLabel(projectTerra.terrain_analysis?.terrain_data_status)}
                    </Badge>
                  </div>
                  {projectTerra.terrain_analysis?.terrain_data_status === 'AVAILABLE' ? (
                    <div style={{ display: 'flex', gap: '14px', flexWrap: 'wrap' }}>
                      <span>Elevation: {projectTerra.terrain_analysis.elevation_meters}m</span>
                      <span>Slope: {projectTerra.terrain_analysis.slope_degrees}°</span>
                    </div>
                  ) : (
                    <div style={{ color: 'var(--us-text-secondary)' }}>
                      External terrain elevation/slope dataset is unavailable in this environment.
                      This is disclosed as unavailable data — not a failed location check.
                    </div>
                  )}
                  <p style={{ margin: 0, color: 'var(--us-text-secondary)' }}>
                    {projectTerra.terrain_analysis?.suitability_explanation}
                  </p>
                </CardBody>
              </Card>
            </div>
          ) : null}

          <Card>
            <CardHeader>
              <CardTitle>Location Consistency Matrix</CardTitle>
            </CardHeader>
            <CardBody style={{ padding: 0 }}>
              {consistencyList.length === 0 ? (
                <div style={{ padding: '16px' }}>
                  <EmptyState
                    icon={<Layers size={18} />}
                    title="No location records in scope"
                    description="Authorized projects will be evaluated for WGS84 consistency here."
                  />
                </div>
              ) : (
                <TableContainer>
                  <Table>
                    <TableHead>
                      <TableRow>
                        <TableHeaderCell>Project</TableHeaderCell>
                        <TableHeaderCell>Coordinates</TableHeaderCell>
                        <TableHeaderCell>Near Duplicates</TableHeaderCell>
                        <TableHeaderCell>Consistency Status</TableHeaderCell>
                      </TableRow>
                    </TableHead>
                    <TableBody>
                      {consistencyList.map((item) => (
                        <TableRow key={item.project_id}>
                          <TableCell>
                            <Link
                              to={`/gov/projects/${item.project_id}`}
                              style={{ fontWeight: 700, color: 'var(--us-color-deep-teal)' }}
                            >
                              {item.project_code} — {item.project_name}
                            </Link>
                          </TableCell>
                          <TableCell style={{ fontFamily: 'var(--us-font-mono)', fontSize: '0.76rem' }}>
                            {item.has_coordinates
                              ? `${Number(item.latitude).toFixed(4)}, ${Number(item.longitude).toFixed(4)}`
                              : 'Missing'}
                          </TableCell>
                          <TableCell>{item.near_duplicate_count}</TableCell>
                          <TableCell>
                            <GovRiskBadge value={item.consistency_status} />
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </TableContainer>
              )}
            </CardBody>
          </Card>

          {dataSources?.active_provider_sources?.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle>Provider Source Attribution</CardTitle>
              </CardHeader>
              <CardBody style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                {dataSources.active_provider_sources.map((src) => (
                  <div
                    key={`${src.provider_name}-${src.dataset_identifier}`}
                    style={{
                      padding: '10px 12px',
                      borderRadius: '8px',
                      border: '1px solid var(--us-border)',
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'center',
                      gap: '10px',
                      flexWrap: 'wrap',
                      fontSize: '0.82rem',
                    }}
                  >
                    <div>
                      <strong>{src.provider_name}</strong> ({src.dataset_identifier}) ·{' '}
                      {src.data_category} · {src.coordinate_reference_system}
                      {src.notes && (
                        <div style={{ fontSize: '0.74rem', color: 'var(--us-text-secondary)' }}>
                          {src.notes}
                        </div>
                      )}
                    </div>
                    <Badge variant={src.available ? 'success' : 'neutral'}>
                      {src.available ? 'Active' : 'Unavailable'}
                    </Badge>
                  </div>
                ))}
              </CardBody>
            </Card>
          )}
        </>
      )}
    </div>
  );
}
