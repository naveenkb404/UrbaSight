import React, { useEffect, useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { ArrowRight, Globe, Layers, MapPin, RotateCcw } from '../../components/Icons';
import {
  Badge,
  Button,
  Card,
  CardBody,
  CardHeader,
  CardTitle,
  EmptyState,
  ErrorState,
  Input,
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
import { GovPageHeader, GovRiskBadge } from '../../components/government/GovernmentPrimitives';
import { fetchProjectsRequest } from '../../api/projectsClient';
import { formatLakhs } from '../../utils/formatters';

export function GovMapPage() {
  const [searchParams] = useSearchParams();
  const initialProjectId = searchParams.get('projectId') || '';

  const [projects, setProjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const [statusFilter, setStatusFilter] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('');
  const [districtFilter, setDistrictFilter] = useState('');
  const [selectedProjectId, setSelectedProjectId] = useState(initialProjectId);

  useEffect(() => {
    let cancelled = false;
    fetchProjectsRequest({
      authenticated: true,
      status: statusFilter || undefined,
      category: categoryFilter || undefined,
      district: districtFilter.trim() || undefined,
      page: 1,
      pageSize: 100,
    })
      .then((res) => {
        if (cancelled) return;
        const list = res.items || [];
        setProjects(list);
        setError('');
        setSelectedProjectId((prev) => {
          if (prev && list.some((p) => String(p.id) === String(prev))) return prev;
          const firstGeo = list.find((p) => p.latitude !== null && p.longitude !== null);
          return firstGeo ? String(firstGeo.id) : list[0] ? String(list[0].id) : '';
        });
      })
      .catch((err) => {
        if (!cancelled) setError(err.message || 'Unable to load authorized map records.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [statusFilter, categoryFilter, districtFilter]);

  const geocoded = useMemo(
    () =>
      projects.filter(
        (p) =>
          p.latitude !== null &&
          p.latitude !== undefined &&
          p.longitude !== null &&
          p.longitude !== undefined
      ),
    [projects]
  );

  const ungeocoded = useMemo(
    () => projects.filter((p) => p.latitude === null || p.longitude === null),
    [projects]
  );

  // Project WGS84 lat/lng coordinates deterministically onto the viewport box (real coords only)
  const plottedPoints = useMemo(() => {
    if (geocoded.length === 0) return [];
    const lats = geocoded.map((p) => Number(p.latitude));
    const lngs = geocoded.map((p) => Number(p.longitude));
    const minLat = Math.min(...lats);
    const maxLat = Math.max(...lats);
    const minLng = Math.min(...lngs);
    const maxLng = Math.max(...lngs);
    const latSpan = Math.max(0.02, maxLat - minLat);
    const lngSpan = Math.max(0.02, maxLng - minLng);

    return geocoded.map((p) => {
      const lat = Number(p.latitude);
      const lng = Number(p.longitude);
      const x =
        geocoded.length === 1
          ? 50
          : 12 + ((lng - minLng) / lngSpan) * 76;
      const y =
        geocoded.length === 1
          ? 50
          : 88 - ((lat - minLat) / latSpan) * 76;
      return { project: p, x, y };
    });
  }, [geocoded]);

  const selectedProject = useMemo(
    () => projects.find((p) => String(p.id) === String(selectedProjectId)) || null,
    [projects, selectedProjectId]
  );

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
      <GovPageHeader
        eyebrow="Authorized Geospatial Operations"
        title="Government Infrastructure Map"
        subtitle="WGS84 spatial plot of authorized projects in your jurisdiction. Projects missing coordinates are listed separately rather than placed at fabricated locations."
        actions={
          <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
            <Link to="/gov/geotemporal">
              <Button variant="secondary" size="sm" leftIcon={<Globe size={14} />}>
                GeoTemporal Clusters
              </Button>
            </Link>
            <Link to="/gov/terraverify">
              <Button variant="secondary" size="sm" leftIcon={<Layers size={14} />}>
                TerraVerify Checks
              </Button>
            </Link>
          </div>
        }
      />

      <Card>
        <CardBody style={{ padding: '14px 16px' }}>
          <div
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))',
              gap: '12px',
              alignItems: 'end',
            }}
          >
            <Select
              id="gov-map-status"
              label="Project Status"
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
            >
              <option value="">All Statuses</option>
              <option value="Sanctioned">Sanctioned</option>
              <option value="In Progress">In Progress</option>
              <option value="Completed">Completed</option>
              <option value="Delayed">Delayed</option>
            </Select>
            <Select
              id="gov-map-cat"
              label="Category"
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value)}
            >
              <option value="">All Categories</option>
              <option value="Roads & Highways">Roads & Highways</option>
              <option value="Water Supply">Water Supply</option>
              <option value="Drainage & Sanitation">Drainage & Sanitation</option>
              <option value="School Infrastructure">School Infrastructure</option>
              <option value="Healthcare">Healthcare</option>
              <option value="Civic Facilities">Civic Facilities</option>
            </Select>
            <Input
              id="gov-map-dist"
              label="District Filter"
              placeholder="Within assigned jurisdiction"
              value={districtFilter}
              onChange={(e) => setDistrictFilter(e.target.value)}
            />
            <Button
              variant="ghost"
              size="sm"
              leftIcon={<RotateCcw size={14} />}
              onClick={() => {
                setStatusFilter('');
                setCategoryFilter('');
                setDistrictFilter('');
              }}
            >
              Reset
            </Button>
          </div>
        </CardBody>
      </Card>

      {loading ? (
        <SkeletonCard lines={6} />
      ) : error ? (
        <ErrorState title="Map Data Unavailable" description={error} />
      ) : (
        <>
          <div className="us-grid-2">
            <Card>
              <CardHeader>
                <div style={{ width: '100%', display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
                  <CardTitle>WGS84 Spatial Plot ({geocoded.length} Geocoded)</CardTitle>
                  <Badge variant="neutral">Ungeocoded: {ungeocoded.length}</Badge>
                </div>
              </CardHeader>
              <CardBody>
                {geocoded.length === 0 ? (
                  <EmptyState
                    icon={<MapPin size={20} />}
                    title="No geocoded projects in current filter"
                    description="Projects with verified WGS84 latitude and longitude will appear as interactive markers here."
                  />
                ) : (
                  <div
                    role="region"
                    aria-label="Authorized infrastructure coordinate map"
                    style={{
                      position: 'relative',
                      width: '100%',
                      height: '360px',
                      borderRadius: '12px',
                      background:
                        'radial-gradient(circle at 20% 20%, #ecfdf5 0%, #f8fafc 60%, #f1f5f9 100%)',
                      border: '1px solid var(--us-border)',
                      overflow: 'hidden',
                    }}
                  >
                    <svg
                      viewBox="0 0 100 100"
                      preserveAspectRatio="none"
                      aria-hidden="true"
                      style={{ position: 'absolute', inset: 0, width: '100%', height: '100%' }}
                    >
                      {[20, 40, 60, 80].map((v) => (
                        <React.Fragment key={v}>
                          <line x1={v} y1={0} x2={v} y2={100} stroke="#e2e8f0" strokeWidth="0.3" />
                          <line x1={0} y1={v} x2={100} y2={v} stroke="#e2e8f0" strokeWidth="0.3" />
                        </React.Fragment>
                      ))}
                    </svg>

                    {plottedPoints.map(({ project: p, x, y }) => {
                      const isSelected = String(p.id) === String(selectedProjectId);
                      return (
                        <button
                          key={p.id}
                          type="button"
                          onClick={() => setSelectedProjectId(String(p.id))}
                          aria-label={`${p.project_code} ${p.project_name}`}
                          title={`${p.project_code}: ${p.project_name}`}
                          style={{
                            position: 'absolute',
                            left: `${x}%`,
                            top: `${y}%`,
                            transform: 'translate(-50%, -50%)',
                            width: isSelected ? '24px' : '16px',
                            height: isSelected ? '24px' : '16px',
                            borderRadius: '999px',
                            background: isSelected ? 'var(--us-color-deep-teal)' : 'var(--us-color-civic-teal)',
                            border: '2px solid #ffffff',
                            boxShadow: '0 2px 8px rgba(15, 118, 110, 0.35)',
                            cursor: 'pointer',
                          }}
                        />
                      );
                    })}
                  </div>
                )}
              </CardBody>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Selected Site Context</CardTitle>
              </CardHeader>
              <CardBody>
                {selectedProject ? (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                    <div>
                      <div style={{ fontFamily: 'var(--us-font-mono)', fontSize: '0.76rem', color: 'var(--us-color-deep-teal)', fontWeight: 700 }}>
                        {selectedProject.project_code}
                      </div>
                      <h2 style={{ fontSize: '1.1rem', margin: '4px 0 0' }}>
                        {selectedProject.project_name}
                      </h2>
                      <div style={{ fontSize: '0.82rem', color: 'var(--us-text-secondary)', marginTop: '4px' }}>
                        {selectedProject.project_location}, {selectedProject.district},{' '}
                        {selectedProject.state}
                      </div>
                    </div>

                    <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
                      <GovRiskBadge value={selectedProject.project_status} />
                      <Badge variant="neutral">{selectedProject.project_category}</Badge>
                      <Badge variant="teal">
                        {Math.round(Number(selectedProject.reported_progress || 0))}% Progress
                      </Badge>
                    </div>

                    <div style={{ fontSize: '0.84rem', display: 'flex', flexDirection: 'column', gap: '4px' }}>
                      <div>
                        <strong>Budget:</strong> {formatLakhs(selectedProject.sanctioned_amount)} ·{' '}
                        <strong>Expenditure:</strong> {formatLakhs(selectedProject.expenditure_amount)}
                      </div>
                      <div>
                        <strong>WGS84 Coordinates:</strong>{' '}
                        <span style={{ fontFamily: 'var(--us-font-mono)' }}>
                          {selectedProject.latitude !== null && selectedProject.longitude !== null
                            ? `${Number(selectedProject.latitude).toFixed(5)}, ${Number(selectedProject.longitude).toFixed(5)}`
                            : 'Not recorded'}
                        </span>
                      </div>
                    </div>

                    <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap', paddingTop: '6px' }}>
                      <Link to={`/gov/projects/${selectedProject.id}`}>
                        <Button variant="primary" size="sm" rightIcon={<ArrowRight size={13} />}>
                          Project Workspace
                        </Button>
                      </Link>
                      <Link to={`/gov/geotemporal?projectId=${selectedProject.id}`}>
                        <Button variant="secondary" size="sm">
                          GeoTemporal
                        </Button>
                      </Link>
                      <Link to={`/gov/terraverify?projectId=${selectedProject.id}`}>
                        <Button variant="secondary" size="sm">
                          TerraVerify
                        </Button>
                      </Link>
                    </div>
                  </div>
                ) : (
                  <EmptyState
                    icon={<MapPin size={18} />}
                    title="No project selected"
                    description="Click any marker or table row to inspect coordinates and jump into intelligence workflows."
                  />
                )}
              </CardBody>
            </Card>
          </div>

          {/* Accessible Data Table Alternative */}
          <Card>
            <CardHeader>
              <CardTitle>Accessible Spatial Inventory ({projects.length} Projects)</CardTitle>
            </CardHeader>
            <CardBody style={{ padding: 0 }}>
              {projects.length === 0 ? (
                <div style={{ padding: '16px' }}>
                  <EmptyState
                    icon={<MapPin size={18} />}
                    title="No authorized projects found"
                    description="Adjust filters or verify projects exist in your jurisdiction."
                  />
                </div>
              ) : (
                <TableContainer>
                  <Table>
                    <TableHead>
                      <TableRow>
                        <TableHeaderCell>Project</TableHeaderCell>
                        <TableHeaderCell>District / State</TableHeaderCell>
                        <TableHeaderCell>WGS84 Coordinates</TableHeaderCell>
                        <TableHeaderCell>Status</TableHeaderCell>
                        <TableHeaderCell>Inspect</TableHeaderCell>
                      </TableRow>
                    </TableHead>
                    <TableBody>
                      {projects.map((p) => (
                        <TableRow key={p.id}>
                          <TableCell>
                            <div style={{ fontFamily: 'var(--us-font-mono)', fontSize: '0.74rem' }}>
                              {p.project_code}
                            </div>
                            <div style={{ fontWeight: 600 }}>{p.project_name}</div>
                          </TableCell>
                          <TableCell>
                            {p.district}, {p.state}
                          </TableCell>
                          <TableCell style={{ fontFamily: 'var(--us-font-mono)', fontSize: '0.76rem' }}>
                            {p.latitude !== null && p.longitude !== null
                              ? `${Number(p.latitude).toFixed(5)}, ${Number(p.longitude).toFixed(5)}`
                              : 'Missing'}
                          </TableCell>
                          <TableCell>
                            <GovRiskBadge value={p.project_status} />
                          </TableCell>
                          <TableCell>
                            <Link to={`/gov/projects/${p.id}`}>
                              <Button variant="ghost" size="sm" rightIcon={<ArrowRight size={13} />}>
                                Open
                              </Button>
                            </Link>
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </TableContainer>
              )}
            </CardBody>
          </Card>
        </>
      )}
    </div>
  );
}
