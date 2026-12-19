import React, { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Users } from '../../components/Icons';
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
import { fetchAdminUsers } from '../../api/adminClient';
import { formatDateReadable, formatEnumLabel } from '../../utils/formatters';

export function AdminUsersPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const searchQuery = searchParams.get('search') || '';
  const roleFilter = searchParams.get('role') || '';
  const activeFilter = searchParams.get('is_active') || '';
  const page = Math.max(1, Number(searchParams.get('page') || 1) || 1);

  const [searchInput, setSearchInput] = useState(searchQuery);
  const [data, setData] = useState({ items: [], total: 0, page: 1, page_size: 20 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let cancelled = false;
    fetchAdminUsers({
      search: searchQuery || undefined,
      role: roleFilter || undefined,
      is_active: activeFilter === '' ? undefined : activeFilter === 'true',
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
        setError(err.message || 'Unable to load platform users.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [searchQuery, roleFilter, activeFilter, page, reloadKey]);

  const updateFilter = (patch, resetPage = true) => {
    const next = new URLSearchParams(searchParams);
    Object.entries(patch).forEach(([k, v]) => {
      if (v === '' || v === undefined || v === null) next.delete(k);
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
          <div className="us-section__eyebrow">Identity & Access Governance</div>
          <h1 className="us-section__title" style={{ fontSize: '1.75rem' }}>
            User Account Management
          </h1>
          <p className="us-section__subtitle" style={{ marginTop: '6px' }}>
            Inspect roles, MFA enrollment status, officer verification state, and active sessions.
          </p>
        </div>
        <Badge variant="mint">{data.total} Accounts</Badge>
      </div>

      <Card>
        <CardBody
          style={{
            display: 'grid',
            gridTemplateColumns: 'minmax(0, 2fr) minmax(0, 1fr) minmax(0, 1fr)',
            gap: '12px',
            alignItems: 'end',
          }}
        >
          <div className="us-field">
            <label htmlFor="admin-user-search" className="us-field__label">
              Search Users
            </label>
            <SearchField
              id="admin-user-search"
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              onClear={() => setSearchInput('')}
              placeholder="Search by name or email..."
            />
          </div>
          <Select
            label="Role"
            value={roleFilter}
            onChange={(e) => updateFilter({ role: e.target.value })}
            options={[
              { value: '', label: 'All Roles' },
              { value: 'admin', label: 'Administrator' },
              { value: 'official', label: 'Government Official' },
              { value: 'public', label: 'Public Citizen' },
            ]}
          />
          <Select
            label="Account Status"
            value={activeFilter}
            onChange={(e) => updateFilter({ is_active: e.target.value })}
            options={[
              { value: '', label: 'All Statuses' },
              { value: 'true', label: 'Active' },
              { value: 'false', label: 'Deactivated' },
            ]}
          />
        </CardBody>
      </Card>

      {loading ? (
        <SkeletonCard lines={6} />
      ) : error ? (
        <ErrorState
          title="Could not load user accounts"
          description={error}
          onRetry={() => {
            setLoading(true);
            setError('');
            setReloadKey((k) => k + 1);
          }}
        />
      ) : data.items.length === 0 ? (
        <EmptyState
          icon={<Users size={22} />}
          title="No user accounts match your filter"
          description="Adjust your search term, role, or account status filter."
        />
      ) : (
        <Card>
          <CardBody style={{ overflowX: 'auto', padding: 0 }}>
            <table className="us-table">
              <thead>
                <tr>
                  <th>ID</th>
                  <th>User</th>
                  <th>Role</th>
                  <th>Status</th>
                  <th>MFA</th>
                  <th>Sessions</th>
                  <th>Created</th>
                  <th>Action</th>
                </tr>
              </thead>
              <tbody>
                {data.items.map((u) => (
                  <tr key={u.id}>
                    <td style={{ fontFamily: 'var(--us-font-mono)', fontSize: '0.8rem' }}>#{u.id}</td>
                    <td>
                      <div style={{ fontWeight: 700 }}>
                        {u.full_name}{' '}
                        {u.is_permanent_admin && <Badge variant="teal">Permanent</Badge>}
                      </div>
                      <div style={{ fontSize: '0.78rem', color: 'var(--us-text-secondary)' }}>
                        {u.email}
                      </div>
                    </td>
                    <td>
                      <Badge variant={u.role === 'admin' ? 'teal' : u.role === 'official' ? 'mint' : 'neutral'}>
                        {u.role}
                      </Badge>
                      {u.officer_status && (
                        <div style={{ fontSize: '0.72rem', color: 'var(--us-text-secondary)', marginTop: '3px' }}>
                          {formatEnumLabel(u.officer_status)}
                        </div>
                      )}
                    </td>
                    <td>
                      <StatusIndicator
                        label={u.is_active ? 'Active' : 'Deactivated'}
                        tone={u.is_active ? 'success' : 'danger'}
                      />
                    </td>
                    <td>
                      <Badge variant={u.mfa_enabled ? 'success' : u.mfa_required ? 'warning' : 'neutral'}>
                        {u.mfa_enabled ? 'Enrolled' : u.mfa_required ? 'Required' : 'Optional'}
                      </Badge>
                    </td>
                    <td style={{ fontWeight: 600 }}>{u.active_sessions_count}</td>
                    <td style={{ fontSize: '0.8rem', color: 'var(--us-text-secondary)' }}>
                      {formatDateReadable(u.created_at)}
                    </td>
                    <td>
                      <Link
                        to={`/admin/users/${u.id}`}
                        className="us-btn us-btn--secondary us-btn--sm"
                      >
                        Manage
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
