import React, { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { FileCheck } from '../../components/Icons';
import {
  Badge,
  Button,
  Card,
  CardBody,
  EmptyState,
  ErrorState,
  SearchField,
  Select,
  SkeletonCard,
  StatusIndicator,
} from '../../components/ui';
import { fetchAdminApplications } from '../../api/adminClient';
import {
  formatDateReadable,
  formatEnumLabel,
  getStatusTone,
} from '../../utils/formatters';

const STATUS_OPTIONS = [
  { value: '', label: 'All Statuses' },
  { value: 'PENDING_APPROVAL', label: 'Pending Approval' },
  { value: 'UNDER_REVIEW', label: 'Under Review' },
  { value: 'ADDITIONAL_INFORMATION_REQUIRED', label: 'Additional Info Required' },
  { value: 'APPROVED', label: 'Approved' },
  { value: 'REJECTED', label: 'Rejected' },
  { value: 'SUSPENDED', label: 'Suspended' },
];

export function AdminApplicationsPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const statusFilter = searchParams.get('status') || '';
  const searchQuery = searchParams.get('search') || '';
  const page = Math.max(1, Number(searchParams.get('page') || 1) || 1);

  const [searchInput, setSearchInput] = useState(searchQuery);
  const [data, setData] = useState({ items: [], total: 0, page: 1, page_size: 20 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let cancelled = false;
    fetchAdminApplications({
      status: statusFilter || undefined,
      search: searchQuery || undefined,
      page,
      page_size: 20,
    })
      .then((res) => {
        if (cancelled) return;
        setData(res);
        setError('');
      })
      .catch((err) => {
        if (cancelled) return;
        setError(err.message || 'Unable to load officer applications.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [statusFilter, searchQuery, page, reloadKey]);

  const updateFilter = (patch, resetPage = true) => {
    const next = new URLSearchParams(searchParams);
    Object.entries(patch).forEach(([k, v]) => {
      if (!v) next.delete(k);
      else next.set(k, String(v));
    });
    if (resetPage) next.delete('page');
    setLoading(true);
    setSearchParams(next);
  };

  useEffect(() => {
    const timer = window.setTimeout(() => {
      if (searchInput !== searchQuery) {
        const next = new URLSearchParams(searchParams);
        if (searchInput.trim()) next.set('search', searchInput.trim());
        else next.delete('search');
        next.delete('page');
        setLoading(true);
        setSearchParams(next, { replace: true });
      }
    }, 300);
    return () => window.clearTimeout(timer);
  }, [searchInput, searchQuery, searchParams, setSearchParams]);

  const totalPages = Math.max(1, Math.ceil((data.total || 0) / (data.page_size || 20)));

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '12px' }}>
        <div>
          <div className="us-section__eyebrow">Verification Queue</div>
          <h1 className="us-section__title" style={{ fontSize: '1.75rem' }}>
            Officer Verification Applications
          </h1>
          <p className="us-section__subtitle" style={{ marginTop: '6px' }}>
            Review submitted credentials and privately stored identity documents before granting
            Government Official access.
          </p>
        </div>
        <Badge variant="mint">{data.total} Applications</Badge>
      </div>

      {/* Filters */}
      <Card>
        <CardBody
          style={{
            display: 'grid',
            gridTemplateColumns: 'minmax(0, 2fr) minmax(0, 1fr)',
            gap: '12px',
            alignItems: 'end',
          }}
        >
          <div className="us-field">
            <label htmlFor="admin-app-search" className="us-field__label">
              Search Applications
            </label>
            <SearchField
              id="admin-app-search"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              onClear={() => setSearchInput('')}
              placeholder="Reference, applicant name, email, department, or district..."
            />
          </div>
          <Select
            label="Application Status"
            value={statusFilter}
            onChange={(e) => updateFilter({ status: e.target.value })}
            options={STATUS_OPTIONS}
          />
        </CardBody>
      </Card>

      {loading ? (
        <SkeletonCard lines={6} />
      ) : error ? (
        <ErrorState
          title="Could not load officer applications"
          description={error}
          onRetry={() => {
            setLoading(true);
            setError('');
            setReloadKey((k) => k + 1);
          }}
        />
      ) : data.items.length === 0 ? (
        <EmptyState
          icon={<FileCheck size={22} />}
          title="No officer applications match this view"
          description="Try clearing your filters or check back when government officers submit verification requests."
        />
      ) : (
        <Card>
          <CardBody style={{ overflowX: 'auto', padding: 0 }}>
            <table className="us-table">
              <thead>
                <tr>
                  <th>Reference</th>
                  <th>Applicant</th>
                  <th>Department & Designation</th>
                  <th>Jurisdiction</th>
                  <th>Submitted</th>
                  <th>Status</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((app) => (
                  <tr key={app.id}>
                    <td style={{ fontFamily: 'var(--us-font-mono)', fontSize: '0.8rem', fontWeight: 600 }}>
                      {app.application_reference}
                    </td>
                    <td>
                      <div style={{ fontWeight: 700 }}>{app.full_name}</div>
                      <div style={{ fontSize: '0.78rem', color: 'var(--us-text-secondary)' }}>
                        {app.official_email}
                      </div>
                    </td>
                    <td>
                      <div style={{ fontWeight: 600 }}>{app.designation}</div>
                      <div style={{ fontSize: '0.78rem', color: 'var(--us-text-secondary)' }}>
                        {app.department}
                      </div>
                    </td>
                    <td>
                      {app.district}, {app.state}
                    </td>
                    <td style={{ fontSize: '0.82rem', color: 'var(--us-text-secondary)' }}>
                      {formatDateReadable(app.submitted_at)}
                    </td>
                    <td>
                      <StatusIndicator
                        label={formatEnumLabel(app.status)}
                        tone={getStatusTone(app.status)}
                      />
                    </td>
                    <td>
                      <Link
                        to={`/admin/applications/${app.id}`}
                        className="us-btn us-btn--secondary us-btn--sm"
                      >
                        Inspect
                      </Link>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </CardBody>
        </Card>
      )}

      {totalPages > 1 && (
        <div style={{ display: 'flex', justifyContent: 'center', alignItems: 'center', gap: '12px' }}>
          <Button
            variant="secondary"
            size="sm"
            disabled={page <= 1}
            onClick={() => updateFilter({ page: page - 1 }, false)}
          >
            Previous
          </Button>
          <span style={{ fontSize: '0.86rem', color: 'var(--us-text-secondary)' }}>
            Page {page} of {totalPages}
          </span>
          <Button
            variant="secondary"
            size="sm"
            disabled={page >= totalPages}
            onClick={() => updateFilter({ page: page + 1 }, false)}
          >
            Next
          </Button>
        </div>
      )}
    </div>
  );
}
