import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Activity,
  ArrowRight,
  Briefcase,
  Camera,
  DollarSign,
  FileSearch,
  MapPin,
  ShieldAlert,
  ShieldCheck,
} from '../../components/Icons';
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
import {
  GovDisclaimerBanner,
  GovPageHeader,
  GovRiskBadge,
} from '../../components/government/GovernmentPrimitives';
import { fetchProjectsRequest } from '../../api/projectsClient';
import { fetchMyOfficerApplicationRequest } from '../../api/officerClient';
import {
  fetchFairCostSummary,
  fetchProjectPulseSummary,
  fetchTerraVerifySummary,
} from '../../api/analyticsClient';
import { fetchRiskFusionPortfolio, fetchRiskFusionSummary } from '../../api/riskFusionClient';
import { useAuth } from '../../context/useAuth';
import {
  formatDateReadable,
  formatDateTimeReadable,
  formatEnumLabel,
  formatLakhs,
  getStatusTone,
} from '../../utils/formatters';

export function GovDashboardPage() {
  const { user } = useAuth();
  const navigate = useNavigate();

  const [todayLabel] = useState(() =>
    new Date().toLocaleDateString('en-IN', {
      weekday: 'long',
      year: 'numeric',
      month: 'long',
      day: 'numeric',
    })
  );
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [reloadKey, setReloadKey] = useState(0);

  const [officerApp, setOfficerApp] = useState(null);
  const [projectsRes, setProjectsRes] = useState(null);
  const [pulseSummary, setPulseSummary] = useState(null);
  const [costSummary, setCostSummary] = useState(null);
  const [riskSummary, setRiskSummary] = useState(null);
  const [riskPortfolio, setRiskPortfolio] = useState(null);
  const [terraSummary, setTerraSummary] = useState(null);

  useEffect(() => {
    let cancelled = false;
    Promise.allSettled([
      fetchProjectsRequest({ authenticated: true, page: 1, pageSize: 100 }),
      fetchProjectPulseSummary(),
      fetchFairCostSummary(),
      fetchRiskFusionSummary(),
      fetchRiskFusionPortfolio(null, { page: 1, page_size: 10 }),
      fetchTerraVerifySummary(),
      user?.role === 'official' ? fetchMyOfficerApplicationRequest() : Promise.resolve(null),
    ])
      .then(([projP, pulseP, costP, rfSumP, rfPortP, terraP, appP]) => {
        if (cancelled) return;
        if (projP.status === 'rejected') {
          setError(projP.reason?.message || 'Unable to load authorized portfolio data.');
          return;
        }
        setProjectsRes(projP.value);
        setPulseSummary(pulseP.status === 'fulfilled' ? pulseP.value : null);
        setCostSummary(costP.status === 'fulfilled' ? costP.value : null);
        setRiskSummary(rfSumP.status === 'fulfilled' ? rfSumP.value : null);
        setRiskPortfolio(rfPortP.status === 'fulfilled' ? rfPortP.value : null);
        setTerraSummary(terraP.status === 'fulfilled' ? terraP.value : null);
        setOfficerApp(appP.status === 'fulfilled' ? appP.value : null);
        setError('');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [reloadKey, user?.role]);

  if (loading) {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
        <SkeletonCard lines={3} />
        <SkeletonCard lines={5} />
      </div>
    );
  }

  if (error) {
    return (
      <ErrorState
        title="Unable to load Government Operations Dashboard"
        description={error}
        onRetry={() => {
          setLoading(true);
          setError('');
          setReloadKey((k) => k + 1);
        }}
      />
    );
  }

  const projects = projectsRes?.items || [];
  const totalProjects = projectsRes?.total ?? projects.length;
  const inProgressCount = projects.filter(
    (p) => (p.project_status || '').toLowerCase() === 'in progress'
  ).length;
  const completedCount = projects.filter(
    (p) => (p.project_status || '').toLowerCase() === 'completed'
  ).length;
  const delayedTotal =
    (pulseSummary?.delayed_count || 0) +
    (pulseSummary?.overdue_count || 0) +
    (pulseSummary?.stalled_count || 0);
  const elevatedRiskCount =
    (riskSummary?.high_risk_count || 0) + (riskSummary?.critical_risk_count || 0);
  const assessedCount = riskSummary?.assessed_projects ?? riskPortfolio?.total ?? 0;

  // Build priority attention items strictly from real backend outputs
  const attentionItems = [];
  (pulseSummary?.items || []).forEach((item) => {
    if (['DELAYED', 'SEVERELY_DELAYED', 'OVERDUE', 'STALLED'].includes(item.timeline_condition)) {
      attentionItems.push({
        key: `pulse-${item.project_id}`,
        projectId: item.project_id,
        code: item.project_code,
        name: item.project_name,
        category: 'Schedule / Progress',
        signal: item.timeline_condition,
        summary: item.explanation,
        target: `/gov/projectpulse?projectId=${item.project_id}`,
      });
    }
  });
  (costSummary?.items || []).forEach((item) => {
    if (['ELEVATED_RISK', 'HIGH_COST_ANOMALY'].includes(item.risk_classification)) {
      attentionItems.push({
        key: `cost-${item.project_id}`,
        projectId: item.project_id,
        code: item.project_code,
        name: item.project_name,
        category: 'Budget Variance',
        signal: item.risk_classification,
        summary: item.explanation,
        target: `/gov/faircost?projectId=${item.project_id}`,
      });
    }
  });
  (riskPortfolio?.items || []).forEach((item) => {
    if (['HIGH', 'CRITICAL'].includes(item.risk_classification)) {
      attentionItems.push({
        key: `rf-${item.project_id}`,
        projectId: item.project_id,
        code: item.project_code,
        name: item.project_name,
        category: 'Fused Risk (rf-v1.0)',
        signal: item.risk_classification,
        summary: `Score ${item.overall_risk_score ?? 'N/A'}/100 · Coverage ${item.data_coverage_pct}%`,
        target: `/gov/audit/${item.project_id}`,
      });
    }
  });

  const jurisdictionDisplay =
    [user?.jurisdiction_district, user?.jurisdiction_state].filter(Boolean).join(', ') ||
    (user?.role === 'admin' ? 'All Jurisdictions (Administrator Access)' : 'Authorized Scope');

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
      <GovPageHeader
        eyebrow="Government Operations Workspace"
        title={`Welcome, ${user?.full_name || 'Government Official'}`}
        subtitle={`${
          officerApp?.designation ? `${officerApp.designation} · ${officerApp.department} · ` : ''
        }Jurisdiction: ${jurisdictionDisplay} · ${todayLabel}`}
        actions={
          <>
            <StatusIndicator
              label={
                user?.role === 'admin'
                  ? 'Administrator Verified'
                  : formatEnumLabel(user?.officer_status || 'APPROVED')
              }
              tone={getStatusTone(user?.officer_status || 'APPROVED')}
            />
            <Button
              variant="primary"
              size="sm"
              leftIcon={<Briefcase size={14} />}
              onClick={() => navigate('/gov/projects')}
            >
              Browse Portfolio
            </Button>
          </>
        }
      />

      <GovDisclaimerBanner text="All portfolio metrics, delay indicators, cost ratios, and Risk Fusion scores are retrieved directly from PostgreSQL and backend analytical engines. Signals support human audit prioritization and do not represent confirmed proof of wrongdoing." />

      {/* 8.2 Portfolio Overview KPIs */}
      <div className="us-stat-grid">
        <Card>
          <CardBody style={{ padding: '18px' }}>
            <div className="us-metric-label">Authorized Projects</div>
            <div style={{ fontSize: '1.7rem', fontWeight: 800, marginTop: '4px' }}>
              {totalProjects}
            </div>
            <div style={{ fontSize: '0.78rem', color: 'var(--us-text-secondary)' }}>
              {inProgressCount} in progress · {completedCount} completed
            </div>
          </CardBody>
        </Card>

        <Card>
          <CardBody style={{ padding: '18px' }}>
            <div className="us-metric-label">Delayed / Overdue / Stalled</div>
            <div style={{ fontSize: '1.7rem', fontWeight: 800, marginTop: '4px' }}>
              {pulseSummary ? delayedTotal : '—'}
            </div>
            <div style={{ fontSize: '0.78rem', color: 'var(--us-text-secondary)' }}>
              {pulseSummary
                ? `${pulseSummary.on_track_count} on track · ${pulseSummary.insufficient_data_count} incomplete dates`
                : 'ProjectPulse summary unavailable'}
            </div>
          </CardBody>
        </Card>

        <Card>
          <CardBody style={{ padding: '18px' }}>
            <div className="us-metric-label">Portfolio Expenditure</div>
            <div style={{ fontSize: '1.5rem', fontWeight: 800, marginTop: '4px' }}>
              {costSummary ? formatLakhs(costSummary.total_expenditure_amount) : '—'}
            </div>
            <div style={{ fontSize: '0.78rem', color: 'var(--us-text-secondary)' }}>
              {costSummary
                ? `of ${formatLakhs(costSummary.total_sanctioned_amount)} sanctioned (${
                    costSummary.portfolio_utilization_pct ?? 0
                  }%)`
                : 'FairCost summary unavailable'}
            </div>
          </CardBody>
        </Card>

        <Card>
          <CardBody style={{ padding: '18px' }}>
            <div className="us-metric-label">Active Risk Assessments</div>
            <div style={{ fontSize: '1.7rem', fontWeight: 800, marginTop: '4px' }}>
              {riskSummary ? assessedCount : '—'}
            </div>
            <div style={{ fontSize: '0.78rem', color: 'var(--us-text-secondary)' }}>
              {riskSummary
                ? `${elevatedRiskCount} high/critical · ${
                    costSummary?.elevated_or_high_risk_count ?? 0
                  } cost flags`
                : 'Risk Fusion summary unavailable'}
            </div>
          </CardBody>
        </Card>
      </div>

      {/* 8.6 Quick Actions */}
      <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap' }}>
        <Button
          variant="secondary"
          size="sm"
          leftIcon={<Briefcase size={14} />}
          onClick={() => navigate('/gov/projects')}
        >
          Project Portfolio
        </Button>
        <Button
          variant="secondary"
          size="sm"
          leftIcon={<MapPin size={14} />}
          onClick={() => navigate('/gov/map')}
        >
          Infrastructure Map
        </Button>
        <Button
          variant="secondary"
          size="sm"
          leftIcon={<Camera size={14} />}
          onClick={() => navigate('/gov/evidence')}
        >
          Review Evidence
        </Button>
        <Button
          variant="secondary"
          size="sm"
          leftIcon={<ShieldAlert size={14} />}
          onClick={() => navigate('/gov/risk')}
        >
          Risk Fusion (rf-v1.0)
        </Button>
        <Button
          variant="secondary"
          size="sm"
          leftIcon={<FileSearch size={14} />}
          onClick={() => navigate('/gov/audit')}
        >
          ExplainAudit Dossiers
        </Button>
      </div>

      {/* 8.3 Portfolio Health Breakdown (Backend-derived definitions) */}
      <Card>
        <CardHeader>
          <CardTitle>Portfolio Intelligence Summary (Backend-Derived Definitions)</CardTitle>
        </CardHeader>
        <CardBody>
          <div className="us-grid-3">
            <div
              style={{
                padding: '14px',
                borderRadius: '10px',
                border: '1px solid var(--us-border)',
                background: 'var(--us-color-bg)',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px', fontWeight: 700 }}>
                <Activity size={16} style={{ color: 'var(--us-color-civic-teal)' }} />
                <span>ProjectPulse Schedule Health</span>
              </div>
              <p style={{ fontSize: '0.78rem', color: 'var(--us-text-secondary)', marginTop: '6px' }}>
                Compares reported progress against elapsed timeline dates.
              </p>
              <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap', marginTop: '10px' }}>
                <Badge variant="success">On Track: {pulseSummary?.on_track_count ?? 0}</Badge>
                <Badge variant="warning">Delayed: {pulseSummary?.delayed_count ?? 0}</Badge>
                <Badge variant="danger">Overdue: {pulseSummary?.overdue_count ?? 0}</Badge>
                <Badge variant="neutral">Stalled: {pulseSummary?.stalled_count ?? 0}</Badge>
              </div>
            </div>

            <div
              style={{
                padding: '14px',
                borderRadius: '10px',
                border: '1px solid var(--us-border)',
                background: 'var(--us-color-bg)',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px', fontWeight: 700 }}>
                <DollarSign size={16} style={{ color: 'var(--us-color-civic-teal)' }} />
                <span>FairCost Financial Signals</span>
              </div>
              <p style={{ fontSize: '0.78rem', color: 'var(--us-text-secondary)', marginTop: '6px' }}>
                Measures expenditure utilization, overruns, and category peer deviation.
              </p>
              <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap', marginTop: '10px' }}>
                <Badge variant="danger">Overruns: {costSummary?.overrun_project_count ?? 0}</Badge>
                <Badge variant="warning">
                  Elevated/High: {costSummary?.elevated_or_high_risk_count ?? 0}
                </Badge>
                <Badge variant="neutral">
                  Incomplete: {costSummary?.insufficient_data_count ?? 0}
                </Badge>
              </div>
            </div>

            <div
              style={{
                padding: '14px',
                borderRadius: '10px',
                border: '1px solid var(--us-border)',
                background: 'var(--us-color-bg)',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px', fontWeight: 700 }}>
                <ShieldCheck size={16} style={{ color: 'var(--us-color-civic-teal)' }} />
                <span>TerraVerify & Geo Coverage</span>
              </div>
              <p style={{ fontSize: '0.78rem', color: 'var(--us-text-secondary)', marginTop: '6px' }}>
                Checks WGS84 coordinates, PostGIS proximity, and geographic anomalies.
              </p>
              <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap', marginTop: '10px' }}>
                <Badge variant="teal">
                  Geocoded: {terraSummary?.geocoded_projects ?? 0}
                </Badge>
                <Badge variant="warning">
                  Findings: {terraSummary?.findings_count ?? 0}
                </Badge>
                <Badge variant="neutral">
                  Missing Coords: {terraSummary?.missing_coordinates_count ?? 0}
                </Badge>
              </div>
            </div>
          </div>
        </CardBody>
      </Card>

      {/* 8.4 Priority Attention & 8.5 Recent Activity */}
      <div className="us-grid-2">
        <Card>
          <CardHeader>
            <div
              style={{
                width: '100%',
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
                gap: '12px',
              }}
            >
              <CardTitle>Priority Attention Signals</CardTitle>
              <Link
                to="/gov/risk"
                style={{ fontSize: '0.82rem', fontWeight: 600, color: 'var(--us-color-deep-teal)' }}
              >
                Open Risk Fusion →
              </Link>
            </div>
          </CardHeader>
          <CardBody>
            {attentionItems.length === 0 ? (
              <EmptyState
                icon={<ShieldCheck size={18} />}
                title="No elevated attention signals in your authorized scope"
                description={
                  totalProjects === 0
                    ? 'No infrastructure projects are currently registered in your assigned jurisdiction.'
                    : 'All authorized projects currently fall within normal schedule, expenditure, and risk thresholds.'
                }
              />
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                {attentionItems.slice(0, 8).map((item) => (
                  <Link
                    key={item.key}
                    to={item.target}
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
                      <div style={{ fontWeight: 700, fontSize: '0.88rem' }}>
                        <span style={{ fontFamily: 'var(--us-font-mono)', marginRight: '6px' }}>
                          {item.code}
                        </span>
                        {item.name}
                      </div>
                      <div style={{ fontSize: '0.76rem', color: 'var(--us-text-secondary)', marginTop: '3px' }}>
                        {item.category} · {item.summary}
                      </div>
                    </div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexShrink: 0 }}>
                      <GovRiskBadge value={item.signal} />
                      <ArrowRight size={14} />
                    </div>
                  </Link>
                ))}
              </div>
            )}
          </CardBody>
        </Card>

        <Card>
          <CardHeader>
            <div
              style={{
                width: '100%',
                display: 'flex',
                justifyContent: 'space-between',
                alignItems: 'center',
                gap: '12px',
              }}
            >
              <CardTitle>Recent Authorized Projects & Assessments</CardTitle>
              <Link
                to="/gov/projects"
                style={{ fontSize: '0.82rem', fontWeight: 600, color: 'var(--us-color-deep-teal)' }}
              >
                Full portfolio →
              </Link>
            </div>
          </CardHeader>
          <CardBody>
            {projects.length === 0 ? (
              <EmptyState
                icon={<Briefcase size={18} />}
                title="No authorized projects found"
                description="Projects registered within your jurisdiction will appear here for ongoing monitoring and verification."
              />
            ) : (
              <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                {projects.slice(0, 6).map((proj) => (
                  <Link
                    key={proj.id}
                    to={`/gov/projects/${proj.id}`}
                    style={{
                      padding: '12px 14px',
                      borderRadius: '10px',
                      border: '1px solid var(--us-border)',
                      background: '#ffffff',
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'center',
                      gap: '12px',
                    }}
                  >
                    <div style={{ minWidth: 0 }}>
                      <div style={{ fontWeight: 700, fontSize: '0.88rem' }}>
                        {proj.project_name}
                      </div>
                      <div style={{ fontSize: '0.76rem', color: 'var(--us-text-secondary)', marginTop: '2px' }}>
                        <span style={{ fontFamily: 'var(--us-font-mono)' }}>{proj.project_code}</span>{' '}
                        · {proj.district}, {proj.state} · Updated{' '}
                        {formatDateTimeReadable(proj.updated_at)}
                      </div>
                    </div>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexShrink: 0 }}>
                      <Badge variant="teal">{Math.round(Number(proj.reported_progress || 0))}%</Badge>
                      <GovRiskBadge value={proj.project_status} />
                    </div>
                  </Link>
                ))}
              </div>
            )}
            {riskPortfolio?.items?.length > 0 && (
              <div
                style={{
                  marginTop: '14px',
                  paddingTop: '12px',
                  borderTop: '1px solid var(--us-border)',
                  fontSize: '0.78rem',
                  color: 'var(--us-text-secondary)',
                }}
              >
                Latest Risk Fusion snapshot:{' '}
                <strong>{riskPortfolio.items[0].project_code}</strong> (
                {formatDateReadable(riskPortfolio.items[0].assessed_at)})
              </div>
            )}
          </CardBody>
        </Card>
      </div>
    </div>
  );
}
