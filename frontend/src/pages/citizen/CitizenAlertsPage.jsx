import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowRight, Bell, Check, Info } from '../../components/Icons';
import {
  Badge,
  Button,
  Card,
  CardBody,
  EmptyState,
  ErrorState,
  SkeletonCard,
  StatusIndicator,
} from '../../components/ui';
import {
  fetchCitizenAlerts,
  markCitizenAlertsRead,
} from '../../api/citizenClient';
import { useAuth } from '../../context/useAuth';
import { formatDateTimeReadable, getStatusTone } from '../../utils/formatters';

export function CitizenAlertsPage() {
  const { token, user } = useAuth();
  const navigate = useNavigate();

  const [alertsData, setAlertsData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [marking, setMarking] = useState(false);
  const [error, setError] = useState('');
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    if (!user) return;
    let cancelled = false;
    fetchCitizenAlerts(token)
      .then((res) => {
        if (cancelled) return;
        setAlertsData(res);
        setError('');
      })
      .catch((err) => {
        if (cancelled) return;
        setError(err.message || 'Unable to load project update alerts.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [token, user, reloadKey]);

  const handleMarkAllRead = async () => {
    if (!user) return;
    setMarking(true);
    try {
      const updated = await markCitizenAlertsRead(token);
      setAlertsData(updated);
    } catch (err) {
      setError(err.message || 'Unable to mark alerts as read.');
    } finally {
      setMarking(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'flex-start',
          gap: '16px',
          flexWrap: 'wrap',
        }}
      >
        <div>
          <div className="us-section__eyebrow">Recorded Project Updates</div>
          <h1 className="us-section__title" style={{ fontSize: '1.75rem' }}>
            Project Alerts
          </h1>
          <p className="us-section__subtitle" style={{ marginTop: '6px' }}>
            Factual status updates derived directly from your bookmarked projects and preferred
            locality in PostgreSQL.
          </p>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
          {alertsData && (
            <Badge variant={alertsData.unread_count > 0 ? 'teal' : 'neutral'}>
              {alertsData.unread_count} Unread
            </Badge>
          )}
          <Button
            variant="secondary"
            size="sm"
            leftIcon={<Check size={15} />}
            loading={marking}
            disabled={!alertsData || alertsData.unread_count === 0}
            onClick={handleMarkAllRead}
          >
            Mark All Read
          </Button>
        </div>
      </div>

      {alertsData?.alerts_basis_note && (
        <div
          style={{
            display: 'flex',
            gap: '10px',
            padding: '12px 16px',
            borderRadius: '10px',
            background: 'var(--us-color-soft-mint)',
            border: '1px solid var(--us-color-mint-accent)',
            fontSize: '0.84rem',
            color: 'var(--us-color-deep-teal)',
          }}
        >
          <Info size={16} style={{ flexShrink: 0, marginTop: '2px' }} />
          <span>{alertsData.alerts_basis_note}</span>
        </div>
      )}

      {loading ? (
        <SkeletonCard lines={5} />
      ) : error ? (
        <ErrorState
          title="Could not load project alerts"
          description={error}
          onRetry={() => {
            setLoading(true);
            setError('');
            setReloadKey((k) => k + 1);
          }}
        />
      ) : !alertsData || alertsData.items.length === 0 ? (
        <EmptyState
          icon={<Bell size={22} />}
          title="No project alerts yet"
          description="Save a public project or set your preferred state and district in Locality Preferences to receive factual update summaries here."
          action={
            <div style={{ display: 'flex', gap: '10px', justifyContent: 'center', flexWrap: 'wrap' }}>
              <Button variant="primary" size="sm" onClick={() => navigate('/citizen/profile')}>
                Set Locality Preferences
              </Button>
              <Button variant="secondary" size="sm" onClick={() => navigate('/projects')}>
                Explore Projects
              </Button>
            </div>
          }
        />
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
          {alertsData.items.map((alert) => (
            <Card key={alert.alert_id}>
              <CardBody
                style={{
                  padding: '18px 20px',
                  background: alert.is_read ? '#ffffff' : 'var(--us-color-soft-mint)',
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  gap: '16px',
                  flexWrap: 'wrap',
                }}
              >
                <div style={{ maxWidth: '720px' }}>
                  <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap', marginBottom: '6px' }}>
                    <Badge variant={alert.source === 'SAVED_PROJECT' ? 'teal' : 'mint'}>
                      {alert.source === 'SAVED_PROJECT' ? 'Saved Watchlist' : 'Locality Match'}
                    </Badge>
                    <StatusIndicator
                      label={alert.project_status}
                      tone={getStatusTone(alert.project_status)}
                    />
                    {!alert.is_read && <Badge variant="warning">Unread</Badge>}
                  </div>
                  <div style={{ fontWeight: 700, fontSize: '1rem' }}>
                    {alert.project_code} — {alert.project_name}
                  </div>
                  <p style={{ margin: '4px 0 6px', fontSize: '0.88rem', color: 'var(--us-text-secondary)' }}>
                    {alert.summary}
                  </p>
                  <div style={{ fontSize: '0.78rem', color: 'var(--us-text-secondary)' }}>
                    Recorded at: {formatDateTimeReadable(alert.updated_at)}
                  </div>
                </div>

                <Link
                  to={`/projects/${alert.project_id}`}
                  className="us-btn us-btn--secondary us-btn--sm"
                >
                  <span>Inspect Project</span>
                  <ArrowRight size={14} />
                </Link>
              </CardBody>
            </Card>
          ))}
        </div>
      )}
    </div>
  );
}
