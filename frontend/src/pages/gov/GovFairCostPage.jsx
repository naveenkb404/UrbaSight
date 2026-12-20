import React, { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { ArrowRight, DollarSign, FileSearch, ShieldAlert } from '../../components/Icons';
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
  EvidenceReferenceList,
} from '../../components/intelligence/IntelligenceProvenance';
import { FinancialComparisonBar } from '../../components/intelligence/DataVisualizations';
import { useAuthorizedProjects } from '../../components/government/govHelpers';
import { fetchFairCostById, fetchFairCostSummary } from '../../api/analyticsClient';
import { formatLakhs } from '../../utils/formatters';

export function GovFairCostPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const urlProjectId = searchParams.get('projectId') || '';

  const { projects, selectedId, setSelectedId, loading: projLoading } =
    useAuthorizedProjects(urlProjectId);

  const [summary, setSummary] = useState(null);
  const [summaryLoading, setSummaryLoading] = useState(true);
  const [summaryError, setSummaryError] = useState('');

  const [detail, setDetail] = useState(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState('');

  useEffect(() => {
    let cancelled = false;
    fetchFairCostSummary()
      .then((res) => {
        if (!cancelled) {
          setSummary(res);
          setSummaryError('');
        }
      })
      .catch((err) => {
        if (!cancelled) setSummaryError(err.message || 'Unable to load FairCost summary.');
      })
      .finally(() => {
        if (!cancelled) setSummaryLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!selectedId) return;
    let cancelled = false;
    fetchFairCostById(null, selectedId)
      .then((res) => {
        if (!cancelled) {
          setDetail(res);
          setDetailError('');
        }
      })
      .catch((err) => {
        if (!cancelled) setDetailError(err.message || 'Unable to load FairCost analysis.');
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

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
      <GovPageHeader
        eyebrow="Intelligence Engine 2 · Expenditure & Benchmarking"
        title="FairCost AI"
        subtitle="Deterministic budget utilization, overrun detection, and same-category peer allocation comparisons."
      />

      <GovDisclaimerBanner
        text={
          detail?.analysis_disclaimer ||
          'FairCost indicators are deterministic financial and statistical signals intended for human audit examination, not proof of fraud or wrongdoing.'
        }
      />

      {summaryLoading ? (
        <SkeletonCard lines={2} />
      ) : summaryError ? (
        <ErrorState title="FairCost Summary Unavailable" description={summaryError} />
      ) : (
        <div className="us-stat-grid">
          <Card>
            <CardBody style={{ padding: '16px' }}>
              <div className="us-metric-label">Sanctioned Total (Recorded)</div>
              <div style={{ fontSize: '1.45rem', fontWeight: 800 }}>
                {formatLakhs(summary?.total_sanctioned_amount)}
              </div>
              <div style={{ fontSize: '0.76rem', color: 'var(--us-text-secondary)' }}>
                Across {summary?.total_projects_analyzed ?? 0} authorized projects
              </div>
            </CardBody>
          </Card>
          <Card>
            <CardBody style={{ padding: '16px' }}>
              <div className="us-metric-label">Expenditure Total (Recorded)</div>
              <div style={{ fontSize: '1.45rem', fontWeight: 800 }}>
                {formatLakhs(summary?.total_expenditure_amount)}
              </div>
              <div style={{ fontSize: '0.76rem', color: 'var(--us-text-secondary)' }}>
                Portfolio utilization:{' '}
                {summary?.portfolio_utilization_pct !== null && summary?.portfolio_utilization_pct !== undefined
                  ? `${summary.portfolio_utilization_pct}%`
                  : 'N/A'}
              </div>
            </CardBody>
          </Card>
          <Card>
            <CardBody style={{ padding: '16px' }}>
              <div className="us-metric-label">Budget Overruns</div>
              <div style={{ fontSize: '1.6rem', fontWeight: 800 }}>
                {summary?.overrun_project_count ?? 0}
              </div>
              <div style={{ fontSize: '0.76rem', color: 'var(--us-text-secondary)' }}>
                Expenditure exceeding sanctioned budget
              </div>
            </CardBody>
          </Card>
          <Card>
            <CardBody style={{ padding: '16px' }}>
              <div className="us-metric-label">Elevated / High Cost Signals</div>
              <div style={{ fontSize: '1.6rem', fontWeight: 800 }}>
                {summary?.elevated_or_high_risk_count ?? 0}
              </div>
              <div style={{ fontSize: '0.76rem', color: 'var(--us-text-secondary)' }}>
                {summary?.insufficient_data_count ?? 0} insufficient budget records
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
        label="Inspect FairCost Analysis for Project"
      />

      {detailLoading ? (
        <SkeletonCard lines={5} />
      ) : detailError ? (
        <ErrorState title="FairCost Detail Unavailable" description={detailError} />
      ) : detail ? (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '20px' }}>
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
                <div>
                  <CardTitle>
                    {detail.project_code} — {detail.project_name}
                  </CardTitle>
                  <div style={{ fontSize: '0.78rem', color: 'var(--us-text-secondary)', marginTop: '2px' }}>
                    {detail.project_category} · {detail.district}, {detail.state}
                  </div>
                </div>
                <GovRiskBadge value={detail.risk_classification} />
              </div>
            </CardHeader>
            <CardBody style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
              <div className="us-stat-grid">
                <div>
                  <div className="us-metric-label">Approved Budget (Recorded)</div>
                  <div style={{ fontSize: '1.3rem', fontWeight: 800 }}>
                    {formatLakhs(detail.sanctioned_amount)}
                  </div>
                </div>
                <div>
                  <div className="us-metric-label">Expenditure (Recorded)</div>
                  <div style={{ fontSize: '1.3rem', fontWeight: 800 }}>
                    {formatLakhs(detail.expenditure_amount)}
                  </div>
                </div>
                <div>
                  <div className="us-metric-label">Remaining / Variance</div>
                  <div style={{ fontSize: '1.2rem', fontWeight: 700 }}>
                    {formatLakhs(detail.remaining_budget)}
                  </div>
                  <div style={{ fontSize: '0.74rem', color: 'var(--us-text-secondary)' }}>
                    Variance: {formatLakhs(detail.budget_variance)}
                  </div>
                </div>
                <div>
                  <div className="us-metric-label">Utilization vs Progress</div>
                  <div style={{ fontSize: '1.2rem', fontWeight: 700 }}>
                    {detail.expenditure_utilization_pct !== null
                      ? `${detail.expenditure_utilization_pct}%`
                      : 'Unavailable'}{' '}
                    / {detail.reported_progress}%
                  </div>
                </div>
              </div>

              <FinancialComparisonBar
                sanctionedAmount={detail.sanctioned_amount}
                expenditureAmount={detail.expenditure_amount}
                remainingBudget={detail.remaining_budget}
                utilizationPct={detail.expenditure_utilization_pct}
                peerMedianSanctioned={
                  detail.category_benchmark?.peer_comparison_status === 'AVAILABLE'
                    ? detail.category_benchmark.category_median_sanctioned
                    : null
                }
              />

              <p style={{ margin: 0, fontSize: '0.88rem', lineHeight: 1.55 }}>{detail.explanation}</p>

              <AssessmentMetadata
                sourceEngine="FairCost AI"
                assessmentId={`COST-${detail.project_id}`}
                version="deterministic-v1"
                evaluatedAt={detail.evaluated_at}
                projectCode={detail.project_code}
                originKind="AUTOMATED_SIGNAL"
              />

              <EvidenceReferenceList
                title="FairCost Supporting Data References"
                references={detail.supporting_data_references}
              />

              {/* Peer Benchmark Comparison — clearly labeled vs recorded figures */}
              <div
                style={{
                  padding: '14px',
                  borderRadius: '10px',
                  border: '1px solid var(--us-border)',
                  background: 'var(--us-color-bg)',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
                  <strong style={{ fontSize: '0.86rem' }}>
                    Category Peer Benchmark ({detail.category_benchmark?.category})
                  </strong>
                  <GovRiskBadge value={detail.category_benchmark?.peer_comparison_status} />
                </div>
                {detail.category_benchmark?.peer_comparison_status === 'AVAILABLE' ? (
                  <div style={{ display: 'flex', gap: '16px', flexWrap: 'wrap', marginTop: '10px', fontSize: '0.8rem' }}>
                    <span>
                      Peers: <strong>{detail.category_benchmark.peer_count}</strong>
                    </span>
                    <span>
                      Median Sanctioned:{' '}
                      <strong>{formatLakhs(detail.category_benchmark.category_median_sanctioned)}</strong>
                    </span>
                    <span>
                      Mean Utilization:{' '}
                      <strong>{detail.category_benchmark.category_mean_utilization_pct}%</strong>
                    </span>
                    {detail.category_benchmark.allocation_variance_vs_median_pct !== null && (
                      <span>
                        Allocation vs Median:{' '}
                        <strong>{detail.category_benchmark.allocation_variance_vs_median_pct}%</strong>
                      </span>
                    )}
                  </div>
                ) : (
                  <div style={{ fontSize: '0.8rem', color: 'var(--us-text-secondary)', marginTop: '6px' }}>
                    Insufficient peer projects in this category ({detail.category_benchmark?.peer_count ?? 0} found; minimum 2 required for deterministic benchmarking). No synthetic benchmark values are estimated.
                  </div>
                )}
              </div>

              <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
                <Link to={`/gov/risk?projectId=${detail.project_id}`}>
                  <Button variant="secondary" size="sm" leftIcon={<ShieldAlert size={14} />}>
                    View in Risk Fusion
                  </Button>
                </Link>
                <Link to={`/gov/audit/${detail.project_id}`}>
                  <Button variant="secondary" size="sm" leftIcon={<FileSearch size={14} />}>
                    ExplainAudit Dossier
                  </Button>
                </Link>
              </div>
            </CardBody>
          </Card>

          <div className="us-grid-2">
            <Card>
              <CardHeader>
                <CardTitle>Financial Risk Indicators</CardTitle>
              </CardHeader>
              <CardBody>
                {detail.risk_indicators?.length === 0 ? (
                  <EmptyState
                    icon={<DollarSign size={18} />}
                    title="No financial anomalies detected"
                    description="Budget utilization and category comparison are within normal parameters."
                  />
                ) : (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                    {detail.risk_indicators.map((ind) => (
                      <div
                        key={ind.code}
                        style={{
                          padding: '12px',
                          borderRadius: '10px',
                          border: '1px solid var(--us-border)',
                          background: 'var(--us-color-bg)',
                        }}
                      >
                        <div style={{ display: 'flex', justifyContent: 'space-between', gap: '8px', flexWrap: 'wrap' }}>
                          <strong style={{ fontSize: '0.86rem' }}>{ind.title}</strong>
                          <GovRiskBadge value={ind.severity} />
                        </div>
                        <div style={{ fontFamily: 'var(--us-font-mono)', fontSize: '0.75rem', color: 'var(--us-color-deep-teal)', marginTop: '4px' }}>
                          {ind.metric}
                        </div>
                        <p style={{ fontSize: '0.8rem', color: 'var(--us-text-secondary)', margin: '6px 0 0' }}>
                          {ind.detail}
                        </p>
                      </div>
                    ))}
                  </div>
                )}
              </CardBody>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Recommended Financial Examination Steps</CardTitle>
              </CardHeader>
              <CardBody>
                {detail.recommended_actions?.length === 0 ? (
                  <EmptyState
                    icon={<DollarSign size={18} />}
                    title="No special examination required"
                    description="Continue standard expenditure reporting."
                  />
                ) : (
                  <ul style={{ margin: 0, paddingLeft: '18px', display: 'flex', flexDirection: 'column', gap: '8px', fontSize: '0.84rem' }}>
                    {detail.recommended_actions.map((act, idx) => (
                      <li key={idx}>{act}</li>
                    ))}
                  </ul>
                )}
              </CardBody>
            </Card>
          </div>
        </div>
      ) : (
        <Card>
          <CardBody>
            <EmptyState
              icon={<DollarSign size={20} />}
              title="No authorized projects available for FairCost"
              description="Projects in your authorized jurisdiction will be evaluated here automatically."
            />
          </CardBody>
        </Card>
      )}

      {summary?.items?.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Portfolio Expenditure Breakdown</CardTitle>
          </CardHeader>
          <CardBody style={{ padding: 0 }}>
            <TableContainer>
              <Table>
                <TableHead>
                  <TableRow>
                    <TableHeaderCell>Project</TableHeaderCell>
                    <TableHeaderCell>Sanctioned</TableHeaderCell>
                    <TableHeaderCell>Expenditure</TableHeaderCell>
                    <TableHeaderCell>Utilization</TableHeaderCell>
                    <TableHeaderCell>Classification</TableHeaderCell>
                    <TableHeaderCell>Action</TableHeaderCell>
                  </TableRow>
                </TableHead>
                <TableBody>
                  {summary.items.map((item) => (
                    <TableRow key={item.project_id}>
                      <TableCell>
                        <div style={{ fontFamily: 'var(--us-font-mono)', fontSize: '0.74rem' }}>
                          {item.project_code}
                        </div>
                        <div style={{ fontWeight: 600, fontSize: '0.85rem' }}>{item.project_name}</div>
                      </TableCell>
                      <TableCell>{formatLakhs(item.sanctioned_amount)}</TableCell>
                      <TableCell>{formatLakhs(item.expenditure_amount)}</TableCell>
                      <TableCell>
                        <Badge variant="teal">
                          {item.expenditure_utilization_pct !== null
                            ? `${item.expenditure_utilization_pct}%`
                            : 'N/A'}
                        </Badge>
                      </TableCell>
                      <TableCell>
                        <GovRiskBadge value={item.risk_classification} />
                      </TableCell>
                      <TableCell>
                        <Button
                          variant="ghost"
                          size="sm"
                          rightIcon={<ArrowRight size={13} />}
                          onClick={() => handleSelectProject(String(item.project_id))}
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
