import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import { CheckCircle2, FileSearch } from '../../components/Icons';
import {
  Badge,
  Button,
  Card,
  CardBody,
  CardHeader,
  CardTitle,
  EmptyState,
  ErrorState,
  Select,
  SkeletonCard,
  Textarea,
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
  FindingSourceBadge,
  HumanReviewStatus,
} from '../../components/intelligence/IntelligenceProvenance';
import { useAuthorizedProjects } from '../../components/government/govHelpers';
import {
  createExplainAuditReview,
  fetchExplainAuditDossier,
  fetchExplainAuditReviews,
} from '../../api/riskFusionClient';
import { formatDateTimeReadable, formatEnumLabel } from '../../utils/formatters';

const REVIEW_STATUSES = [
  'PENDING_REVIEW',
  'UNDER_INVESTIGATION',
  'ADDITIONAL_INFORMATION_REQUIRED',
  'REVIEWED',
  'CLOSED',
];

export function GovExplainAuditPage() {
  const { projectId: routeProjectId } = useParams();
  const navigate = useNavigate();

  const { projects, selectedId, setSelectedId, loading: projLoading } =
    useAuthorizedProjects(routeProjectId || '');

  const activeId = routeProjectId || selectedId;

  const [dossier, setDossier] = useState(null);
  const [reviews, setReviews] = useState([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [reloadKey, setReloadKey] = useState(0);

  // Human audit review form
  const [reviewStatus, setReviewStatus] = useState('UNDER_INVESTIGATION');
  const [rationale, setRationale] = useState('');
  const [investigationNotes, setInvestigationNotes] = useState('');
  const [requestedDocumentation, setRequestedDocumentation] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [submitFeedback, setSubmitFeedback] = useState('');

  useEffect(() => {
    if (!activeId) return;
    let cancelled = false;
    Promise.all([
      fetchExplainAuditDossier(null, activeId),
      fetchExplainAuditReviews(null, activeId).catch(() => ({ items: [] })),
    ])
      .then(([dosRes, revRes]) => {
        if (cancelled) return;
        setDossier(dosRes);
        setReviews(revRes.items || []);
        setError('');
      })
      .catch((err) => {
        if (!cancelled) setError(err.message || 'Unable to load ExplainAudit dossier.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [activeId, reloadKey]);

  const handleSelectProject = (nextId) => {
    setLoading(Boolean(nextId));
    setSelectedId(nextId);
    if (nextId) navigate(`/gov/audit/${nextId}`);
  };

  const handleCreateReview = async (e) => {
    e.preventDefault();
    if (!activeId || rationale.trim().length < 10) return;
    setSubmitting(true);
    setSubmitFeedback('');
    try {
      await createExplainAuditReview(null, activeId, {
        review_status: reviewStatus,
        rationale: rationale.trim(),
        investigation_notes: investigationNotes.trim() || null,
        requested_documentation: requestedDocumentation.trim() || null,
        flagged_finding_ids: (dossier?.explanation?.highest_impact_signals || [])
          .slice(0, 5)
          .map((s) => s.signal_id),
      });
      setRationale('');
      setInvestigationNotes('');
      setRequestedDocumentation('');
      setSubmitFeedback('Human audit review decision recorded in PostgreSQL.');
      setReloadKey((k) => k + 1);
    } catch (err) {
      setSubmitFeedback(err.message || 'Unable to record human audit review.');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
      <GovPageHeader
        eyebrow="Intelligence Engine 8 · Explainability & Human Audit Review"
        title="ExplainAudit AI"
        subtitle="Traceable risk explanations, prioritized investigation actions, automated-vs-human timeline, and authoritative officer review records."
      />

      <GovDisclaimerBanner
        text={
          dossier?.disclaimer ||
          'ExplainAudit explanations trace every indicator back to backend evidence and analytics. AI-generated recommendations are never legal conclusions; human audit reviews remain authoritative.'
        }
      />

      <GovProjectSelectorBar
        projects={projects}
        selectedProjectId={activeId}
        onSelectProject={handleSelectProject}
        loading={projLoading}
        label="Inspect ExplainAudit Dossier for Project"
      />

      {loading ? (
        <SkeletonCard lines={6} />
      ) : error ? (
        <ErrorState title="ExplainAudit Dossier Unavailable" description={error} />
      ) : dossier ? (
        <>
          {/* Structured Explanation */}
          <Card>
            <CardHeader>
              <div style={{ width: '100%', display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '10px', flexWrap: 'wrap' }}>
                <div>
                  <CardTitle>
                    Why Flagged — {dossier.explanation.project_code} ({dossier.explanation.project_name})
                  </CardTitle>
                  <div style={{ fontSize: '0.76rem', color: 'var(--us-text-secondary)', fontFamily: 'var(--us-font-mono)', marginTop: '2px' }}>
                    Assessment {dossier.explanation.assessment_uid} · v{dossier.explanation.version_number}
                  </div>
                </div>
                <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
                  <GovRiskBadge value={dossier.explanation.risk_classification} prefix="Risk" />
                  <Badge variant="teal">
                    Score:{' '}
                    {dossier.explanation.overall_risk_score !== null
                      ? `${dossier.explanation.overall_risk_score}/100`
                      : 'Insufficient Data'}
                  </Badge>
                </div>
              </div>
            </CardHeader>
            <CardBody style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
              <p style={{ margin: 0, fontSize: '0.9rem', lineHeight: 1.6 }}>
                {dossier.explanation.why_flagged_summary}
              </p>

              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '10px', flexWrap: 'wrap' }}>
                <FindingSourceBadge kind="AI_EXPLANATION" engine={dossier.explanation.explanation_method || 'ExplainAudit'} />
                <HumanReviewStatus
                  status={dossier.latest_review?.review_status || null}
                  reviewerName={dossier.latest_review?.reviewer_name || null}
                  reviewedAt={dossier.latest_review?.created_at || null}
                />
              </div>

              <AssessmentMetadata
                sourceEngine="ExplainAudit AI"
                assessmentId={dossier.explanation.assessment_uid}
                version={`v${dossier.explanation.version_number} · ${dossier.explanation.explanation_method || 'DETERMINISTIC_TEMPLATE_V1'}`}
                evaluatedAt={dossier.generated_at}
                projectCode={dossier.explanation.project_code}
                originKind="AI_EXPLANATION"
              />

              <ConfidenceIndicator
                label="Underlying Risk Assessment Confidence"
                score={dossier.explanation.confidence_score}
                level={dossier.explanation.confidence_level}
                coveragePct={dossier.explanation.data_coverage_pct}
              />

              {dossier.explanation.missing_information?.length > 0 && (
                <div
                  style={{
                    padding: '12px',
                    borderRadius: '10px',
                    background: 'var(--us-status-warning-bg)',
                    color: 'var(--us-status-warning-text)',
                    fontSize: '0.82rem',
                  }}
                >
                  <strong>Missing Information Disclosed:</strong>
                  <ul style={{ margin: '6px 0 0', paddingLeft: '18px' }}>
                    {dossier.explanation.missing_information.map((m, idx) => (
                      <li key={idx}>{m}</li>
                    ))}
                  </ul>
                </div>
              )}

              {dossier.explanation.uncertain_or_unverified_indicators?.length > 0 && (
                <div style={{ fontSize: '0.82rem', color: 'var(--us-text-secondary)' }}>
                  <strong>Uncertain / Unverified Indicators:</strong>
                  <ul style={{ margin: '4px 0 0', paddingLeft: '18px' }}>
                    {dossier.explanation.uncertain_or_unverified_indicators.map((u, idx) => (
                      <li key={idx}>{u}</li>
                    ))}
                  </ul>
                </div>
              )}
            </CardBody>
          </Card>

          {/* Prioritized Recommendations & Supporting Evidence */}
          <div className="us-grid-2">
            <Card>
              <CardHeader>
                <CardTitle>
                  Prioritized Investigation Recommendations ({dossier.recommendations?.length ?? 0})
                </CardTitle>
              </CardHeader>
              <CardBody>
                {dossier.recommendations?.length === 0 ? (
                  <EmptyState
                    icon={<FileSearch size={18} />}
                    title="No elevated audit recommendations"
                    description="Continue standard periodic monitoring."
                  />
                ) : (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                    {dossier.recommendations.map((rec) => (
                      <div
                        key={rec.recommendation_id}
                        style={{
                          padding: '12px',
                          borderRadius: '10px',
                          border: '1px solid var(--us-border)',
                          background: 'var(--us-color-bg)',
                        }}
                      >
                        <div style={{ display: 'flex', justifyContent: 'space-between', gap: '8px', flexWrap: 'wrap' }}>
                          <strong style={{ fontSize: '0.86rem' }}>{rec.action}</strong>
                          <GovRiskBadge value={rec.priority} />
                        </div>
                        <p style={{ margin: '6px 0 0', fontSize: '0.8rem', color: 'var(--us-text-secondary)' }}>
                          {rec.rationale}
                        </p>
                      </div>
                    ))}
                  </div>
                )}
              </CardBody>
            </Card>

            {/* Human Audit Review Submission Form */}
            <Card>
              <CardHeader>
                <CardTitle>Record Authoritative Human Audit Review</CardTitle>
              </CardHeader>
              <CardBody>
                <form onSubmit={handleCreateReview} style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                  <Select
                    id="audit-review-status"
                    label="Review Status"
                    value={reviewStatus}
                    onChange={(e) => setReviewStatus(e.target.value)}
                  >
                    {REVIEW_STATUSES.map((st) => (
                      <option key={st} value={st}>
                        {formatEnumLabel(st)}
                      </option>
                    ))}
                  </Select>
                  <Textarea
                    id="audit-review-rationale"
                    label="Review Rationale (min 10 characters)"
                    rows={3}
                    placeholder="Document your field verification observations or audit conclusion…"
                    value={rationale}
                    onChange={(e) => setRationale(e.target.value)}
                    required
                  />
                  <Textarea
                    id="audit-review-notes"
                    label="Investigation Notes (optional)"
                    rows={2}
                    value={investigationNotes}
                    onChange={(e) => setInvestigationNotes(e.target.value)}
                  />
                  <Textarea
                    id="audit-review-docs"
                    label="Requested Documentation (optional)"
                    rows={2}
                    value={requestedDocumentation}
                    onChange={(e) => setRequestedDocumentation(e.target.value)}
                  />
                  {submitFeedback && (
                    <div style={{ fontSize: '0.8rem', color: 'var(--us-color-deep-teal)' }}>
                      {submitFeedback}
                    </div>
                  )}
                  <Button
                    type="submit"
                    variant="primary"
                    size="sm"
                    leftIcon={<CheckCircle2 size={14} />}
                    disabled={submitting || rationale.trim().length < 10}
                  >
                    {submitting ? 'Saving Review…' : 'Submit Human Audit Review'}
                  </Button>
                </form>
              </CardBody>
            </Card>
          </div>

          {/* Recorded Human Reviews & Chronological Timeline */}
          <div className="us-grid-2">
            <Card>
              <CardHeader>
                <CardTitle>Human Review Ledger ({reviews.length})</CardTitle>
              </CardHeader>
              <CardBody>
                {reviews.length === 0 ? (
                  <EmptyState
                    icon={<FileSearch size={18} />}
                    title="No human audit reviews yet"
                    description="Submit a review above to record an official audit determination separate from the automated risk score."
                  />
                ) : (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                    {reviews.map((rev) => (
                      <div
                        key={rev.id}
                        style={{
                          padding: '12px',
                          borderRadius: '10px',
                          border: '1px solid var(--us-border)',
                          background: '#ffffff',
                        }}
                      >
                        <div style={{ display: 'flex', justifyContent: 'space-between', gap: '8px', flexWrap: 'wrap' }}>
                          <strong style={{ fontSize: '0.86rem' }}>
                            {rev.reviewer_name} ({formatEnumLabel(rev.reviewer_role)})
                          </strong>
                          <GovRiskBadge value={rev.review_status} />
                        </div>
                        <p style={{ margin: '6px 0 0', fontSize: '0.82rem' }}>{rev.rationale}</p>
                        {rev.investigation_notes && (
                          <p style={{ margin: '4px 0 0', fontSize: '0.78rem', color: 'var(--us-text-secondary)' }}>
                            Notes: {rev.investigation_notes}
                          </p>
                        )}
                        <div style={{ fontSize: '0.74rem', color: 'var(--us-text-muted)', marginTop: '6px' }}>
                          Recorded: {formatDateTimeReadable(rev.created_at)}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </CardBody>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Audit & Analytics Timeline</CardTitle>
              </CardHeader>
              <CardBody>
                {dossier.timeline?.events?.length === 0 ? (
                  <EmptyState
                    icon={<FileSearch size={18} />}
                    title="No timeline events"
                    description="Automated snapshots and human reviews appear chronologically here."
                  />
                ) : (
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                    {dossier.timeline.events.map((evt) => (
                      <div
                        key={evt.event_id}
                        style={{
                          padding: '10px 12px',
                          borderRadius: '8px',
                          border: '1px solid var(--us-border)',
                          background: 'var(--us-color-bg)',
                          fontSize: '0.8rem',
                        }}
                      >
                        <div style={{ display: 'flex', justifyContent: 'space-between', gap: '8px', flexWrap: 'wrap' }}>
                          <Badge variant={evt.actor_type === 'HUMAN_REVIEWER' ? 'teal' : 'neutral'}>
                            {evt.actor_type === 'HUMAN_REVIEWER' ? 'Human' : 'Automated'}
                          </Badge>
                          <span style={{ fontSize: '0.72rem', color: 'var(--us-text-secondary)' }}>
                            {formatDateTimeReadable(evt.timestamp)}
                          </span>
                        </div>
                        <div style={{ fontWeight: 700, marginTop: '4px' }}>{evt.title}</div>
                        <div style={{ color: 'var(--us-text-secondary)', marginTop: '2px' }}>
                          {evt.summary}
                        </div>
                      </div>
                    ))}
                  </div>
                )}
              </CardBody>
            </Card>
          </div>
        </>
      ) : (
        <Card>
          <CardBody>
            <EmptyState
              icon={<FileSearch size={20} />}
              title="No authorized project selected"
              description="Select an authorized project above or browse the Project Portfolio to open an ExplainAudit dossier."
              action={
                <Link to="/gov/projects">
                  <Button variant="secondary" size="sm">
                    Browse Projects
                  </Button>
                </Link>
              }
            />
          </CardBody>
        </Card>
      )}
    </div>
  );
}
