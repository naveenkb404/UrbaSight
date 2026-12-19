import React, { useCallback, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, Bell, CheckCircle2, RefreshCw } from '../Icons';
import { Badge, Button, Drawer, EmptyState, ErrorState, SkeletonCard } from '../ui';
import { fetchCitizenAlerts, markCitizenAlertsRead } from '../../api/citizenClient';
import { fetchAdminOverview } from '../../api/adminClient';
import { fetchFairCostSummary, fetchProjectPulseSummary } from '../../api/analyticsClient';
import { fetchRiskFusionPortfolio } from '../../api/riskFusionClient';
import { formatDateTimeReadable, formatEnumLabel } from '../../utils/formatters';

/**
 * Unified, RBAC-isolated notification center backed exclusively by real portal APIs.
 * Never fabricates alerts and never marks citizen notifications read automatically.
 */
export function NotificationBellDrawer({ portal = 'citizen' }) {
  const [open, setOpen] = useState(false);
  const [items, setItems] = useState([]);
  const [unreadCount, setUnreadCount] = useState(0);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [markingRead, setMarkingRead] = useState(false);

  const loadNotifications = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      if (portal === 'citizen') {
        const res = await fetchCitizenAlerts();
        const alerts = (res.items || []).map((a) => {
          const isUnread = a.is_unread !== undefined ? Boolean(a.is_unread) : !a.is_read;
          const title =
            a.title ||
            (a.project_code && a.project_name
              ? `${a.project_code} — ${a.project_name}`
              : a.project_name || formatEnumLabel(a.event_type || a.alert_type || 'PROJECT_UPDATE'));
          const summary =
            a.summary || a.message || 'Project activity update recorded.';
          return {
            id: `ctz-${a.alert_id || a.id || a.project_id}`,
            title,
            summary,
            timestamp: a.occurred_at || a.created_at || null,
            badge: isUnread ? 'Unread' : 'Read',
            badgeVariant: isUnread ? 'teal' : 'neutral',
            to: a.project_id ? `/projects/${a.project_id}` : '/citizen/alerts',
          };
        });
        setItems(alerts);
        setUnreadCount(res.unread_count ?? alerts.filter((x) => x.badge === 'Unread').length);
      } else if (portal === 'admin') {
        const ov = await fetchAdminOverview();
        const next = [];
        if ((ov.pending_applications || 0) > 0) {
          next.push({
            id: 'adm-pending-apps',
            title: `${ov.pending_applications} Officer Application(s) Pending Review`,
            summary: `${ov.under_review_applications || 0} under review · ${ov.additional_info_applications || 0} awaiting applicant follow-up.`,
            timestamp: null,
            badge: 'Action Required',
            badgeVariant: 'warning',
            to: '/admin/applications',
          });
        }
        if ((ov.active_admin_invitations || 0) > 0) {
          next.push({
            id: 'adm-invites',
            title: `${ov.active_admin_invitations} Active Administrator Invitation(s)`,
            summary: 'Pending single-use invitations awaiting recipient acceptance and MFA setup.',
            timestamp: null,
            badge: 'Governance',
            badgeVariant: 'teal',
            to: '/admin/invitations',
          });
        }
        if ((ov.auth_failures_24h || 0) > 0) {
          next.push({
            id: 'adm-auth-fail',
            title: `${ov.auth_failures_24h} Authentication Failure / Denial Event(s) (24h)`,
            summary: 'Inspect the append-only security audit log for denied access attempts.',
            timestamp: null,
            badge: 'Security',
            badgeVariant: 'danger',
            to: '/admin/audit-logs',
          });
        }
        (ov.recent_security_events || []).slice(0, 5).forEach((evt) => {
          next.push({
            id: `adm-evt-${evt.id}`,
            title: formatEnumLabel(evt.event_type),
            summary: `Outcome: ${evt.outcome}${evt.actor_user_id ? ` · Actor #${evt.actor_user_id}` : ''}`,
            timestamp: evt.created_at,
            badge: evt.outcome,
            badgeVariant: evt.outcome === 'SUCCESS' ? 'success' : evt.outcome === 'DENIED' ? 'warning' : 'danger',
            to: '/admin/audit-logs',
          });
        });
        setItems(next);
        setUnreadCount(
          (ov.pending_applications || 0) + (ov.auth_failures_24h > 0 ? 1 : 0)
        );
      } else {
        const [pulseP, costP, rfP] = await Promise.allSettled([
          fetchProjectPulseSummary(),
          fetchFairCostSummary(),
          fetchRiskFusionPortfolio(null, { page: 1, page_size: 10 }),
        ]);
        const next = [];
        if (pulseP.status === 'fulfilled') {
          (pulseP.value.items || [])
            .filter((i) => ['DELAYED', 'SEVERELY_DELAYED', 'OVERDUE', 'STALLED'].includes(i.timeline_condition))
            .slice(0, 5)
            .forEach((i) => {
              next.push({
                id: `gov-pulse-${i.project_id}`,
                title: `${i.project_code}: ${formatEnumLabel(i.timeline_condition)}`,
                summary: i.explanation,
                timestamp: i.evaluated_at,
                badge: 'ProjectPulse',
                badgeVariant: 'warning',
                to: `/gov/projectpulse?projectId=${i.project_id}`,
              });
            });
        }
        if (costP.status === 'fulfilled') {
          (costP.value.items || [])
            .filter((i) => ['ELEVATED_RISK', 'HIGH_COST_ANOMALY'].includes(i.risk_classification))
            .slice(0, 5)
            .forEach((i) => {
              next.push({
                id: `gov-cost-${i.project_id}`,
                title: `${i.project_code}: ${formatEnumLabel(i.risk_classification)}`,
                summary: i.explanation,
                timestamp: i.evaluated_at,
                badge: 'FairCost',
                badgeVariant: 'danger',
                to: `/gov/faircost?projectId=${i.project_id}`,
              });
            });
        }
        if (rfP.status === 'fulfilled') {
          (rfP.value.items || []).slice(0, 4).forEach((r) => {
            next.push({
              id: `gov-rf-${r.project_id}`,
              title: `${r.project_code}: Risk Fusion v${r.version_number} (${formatEnumLabel(r.risk_classification)})`,
              summary: `Score ${r.overall_risk_score ?? 'N/A'}/100 · Coverage ${r.data_coverage_pct}%`,
              timestamp: r.assessed_at,
              badge: 'Risk Fusion',
              badgeVariant: ['HIGH', 'CRITICAL'].includes(r.risk_classification) ? 'danger' : 'teal',
              to: `/gov/audit/${r.project_id}`,
            });
          });
        }
        setItems(next);
        setUnreadCount(next.length);
      }
    } catch (err) {
      setError(err.message || 'Unable to load portal notifications.');
    } finally {
      setLoading(false);
    }
  }, [portal]);

  const handleOpen = () => {
    setOpen(true);
    void loadNotifications();
  };

  const handleMarkCitizenRead = async () => {
    setMarkingRead(true);
    try {
      await markCitizenAlertsRead();
      await loadNotifications();
    } catch (err) {
      setError(err.message || 'Unable to update read status.');
    } finally {
      setMarkingRead(false);
    }
  };

  const titleByPortal = {
    citizen: 'Citizen Project Alerts',
    admin: 'Administrator Governance Alerts',
    gov: 'Official Operational Signals',
  };

  return (
    <>
      <Button
        variant="ghost"
        size="sm"
        aria-label={titleByPortal[portal] || 'Notifications'}
        leftIcon={<Bell size={15} />}
        onClick={handleOpen}
      >
        <span>Alerts</span>
        {unreadCount > 0 && (
          <Badge variant="teal" style={{ marginLeft: '4px', padding: '1px 6px', fontSize: '0.7rem' }}>
            {unreadCount}
          </Badge>
        )}
      </Button>

      <Drawer
        isOpen={open}
        onClose={() => setOpen(false)}
        title={titleByPortal[portal] || 'Notifications'}
      >
        <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
            <Button
              variant="ghost"
              size="sm"
              leftIcon={<RefreshCw size={13} />}
              disabled={loading}
              onClick={() => void loadNotifications()}
            >
              Refresh
            </Button>
            {portal === 'citizen' && unreadCount > 0 && (
              <Button
                variant="secondary"
                size="sm"
                leftIcon={<CheckCircle2 size={13} />}
                disabled={markingRead}
                onClick={handleMarkCitizenRead}
              >
                {markingRead ? 'Updating…' : 'Mark All Read'}
              </Button>
            )}
          </div>

          {loading ? (
            <SkeletonCard lines={4} />
          ) : error ? (
            <ErrorState
              title="Notifications Unavailable"
              description={error}
              onRetry={() => void loadNotifications()}
            />
          ) : items.length === 0 ? (
            <EmptyState
              icon={<Bell size={18} />}
              title="No active alerts in your scope"
              description="Real backend events for your authorized role and scope will appear here automatically."
            />
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
              {items.map((item) => (
                <Link
                  key={item.id}
                  to={item.to}
                  onClick={() => setOpen(false)}
                  style={{
                    padding: '12px',
                    borderRadius: '10px',
                    border: '1px solid var(--us-border)',
                    background: 'var(--us-color-bg)',
                    display: 'flex',
                    flexDirection: 'column',
                    gap: '4px',
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '8px' }}>
                    <Badge variant={item.badgeVariant}>{item.badge}</Badge>
                    <ArrowRight size={13} style={{ color: 'var(--us-text-secondary)' }} />
                  </div>
                  <div style={{ fontWeight: 700, fontSize: '0.84rem', color: 'var(--us-text-primary)' }}>
                    {item.title}
                  </div>
                  <div style={{ fontSize: '0.76rem', color: 'var(--us-text-secondary)', lineHeight: 1.4 }}>
                    {item.summary}
                  </div>
                  {item.timestamp && (
                    <div style={{ fontSize: '0.7rem', color: 'var(--us-text-muted)' }}>
                      {formatDateTimeReadable(item.timestamp)}
                    </div>
                  )}
                </Link>
              ))}
            </div>
          )}

          {portal === 'citizen' && (
            <Link to="/citizen/alerts" onClick={() => setOpen(false)}>
              <Button variant="secondary" size="sm" fullWidth>
                Open Full Alerts History
              </Button>
            </Link>
          )}
        </div>
      </Drawer>
    </>
  );
}
