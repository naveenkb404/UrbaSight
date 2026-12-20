import React, { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Globe, Layers, MapPin } from '../../components/Icons';
import {
  Badge,
  Button,
  Card,
  CardBody,
  CardHeader,
  CardTitle,
  EmptyState,
  ErrorState,
  Select,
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
import { AssessmentMetadata } from '../../components/intelligence/IntelligenceProvenance';
import { TemporalActivityChart } from '../../components/intelligence/DataVisualizations';
import { useAuthorizedProjects } from '../../components/government/govHelpers';
import {
  fetchGeoTemporalClusters,
  fetchGeoTemporalDistribution,
  fetchGeoTemporalSpatialRisks,
  fetchGeoTemporalSummary,
  fetchGeoTemporalTemporalTrends,
  fetchProjectGeoTemporal,
} from '../../api/analyticsClient';
import { formatLakhs } from '../../utils/formatters';

export function GovGeoTemporalPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const urlProjectId = searchParams.get('projectId') || '';

  const { projects, selectedId, setSelectedId, loading: projLoading } =
    useAuthorizedProjects(urlProjectId);

  const [radiusMeters, setRadiusMeters] = useState('2000');
  const [granularity, setGranularity] = useState('monthly');

  const [summary, setSummary] = useState(null);
  const [distribution, setDistribution] = useState(null);
  const [clusters, setClusters] = useState(null);
  const [spatialRisks, setSpatialRisks] = useState(null);
  const [trends, setTrends] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const [projectGeo, setProjectGeo] = useState(null);
  const [projectGeoLoading, setProjectGeoLoading] = useState(false);

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      fetchGeoTemporalSummary(null, { eps_meters: radiusMeters }),
      fetchGeoTemporalDistribution(),
      fetchGeoTemporalClusters(null, { eps_meters: radiusMeters }),
      fetchGeoTemporalSpatialRisks(),
      fetchGeoTemporalTemporalTrends(null, { granularity }),
    ])
      .then(([sumRes, distRes, clRes, riskRes, trRes]) => {
        if (cancelled) return;
        setSummary(sumRes);
        setDistribution(distRes);
        setClusters(clRes);
        setSpatialRisks(riskRes);
        setTrends(trRes);
        setError('');
      })
      .catch((err) => {
        if (!cancelled) setError(err.message || 'Unable to load GeoTemporal PostGIS analysis.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [radiusMeters, granularity]);

  useEffect(() => {
    if (!selectedId) return;
    let cancelled = false;
    fetchProjectGeoTemporal(null, selectedId, { radius_meters: radiusMeters })
      .then((res) => {
        if (!cancelled) setProjectGeo(res);
      })
      .catch(() => {
        if (!cancelled) setProjectGeo(null);
      })
      .finally(() => {
        if (!cancelled) setProjectGeoLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedId, radiusMeters]);

  const handleSelectProject = (nextId) => {
    setProjectGeoLoading(Boolean(nextId));
    setSelectedId(nextId);
    if (nextId) setSearchParams({ projectId: nextId });
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
      <GovPageHeader
        eyebrow="Intelligence Engine 3 · PostGIS Spatial & Temporal Intelligence"
        title="GeoTemporal AI"
        subtitle="WGS84 geodesic clustering (PostGIS ST_DWithin / ST_Distance), regional risk concentration, and temporal lifecycle trends."
        actions={
          <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap', alignItems: 'center' }}>
            <Select
              id="geo-radius-select"
              aria-label="Clustering radius"
              value={radiusMeters}
              onChange={(e) => setRadiusMeters(e.target.value)}
            >
              <option value="500">Radius: 500m</option>
              <option value="1000">Radius: 1 km</option>
              <option value="2000">Radius: 2 km</option>
              <option value="5000">Radius: 5 km</option>
              <option value="10000">Radius: 10 km</option>
            </Select>
            <Select
              id="geo-granularity-select"
              aria-label="Temporal granularity"
              value={granularity}
              onChange={(e) => setGranularity(e.target.value)}
            >
              <option value="monthly">Monthly Trends</option>
              <option value="quarterly">Quarterly Trends</option>
            </Select>
            <Link to="/gov/map">
              <Button variant="secondary" size="sm" leftIcon={<MapPin size={14} />}>
                Open Map
              </Button>
            </Link>
          </div>
        }
      />

      <GovDisclaimerBanner
        text={
          summary?.analysis_disclaimer ||
          'GeoTemporal findings are deterministic spatial and temporal patterns computed in PostGIS to prioritize human review. Spatial concentration does not imply misconduct.'
        }
      />

      {loading ? (
        <SkeletonCard lines={4} />
      ) : error ? (
        <ErrorState title="GeoTemporal Analysis Unavailable" description={error} />
      ) : (
        <>
          <div className="us-stat-grid">
            <Card>
              <CardBody style={{ padding: '16px' }}>
                <div className="us-metric-label">Geocoded Coverage</div>
                <div style={{ fontSize: '1.5rem', fontWeight: 800 }}>
                  {summary?.geocoded_projects ?? 0} / {summary?.total_projects ?? 0}
                </div>
                <div style={{ fontSize: '0.76rem', color: 'var(--us-text-secondary)' }}>
                  {summary?.coordinate_completeness_pct !== null &&
                  summary?.coordinate_completeness_pct !== undefined
                    ? `${summary.coordinate_completeness_pct}% WGS84 coordinates`
                    : 'No coordinate records'}
                </div>
              </CardBody>
            </Card>
            <Card>
              <CardBody style={{ padding: '16px' }}>
                <div className="us-metric-label">PostGIS Spatial Clusters</div>
                <div style={{ fontSize: '1.5rem', fontWeight: 800 }}>
                  {summary?.cluster_count ?? 0}
                </div>
                <div style={{ fontSize: '0.76rem', color: 'var(--us-text-secondary)' }}>
                  {summary?.clustered_projects ?? 0} clustered · {summary?.isolated_projects ?? 0}{' '}
                  isolated
                </div>
              </CardBody>
            </Card>
            <Card>
              <CardBody style={{ padding: '16px' }}>
                <div className="us-metric-label">Elevated-Risk Regions</div>
                <div style={{ fontSize: '1.5rem', fontWeight: 800 }}>
                  {summary?.elevated_risk_regions_count ?? 0}
                </div>
                <div style={{ fontSize: '0.76rem', color: 'var(--us-text-secondary)' }}>
                  Across {summary?.total_districts ?? 0} district(s)
                </div>
              </CardBody>
            </Card>
            <Card>
              <CardBody style={{ padding: '16px' }}>
                <div className="us-metric-label">Delayed / Overdue (Temporal)</div>
                <div style={{ fontSize: '1.5rem', fontWeight: 800 }}>
                  {summary?.delayed_or_overdue_projects ?? 0}
                </div>
                <div style={{ fontSize: '0.76rem', color: 'var(--us-text-secondary)' }}>
                  Granularity: {granularity}
                </div>
              </CardBody>
            </Card>
          </div>

          <GovProjectSelectorBar
            projects={projects}
            selectedProjectId={selectedId}
            onSelectProject={handleSelectProject}
            loading={projLoading}
            label="Project-Level PostGIS Proximity Inspection"
          />

          {projectGeoLoading ? (
            <SkeletonCard lines={3} />
          ) : projectGeo ? (
            <Card>
              <CardHeader>
                <div style={{ width: '100%', display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '8px' }}>
                  <CardTitle>
                    Proximity Context: {projectGeo.project_code} — {projectGeo.project_name}
                  </CardTitle>
                  <Link to={`/gov/terraverify?projectId=${projectGeo.project_id}`}>
                    <Button variant="secondary" size="sm" leftIcon={<Layers size={14} />}>
                      Verify in TerraVerify
                    </Button>
                  </Link>
                </div>
              </CardHeader>
              <CardBody style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                <p style={{ margin: 0, fontSize: '0.86rem' }}>{projectGeo.explanation}</p>
                {projectGeo.nearby_projects?.length > 0 ? (
                  <TableContainer>
                    <Table>
                      <TableHead>
                        <TableRow>
                          <TableHeaderCell>Nearby Project</TableHeaderCell>
                          <TableHeaderCell>Category</TableHeaderCell>
                          <TableHeaderCell>Distance (PostGIS)</TableHeaderCell>
                          <TableHeaderCell>Progress</TableHeaderCell>
                        </TableRow>
                      </TableHead>
                      <TableBody>
                        {projectGeo.nearby_projects.map((n) => (
                          <TableRow key={n.project_id}>
                            <TableCell>
                              <Link
                                to={`/gov/projects/${n.project_id}`}
                                style={{ fontWeight: 700, color: 'var(--us-color-deep-teal)' }}
                              >
                                {n.project_code} — {n.project_name}
                              </Link>
                            </TableCell>
                            <TableCell>
                              {n.project_category}{' '}
                              {n.same_category && <Badge variant="warning">Same Category</Badge>}
                            </TableCell>
                            <TableCell style={{ fontFamily: 'var(--us-font-mono)' }}>
                              {n.distance_meters} m
                            </TableCell>
                            <TableCell>{n.reported_progress}%</TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  </TableContainer>
                ) : (
                  <div style={{ fontSize: '0.82rem', color: 'var(--us-text-secondary)' }}>
                    No other authorized projects detected within {projectGeo.search_radius_meters}m.
                  </div>
                )}
              </CardBody>
            </Card>
          ) : null}

          {/* Accessible Tables: District Distribution, Clusters, Spatial Risks, Temporal Buckets */}
          <div className="us-grid-2">
            <Card>
              <CardHeader>
                <CardTitle>District Geographic Distribution (Accessible Table)</CardTitle>
              </CardHeader>
              <CardBody style={{ padding: 0 }}>
                {distribution?.by_district?.length > 0 ? (
                  <TableContainer>
                    <Table>
                      <TableHead>
                        <TableRow>
                          <TableHeaderCell>District</TableHeaderCell>
                          <TableHeaderCell>Projects</TableHeaderCell>
                          <TableHeaderCell>Geocoded</TableHeaderCell>
                          <TableHeaderCell>Sanctioned</TableHeaderCell>
                        </TableRow>
                      </TableHead>
                      <TableBody>
                        {distribution.by_district.map((row) => (
                          <TableRow key={`${row.parent_region}-${row.name}`}>
                            <TableCell>
                              <strong>{row.name}</strong>
                              <div style={{ fontSize: '0.72rem', color: 'var(--us-text-secondary)' }}>
                                {row.parent_region}
                              </div>
                            </TableCell>
                            <TableCell>{row.project_count}</TableCell>
                            <TableCell>{row.geocoded_count}</TableCell>
                            <TableCell>{formatLakhs(row.total_sanctioned)}</TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  </TableContainer>
                ) : (
                  <div style={{ padding: '16px' }}>
                    <EmptyState
                      icon={<Globe size={18} />}
                      title="No geographic records in scope"
                      description="District distribution will populate once authorized projects exist."
                    />
                  </div>
                )}
              </CardBody>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Regional Risk Concentration</CardTitle>
              </CardHeader>
              <CardBody style={{ padding: 0 }}>
                {spatialRisks?.regions?.length > 0 ? (
                  <TableContainer>
                    <Table>
                      <TableHead>
                        <TableRow>
                          <TableHeaderCell>Region</TableHeaderCell>
                          <TableHeaderCell>High/Critical</TableHeaderCell>
                          <TableHeaderCell>Concentration</TableHeaderCell>
                          <TableHeaderCell>Priority</TableHeaderCell>
                        </TableRow>
                      </TableHead>
                      <TableBody>
                        {spatialRisks.regions.map((reg) => (
                          <TableRow key={`${reg.state}-${reg.district}`}>
                            <TableCell>
                              <strong>{reg.district}</strong>
                              <div style={{ fontSize: '0.72rem', color: 'var(--us-text-secondary)' }}>
                                {reg.state}
                              </div>
                            </TableCell>
                            <TableCell>
                              {reg.high_or_critical_risk_count} / {reg.total_projects}
                            </TableCell>
                            <TableCell>{reg.risk_concentration_pct}%</TableCell>
                            <TableCell>
                              <GovRiskBadge value={reg.investigation_priority} />
                            </TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  </TableContainer>
                ) : (
                  <div style={{ padding: '16px' }}>
                    <EmptyState
                      icon={<Globe size={18} />}
                      title="No regional risk buckets"
                      description="Regional risk summaries require at least one authorized project."
                    />
                  </div>
                )}
              </CardBody>
            </Card>
          </div>

          {clusters?.clusters?.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle>Detected PostGIS DBSCAN Clusters (eps = {radiusMeters}m)</CardTitle>
              </CardHeader>
              <CardBody style={{ padding: 0 }}>
                <TableContainer>
                  <Table>
                    <TableHead>
                      <TableRow>
                        <TableHeaderCell>Cluster</TableHeaderCell>
                        <TableHeaderCell>Projects</TableHeaderCell>
                        <TableHeaderCell>Max Span</TableHeaderCell>
                        <TableHeaderCell>Mean Progress</TableHeaderCell>
                        <TableHeaderCell>Spread</TableHeaderCell>
                      </TableRow>
                    </TableHead>
                    <TableBody>
                      {clusters.clusters.map((c) => (
                        <TableRow key={c.cluster_id}>
                          <TableCell style={{ fontFamily: 'var(--us-font-mono)' }}>
                            CL-{c.cluster_id}
                          </TableCell>
                          <TableCell>
                            <strong>{c.project_count}</strong> ({c.districts.join(', ')})
                          </TableCell>
                          <TableCell>{c.max_span_meters} m</TableCell>
                          <TableCell>{c.mean_progress_pct}%</TableCell>
                          <TableCell>
                            {c.progress_spread_pct}%{' '}
                            {c.has_performance_disparity && (
                              <Badge variant="warning">Disparity</Badge>
                            )}
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </TableContainer>
              </CardBody>
            </Card>
          )}

          {trends?.buckets?.length > 0 && (
            <>
              <TemporalActivityChart buckets={trends.buckets} granularity={granularity} />
              <AssessmentMetadata
                sourceEngine="GeoTemporal AI (PostGIS WGS84)"
                assessmentId={`GEO-${granularity.toUpperCase()}`}
                version="postgis-4326-v1"
                evaluatedAt={trends.evaluated_at || summary?.evaluated_at}
                originKind="AUTOMATED_SIGNAL"
              />
            </>
          )}

          {trends?.buckets?.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle>Temporal Project Activity ({granularity})</CardTitle>
              </CardHeader>
              <CardBody style={{ padding: 0 }}>
                <TableContainer>
                  <Table>
                    <TableHead>
                      <TableRow>
                        <TableHeaderCell>Period</TableHeaderCell>
                        <TableHeaderCell>Started</TableHeaderCell>
                        <TableHeaderCell>Expected Completions</TableHeaderCell>
                        <TableHeaderCell>Delayed/Overdue</TableHeaderCell>
                        <TableHeaderCell>Sanctioned</TableHeaderCell>
                      </TableRow>
                    </TableHead>
                    <TableBody>
                      {trends.buckets.map((b) => (
                        <TableRow key={b.period}>
                          <TableCell style={{ fontFamily: 'var(--us-font-mono)', fontWeight: 600 }}>
                            {b.period}
                          </TableCell>
                          <TableCell>{b.started_count}</TableCell>
                          <TableCell>{b.expected_completion_count}</TableCell>
                          <TableCell>{b.delayed_or_overdue_count}</TableCell>
                          <TableCell>{formatLakhs(b.total_sanctioned)}</TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </TableContainer>
              </CardBody>
            </Card>
          )}
        </>
      )}
    </div>
  );
}
