import React, { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { ArrowRight, Briefcase, Filter, MapPin, RotateCcw } from '../../components/Icons';
import {
  Badge,
  Button,
  Card,
  CardBody,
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
import { isAbortError } from '../../api/httpClient';
import { fetchProjectsRequest } from '../../api/projectsClient';
import { formatDateReadable, formatLakhs } from '../../utils/formatters';

const STATUS_OPTIONS = ['', 'Sanctioned', 'In Progress', 'Completed', 'Delayed', 'On Hold'];
const CATEGORY_OPTIONS = [
  '',
  'Roads & Highways',
  'Water Supply',
  'Drainage & Sanitation',
  'School Infrastructure',
  'Healthcare',
  'Civic Facilities',
  'Urban Transport',
  'Street Lighting',
];

export function GovProjectsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [reloadKey, setReloadKey] = useState(0);

  const search = searchParams.get('search') || '';
  const status = searchParams.get('status') || '';
  const category = searchParams.get('category') || '';
  const district = searchParams.get('district') || '';
  const sortBy = searchParams.get('sort_by') || 'created_at';
  const sortOrder = searchParams.get('sort_order') || 'desc';
  const page = Math.max(1, Number(searchParams.get('page') || 1));

  const [searchInput, setSearchInput] = useState(search);
  const [districtInput, setDistrictInput] = useState(district);

  useEffect(() => {
    const controller = new AbortController();
    fetchProjectsRequest({
      authenticated: true,
      search: search || undefined,
      status: status || undefined,
      category: category || undefined,
      district: district || undefined,
      sortBy,
      sortOrder,
      page,
      pageSize: 15,
      signal: controller.signal,
    })
      .then((res) => {
        if (controller.signal.aborted) return;
        setData(res);
        setError('');
      })
      .catch((err) => {
        if (controller.signal.aborted || isAbortError(err)) return;
        setError(err.message || 'Unable to load authorized project portfolio.');
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });

    return () => {
      controller.abort();
    };
  }, [search, status, category, district, sortBy, sortOrder, page, reloadKey]);

  const updateParams = (patch) => {
    setLoading(true);
    const next = new URLSearchParams(searchParams);
    Object.entries(patch).forEach(([k, v]) => {
      if (v === undefined || v === null || v === '') next.delete(k);
      else next.set(k, String(v));
    });
    if (!('page' in patch)) next.set('page', '1');
    setSearchParams(next);
  };

  const handleFilterSubmit = (e) => {
    e.preventDefault();
    updateParams({ search: searchInput.trim(), district: districtInput.trim() });
  };

  const handleClearFilters = () => {
    setSearchInput('');
    setDistrictInput('');
    setSearchParams({});
  };

  const items = data?.items || [];
  const total = data?.total || 0;
  const totalPages = data?.total_pages || 1;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
      <GovPageHeader
        eyebrow="Authorized Project Portfolio"
        title="Infrastructure Projects Registry"
        subtitle="Server-filtered and jurisdiction-scoped public infrastructure records. Select any project to open its unified multi-engine investigation workspace."
        actions={
          <Link to="/gov/map">
            <Button variant="secondary" size="sm" leftIcon={<MapPin size={14} />}>
              View on Map
            </Button>
          </Link>
        }
      />

      {/* Backend-backed Filter Form */}
      <Card>
        <CardBody style={{ padding: '16px' }}>
          <form
            onSubmit={handleFilterSubmit}
            style={{
              display: 'grid',
              gridTemplateColumns: 'repeat(auto-fit, minmax(175px, 1fr))',
              gap: '12px',
              alignItems: 'end',
            }}
          >
            <Input
              id="gov-proj-search"
              label="Search code, title, or location"
              placeholder="e.g. MPLADS, water, road..."
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
            />
            <Input
              id="gov-proj-district"
              label="District filter"
              placeholder="Within your jurisdiction"
              value={districtInput}
              onChange={(e) => setDistrictInput(e.target.value)}
            />
            <Select
              id="gov-proj-status"
              label="Project Status"
              value={status}
              onChange={(e) => updateParams({ status: e.target.value })}
            >
              <option value="">All Statuses</option>
              {STATUS_OPTIONS.filter(Boolean).map((opt) => (
                <option key={opt} value={opt}>
                  {opt}
                </option>
              ))}
            </Select>
            <Select
              id="gov-proj-category"
              label="Category"
              value={category}
              onChange={(e) => updateParams({ category: e.target.value })}
            >
              <option value="">All Categories</option>
              {CATEGORY_OPTIONS.filter(Boolean).map((opt) => (
                <option key={opt} value={opt}>
                  {opt}
                </option>
              ))}
            </Select>
            <Select
              id="gov-proj-sort"
              label="Sort By"
              value={`${sortBy}:${sortOrder}`}
              onChange={(e) => {
                const [sb, so] = e.target.value.split(':');
                updateParams({ sort_by: sb, sort_order: so });
              }}
            >
              <option value="created_at:desc">Newest First</option>
              <option value="sanctioned_amount:desc">Highest Budget</option>
              <option value="reported_progress:asc">Lowest Progress</option>
              <option value="expected_completion_date:asc">Earliest Deadline</option>
              <option value="project_name:asc">Title (A–Z)</option>
            </Select>
            <div style={{ display: 'flex', gap: '8px' }}>
              <Button type="submit" variant="primary" size="sm" leftIcon={<Filter size={14} />}>
                Apply
              </Button>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                leftIcon={<RotateCcw size={14} />}
                onClick={handleClearFilters}
              >
                Clear
              </Button>
            </div>
          </form>
        </CardBody>
      </Card>

      {loading ? (
        <SkeletonCard lines={6} />
      ) : error ? (
        <ErrorState
          title="Unable to load projects"
          description={error}
          onRetry={() => setReloadKey((k) => k + 1)}
        />
      ) : items.length === 0 ? (
        <Card>
          <CardBody>
            <EmptyState
              icon={<Briefcase size={20} />}
              title="No matching projects in your authorized scope"
              description="Try clearing search filters, or confirm projects exist within your assigned state and district jurisdiction."
              action={
                <Button variant="secondary" size="sm" onClick={handleClearFilters}>
                  Reset Filters
                </Button>
              }
            />
          </CardBody>
        </Card>
      ) : (
        <Card>
          <CardBody style={{ padding: 0 }}>
            <div
              style={{
                padding: '12px 16px',
                borderBottom: '1px solid var(--us-border)',
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
                flexWrap: 'wrap',
                gap: '8px',
                fontSize: '0.82rem',
                color: 'var(--us-text-secondary)',
              }}
            >
              <span>
                Showing <strong>{items.length}</strong> of <strong>{total}</strong> authorized
                project(s)
              </span>
              <span>
                Page {page} of {Math.max(1, totalPages)}
              </span>
            </div>

            <TableContainer>
              <Table>
                <TableHead>
                  <TableRow>
                    <TableHeaderCell>Project Code & Title</TableHeaderCell>
                    <TableHeaderCell>Location</TableHeaderCell>
                    <TableHeaderCell>Category</TableHeaderCell>
                    <TableHeaderCell>Budget / Expenditure</TableHeaderCell>
                    <TableHeaderCell>Progress</TableHeaderCell>
                    <TableHeaderCell>Status & Deadline</TableHeaderCell>
                    <TableHeaderCell>Investigate</TableHeaderCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {items.map((proj) => (
                    <TableRow key={proj.id}>
                      <TableCell>
                        <div
                          style={{
                            fontFamily: 'var(--us-font-mono)',
                            fontSize: '0.75rem',
                            color: 'var(--us-color-deep-teal)',
                            fontWeight: 700,
                          }}
                        >
                          {proj.project_code}
                        </div>
                        <div style={{ fontWeight: 700, fontSize: '0.88rem', marginTop: '2px' }}>
                          {proj.project_name}
                        </div>
                      </TableCell>
                      <TableCell>
                        <div style={{ fontSize: '0.84rem' }}>{proj.district}</div>
                        <div style={{ fontSize: '0.74rem', color: 'var(--us-text-secondary)' }}>
                          {proj.state}
                        </div>
                      </TableCell>
                      <TableCell>
                        <Badge variant="neutral">{proj.project_category}</Badge>
                      </TableCell>
                      <TableCell>
                        <div style={{ fontWeight: 600, fontSize: '0.84rem' }}>
                          {formatLakhs(proj.sanctioned_amount)}
                        </div>
                        <div style={{ fontSize: '0.74rem', color: 'var(--us-text-secondary)' }}>
                          Spent: {formatLakhs(proj.expenditure_amount)}
                        </div>
                      </TableCell>
                      <TableCell>
                        <div style={{ fontWeight: 700, fontSize: '0.84rem' }}>
                          {Math.round(Number(proj.reported_progress || 0))}%
                        </div>
                        <div
                          style={{
                            width: '76px',
                            height: '6px',
                            borderRadius: '999px',
                            background: 'var(--us-color-surface-subtle)',
                            overflow: 'hidden',
                            marginTop: '4px',
                          }}
                        >
                          <div
                            style={{
                              width: `${Math.min(100, Math.max(0, Number(proj.reported_progress || 0)))}%`,
                              height: '100%',
                              background: 'var(--us-color-civic-teal)',
                            }}
                          />
                        </div>
                      </TableCell>
                      <TableCell>
                        <GovRiskBadge value={proj.project_status} />
                        <div style={{ fontSize: '0.74rem', color: 'var(--us-text-secondary)', marginTop: '4px' }}>
                          Due: {proj.expected_completion_date ? formatDateReadable(proj.expected_completion_date) : 'Not set'}
                        </div>
                      </TableCell>
                      <TableCell>
                        <Link to={`/gov/projects/${proj.id}`}>
                          <Button variant="secondary" size="sm" rightIcon={<ArrowRight size={13} />}>
                            Open
                          </Button>
                        </Link>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </TableContainer>

            {totalPages > 1 && (
              <div
                style={{
                  padding: '12px 16px',
                  borderTop: '1px solid var(--us-border)',
                  display: 'flex',
                  justifyContent: 'flex-end',
                  gap: '8px',
                }}
              >
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={page <= 1}
                  onClick={() => updateParams({ page: page - 1 })}
                >
                  Previous
                </Button>
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={page >= totalPages}
                  onClick={() => updateParams({ page: page + 1 })}
                >
                  Next
                </Button>
              </div>
            )}
          </CardBody>
        </Card>
      )}
    </div>
  );
}
