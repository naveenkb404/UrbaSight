import React, { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { ArrowRight, FileSearch, RefreshCw, ShieldAlert } from '../../components/Icons';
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
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableHeaderCell,
  TableRow,
} from '../../components/ui';
import {
  GovDisclaimerBanner,
  GovPageHeader,
  GovProjectSelectorBar,
  GovRiskBadge,
} from '../../components/government/GovernmentPrimitives';
import {
  AssessmentMetadata,
  ConfidenceIndicator,
  DataAvailabilityNotice,
} from '../../components/intelligence/IntelligenceProvenance';
import { RiskDimensionChart } from '../../components/intelligence/DataVisualizations';
import { useAuthorizedProjects } from '../../components/government/govHelpers';
import {
  fetchProjectRiskFusion,
  fetchProjectRiskHistory,
  fetchRiskFusionPortfolio,
  fetchRiskFusionSummary,
  refreshProjectRiskFusion,
} from '../../api/riskFusionClient';
import { formatDateTimeReadable, formatEnumLabel } from '../../utils/formatters';

const ENGINE_TO_ROUTE = {
  PROJECT_PULSE: '/gov/projectpulse',
  FAIR_COST: '/gov/faircost',
  GEO_TEMPORAL: '/gov/geotemporal',
  VISION_VERIFY: '/gov/evidence',
  NETWORK_GUARD: '/gov/networkguard',
  TERRA_VERIFY: '/gov/terraverify',
};

export function GovRiskFusionPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const urlProjectId = searchParams.get('projectId') || '';

  const { projects, selectedId, setSelectedId, loading: projLoading } =
    useAuthorizedProjects(urlProjectId);

  const [summary, setSummary] = useState(null);
  const [portfolio, setPortfolio] = useState([]);
  const [sumLoading, setSumLoading] = useState(true);
  const [sumError, setSumError] = useState('');

  const [assessment, setAssessment] = useState(null);
  const [history, setHistory] = useState([]);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState('');
  const [refreshing, setRefreshing] = useState(false);

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      fetchRiskFusionSummary(),
      fetchRiskFusionPortfolio(null, { page: 1, page_size: 25 }),
    ])
      .then(([sumRes, portRes]) => {
        if (cancelled) return;
        setSummary(sumRes);
        setPortfolio(portRes.items || []);
        setSumError('');
      })
      .catch((err) => {
        if (!cancelled) setSumError(err.message || 'Unable to load Risk Fusion summary.');
      })
      .finally(() => {
        if (!cancelled) setSumLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!selectedId) return;
    let cancelled = false;
    Promise.all([
      fetchProjectRiskFusion(null, selectedId),
      fetchProjectRiskHistory(null, selectedId).catch(() => ({ items: [] })),
    ])
      .then(([assessRes, histRes]) => {
        if (cancelled) return;
        setAssessment(assessRes);
        setHistory(histRes.items || []);
        setDetailError('');
      })
      .catch((err) => {
        if (!cancelled) setDetailError(err.message || 'Unable to load Risk Fusion assessment.');
      })
      .finally(() => {
        if (!cancelled) setDetailLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedId]);

  const handleSelectProject = (nextId) => {
    setDetailLoading(Boolean(nextId));
    setSelectedId(nextId);
    if (nextId) setSearchParams({ projectId: nextId });
  };

  const handleRefreshSnapshot = async () => {
    if (!selectedId) return;
    setRefreshing(true);
    try {
      const updated = await refreshProjectRiskFusion(null, selectedId);
      setAssessment(updated);
      const histRes = await fetchProjectRiskHistory(null, selectedId);
      setHistory(histRes.items || []);
    } catch (err) {
      setDetailError(err.message || 'Failed to refresh Risk Fusion snapshot.');
    } finally {
      setRefreshing(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
      <GovPageHeader
        eyebrow="Intelligence Engine 7 · Unified 6-Dimension Weighted Risk Fusion"
        title="Risk Fusion Engine (rf-v1.0)"
        subtitle="Preserved deterministic rf-v1.0 scoring across Project Execution, Financial, Geographical, Evidence Verification, Network Relationships, and Data Reliability."
        actions={
          selectedId && (
            <Button
              variant="secondary"
              size="sm"
              leftIcon={<RefreshCw size={14} />}
              disabled={refreshing}
              onClick={handleRefreshSnapshot}
            >
              {refreshing ? 'Creating New Snapshot…' : 'Re-Evaluate Snapshot'}
            </Button>
          )
        }
      />

      <GovDisclaimerBanner
        text={
          assessment?.disclaimer ||
          'Risk Fusion scores (rf-v1.0) are deterministic investigative prioritization signals computed strictly by the backend. A risk score is never proof of fraud or misconduct.'
        }
      />

      {sumLoading ? (
        <SkeletonCard lines={2} />
      ) : sumError ? (
        <ErrorState title="Risk Fusion Portfolio Unavailable" description={sumError} />
      ) : (
        <div className="us-stat-grid">
          <Card>
            <CardBody style={{ padding: '16px' }}>
              <div className="us-metric-label">Assessed Projects</div>
              <div style={{ fontSize: '1.5rem', fontWeight: 800 }}>
                {summary?.assessed_projects ?? portfolio.length}
              </div>
              <div style={{ fontSize: '0.74rem', color: 'var(--us-text-secondary)' }}>
                Config: {summary?.scoring_config_version || 'rf-v1.0'}
              </div>
            </CardBody>
          </Card>
          <Card>
            <CardBody style={{ padding: '16px' }}>
              <div className="us-metric-label">High / Critical Risk</div>
              <div style={{ fontSize: '1.5rem', fontWeight: 800 }}>
                {(summary?.high_risk_count ?? 0) + (summary?.critical_risk_count ?? 0)}
              </div>
              <div style={{ fontSize: '0.74rem', color: 'var(--us-text-secondary)' }}>
                {summary?.critical_risk_count ?? 0} critical · {summary?.high_risk_count ?? 0} high
              </div>
            </CardBody>
          </Card>
          <Card>
            <CardBody style={{ padding: '16px' }}>
              <div className="us-metric-label">Moderate / Low Risk</div>
              <div style={{ fontSize: '1.5rem', fontWeight: 800 }}>
                {(summary?.moderate_risk_count ?? 0) + (summary?.low_risk_count ?? 0)}
              </div>
              <div style={{ fontSize: '0.74rem', color: 'var(--us-text-secondary)' }}>
                {summary?.moderate_risk_count ?? 0} moderate · {summary?.low_risk_count ?? 0} low
              </div>
            </CardBody>
          </Card>
          <Card>
            <CardBody style={{ padding: '16px' }}>
              <div className="us-metric-label">Insufficient Data</div>
              <div style={{ fontSize: '1.5rem', fontWeight: 800 }}>
                {summary?.insufficient_data_count ?? 0}
              </div>
              <div style={{ fontSize: '0.74rem', color: 'var(--us-text-secondary)' }}>
                Baseline fields required before rating
              </div>
            </CardBody>
          </Card>
        </div>
      )}

      <GovProjectSelectorBar
        projects={projects}
        selectedProjectId={selectedId}
        onSelectProject={handleSelectProject}
        loading={projLoading}
        label="Inspect Versioned rf-v1.0 Risk Assessment"
      />

      {detailLoading ? (
        <SkeletonCard lines={5} />
      ) : detailError ? (
        <ErrorState title="Assessment Unavailable" description={detailError} />
      ) : assessment ? (
        <>
          <Card>
            <CardHeader>
              <div style={{ width: '100%', display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '10px', flexWrap: 'wrap' }}>
                <div>
                  <CardTitle>
                    {assessment.project_code} — {assessment.project_name}
                  </CardTitle>
                  <div style={{ fontSize: '0.76rem', color: 'var(--us-text-secondary)', fontFamily: 'var(--us-font-mono)', marginTop: '2px' }}>
                    {assessment.assessment_uid} · v{assessment.version_number} ·{' '}
                    {assessment.scoring_config_version} · {formatDateTimeReadable(assessment.assessed_at)}
                  </div>
                </div>
                <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
                  <GovRiskBadge value={assessment.risk_classification} prefix="Risk" />
                  <Badge variant="teal">
                    Score:{' '}
                    {assessment.overall_risk_score !== null
                      ? `${assessment.overall_risk_score}/100`
                      : 'Insufficient Data'}
                  </Badge>
                </div>
              </div>
            </CardHeader>
            <CardBody style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
              <div className="us-stat-grid">
                <div>
                  <div className="us-metric-label">Assessment Confidence</div>
                  <div style={{ fontWeight: 700, fontSize: '1.15rem' }}>
                    {assessment.confidence_level} ({assessment.confidence_score}%)
                  </div>
                </div>
                <div>
                  <div className="us-metric-label">Data Coverage</div>
                  <div style={{ fontWeight: 700, fontSize: '1.15rem' }}>
                    {assessment.data_coverage_pct}%
                  </div>
                </div>
                <div>
                  <div className="us-metric-label">Evidence Verification</div>
                  <div style={{ fontWeight: 700, fontSize: '1.15rem' }}>
                    {assessment.evidence_verification_pct !== null
                      ? `${assessment.evidence_verification_pct}%`
                      : 'No evidence'}
                  </div>
                </div>
                <div>
                  <div className="us-metric-label">Correlated Groups</div>
                  <div style={{ fontWeight: 700, fontSize: '1.15rem' }}>
                    {assessment.correlated_groups?.length ?? 0}
                  </div>
                </div>
              </div>

              <AssessmentMetadata
                sourceEngine="Risk Fusion Engine"
                assessmentId={assessment.assessment_uid}
                version={`${assessment.scoring_config_version} · v${assessment.version_number}`}
                evaluatedAt={assessment.assessed_at}
                projectCode={assessment.project_code}
                originKind="AUTOMATED_SIGNAL"
              />

              <ConfidenceIndicator
                label="Risk Fusion Assessment Confidence"
                score={assessment.confidence_score}
                level={assessment.confidence_level}
                coveragePct={assessment.data_coverage_pct}
              />

              {assessment.partial_coverage_disclosed && (
                <DataAvailabilityNotice
                  statusLabel="Partial Dimension Coverage Disclosed"
                  tone="warning"
                  message={`Unavailable dimension(s): ${(assessment.unavailable_dimensions || [])
                    .map(formatEnumLabel)
                    .join(', ')}. Effective weights are transparently redistributed by rf-v1.0 without fabricating missing engine results.`}
                />
              )}

              <RiskDimensionChart dimensions={assessment.dimension_scores} />

              {/* 6 Dimensions Table (Backend weights & raw scores untouched) */}
              <TableContainer>
                <Table>
                  <TableHead>
                    <TableRow>
                      <TableHeaderCell>Risk Dimension</TableHeaderCell>
                      <TableHeaderCell>Status</TableHeaderCell>
                      <TableHeaderCell>Config / Effective Weight</TableHeaderCell>
                      <TableHeaderCell>Raw Score</TableHeaderCell>
                      <TableHeaderCell>Contribution</TableHeaderCell>
                    </TableRow>
                  </TableHead>
                  <TableBody>
                    {assessment.dimension_scores.map((dim) => (
                      <TableRow key={dim.dimension}>
                        <TableCell>
                          <strong>{dim.label}</strong>
                          <div style={{ fontSize: '0.74rem', color: 'var(--us-text-secondary)' }}>
                            {dim.rationale}
                          </div>
                        </TableCell>
                        <TableCell>
                          <GovRiskBadge value={dim.status} />
                        </TableCell>
                        <TableCell style={{ fontFamily: 'var(--us-font-mono)', fontSize: '0.78rem' }}>
                          {dim.configured_weight_pct}% /{' '}
                          {dim.effective_weight_pct !== null ? `${dim.effective_weight_pct}%` : '—'}
                        </TableCell>
                        <TableCell style={{ fontWeight: 700 }}>
                          {dim.raw_score !== null ? `${dim.raw_score}/100` : '—'}
                        </TableCell>
                        <TableCell>
                          {dim.weighted_contribution !== null ? dim.weighted_contribution : '—'}
                        </TableCell>
                      </TableRow>
                    ))}
                  </TableBody>
                </Table>
              </TableContainer>

              {/* Contextual Cross-Engine Source Links */}
              <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap', alignItems: 'center' }}>
                <span style={{ fontSize: '0.78rem', fontWeight: 700, color: 'var(--us-text-secondary)' }}>
                  Inspect Contributing Sources:
                </span>
                {(assessment.contributing_engines || []).map((eng) => (
                  <Link key={eng} to={`${ENGINE_TO_ROUTE[eng] || '/gov/projects'}?projectId=${assessment.project_id}`}>
                    <Button variant="ghost" size="sm">
                      {formatEnumLabel(eng)}
                    </Button>
                  </Link>
                ))}
                <Link to={`/gov/audit/${assessment.project_id}`}>
                  <Button variant="primary" size="sm" leftIcon={<FileSearch size={14} />}>
                    ExplainAudit & Review
                  </Button>
                </Link>
              </div>
            </CardBody>
          </Card>

          {assessment.correlated_groups?.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle>Cross-Engine Correlated Observations</CardTitle>
              </CardHeader>
              <CardBody style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                {assessment.correlated_groups.map((cg) => (
                  <div
                    key={cg.correlation_code}
                    style={{
                      padding: '12px',
                      borderRadius: '10px',
                      border: '1px solid var(--us-border)',
                      background: 'var(--us-color-bg)',
                    }}
                  >
                    <div style={{ display: 'flex', justifyContent: 'space-between', gap: '8px', flexWrap: 'wrap' }}>
                      <strong>{cg.title}</strong>
                      <GovRiskBadge value={cg.severity} />
                    </div>
                    <p style={{ margin: '6px 0 0', fontSize: '0.82rem', color: 'var(--us-text-secondary)' }}>
                      {cg.interpretation}
                    </p>
                  </div>
                ))}
              </CardBody>
            </Card>
          )}

          {history.length > 0 && (
            <Card>
              <CardHeader>
                <CardTitle>Versioned Assessment History ({history.length})</CardTitle>
              </CardHeader>
              <CardBody style={{ padding: 0 }}>
                <TableContainer>
                  <Table>
                    <TableHead>
                      <TableRow>
                        <TableHeaderCell>Version</TableHeaderCell>
                        <TableHeaderCell>Score & Classification</TableHeaderCell>
                        <TableHeaderCell>Confidence</TableHeaderCell>
                        <TableHeaderCell>Assessed At</TableHeaderCell>
                      </TableRow>
                    </TableHead>
                    <TableBody>
                      {history.map((h) => (
                        <TableRow key={h.assessment_id}>
                          <TableCell style={{ fontFamily: 'var(--us-font-mono)' }}>
                            v{h.version_number} ({h.scoring_config_version}){' '}
                            {h.is_latest && <Badge variant="teal">Latest</Badge>}
                          </TableCell>
                          <TableCell>
                            <strong>{h.overall_risk_score ?? 'N/A'}</strong>{' '}
                            <GovRiskBadge value={h.risk_classification} />
                          </TableCell>
                          <TableCell>
                            {h.confidence_level} ({h.confidence_score}%)
                          </TableCell>
                          <TableCell style={{ fontSize: '0.78rem' }}>
                            {formatDateTimeReadable(h.assessed_at)}
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </TableContainer>
              </CardBody>
            </Card>
          )}
        </>
      ) : (
        <Card>
          <CardBody>
            <EmptyState
              icon={<ShieldAlert size={20} />}
              title="No authorized projects available for Risk Fusion"
              description="Authorized projects will display deterministic rf-v1.0 risk assessments here."
            />
          </CardBody>
        </Card>
      )}

      {portfolio.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Portfolio Risk Register</CardTitle>
          </CardHeader>
          <CardBody style={{ padding: 0 }}>
            <TableContainer>
              <Table>
                <TableHead>
                  <TableRow>
                    <TableHeaderCell>Project</TableHeaderCell>
                    <TableHeaderCell>Score</TableHeaderCell>
                    <TableHeaderCell>Classification</TableHeaderCell>
                    <TableHeaderCell>Coverage</TableHeaderCell>
                    <TableHeaderCell>Action</TableHeaderCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {portfolio.map((row) => (
                    <TableRow key={row.project_id}>
                      <TableCell>
                        <div style={{ fontFamily: 'var(--us-font-mono)', fontSize: '0.74rem' }}>
                          {row.project_code}
                        </div>
                        <div style={{ fontWeight: 600 }}>{row.project_name}</div>
                      </TableCell>
                      <TableCell style={{ fontWeight: 700 }}>
                        {row.overall_risk_score !== null ? `${row.overall_risk_score}/100` : 'N/A'}
                      </TableCell>
                      <TableCell>
                        <GovRiskBadge value={row.risk_classification} />
                      </TableCell>
                      <TableCell>{row.data_coverage_pct}%</TableCell>
                      <TableCell>
                        <Button
                          variant="ghost"
                          size="sm"
                          rightIcon={<ArrowRight size={13} />}
                          onClick={() => handleSelectProject(String(row.project_id))}
                        >
                          Inspect
                        </Button>
                      </TableCell>
                    </TableRow>
                  ))}
                </TableBody>
              </Table>
            </TableContainer>
          </CardBody>
        </Card>
      )}
    </div>
  );
}
