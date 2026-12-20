import React, { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Compass, Filter, X } from '../../components/Icons';
import {
  Badge,
  Button,
  EmptyState,
  ErrorState,
  Input,
  PageContainer,
  SearchField,
  Select,
  SkeletonCard,
} from '../../components/ui';
import { PublicProjectCard } from '../../components/public/PublicProjectCard';
import { fetchPublicProjectsRequest } from '../../api/projectsClient';
import {
  COMMON_PROJECT_CATEGORIES,
  COMMON_PROJECT_STATUSES,
} from '../../utils/formatters';

const SORT_OPTIONS = [
  { value: 'updated_at:desc', label: 'Recently Updated' },
  { value: 'created_at:desc', label: 'Newest First' },
  { value: 'sanctioned_amount:desc', label: 'Highest Budget' },
  { value: 'sanctioned_amount:asc', label: 'Lowest Budget' },
  { value: 'reported_progress:desc', label: 'Highest Progress' },
  { value: 'reported_progress:asc', label: 'Lowest Progress' },
];

export function ProjectsDiscoveryPage() {
  const [searchParams, setSearchParams] = useSearchParams();

  const urlSearch = searchParams.get('search') || '';
  const urlState = searchParams.get('state') || '';
  const urlDistrict = searchParams.get('district') || '';
  const urlCategory = searchParams.get('category') || '';
  const urlStatus = searchParams.get('status') || '';
  const urlSortBy = searchParams.get('sort_by') || 'updated_at';
  const urlSortOrder = searchParams.get('sort_order') || 'desc';
  const urlPage = Math.max(1, Number(searchParams.get('page') || 1) || 1);

  const [searchInput, setSearchInput] = useState(urlSearch);
  const [stateInput, setStateInput] = useState(urlState);
  const [districtInput, setDistrictInput] = useState(urlDistrict);

  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  const [totalPages, setTotalPages] = useState(1);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [reloadKey, setReloadKey] = useState(0);

  // Sync URL query params into live backend query
  useEffect(() => {
    let cancelled = false;

    fetchPublicProjectsRequest({
      search: urlSearch || undefined,
      state: urlState || undefined,
      district: urlDistrict || undefined,
      category: urlCategory || undefined,
      status: urlStatus || undefined,
      sortBy: urlSortBy,
      sortOrder: urlSortOrder,
      page: urlPage,
      pageSize: 12,
    })
      .then((res) => {
        if (cancelled) return;
        setItems(res.items || []);
        setTotal(Number(res.total || 0));
        setTotalPages(Math.max(1, Number(res.total_pages || 1)));
        setError('');
      })
      .catch((err) => {
        if (cancelled) return;
        setError(err.message || 'Unable to fetch public infrastructure projects.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [urlSearch, urlState, urlDistrict, urlCategory, urlStatus, urlSortBy, urlSortOrder, urlPage, reloadKey]);

  const updateParams = (patch, resetPage = true) => {
    const next = new URLSearchParams(searchParams);
    Object.entries(patch).forEach(([key, value]) => {
      if (value === undefined || value === null || value === '') {
        next.delete(key);
      } else {
        next.set(key, String(value));
      }
    });
    if (resetPage) {
      next.delete('page');
    }
    setLoading(true);
    setSearchParams(next);
  };

  // Debounce text inputs cleanly into URL searchParams
  useEffect(() => {
    const timer = window.setTimeout(() => {
      if (searchInput !== urlSearch || stateInput !== urlState || districtInput !== urlDistrict) {
        const next = new URLSearchParams(searchParams);
        if (searchInput.trim()) next.set('search', searchInput.trim());
        else next.delete('search');
        if (stateInput.trim()) next.set('state', stateInput.trim());
        else next.delete('state');
        if (districtInput.trim()) next.set('district', districtInput.trim());
        else next.delete('district');
        next.delete('page');
        setLoading(true);
        setSearchParams(next, { replace: true });
      }
    }, 350);
    return () => window.clearTimeout(timer);
  }, [searchInput, stateInput, districtInput, urlSearch, urlState, urlDistrict, searchParams, setSearchParams]);

  const hasActiveFilters = Boolean(
    urlSearch || urlState || urlDistrict || urlCategory || urlStatus
  );

  const handleClearFilters = () => {
    setSearchInput('');
    setStateInput('');
    setDistrictInput('');
    setLoading(true);
    setSearchParams({});
  };

  return (
    <div style={{ padding: '40px 0 64px' }}>
      <PageContainer>
        <div className="us-section__header" style={{ marginBottom: '24px' }}>
          <div>
            <div className="us-section__eyebrow">Public Discovery Directory</div>
            <h1 className="us-section__title">Explore Public Infrastructure Projects</h1>
            <p className="us-section__subtitle">
              Search active government-funded development projects by keyword, state, district,
              category, or execution status.
            </p>
          </div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            <Badge variant="mint">
              {loading ? 'Loading...' : `${total} ${total === 1 ? 'Project' : 'Projects'}`}
            </Badge>
            {hasActiveFilters && (
              <Button
                variant="ghost"
                size="sm"
                leftIcon={<X size={14} />}
                onClick={handleClearFilters}
              >
                Clear Filters
              </Button>
            )}
          </div>
        </div>

        {/* Filter Toolbar */}
        <section
          className="us-filter-bar"
          aria-label="Filter public projects"
          style={{ marginBottom: '28px' }}
        >
          <div className="us-field">
            <label className="us-field__label" htmlFor="discover-search">
              Search
            </label>
            <SearchField
              id="discover-search"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              onClear={() => setSearchInput('')}
              placeholder="Project name, code, or locality..."
            />
          </div>

          <Input
            label="State"
            value={stateInput}
            onChange={(e) => setStateInput(e.target.value)}
            placeholder="e.g. Maharashtra"
          />

          <Input
            label="District"
            value={districtInput}
            onChange={(e) => setDistrictInput(e.target.value)}
            placeholder="e.g. Pune"
          />

          <Select
            label="Category"
            value={urlCategory}
            onChange={(e) => updateParams({ category: e.target.value })}
            options={[
              { value: '', label: 'All Categories' },
              ...COMMON_PROJECT_CATEGORIES.map((c) => ({ value: c, label: c })),
            ]}
          />

          <Select
            label="Status"
            value={urlStatus}
            onChange={(e) => updateParams({ status: e.target.value })}
            options={[
              { value: '', label: 'All Statuses' },
              ...COMMON_PROJECT_STATUSES.map((s) => ({ value: s, label: s })),
            ]}
          />
        </section>

        {/* Sort Row */}
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            flexWrap: 'wrap',
            gap: '12px',
            marginBottom: '20px',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', fontSize: '0.88rem', color: 'var(--us-text-secondary)' }}>
            <Filter size={15} />
            <span>
              {loading
                ? 'Querying public registry...'
                : `Showing ${items.length} of ${total} active public projects (Page ${urlPage} of ${totalPages})`}
            </span>
          </div>

          <div style={{ minWidth: '210px' }}>
            <Select
              aria-label="Sort projects"
              value={`${urlSortBy}:${urlSortOrder}`}
              onChange={(e) => {
                const [sort_by, sort_order] = e.target.value.split(':');
                updateParams({ sort_by, sort_order });
              }}
              options={SORT_OPTIONS}
            />
          </div>
        </div>

        {/* Results Grid */}
        {loading ? (
          <div className="us-grid-3">
            <SkeletonCard lines={4} />
            <SkeletonCard lines={4} />
            <SkeletonCard lines={4} />
            <SkeletonCard lines={4} />
            <SkeletonCard lines={4} />
            <SkeletonCard lines={4} />
          </div>
        ) : error ? (
          <ErrorState
            title="Could not load public projects"
            description={error}
            onRetry={() => {
              setLoading(true);
              setError('');
              setReloadKey((k) => k + 1);
            }}
          />
        ) : items.length === 0 ? (
          <EmptyState
            icon={<Compass size={22} />}
            title={hasActiveFilters ? 'No projects match your filters' : 'No public projects published yet'}
            description={
              hasActiveFilters
                ? 'Try widening your state, district, category, or search term to inspect all recorded public works.'
                : 'There are currently 0 active public projects in the PostgreSQL database.'
            }
            action={
              hasActiveFilters ? (
                <Button variant="secondary" onClick={handleClearFilters}>
                  Reset All Filters
                </Button>
              ) : null
            }
          />
        ) : (
          <>
            <div className="us-grid-3">
              {items.map((project) => (
                <PublicProjectCard key={project.id} project={project} />
              ))}
            </div>

            {totalPages > 1 && (
              <nav
                aria-label="Project list pagination"
                style={{
                  marginTop: '36px',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  gap: '12px',
                }}
              >
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={urlPage <= 1}
                  onClick={() => updateParams({ page: urlPage - 1 }, false)}
                >
                  Previous
                </Button>
                <span style={{ fontSize: '0.88rem', color: 'var(--us-text-secondary)', fontWeight: 600 }}>
                  Page {urlPage} of {totalPages}
                </span>
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={urlPage >= totalPages}
                  onClick={() => updateParams({ page: urlPage + 1 }, false)}
                >
                  Next
                </Button>
              </nav>
            )}
          </>
        )}
      </PageContainer>
    </div>
  );
}
