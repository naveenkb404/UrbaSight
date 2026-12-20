import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  Activity,
  ArrowLeft,
  ArrowRight,
  Camera,
  DollarSign,
  FileSearch,
  Globe,
  Layers,
  MapPin,
  Network,
  RefreshCw,
  ShieldAlert,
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
} from '../../components/ui';
import {
  GovDisclaimerBanner,
  GovEngineErrorBoundary,
  GovPageHeader,
  GovRiskBadge,
} from '../../components/government/GovernmentPrimitives';
import {
  ConfidenceIndicator,
  FindingSourceBadge,
  HumanReviewStatus,
} from '../../components/intelligence/IntelligenceProvenance';
import {
  FinancialComparisonBar,
  ProgressVarianceBar,
} from '../../components/intelligence/DataVisualizations';
import { isAbortError } from '../../api/httpClient';
import { fetchAuthorizedProjectById } from '../../api/projectsClient';
import {
  fetchFairCostById,
  fetchProjectGeoTemporal,
  fetchProjectNetworkGuard,
  fetchProjectPulseById,
  fetchProjectTerraVerify,
} from '../../api/analyticsClient';
import { fetchProjectVisionSummary } from '../../api/evidenceClient';
import {
  fetchExplainAuditDossier,
  refreshProjectRiskFusion,
} from '../../api/riskFusionClient';
import {
  formatDateReadable,
  formatDateTimeReadable,
  formatEnumLabel,
  formatLakhs,
} from '../../utils/formatters';

function EnginePanelCard({
  icon: Icon,
  title,
  subtitle,
  loading,
  error,
  badge,
  summary,
  metrics = [],
  evaluatedAt = null,
  originKind = 'AUTOMATED_SIGNAL',
  linkTo,
  linkLabel,
}) {
  return (
    <GovEngineErrorBoundary title={title}>
      <Card style={{ height: '100%' }}>
        <CardBody style={{ padding: '18px', display: 'flex', flexDirection: 'column', gap: '12px', height: '100%' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '10px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px', minWidth: 0 }}>
              <span className="us-feature-icon" style={{ marginBottom: 0, width: '34px', height: '34px' }}>
                <Icon size={16} />
              </span>
              <div style={{ minWidth: 0 }}>
                <div style={{ fontWeight: 700, fontSize: '0.94rem' }}>{title}</div>
                <div style={{ fontSize: '0.74rem', color: 'var(--us-text-secondary)' }}>{subtitle}</div>
              </div>
            </div>
            {!loading && !error && badge}
          </div>

          {!loading && !error && (
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '6px', flexWrap: 'wrap' }}>
              <FindingSourceBadge kind={originKind} />
              <span style={{ fontSize: '0.7rem', color: 'var(--us-text-muted)' }}>
                {evaluatedAt ? `Evaluated ${formatDateTimeReadable(evaluatedAt)}` : 'Not Yet Assessed'}
              </span>
            </div>
          )}

          {loading ? (
            <div style={{ fontSize: '0.8rem', color: 'var(--us-text-secondary)' }}>
              Loading backend assessment…
            </div>
          ) : error ? (
            <div
              style={{
                padding: '10px 12px',
                borderRadius: '8px',
                background: 'var(--us-status-warning-bg)',
                color: 'var(--us-status-warning-text)',
                fontSize: '0.78rem',
              }}
            >
              {error}
            </div>
          ) : (
            <>
              {metrics.length > 0 && (
                <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
                  {metrics.map((m) => (
                    <span
                      key={m.label}
                      style={{
                        padding: '4px 8px',
                        borderRadius: '6px',
                        background: 'var(--us-color-bg)',
                        border: '1px solid var(--us-border)',
                        fontSize: '0.74rem',
                      }}
                    >
                      <span style={{ color: 'var(--us-text-secondary)' }}>{m.label}: </span>
                      <strong>{m.value}</strong>
                    </span>
                  ))}
                </div>
              )}
              {summary && (
                <p style={{ fontSize: '0.8rem', color: 'var(--us-text-secondary)', margin: 0, lineHeight: 1.45 }}>
                  {summary}
                </p>
              )}
            </>
          )}

          <div style={{ marginTop: 'auto', paddingTop: '6px' }}>
            <Link to={linkTo}>
              <Button variant="secondary" size="sm" rightIcon={<ArrowRight size={13} />}>
                {linkLabel}
              </Button>
            </Link>
          </div>
        </CardBody>
      </Card>
    </GovEngineErrorBoundary>
  );
}

export function GovProjectDetailPage() {
  const { projectId } = useParams();
  const navigate = useNavigate();

  const [project, setProject] = useState(null);
  const [projLoading, setProjLoading] = useState(true);
  const [projError, setProjError] = useState('');
  const [projErrorStatus, setProjErrorStatus] = useState(null);

  const [engines, setEngines] = useState({
    pulse: { loading: true, data: null, error: '' },
    cost: { loading: true, data: null, error: '' },
    geo: { loading: true, data: null, error: '' },
    vision: { loading: true, data: null, error: '' },
    network: { loading: true, data: null, error: '' },
    terra: { loading: true, data: null, error: '' },
    risk: { loading: true, data: null, error: '' },
    audit: { loading: true, data: null, error: '' },
  });
  const [refreshingRisk, setRefreshingRisk] = useState(false);

  useEffect(() => {
    const controller = new AbortController();

    fetchAuthorizedProjectById(projectId, null, { signal: controller.signal })
      .then((res) => {
        if (controller.signal.aborted) return;
        setProject(res);
        setProjError('');
        setProjErrorStatus(null);
        setProjLoading(false);

        const loadEngine = (key, promise) => {
          promise
            .then((val) => {
              if (!controller.signal.aborted) {
                setEngines((prev) => ({ ...prev, [key]: { loading: false, data: val, error: '' } }));
              }
            })
            .catch((err) => {
              if (!controller.signal.aborted && !isAbortError(err)) {
                setEngines((prev) => ({
                  ...prev,
                  [key]: { loading: false, data: null, error: err.message || 'Engine unavailable.' },
                }));
              }
            });
        };

        loadEngine('pulse', fetchProjectPulseById(null, res.id));
        loadEngine('cost', fetchFairCostById(null, res.id));
        loadEngine('geo', fetchProjectGeoTemporal(null, res.id));
        loadEngine('vision', fetchProjectVisionSummary(null, res.id));
        loadEngine('network', fetchProjectNetworkGuard(null, res.id));
        loadEngine('terra', fetchProjectTerraVerify(null, res.id));

        // Reuse dossier.assessment to eliminate duplicate Risk Fusion API call on project load
        fetchExplainAuditDossier(null, res.id)
          .then((dossier) => {
            if (controller.signal.aborted) return;
            setEngines((prev) => ({
              ...prev,
              risk: { loading: false, data: dossier.assessment || null, error: '' },
              audit: { loading: false, data: dossier, error: '' },
            }));
          })
          .catch((err) => {
            if (controller.signal.aborted || isAbortError(err)) return;
            const msg = err.message || 'Risk Fusion / ExplainAudit unavailable.';
            setEngines((prev) => ({
              ...prev,
              risk: { loading: false, data: null, error: msg },
              audit: { loading: false, data: null, error: msg },
            }));
          });
      })
      .catch((err) => {
        if (controller.signal.aborted || isAbortError(err)) return;
        setProjError(err.message || 'Unable to access this project.');
        setProjErrorStatus(err.status || null);
        setProjLoading(false);
      });

    return () => {
      controller.abort();
    };
  }, [projectId]);

  const handleRefreshRisk = async () => {
    if (!project) return;
    setRefreshingRisk(true);
    try {
      const updated = await refreshProjectRiskFusion(null, project.id);
      setEngines((prev) => ({
        ...prev,
        risk: { loading: false, data: updated, error: '' },
      }));
      const dossier = await fetchExplainAuditDossier(null, project.id);
      setEngines((prev) => ({
        ...prev,
        audit: { loading: false, data: dossier, error: '' },
      }));
    } catch (err) {
      setEngines((prev) => ({
        ...prev,
        risk: { ...prev.risk, error: err.message || 'Unable to refresh risk assessment.' },
      }));
    } finally {
      setRefreshingRisk(false);
    }
  };

  if (projLoading) {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
        <SkeletonCard lines={4} />
        <SkeletonCard lines={6} />
      </div>
    );
  }

  if (projError || !project) {
    return (
      <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
        <Button
          variant="ghost"
          size="sm"
          leftIcon={<ArrowLeft size={14} />}
          onClick={() => navigate('/gov/projects')}
          style={{ alignSelf: 'flex-start' }}
        >
          Back to Project Portfolio
        </Button>
        <ErrorState
          title={
            projErrorStatus === 403
              ? 'Access Denied — Out of Authorized Jurisdiction'
              : 'Project Not Accessible'
          }
          description={
            projError ||
            'This project either does not exist or falls outside your authorized government jurisdiction.'
          }
        />
      </div>
    );
  }

  const sanctioned = Number(project.sanctioned_amount || 0);
  const expenditure = Number(project.expenditure_amount || 0);
  const utilPct = sanctioned > 0 ? ((expenditure / sanctioned) * 100).toFixed(1) : null;
  const timelineEvents = engines.audit.data?.timeline?.events || [];

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
      <Button
        variant="ghost"
        size="sm"
        leftIcon={<ArrowLeft size={14} />}
        onClick={() => navigate('/gov/projects')}
        style={{ alignSelf: 'flex-start' }}
      >
        Back to Portfolio
      </Button>

      {/* 10.1 Project Header */}
      <GovPageHeader
        eyebrow={`Project Investigation Workspace · ${project.project_code}`}
        title={project.project_name}
        subtitle={`${project.project_location}, ${project.district}, ${project.state} · Category: ${project.project_category}`}
        actions={
          <>
            <GovRiskBadge value={project.project_status} />
            <Button
              variant="secondary"
              size="sm"
              leftIcon={<RefreshCw size={14} />}
              disabled={refreshingRisk}
              onClick={handleRefreshRisk}
            >
              {refreshingRisk ? 'Re-evaluating…' : 'Refresh Risk Fusion'}
            </Button>
            <Link to={`/gov/audit/${project.id}`}>
              <Button variant="primary" size="sm" leftIcon={<FileSearch size={14} />}>
                Open Audit Review
              </Button>
            </Link>
          </>
        }
      />

      {/* 10.2 Project Financial, Progress & Metadata Summary */}
      <div className="us-stat-grid">
        <Card>
          <CardBody style={{ padding: '16px' }}>
            <div className="us-metric-label">Sanctioned Budget</div>
            <div style={{ fontSize: '1.45rem', fontWeight: 800, marginTop: '4px' }}>
              {formatLakhs(project.sanctioned_amount)}
            </div>
            <div style={{ fontSize: '0.76rem', color: 'var(--us-text-secondary)' }}>
              Expenditure: {formatLakhs(project.expenditure_amount)}
              {utilPct !== null ? ` (${utilPct}%)` : ''}
            </div>
          </CardBody>
        </Card>

        <Card>
          <CardBody style={{ padding: '16px' }}>
            <div className="us-metric-label">Reported Physical Progress</div>
            <div style={{ fontSize: '1.45rem', fontWeight: 800, marginTop: '4px' }}>
              {Math.round(Number(project.reported_progress || 0))}%
            </div>
            <div style={{ fontSize: '0.76rem', color: 'var(--us-text-secondary)' }}>
              Start: {project.start_date ? formatDateReadable(project.start_date) : 'Not set'} ·
              Due:{' '}
              {project.expected_completion_date
                ? formatDateReadable(project.expected_completion_date)
                : 'Not set'}
            </div>
          </CardBody>
        </Card>

        <Card>
          <CardBody style={{ padding: '16px' }}>
            <div className="us-metric-label">Implementing Authority & Contractor</div>
            <div style={{ fontSize: '0.9rem', fontWeight: 700, marginTop: '6px' }}>
              {project.implementing_authority || 'Not recorded'}
            </div>
            <div style={{ fontSize: '0.76rem', color: 'var(--us-text-secondary)', marginTop: '2px' }}>
              Contractor: {project.contractor_name || 'Not recorded'}
            </div>
          </CardBody>
        </Card>

        <Card>
          <CardBody style={{ padding: '16px' }}>
            <div className="us-metric-label">Coordinates & Record Updated</div>
            <div style={{ fontFamily: 'var(--us-font-mono)', fontSize: '0.82rem', fontWeight: 700, marginTop: '6px' }}>
              {project.latitude !== null && project.longitude !== null
                ? `${Number(project.latitude).toFixed(5)}, ${Number(project.longitude).toFixed(5)}`
                : 'Coordinates missing'}
            </div>
            <div style={{ fontSize: '0.76rem', color: 'var(--us-text-secondary)', marginTop: '4px' }}>
              Updated: {formatDateTimeReadable(project.updated_at)}
            </div>
          </CardBody>
        </Card>
      </div>

      <GovDisclaimerBanner text="Each intelligence module below loads independently from its authoritative backend service. An anomaly or elevated score is an investigative signal requiring human verification, never proof of wrongdoing." />

      {/* Visual Financial, Progress & Risk Confidence Summary */}
      <div className="us-grid-2">
        <FinancialComparisonBar
          sanctionedAmount={project.sanctioned_amount}
          expenditureAmount={project.expenditure_amount}
          remainingBudget={
            engines.cost.data?.remaining_budget ??
            Number(project.sanctioned_amount || 0) - Number(project.expenditure_amount || 0)
          }
          utilizationPct={engines.cost.data?.expenditure_utilization_pct ?? utilPct}
          peerMedianSanctioned={
            engines.cost.data?.category_benchmark?.peer_comparison_status === 'AVAILABLE'
              ? engines.cost.data.category_benchmark.category_median_sanctioned
              : null
          }
        />
        <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
          <ProgressVarianceBar
            reportedProgress={project.reported_progress}
            expectedProgress={engines.pulse.data?.expected_progress ?? null}
            progressGap={engines.pulse.data?.progress_gap ?? null}
          />
          {engines.risk.data && (
            <Card>
              <CardBody style={{ padding: '14px', display: 'flex', flexDirection: 'column', gap: '10px' }}>
                <ConfidenceIndicator
                  label={`Risk Fusion (${engines.risk.data.scoring_config_version}) Confidence`}
                  score={engines.risk.data.confidence_score}
                  level={engines.risk.data.confidence_level}
                  coveragePct={engines.risk.data.data_coverage_pct}
                />
                <HumanReviewStatus
                  status={engines.audit.data?.latest_review?.review_status || null}
                  reviewerName={engines.audit.data?.latest_review?.reviewer_name || null}
                  reviewedAt={engines.audit.data?.latest_review?.created_at || null}
                />
              </CardBody>
            </Card>
          )}
        </div>
      </div>

      {/* 10.3 Eight Intelligence Engines Overview */}
      <div>
        <h2 style={{ fontSize: '1.1rem', fontWeight: 700, marginBottom: '12px' }}>
          Multi-Engine Intelligence Synthesis (8 Engines)
        </h2>
        <div className="us-grid-2">
          <EnginePanelCard
            icon={Activity}
            title="1. ProjectPulse AI"
            subtitle="Schedule & physical progress monitoring"
            loading={engines.pulse.loading}
            error={engines.pulse.error}
            evaluatedAt={engines.pulse.data?.evaluated_at}
            originKind="AUTOMATED_SIGNAL"
            badge={
              engines.pulse.data && (
                <GovRiskBadge value={engines.pulse.data.timeline_condition} />
              )
            }
            metrics={
              engines.pulse.data
                ? [
                    { label: 'Reported', value: `${engines.pulse.data.reported_progress}%` },
                    {
                      label: 'Expected',
                      value:
                        engines.pulse.data.expected_progress !== null
                          ? `${engines.pulse.data.expected_progress}%`
                          : 'N/A',
                    },
                    { label: 'Indicators', value: engines.pulse.data.risk_indicators?.length ?? 0 },
                  ]
                : []
            }
            summary={engines.pulse.data?.explanation}
            linkTo={`/gov/projectpulse?projectId=${project.id}`}
            linkLabel="Inspect ProjectPulse"
          />

          <EnginePanelCard
            icon={DollarSign}
            title="2. FairCost AI"
            subtitle="Budget utilization & peer benchmarking"
            loading={engines.cost.loading}
            error={engines.cost.error}
            evaluatedAt={engines.cost.data?.evaluated_at}
            originKind="AUTOMATED_SIGNAL"
            badge={
              engines.cost.data && (
                <GovRiskBadge value={engines.cost.data.risk_classification} />
              )
            }
            metrics={
              engines.cost.data
                ? [
                    {
                      label: 'Utilization',
                      value:
                        engines.cost.data.expenditure_utilization_pct !== null
                          ? `${engines.cost.data.expenditure_utilization_pct}%`
                          : 'N/A',
                    },
                    {
                      label: 'Remaining',
                      value: formatLakhs(engines.cost.data.remaining_budget),
                    },
                    {
                      label: 'Peers',
                      value: engines.cost.data.category_benchmark?.peer_count ?? 0,
                    },
                  ]
                : []
            }
            summary={engines.cost.data?.explanation}
            linkTo={`/gov/faircost?projectId=${project.id}`}
            linkLabel="Inspect FairCost"
          />

          <EnginePanelCard
            icon={Globe}
            title="3. GeoTemporal AI"
            subtitle="PostGIS proximity & regional patterns"
            loading={engines.geo.loading}
            error={engines.geo.error}
            evaluatedAt={engines.geo.data?.evaluated_at}
            originKind="AUTOMATED_SIGNAL"
            badge={
              engines.geo.data && (
                <Badge variant={engines.geo.data.has_coordinates ? 'teal' : 'neutral'}>
                  {engines.geo.data.has_coordinates
                    ? `${engines.geo.data.nearby_project_count} Nearby`
                    : 'No Coords'}
                </Badge>
              )
            }
            metrics={
              engines.geo.data
                ? [
                    { label: 'Radius', value: `${engines.geo.data.search_radius_meters}m` },
                    {
                      label: 'Same Category',
                      value: engines.geo.data.same_category_nearby_count,
                    },
                    { label: 'Findings', value: engines.geo.data.findings?.length ?? 0 },
                  ]
                : []
            }
            summary={engines.geo.data?.explanation}
            linkTo={`/gov/geotemporal?projectId=${project.id}`}
            linkLabel="Inspect GeoTemporal"
          />

          <EnginePanelCard
            icon={Camera}
            title="4. VisionVerify AI"
            subtitle="Evidence uploads & human verification"
            loading={engines.vision.loading}
            error={engines.vision.error}
            evaluatedAt={engines.vision.data?.evaluated_at}
            originKind={engines.vision.data?.verified_count > 0 ? 'HUMAN_REVIEWED' : 'RECORDED_FACT'}
            badge={
              engines.vision.data && (
                <Badge variant={engines.vision.data.verified_count > 0 ? 'success' : 'neutral'}>
                  {engines.vision.data.total_evidence} Item(s)
                </Badge>
              )
            }
            metrics={
              engines.vision.data
                ? [
                    { label: 'Verified', value: engines.vision.data.verified_count },
                    { label: 'Pending Review', value: engines.vision.data.pending_review_count },
                    {
                      label: 'Follow-Up / Rejected',
                      value:
                        (engines.vision.data.needs_follow_up_count || 0) +
                        (engines.vision.data.rejected_count || 0),
                    },
                  ]
                : []
            }
            summary={
              engines.vision.data
                ? engines.vision.data.total_evidence === 0
                  ? 'No field evidence uploaded for this project yet. Upload site photographs to run VisionVerify analysis and human review.'
                  : `${engines.vision.data.verified_count} verified and ${engines.vision.data.pending_review_count} awaiting human review.`
                : ''
            }
            linkTo={`/gov/evidence?projectId=${project.id}`}
            linkLabel="Open Evidence Workflow"
          />

          <EnginePanelCard
            icon={Network}
            title="5. NetworkGuard AI"
            subtitle="Contractor & authority relationship graph"
            loading={engines.network.loading}
            error={engines.network.error}
            evaluatedAt={engines.network.data?.evaluated_at}
            originKind="AUTOMATED_SIGNAL"
            badge={
              engines.network.data && (
                <GovRiskBadge value={engines.network.data.analysis_status} />
              )
            }
            metrics={
              engines.network.data
                ? [
                    { label: 'Relationships', value: engines.network.data.relationships?.length ?? 0 },
                    {
                      label: 'Shared Contractor',
                      value: engines.network.data.shared_contractor_projects?.length ?? 0,
                    },
                    { label: 'Findings', value: engines.network.data.findings?.length ?? 0 },
                  ]
                : []
            }
            summary={
              engines.network.data
                ? `${engines.network.data.findings?.length || 0} relationship pattern finding(s) detected in authorized portfolio scope.`
                : ''
            }
            linkTo={`/gov/networkguard?projectId=${project.id}`}
            linkLabel="Inspect NetworkGuard"
          />

          <EnginePanelCard
            icon={Layers}
            title="6. TerraVerify AI"
            subtitle="Geographic consistency & terrain provenance"
            loading={engines.terra.loading}
            error={engines.terra.error}
            evaluatedAt={engines.terra.data?.evaluated_at}
            originKind="AUTOMATED_SIGNAL"
            badge={
              engines.terra.data && (
                <GovRiskBadge
                  value={
                    engines.terra.data.location_consistency?.consistency_status ||
                    'INSUFFICIENT_GEOGRAPHICAL_DATA'
                  }
                />
              )
            }
            metrics={
              engines.terra.data
                ? [
                    {
                      label: 'Terrain',
                      value: formatEnumLabel(
                        engines.terra.data.terrain_analysis?.suitability_status ||
                          'INSUFFICIENT_TERRAIN_DATA'
                      ),
                    },
                    { label: 'Findings', value: engines.terra.data.findings?.length ?? 0 },
                  ]
                : []
            }
            summary={
              engines.terra.data?.location_consistency?.notes?.[0] ||
              engines.terra.data?.terrain_analysis?.suitability_explanation
            }
            linkTo={`/gov/terraverify?projectId=${project.id}`}
            linkLabel="Inspect TerraVerify"
          />

          <EnginePanelCard
            icon={ShieldAlert}
            title="7. Risk Fusion (rf-v1.0)"
            subtitle="Unified 6-dimension weighted risk snapshot"
            loading={engines.risk.loading}
            error={engines.risk.error}
            evaluatedAt={engines.risk.data?.assessed_at}
            originKind="AUTOMATED_SIGNAL"
            badge={
              engines.risk.data && (
                <GovRiskBadge value={engines.risk.data.risk_classification} />
              )
            }
            metrics={
              engines.risk.data
                ? [
                    {
                      label: 'Score',
                      value:
                        engines.risk.data.overall_risk_score !== null
                          ? `${engines.risk.data.overall_risk_score}/100`
                          : 'Insufficient Data',
                    },
                    { label: 'Coverage', value: `${engines.risk.data.data_coverage_pct}%` },
                    { label: 'Version', value: `v${engines.risk.data.version_number}` },
                  ]
                : []
            }
            summary={
              engines.risk.data
                ? `Confidence: ${engines.risk.data.confidence_level} (${engines.risk.data.confidence_score}%). ${engines.risk.data.correlated_groups?.length || 0} cross-engine correlation group(s).`
                : ''
            }
            linkTo={`/gov/risk?projectId=${project.id}`}
            linkLabel="Inspect Risk Fusion"
          />

          <EnginePanelCard
            icon={FileSearch}
            title="8. ExplainAudit AI"
            subtitle="Traceable explanations & human audit reviews"
            loading={engines.audit.loading}
            error={engines.audit.error}
            evaluatedAt={engines.audit.data?.generated_at}
            originKind={engines.audit.data?.latest_review ? 'HUMAN_REVIEWED' : 'AI_EXPLANATION'}
            badge={
              engines.audit.data?.latest_review ? (
                <GovRiskBadge value={engines.audit.data.latest_review.review_status} />
              ) : (
                <Badge variant="neutral">No Human Review Yet</Badge>
              )
            }
            metrics={
              engines.audit.data
                ? [
                    {
                      label: 'Recommendations',
                      value: engines.audit.data.recommendations?.length ?? 0,
                    },
                    { label: 'Human Reviews', value: engines.audit.data.total_reviews ?? 0 },
                  ]
                : []
            }
            summary={engines.audit.data?.explanation?.why_flagged_summary}
            linkTo={`/gov/audit/${project.id}`}
            linkLabel="Open Audit Dossier"
          />
        </div>
      </div>

      {/* 10.4 Chronological Evidence & Activity Timeline */}
      <Card>
        <CardHeader>
          <div
            style={{
              width: '100%',
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              flexWrap: 'wrap',
              gap: '10px',
            }}
          >
            <CardTitle>Project Audit, Evidence & Assessment Timeline</CardTitle>
            <div style={{ display: 'flex', gap: '8px' }}>
              <Link to={`/gov/map?projectId=${project.id}`}>
                <Button variant="ghost" size="sm" leftIcon={<MapPin size={14} />}>
                  Locate on Map
                </Button>
              </Link>
              <Link to={`/gov/audit/${project.id}`}>
                <Button variant="secondary" size="sm">
                  Record Human Review
                </Button>
              </Link>
            </div>
          </div>
        </CardHeader>
        <CardBody>
          {engines.audit.loading ? (
            <SkeletonCard lines={3} />
          ) : timelineEvents.length === 0 ? (
            <EmptyState
              icon={<FileSearch size={18} />}
              title="No timeline events recorded yet"
              description="Risk assessments, uploaded evidence, and human review decisions will appear here in chronological order."
            />
          ) : (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
              {timelineEvents.map((evt) => (
                <div
                  key={evt.event_id}
                  style={{
                    padding: '12px 14px',
                    borderRadius: '10px',
                    border: '1px solid var(--us-border)',
                    background: 'var(--us-color-bg)',
                    display: 'flex',
                    justifyContent: 'space-between',
                    alignItems: 'flex-start',
                    gap: '12px',
                    flexWrap: 'wrap',
                  }}
                >
                  <div style={{ minWidth: 0, flex: '1 1 260px' }}>
                    <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
                      <Badge variant={evt.actor_type === 'HUMAN_REVIEWER' ? 'teal' : 'neutral'}>
                        {evt.actor_type === 'HUMAN_REVIEWER' ? 'Human Review' : 'Automated Analytics'}
                      </Badge>
                      <span style={{ fontWeight: 700, fontSize: '0.88rem' }}>{evt.title}</span>
                    </div>
                    <div style={{ fontSize: '0.8rem', color: 'var(--us-text-secondary)', marginTop: '4px' }}>
                      {evt.summary}
                    </div>
                  </div>
                  <div style={{ fontSize: '0.75rem', color: 'var(--us-text-secondary)', flexShrink: 0 }}>
                    {formatDateTimeReadable(evt.timestamp)}
                  </div>
                </div>
              ))}
            </div>
          )}
        </CardBody>
      </Card>
    </div>
  );
}
