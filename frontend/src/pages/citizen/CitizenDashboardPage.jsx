import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowRight, Bell, Bookmark, MapPin, Search, Sliders } from '../../components/Icons';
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
  StatusIndicator,
} from '../../components/ui';
import { PublicProjectCard } from '../../components/public/PublicProjectCard';
import { fetchCitizenDashboard } from '../../api/citizenClient';
import { useAuth } from '../../context/useAuth';
import { formatDateTimeReadable, getStatusTone } from '../../utils/formatters';

export function CitizenDashboardPage() {
  const { token, user } = useAuth();
  const navigate = useNavigate();

  const [dashboard, setDashboard] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    if (!user) return;
    let cancelled = false;
    fetchCitizenDashboard(token)
      .then((res) => {
        if (cancelled) return;
        setDashboard(res);
        setError('');
      })
      .catch((err) => {
        if (cancelled) return;
        setError(err.message || 'Unable to load your citizen workspace.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [token, user, reloadKey]);

  const handleRefresh = () => {
    setLoading(true);
    setError('');
    setReloadKey((k) => k + 1);
  };

  if (loading) {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
        <SkeletonCard lines={3} />
        <SkeletonCard lines={4} />
      </div>
    );
  }

  if (error || !dashboard) {
    return (
      <ErrorState
        title="Unable to load citizen dashboard"
        description={error || 'Workspace data could not be loaded.'}
        onRetry={handleRefresh}
      />
    );
  }

  const prefs = dashboard.preferences;
  const localitySummary = [prefs.ward, prefs.city, prefs.district, prefs.state]
    .filter(Boolean)
    .join(', ');

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '28px' }}>
      {/* Welcome Header */}
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'flex-start',
          gap: '16px',
          flexWrap: 'wrap',
        }}
      >
        <div style={{ minWidth: 0, maxWidth: '100%' }}>
          <div className="us-section__eyebrow">Citizen Workspace</div>
          <h1 className="us-section__title" style={{ fontSize: 'clamp(1.3rem, 4.5vw, 1.8rem)' }}>
            Welcome, {user?.full_name || 'Citizen'}
          </h1>
          <p className="us-section__subtitle" style={{ marginTop: '6px' }}>
            Track public infrastructure projects in your preferred locality and manage your
            bookmarked project watchlist.
          </p>
        </div>

        <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap' }}>
          <Button
            variant="secondary"
            size="sm"
            leftIcon={<Sliders size={15} />}
            onClick={() => navigate('/citizen/profile')}
          >
            Edit Locality
          </Button>
          <Button
            variant="primary"
            size="sm"
            leftIcon={<Search size={15} />}
            onClick={() => navigate('/projects')}
          >
            Explore Projects
          </Button>
        </div>
      </div>

      {/* KPI Summary Strip */}
      <div className="us-stat-grid">
        <Card>
          <CardBody style={{ padding: '18px' }}>
            <div className="us-metric-label">Saved Projects</div>
            <div style={{ fontSize: '1.6rem', fontWeight: 800, marginTop: '4px' }}>
              {dashboard.saved_count}
            </div>
            <Link
              to="/citizen/saved"
              style={{ fontSize: '0.8rem', color: 'var(--us-color-deep-teal)', fontWeight: 600 }}
            >
              View watchlist →
            </Link>
          </CardBody>
        </Card>

        <Card>
          <CardBody style={{ padding: '18px' }}>
            <div className="us-metric-label">Locality Matches</div>
            <div style={{ fontSize: '1.6rem', fontWeight: 800, marginTop: '4px' }}>
              {dashboard.locality_projects_total}
            </div>
            <div style={{ fontSize: '0.78rem', color: 'var(--us-text-secondary)' }}>
              {localitySummary || 'No locality set yet'}
            </div>
          </CardBody>
        </Card>

        <Card>
          <CardBody style={{ padding: '18px' }}>
            <div className="us-metric-label">Unread Alerts</div>
            <div style={{ fontSize: '1.6rem', fontWeight: 800, marginTop: '4px' }}>
              {dashboard.unread_alerts_count}
            </div>
            <Link
              to="/citizen/alerts"
              style={{ fontSize: '0.8rem', color: 'var(--us-color-deep-teal)', fontWeight: 600 }}
            >
              Inspect updates →
            </Link>
          </CardBody>
        </Card>

        <Card>
          <CardBody style={{ padding: '18px' }}>
            <div className="us-metric-label">Preferred Categories</div>
            <div style={{ fontSize: '1.6rem', fontWeight: 800, marginTop: '4px' }}>
              {prefs.preferred_categories?.length || 0}
            </div>
            <div style={{ fontSize: '0.78rem', color: 'var(--us-text-secondary)' }}>
              {prefs.preferred_categories?.length
                ? prefs.preferred_categories.slice(0, 2).join(', ')
                : 'All categories'}
            </div>
          </CardBody>
        </Card>
      </div>

      {/* Preferred Locality Projects */}
      <section>
        <div className="us-section__header" style={{ marginBottom: '16px' }}>
          <div>
            <h2 style={{ fontSize: '1.25rem', fontWeight: 800, margin: 0 }}>
              Projects in Your Preferred Locality
            </h2>
            <p style={{ margin: '4px 0 0', fontSize: '0.88rem', color: 'var(--us-text-secondary)' }}>
              {localitySummary
                ? `Showing active public projects matching ${localitySummary}.`
                : 'Configure your state, district, or city in Locality Preferences to see matching public projects here.'}
            </p>
          </div>
          <Button variant="ghost" size="sm" onClick={() => navigate('/citizen/profile')}>
            Configure Locality
          </Button>
        </div>

        {dashboard.locality_projects.length === 0 ? (
          <EmptyState
            icon={<MapPin size={20} />}
            title={
              localitySummary
                ? 'No active projects recorded for this locality yet'
                : 'No locality preferences configured'
            }
            description={
              localitySummary
                ? `We found 0 active public projects matching ${localitySummary}. You can broaden your locality filters or browse all public projects.`
                : 'Set your preferred state, district, city, or categories to track nearby public infrastructure.'
            }
            action={
              <Button variant="primary" size="sm" onClick={() => navigate('/citizen/profile')}>
                {localitySummary ? 'Update Locality Preferences' : 'Set Locality Preferences'}
              </Button>
            }
          />
        ) : (
          <div className="us-grid-3">
            {dashboard.locality_projects.slice(0, 6).map((project) => (
              <PublicProjectCard
                key={project.id}
                project={project}
                onSaveToggled={handleRefresh}
              />
            ))}
          </div>
        )}
      </section>

      {/* Saved Watchlist & Recent Alerts */}
      <div className="us-grid-2">
        <Card>
          <CardHeader>
            <div style={{ width: '100%', display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '12px', flexWrap: 'wrap' }}>
              <CardTitle>Saved Watchlist</CardTitle>
              <Link
                to="/citizen/saved"
                style={{ fontSize: '0.82rem', fontWeight: 600, color: 'var(--us-color-deep-teal)' }}
              >
                View all
              </Link>
            </div>
          </CardHeader>
          <CardBody>
            {dashboard.saved_projects.length === 0 ? (
              <EmptyState
                icon={<Bookmark size={18} />}
                title="No saved projects yet"
                description="Bookmark any public project while browsing to keep track of it here."
                action={
                  <Button variant="secondary" size="sm" onClick={() => navigate('/projects')}>
                    Browse Projects
                  </Button>
                }
              />
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                {dashboard.saved_projects.slice(0, 4).map((item) => (
                  <Link
                    key={item.saved_id}
                    to={`/projects/${item.project_id}`}
                    style={{
                      padding: '12px 14px',
                      borderRadius: '10px',
                      border: '1px solid var(--us-border)',
                      background: 'var(--us-color-bg)',
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'center',
                      gap: '12px',
                    }}
                  >
                    <div style={{ minWidth: 0 }}>
                      <div style={{ fontWeight: 700, fontSize: '0.92rem' }}>
                        {item.project.project_name}
                      </div>
                      <div style={{ fontSize: '0.78rem', color: 'var(--us-text-secondary)' }}>
                        {item.project.district}, {item.project.state} ·{' '}
                        {Number(item.project.reported_progress || 0).toFixed(0)}% progress
                      </div>
                    </div>
                    <ArrowRight size={15} />
                  </Link>
                ))}
              </div>
            )}
          </CardBody>
        </Card>

        <Card>
          <CardHeader>
            <div style={{ width: '100%', display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '12px', flexWrap: 'wrap' }}>
              <CardTitle>Recent Project Alerts</CardTitle>
              <Link
                to="/citizen/alerts"
                style={{ fontSize: '0.82rem', fontWeight: 600, color: 'var(--us-color-deep-teal)' }}
              >
                View all
              </Link>
            </div>
          </CardHeader>
          <CardBody>
            {dashboard.recent_alerts.length === 0 ? (
              <EmptyState
                icon={<Bell size={18} />}
                title="No recorded project alerts"
                description="Real updates on your saved projects and preferred locality will appear here automatically."
              />
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                {dashboard.recent_alerts.slice(0, 4).map((alert) => (
                  <Link
                    key={alert.alert_id}
                    to={`/projects/${alert.project_id}`}
                    style={{
                      padding: '12px 14px',
                      borderRadius: '10px',
                      border: '1px solid var(--us-border)',
                      background: alert.is_read ? '#ffffff' : 'var(--us-color-soft-mint)',
                      display: 'flex',
                      flexDirection: 'column',
                      gap: '4px',
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', gap: '8px', alignItems: 'center', flexWrap: 'wrap' }}>
                      <strong style={{ fontSize: '0.9rem', minWidth: 0 }}>{alert.project_name}</strong>
                      <StatusIndicator
                        label={alert.project_status}
                        tone={getStatusTone(alert.project_status)}
                      />
                    </div>
                    <span style={{ fontSize: '0.8rem', color: 'var(--us-text-secondary)' }}>
                      {alert.summary}
                    </span>
                    <div style={{ display: 'flex', justifyContent: 'space-between', gap: '6px', flexWrap: 'wrap', fontSize: '0.74rem', color: 'var(--us-text-secondary)', marginTop: '2px' }}>
                      <Badge variant="neutral">
                        {alert.source === 'SAVED_PROJECT' ? 'Saved Watchlist' : 'Preferred Locality'}
                      </Badge>
                      <span>{formatDateTimeReadable(alert.updated_at)}</span>
                    </div>
                  </Link>
                ))}
              </div>
            )}
          </CardBody>
        </Card>
      </div>
    </div>
  );
}
