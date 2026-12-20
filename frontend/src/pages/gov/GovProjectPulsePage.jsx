import React, { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Activity, ArrowRight, Camera, FileSearch } from '../../components/Icons';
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
import { ProgressVarianceBar } from '../../components/intelligence/DataVisualizations';
import { useAuthorizedProjects } from '../../components/government/govHelpers';
import { fetchProjectPulseById, fetchProjectPulseSummary } from '../../api/analyticsClient';
import { formatDateReadable } from '../../utils/formatters';

export function GovProjectPulsePage() {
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
    fetchProjectPulseSummary()
      .then((res) => {
        if (!cancelled) {
          setSummary(res);
          setSummaryError('');
        }
      })
      .catch((err) => {
        if (!cancelled) setSummaryError(err.message || 'Unable to load ProjectPulse summary.');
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
    fetchProjectPulseById(null, selectedId)
      .then((res) => {
        if (!cancelled) {
          setDetail(res);
          setDetailError('');
        }
      })
      .catch((err) => {
        if (!cancelled) setDetailError(err.message || 'Unable to load project schedule analysis.');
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
        eyebrow="Intelligence Engine 1 · Schedule & Progress"
        title="ProjectPulse AI"
        subtitle="Deterministic timeline analysis comparing reported physical progress against sanctioned schedule milestones."
      />

      <GovDisclaimerBanner
        text={
          detail?.analysis_disclaimer ||
          'ProjectPulse indicators are deterministic monitoring signals intended for human review and verification, not proof of wrongdoing.'
        }
      />

      {summaryLoading ? (
        <SkeletonCard lines={2} />
      ) : summaryError ? (
        <ErrorState title="ProjectPulse Summary Unavailable" description={summaryError} />
      ) : (
        <div className="us-stat-grid">
          <Card>
            <CardBody style={{ padding: '16px' }}>
              <div className="us-metric-label">Projects Analyzed</div>
              <div style={{ fontSize: '1.6rem', fontWeight: 800 }}>
                {summary?.total_projects_analyzed ?? 0}
              </div>
              <div style={{ fontSize: '0.76rem', color: 'var(--us-text-secondary)' }}>
                {summary?.on_track_count ?? 0} on track / completed
              </div>
            </CardBody>
          </Card>
          <Card>
            <CardBody style={{ padding: '16px' }}>
              <div className="us-metric-label">Delayed</div>
              <div style={{ fontSize: '1.6rem', fontWeight: 800 }}>
                {summary?.delayed_count ?? 0}
              </div>
              <div style={{ fontSize: '0.76rem', color: 'var(--us-text-secondary)' }}>
                Schedule lag behind elapsed timeline
              </div>
            </CardBody>
          </Card>
          <Card>
            <CardBody style={{ padding: '16px' }}>
              <div className="us-metric-label">Overdue / Stalled</div>
              <div style={{ fontSize: '1.6rem', fontWeight: 800 }}>
                {(summary?.overdue_count ?? 0) + (summary?.stalled_count ?? 0)}
              </div>
              <div style={{ fontSize: '0.76rem', color: 'var(--us-text-secondary)' }}>
                {summary?.overdue_count ?? 0} overdue · {summary?.stalled_count ?? 0} stalled
              </div>
            </CardBody>
          </Card>
          <Card>
            <CardBody style={{ padding: '16px' }}>
              <div className="us-metric-label">High / Critical Signals</div>
              <div style={{ fontSize: '1.6rem', fontWeight: 800 }}>
                {summary?.high_or_critical_risk_count ?? 0}
              </div>
              <div style={{ fontSize: '0.76rem', color: 'var(--us-text-secondary)' }}>
                {summary?.insufficient_data_count ?? 0} missing timeline dates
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
        label="Inspect ProjectPulse Analysis for Project"
      />

      {detailLoading ? (
        <SkeletonCard lines={5} />
      ) : detailError ? (
        <ErrorState title="ProjectPulse Analysis Unavailable" description={detailError} />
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
                    {detail.district}, {detail.state} · {detail.project_category}
                  </div>
                </div>
                <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
                  <GovRiskBadge value={detail.timeline_condition} />
                  <GovRiskBadge value={detail.risk_severity} prefix="Severity" />
                </div>
              </div>
            </CardHeader>
            <CardBody style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
              <div className="us-stat-grid">
                <div>
                  <div className="us-metric-label">Reported Progress</div>
                  <div style={{ fontSize: '1.35rem', fontWeight: 800 }}>
                    {detail.reported_progress}%
                  </div>
                </div>
                <div>
                  <div className="us-metric-label">Expected Progress</div>
                  <div style={{ fontSize: '1.35rem', fontWeight: 800 }}>
                    {detail.expected_progress !== null ? `${detail.expected_progress}%` : 'Unavailable'}
                  </div>
                </div>
                <div>
                  <div className="us-metric-label">Schedule Variance</div>
                  <div style={{ fontSize: '1.35rem', fontWeight: 800 }}>
                    {detail.progress_gap !== null ? `${detail.progress_gap}%` : 'N/A'}
                  </div>
                </div>
                <div>
                  <div className="us-metric-label">Days Remaining / Since Update</div>
                  <div style={{ fontSize: '1.15rem', fontWeight: 700 }}>
                    {detail.days_remaining !== null ? `${detail.days_remaining}d left` : 'No deadline'} ·{' '}
                    {detail.days_since_last_update}d idle
                  </div>
                </div>
              </div>

              <ProgressVarianceBar
                reportedProgress={detail.reported_progress}
                expectedProgress={detail.expected_progress}
                progressGap={detail.progress_gap}
              />

              <p style={{ margin: 0, fontSize: '0.88rem', lineHeight: 1.55 }}>{detail.explanation}</p>

              <AssessmentMetadata
                sourceEngine="ProjectPulse AI"
                assessmentId={`PULSE-${detail.project_id}`}
                version="deterministic-v1"
                evaluatedAt={detail.evaluated_at}
                projectCode={detail.project_code}
                originKind="AUTOMATED_SIGNAL"
              />

              <EvidenceReferenceList
                title="ProjectPulse Data References"
                references={detail.data_references}
              />

              <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
                <Link to={`/gov/evidence?projectId=${detail.project_id}`}>
                  <Button variant="secondary" size="sm" leftIcon={<Camera size={14} />}>
                    Check Supporting Evidence
                  </Button>
                </Link>
                <Link to={`/gov/audit/${detail.project_id}`}>
                  <Button variant="secondary" size="sm" leftIcon={<FileSearch size={14} />}>
                    Open ExplainAudit Recommendations
                  </Button>
                </Link>
              </div>
            </CardBody>
          </Card>

          <div className="us-grid-2">
            <Card>
              <CardHeader>
                <CardTitle>Traceable Schedule & Progress Indicators</CardTitle>
              </CardHeader>
              <CardBody>
                {detail.risk_indicators?.length === 0 ? (
                  <EmptyState
                    icon={<Activity size={18} />}
                    title="No schedule anomalies flagged"
                    description="Reported physical progress aligns with recorded schedule dates."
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
                        <div
                          style={{
                            display: 'flex',
                            justifyContent: 'space-between',
                            alignItems: 'center',
                            gap: '8px',
                            flexWrap: 'wrap',
                          }}
                        >
                          <strong style={{ fontSize: '0.86rem' }}>{ind.title}</strong>
                          <GovRiskBadge value={ind.severity} />
                        </div>
                        <div
                          style={{
                            fontFamily: 'var(--us-font-mono)',
                            fontSize: '0.75rem',
                            color: 'var(--us-color-deep-teal)',
                            marginTop: '4px',
                          }}
                        >
                          Metric: {ind.metric}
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
                <CardTitle>Backend Recommended Follow-Up Actions</CardTitle>
              </CardHeader>
              <CardBody>
                {detail.recommended_actions?.length === 0 ? (
                  <EmptyState
                    icon={<Activity size={18} />}
                    title="Routine monitoring"
                    description="No elevated follow-up actions generated."
                  />
                ) : (
                  <ul style={{ margin: 0, paddingLeft: '18px', display: 'flex', flexDirection: 'column', gap: '8px', fontSize: '0.84rem' }}>
                    {detail.recommended_actions.map((act, idx) => (
                      <li key={idx}>{act}</li>
                    ))}
                  </ul>
                )}
                <div
                  style={{
                    marginTop: '14px',
                    paddingTop: '12px',
                    borderTop: '1px solid var(--us-border)',
                    fontSize: '0.76rem',
                    color: 'var(--us-text-secondary)',
                  }}
                >
                  Schedule dates: Start{' '}
                  <strong>{detail.start_date ? formatDateReadable(detail.start_date) : 'Not set'}</strong>{' '}
                  · Expected Completion{' '}
                  <strong>
                    {detail.expected_completion_date
                      ? formatDateReadable(detail.expected_completion_date)
                      : 'Not set'}
                  </strong>
                </div>
              </CardBody>
            </Card>
          </div>
        </div>
      ) : (
        <Card>
          <CardBody>
            <EmptyState
              icon={<Activity size={20} />}
              title="No authorized projects available for ProjectPulse"
              description="Projects registered in your assigned jurisdiction will appear here automatically."
            />
          </CardBody>
        </Card>
      )}

      {summary?.items?.length > 0 && (
        <Card>
          <CardHeader>
            <CardTitle>Portfolio Schedule Table</CardTitle>
          </CardHeader>
          <CardBody style={{ padding: 0 }}>
            <TableContainer>
              <Table>
                <TableHead>
                  <TableRow>
                    <TableHeaderCell>Project</TableHeaderCell>
                    <TableHeaderCell>Reported vs Expected</TableHeaderCell>
                    <TableHeaderCell>Timeline Condition</TableHeaderCell>
                    <TableHeaderCell>Severity</TableHeaderCell>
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
                      <TableCell>
                        <Badge variant="teal">{item.reported_progress}%</Badge>{' '}
                        <span style={{ fontSize: '0.76rem', color: 'var(--us-text-secondary)' }}>
                          / {item.expected_progress !== null ? `${item.expected_progress}%` : 'N/A'}
                        </span>
                      </TableCell>
                      <TableCell>
                        <GovRiskBadge value={item.timeline_condition} />
                      </TableCell>
                      <TableCell>
                        <GovRiskBadge value={item.risk_severity} />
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
