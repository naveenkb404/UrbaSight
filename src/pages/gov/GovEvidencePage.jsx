import React, { useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Camera, CheckCircle2, Eye, FileSearch, Play, Upload } from '../../components/Icons';
import {
  Badge,
  Button,
  Card,
  CardBody,
  CardHeader,
  CardTitle,
  Drawer,
  EmptyState,
  ErrorState,
  Input,
  Select,
  SkeletonCard,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableHeaderCell,
  TableRow,
  Textarea,
} from '../../components/ui';
import {
  GovDisclaimerBanner,
  GovPageHeader,
  GovProjectSelectorBar,
  GovRiskBadge,
} from '../../components/government/GovernmentPrimitives';
import { useAuthorizedProjects } from '../../components/government/govHelpers';
import {
  analyzeEvidenceItem,
  fetchEvidenceAnalysis,
  fetchEvidenceFileBlobUrl,
  fetchEvidenceReviewHistory,
  fetchProjectProgressComparison,
  fetchProjectVisionSummary,
  submitEvidenceReview,
  uploadProjectEvidence,
} from '../../api/evidenceClient';
import { formatDateTimeReadable, formatEnumLabel } from '../../utils/formatters';

const EVIDENCE_TYPES = [
  { value: 'progress_photo', label: 'Progress Photograph' },
  { value: 'construction_photo', label: 'Construction Photograph' },
  { value: 'infrastructure_photo', label: 'Infrastructure Photograph' },
  { value: 'before_photo', label: 'Before-Work Photograph' },
  { value: 'after_photo', label: 'After-Work Photograph' },
  { value: 'completion_photo', label: 'Completion Photograph' },
  { value: 'supporting_document', label: 'Supporting Document (PDF)' },
];

export function GovEvidencePage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const urlProjectId = searchParams.get('projectId') || '';

  const { projects, selectedId, setSelectedId, loading: projLoading } =
    useAuthorizedProjects(urlProjectId);

  const [visionSummary, setVisionSummary] = useState(null);
  const [comparison, setComparison] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [reloadKey, setReloadKey] = useState(0);

  // Upload state
  const [uploadFile, setUploadFile] = useState(null);
  const [evidenceType, setEvidenceType] = useState('progress_photo');
  const [title, setTitle] = useState('');
  const [notes, setNotes] = useState('');
  const [uploading, setUploading] = useState(false);
  const [uploadMessage, setUploadMessage] = useState('');

  // Selected evidence inspection / analysis / human review
  const [activeEvidence, setActiveEvidence] = useState(null);
  const [analysis, setAnalysis] = useState(null);
  const [reviews, setReviews] = useState([]);
  const [analyzingId, setAnalyzingId] = useState(null);
  const [reviewDecision, setReviewDecision] = useState('VERIFIED');
  const [reviewNotes, setReviewNotes] = useState('');
  const [submittingReview, setSubmittingReview] = useState(false);
  const [reviewFeedback, setReviewFeedback] = useState('');

  // Authorized Blob preview drawer (revoked on close/unmount)
  const [previewOpen, setPreviewOpen] = useState(false);
  const [previewBlobUrl, setPreviewBlobUrl] = useState('');
  const [previewMime, setPreviewMime] = useState('');
  const [previewFilename, setPreviewFilename] = useState('');
  const [previewError, setPreviewError] = useState('');

  useEffect(() => {
    return () => {
      if (previewBlobUrl) URL.revokeObjectURL(previewBlobUrl);
    };
  }, [previewBlobUrl]);

  useEffect(() => {
    if (!selectedId) return;
    let cancelled = false;
    Promise.all([
      fetchProjectVisionSummary(null, selectedId),
      fetchProjectProgressComparison(null, selectedId).catch(() => null),
    ])
      .then(([sumRes, compRes]) => {
        if (cancelled) return;
        setVisionSummary(sumRes);
        setComparison(compRes);
        setError('');
      })
      .catch((err) => {
        if (!cancelled) setError(err.message || 'Unable to load project evidence.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedId, reloadKey]);

  const handleSelectProject = (nextId) => {
    setLoading(Boolean(nextId));
    setSelectedId(nextId);
    setActiveEvidence(null);
    setAnalysis(null);
    setReviews([]);
    if (nextId) setSearchParams({ projectId: nextId });
  };

  const handleUploadSubmit = async (e) => {
    e.preventDefault();
    if (!selectedId || !uploadFile) return;
    setUploading(true);
    setUploadMessage('');
    try {
      await uploadProjectEvidence(null, selectedId, {
        file: uploadFile,
        evidenceType,
        title,
        notes,
      });
      setUploadFile(null);
      setTitle('');
      setNotes('');
      setUploadMessage('Evidence uploaded securely with SHA-256 checksum. Ready for VisionVerify analysis and human review.');
      setReloadKey((k) => k + 1);
    } catch (err) {
      setUploadMessage(`Upload failed: ${err.message}`);
    } finally {
      setUploading(false);
    }
  };

  const handleInspectEvidence = async (item) => {
    setActiveEvidence(item);
    setReviewFeedback('');
    setAnalysis(null);
    setReviews([]);
    const [anRes, revRes] = await Promise.allSettled([
      fetchEvidenceAnalysis(null, item.id),
      fetchEvidenceReviewHistory(null, item.id),
    ]);
    if (anRes.status === 'fulfilled') setAnalysis(anRes.value);
    if (revRes.status === 'fulfilled') setReviews(revRes.value || []);
  };

  const handleRunVisionAnalysis = async (item) => {
    setAnalyzingId(item.id);
    try {
      const res = await analyzeEvidenceItem(null, item.id);
      setActiveEvidence(item);
      setAnalysis(res);
      setReloadKey((k) => k + 1);
    } catch (err) {
      setReviewFeedback(err.message || 'VisionVerify analysis failed.');
    } finally {
      setAnalyzingId(null);
    }
  };

  const handleOpenPreview = async (item) => {
    if (previewBlobUrl) {
      URL.revokeObjectURL(previewBlobUrl);
      setPreviewBlobUrl('');
    }
    setPreviewFilename(item.original_filename);
    setPreviewError('');
    setPreviewOpen(true);
    try {
      const { url, mimeType } = await fetchEvidenceFileBlobUrl(null, item.id);
      setPreviewBlobUrl(url);
      setPreviewMime(mimeType || item.mime_type);
    } catch (err) {
      setPreviewError(err.message || 'Unable to retrieve authorized evidence file.');
    }
  };

  const handleClosePreview = () => {
    if (previewBlobUrl) {
      URL.revokeObjectURL(previewBlobUrl);
      setPreviewBlobUrl('');
    }
    setPreviewOpen(false);
  };

  const handleSubmitReview = async (e) => {
    e.preventDefault();
    if (!activeEvidence || reviewNotes.trim().length < 5) return;
    setSubmittingReview(true);
    setReviewFeedback('');
    try {
      await submitEvidenceReview(null, activeEvidence.id, {
        decision: reviewDecision,
        reviewNotes: reviewNotes.trim(),
      });
      setReviewNotes('');
      setReviewFeedback('Human verification decision recorded in audit history.');
      const revRes = await fetchEvidenceReviewHistory(null, activeEvidence.id);
      setReviews(revRes || []);
      setReloadKey((k) => k + 1);
    } catch (err) {
      setReviewFeedback(err.message || 'Failed to record review decision.');
    } finally {
      setSubmittingReview(false);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
      <GovPageHeader
        eyebrow="Intelligence Engine 4 · VisionVerify AI & Evidence Workflow"
        title="VisionVerify & Field Evidence"
        subtitle="Upload, inspect, analyze, and record authoritative human verification decisions for project photographs and supporting documents."
      />

      <GovDisclaimerBanner text="Automated VisionVerify analysis never automatically approves or rejects evidence. Human officer verification remains authoritative, all uploads preserve original SHA-256 checksums, and private files are streamed via authenticated Blob URLs only." />

      <GovProjectSelectorBar
        projects={projects}
        selectedProjectId={selectedId}
        onSelectProject={handleSelectProject}
        loading={projLoading}
        label="Manage Evidence for Authorized Project"
      />

      {loading ? (
        <SkeletonCard lines={5} />
      ) : error ? (
        <ErrorState title="Evidence Unavailable" description={error} />
      ) : selectedId && visionSummary ? (
        <>
          <div className="us-stat-grid">
            <Card>
              <CardBody style={{ padding: '16px' }}>
                <div className="us-metric-label">Total Evidence</div>
                <div style={{ fontSize: '1.5rem', fontWeight: 800 }}>
                  {visionSummary.total_evidence}
                </div>
                <div style={{ fontSize: '0.76rem', color: 'var(--us-text-secondary)' }}>
                  {visionSummary.analyzed_count} VisionVerify analyzed
                </div>
              </CardBody>
            </Card>
            <Card>
              <CardBody style={{ padding: '16px' }}>
                <div className="us-metric-label">Human Verified</div>
                <div style={{ fontSize: '1.5rem', fontWeight: 800 }}>
                  {visionSummary.verified_count}
                </div>
                <div style={{ fontSize: '0.76rem', color: 'var(--us-text-secondary)' }}>
                  {visionSummary.pending_review_count} pending human review
                </div>
              </CardBody>
            </Card>
            <Card>
              <CardBody style={{ padding: '16px' }}>
                <div className="us-metric-label">Duplicate / Low Quality Signals</div>
                <div style={{ fontSize: '1.5rem', fontWeight: 800 }}>
                  {visionSummary.duplicate_or_similar_count +
                    visionSummary.low_quality_or_unusable_count}
                </div>
                <div style={{ fontSize: '0.76rem', color: 'var(--us-text-secondary)' }}>
                  {visionSummary.duplicate_or_similar_count} duplicate ·{' '}
                  {visionSummary.low_quality_or_unusable_count} low quality
                </div>
              </CardBody>
            </Card>
            <Card>
              <CardBody style={{ padding: '16px' }}>
                <div className="us-metric-label">Progress Consistency</div>
                <div style={{ marginTop: '6px' }}>
                  <GovRiskBadge value={comparison?.consistency_status || 'INSUFFICIENT_EVIDENCE'} />
                </div>
                <div style={{ fontSize: '0.74rem', color: 'var(--us-text-secondary)', marginTop: '6px' }}>
                  Reported: {comparison?.reported_progress ?? '—'}%
                </div>
              </CardBody>
            </Card>
          </div>

          <div className="us-grid-2">
            {/* Upload Evidence Form */}
            <Card>
              <CardHeader>
                <CardTitle>Upload Field Evidence</CardTitle>
              </CardHeader>
              <CardBody>
                <form onSubmit={handleUploadSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                  <Select
                    id="ev-type-select"
                    label="Evidence Category"
                    value={evidenceType}
                    onChange={(e) => setEvidenceType(e.target.value)}
                  >
                    {EVIDENCE_TYPES.map((t) => (
                      <option key={t.value} value={t.value}>
                        {t.label}
                      </option>
                    ))}
                  </Select>
                  <Input
                    id="ev-title-input"
                    label="Evidence Title (optional)"
                    placeholder="e.g. Ward 14 culvert slab casting inspection"
                    value={title}
                    onChange={(e) => setTitle(e.target.value)}
                  />
                  <div>
                    <label
                      htmlFor="ev-file-input"
                      style={{ display: 'block', fontSize: '0.8rem', fontWeight: 600, marginBottom: '6px' }}
                    >
                      Image or PDF File
                    </label>
                    <input
                      id="ev-file-input"
                      type="file"
                      accept="image/jpeg,image/png,image/webp,application/pdf"
                      onChange={(e) => setUploadFile(e.target.files?.[0] || null)}
                      style={{ fontSize: '0.82rem', width: '100%' }}
                    />
                  </div>
                  <Textarea
                    id="ev-notes-input"
                    label="Field Observation Notes (optional)"
                    rows={2}
                    value={notes}
                    onChange={(e) => setNotes(e.target.value)}
                  />
                  {uploadMessage && (
                    <div style={{ fontSize: '0.8rem', color: 'var(--us-color-deep-teal)' }}>
                      {uploadMessage}
                    </div>
                  )}
                  <Button
                    type="submit"
                    variant="primary"
                    size="sm"
                    leftIcon={<Upload size={14} />}
                    disabled={!uploadFile || uploading}
                  >
                    {uploading ? 'Uploading & Hashing…' : 'Upload Evidence'}
                  </Button>
                </form>
              </CardBody>
            </Card>

            {/* Human Review & VisionVerify Detail */}
            <Card>
              <CardHeader>
                <div style={{ width: '100%', display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '8px' }}>
                  <CardTitle>
                    {activeEvidence
                      ? `Inspection: ${activeEvidence.original_filename}`
                      : 'Select an Evidence Item to Inspect or Review'}
                  </CardTitle>
                  <Link to={`/gov/audit/${selectedId}`}>
                    <Button variant="ghost" size="sm" leftIcon={<FileSearch size={14} />}>
                      ExplainAudit
                    </Button>
                  </Link>
                </div>
              </CardHeader>
              <CardBody style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
                {!activeEvidence ? (
                  <EmptyState
                    icon={<Camera size={18} />}
                    title="No evidence item selected"
                    description="Choose an item from the table below to inspect VisionVerify findings, preview securely, or record a human verification decision."
                  />
                ) : (
                  <>
                    <div style={{ fontSize: '0.76rem', fontFamily: 'var(--us-font-mono)', color: 'var(--us-text-secondary)', wordBreak: 'break-all' }}>
                      SHA-256: {activeEvidence.sha256_checksum}
                    </div>

                    {analysis ? (
                      <div
                        style={{
                          padding: '12px',
                          borderRadius: '10px',
                          border: '1px solid var(--us-border)',
                          background: 'var(--us-color-bg)',
                          fontSize: '0.8rem',
                        }}
                      >
                        <div style={{ display: 'flex', justifyContent: 'space-between', gap: '8px', flexWrap: 'wrap' }}>
                          <strong>VisionVerify Analysis ({analysis.pipeline_status})</strong>
                          <GovRiskBadge value={analysis.image_quality || 'NOT_APPLICABLE'} />
                        </div>
                        {analysis.quality_explanation && (
                          <p style={{ margin: '6px 0 0', color: 'var(--us-text-secondary)' }}>
                            {analysis.quality_explanation}
                          </p>
                        )}
                        {analysis.findings?.length > 0 && (
                          <ul style={{ margin: '8px 0 0', paddingLeft: '18px' }}>
                            {analysis.findings.map((f) => (
                              <li key={f.id}>
                                <strong>[{f.severity}] {f.title}:</strong> {f.explanation}
                              </li>
                            ))}
                          </ul>
                        )}
                      </div>
                    ) : (
                      <div style={{ fontSize: '0.8rem', color: 'var(--us-text-secondary)' }}>
                        VisionVerify pipeline has not been run on this item yet.
                      </div>
                    )}

                    <form onSubmit={handleSubmitReview} style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                      <Select
                        id="ev-review-decision"
                        label="Authoritative Human Review Decision"
                        value={reviewDecision}
                        onChange={(e) => setReviewDecision(e.target.value)}
                      >
                        <option value="VERIFIED">Verified</option>
                        <option value="NEEDS_FOLLOW_UP">Needs Follow-Up</option>
                        <option value="REJECTED">Rejected</option>
                      </Select>
                      <Textarea
                        id="ev-review-notes"
                        label="Reviewer Rationale (min 5 characters)"
                        rows={2}
                        value={reviewNotes}
                        onChange={(e) => setReviewNotes(e.target.value)}
                        required
                      />
                      {reviewFeedback && (
                        <div style={{ fontSize: '0.78rem', color: 'var(--us-color-deep-teal)' }}>
                          {reviewFeedback}
                        </div>
                      )}
                      <Button
                        type="submit"
                        variant="primary"
                        size="sm"
                        leftIcon={<CheckCircle2 size={14} />}
                        disabled={submittingReview || reviewNotes.trim().length < 5}
                      >
                        {submittingReview ? 'Recording Decision…' : 'Record Human Review'}
                      </Button>
                    </form>

                    {reviews.length > 0 && (
                      <div style={{ borderTop: '1px solid var(--us-border)', paddingTop: '10px' }}>
                        <div style={{ fontWeight: 700, fontSize: '0.8rem', marginBottom: '6px' }}>
                          Human Review History ({reviews.length})
                        </div>
                        {reviews.map((rev) => (
                          <div key={rev.id} style={{ fontSize: '0.78rem', marginBottom: '6px' }}>
                            <GovRiskBadge value={rev.decision} /> — {rev.review_notes}{' '}
                            <span style={{ color: 'var(--us-text-secondary)' }}>
                              ({formatDateTimeReadable(rev.reviewed_at)})
                            </span>
                          </div>
                        ))}
                      </div>
                    )}
                  </>
                )}
              </CardBody>
            </Card>
          </div>

          <Card>
            <CardHeader>
              <CardTitle>Project Evidence Ledger</CardTitle>
            </CardHeader>
            <CardBody style={{ padding: 0 }}>
              {visionSummary.evidence_items?.length === 0 ? (
                <div style={{ padding: '16px' }}>
                  <EmptyState
                    icon={<Camera size={18} />}
                    title="No evidence uploaded for this project"
                    description="Use the upload form above to submit progress photos or supporting PDFs."
                  />
                </div>
              ) : (
                <TableContainer>
                  <Table>
                    <TableHead>
                      <TableRow>
                        <TableHeaderCell>File & Type</TableHeaderCell>
                        <TableHeaderCell>Uploaded</TableHeaderCell>
                        <TableHeaderCell>Processing</TableHeaderCell>
                        <TableHeaderCell>Human Status</TableHeaderCell>
                        <TableHeaderCell>Actions</TableHeaderCell>
                      </TableRow>
                    </TableHead>
                    <TableBody>
                      {visionSummary.evidence_items.map((item) => (
                        <TableRow key={item.id}>
                          <TableCell>
                            <div style={{ fontWeight: 700, fontSize: '0.84rem' }}>
                              {item.title || item.original_filename}
                            </div>
                            <div style={{ fontSize: '0.74rem', color: 'var(--us-text-secondary)' }}>
                              {formatEnumLabel(item.evidence_type)} · {item.mime_type}
                            </div>
                          </TableCell>
                          <TableCell style={{ fontSize: '0.78rem' }}>
                            {formatDateTimeReadable(item.uploaded_at)}
                          </TableCell>
                          <TableCell>
                            <Badge variant="neutral">{formatEnumLabel(item.processing_status)}</Badge>
                          </TableCell>
                          <TableCell>
                            <GovRiskBadge value={item.verification_status} />
                          </TableCell>
                          <TableCell>
                            <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap' }}>
                              <Button
                                variant="ghost"
                                size="sm"
                                leftIcon={<Eye size={13} />}
                                onClick={() => handleOpenPreview(item)}
                              >
                                Preview
                              </Button>
                              <Button
                                variant="secondary"
                                size="sm"
                                leftIcon={<Play size={13} />}
                                disabled={analyzingId === item.id}
                                onClick={() => handleRunVisionAnalysis(item)}
                              >
                                {analyzingId === item.id ? 'Analyzing…' : 'Analyze'}
                              </Button>
                              <Button
                                variant="secondary"
                                size="sm"
                                onClick={() => handleInspectEvidence(item)}
                              >
                                Review
                              </Button>
                            </div>
                          </TableCell>
                        </TableRow>
                      ))}
                    </TableBody>
                  </Table>
                </TableContainer>
              )}
            </CardBody>
          </Card>
        </>
      ) : (
        <Card>
          <CardBody>
            <EmptyState
              icon={<Camera size={20} />}
              title="No authorized projects available"
              description="Select a project within your jurisdiction to manage field evidence."
            />
          </CardBody>
        </Card>
      )}

      <Drawer isOpen={previewOpen} onClose={handleClosePreview} title={`Authorized Preview — ${previewFilename}`}>
        {previewError ? (
          <ErrorState title="Preview unavailable" description={previewError} />
        ) : !previewBlobUrl ? (
          <SkeletonCard lines={4} />
        ) : previewMime.startsWith('image/') ? (
          <img
            src={previewBlobUrl}
            alt={previewFilename}
            style={{ maxWidth: '100%', borderRadius: '10px', border: '1px solid var(--us-border)' }}
          />
        ) : (
          <iframe
            src={previewBlobUrl}
            title={previewFilename}
            style={{ width: '100%', height: '70vh', border: '1px solid var(--us-border)', borderRadius: '10px' }}
          />
        )}
      </Drawer>
    </div>
  );
}
