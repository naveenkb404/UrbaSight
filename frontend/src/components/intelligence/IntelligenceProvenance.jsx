import React from 'react';
import { Info, ShieldCheck } from '../Icons';
import { Badge } from '../ui';
import { formatDateTimeReadable, formatEnumLabel } from '../../utils/formatters';

const EPISTEMIC_SOURCE_CONFIG = {
  RECORDED_FACT: { label: 'Recorded Fact', variant: 'neutral' },
  AUTOMATED_SIGNAL: { label: 'Automated Statistical Signal', variant: 'warning' },
  AI_EXPLANATION: { label: 'Deterministic Explanation', variant: 'teal' },
  INVESTIGATION_RECOMMENDATION: { label: 'Investigation Recommendation', variant: 'mint' },
  HUMAN_REVIEWED: { label: 'Human-Reviewed Finding', variant: 'success' },
  ADMIN_DECISION: { label: 'Confirmed Administrative Decision', variant: 'teal' },
};

/**
 * Clearly distinguishes recorded facts, automated analytical signals, explanations,
 * recommendations, human reviews, and administrative decisions.
 */
export function FindingSourceBadge({ kind = 'AUTOMATED_SIGNAL', engine = '' }) {
  const cfg = EPISTEMIC_SOURCE_CONFIG[kind] || EPISTEMIC_SOURCE_CONFIG.AUTOMATED_SIGNAL;
  return (
    <Badge variant={cfg.variant} style={{ display: 'inline-flex', alignItems: 'center', gap: '4px' }}>
      <span>{cfg.label}</span>
      {engine ? <span style={{ opacity: 0.85 }}>· {engine}</span> : null}
    </Badge>
  );
}

/**
 * Displays backend-supplied provenance metadata for an intelligence assessment.
 * Never fabricates omitted fields; displays 'Not Available' / 'Not Yet Assessed' honestly.
 */
export function AssessmentMetadata({
  sourceEngine,
  assessmentId = null,
  version = null,
  evaluatedAt = null,
  projectCode = null,
  originKind = 'AUTOMATED_SIGNAL',
}) {
  const items = [
    { label: 'Source Engine', value: sourceEngine || 'Not Available' },
    { label: 'Assessment Ref', value: assessmentId || 'Not Available', mono: true },
    { label: 'Version', value: version || 'Not Available', mono: true },
    {
      label: 'Evaluated',
      value: evaluatedAt ? formatDateTimeReadable(evaluatedAt) : 'Not Yet Assessed',
    },
    ...(projectCode ? [{ label: 'Project Ref', value: projectCode, mono: true }] : []),
  ];

  return (
    <div
      aria-label="Assessment provenance metadata"
      style={{
        padding: '10px 12px',
        borderRadius: '10px',
        border: '1px solid var(--us-border)',
        background: 'var(--us-color-bg)',
        display: 'flex',
        flexDirection: 'column',
        gap: '8px',
      }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
        <span
          style={{
            fontSize: '0.7rem',
            fontWeight: 700,
            textTransform: 'uppercase',
            letterSpacing: '0.06em',
            color: 'var(--us-text-secondary)',
          }}
        >
          Assessment Provenance
        </span>
        <FindingSourceBadge kind={originKind} />
      </div>
      <dl
        style={{
          margin: 0,
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(135px, 1fr))',
          gap: '8px 14px',
          fontSize: '0.76rem',
        }}
      >
        {items.map((item) => (
          <div key={item.label}>
            <dt style={{ color: 'var(--us-text-muted)', fontSize: '0.68rem', fontWeight: 600 }}>
              {item.label}
            </dt>
            <dd
              style={{
                margin: '2px 0 0',
                fontWeight: 600,
                color: 'var(--us-text-primary)',
                fontFamily: item.mono ? 'var(--us-font-mono)' : 'inherit',
                wordBreak: 'break-word',
              }}
            >
              {item.value}
            </dd>
          </div>
        ))}
      </dl>
    </div>
  );
}

/**
 * Displays backend supporting data references traceably without manufacturing links.
 */
export function EvidenceReferenceList({ references = null, title = 'Supporting Data References' }) {
  if (!references || typeof references !== 'object') {
    return (
      <div style={{ fontSize: '0.78rem', color: 'var(--us-text-secondary)' }}>
        {title}: Not Available
      </div>
    );
  }
  const entries = Object.entries(references).filter(
    ([, val]) => val !== undefined && val !== null && val !== ''
  );
  if (entries.length === 0) {
    return (
      <div style={{ fontSize: '0.78rem', color: 'var(--us-text-secondary)' }}>
        {title}: Not Available
      </div>
    );
  }

  return (
    <div
      style={{
        padding: '10px 12px',
        borderRadius: '10px',
        border: '1px solid var(--us-border)',
        background: '#ffffff',
      }}
    >
      <div
        style={{
          fontSize: '0.72rem',
          fontWeight: 700,
          textTransform: 'uppercase',
          letterSpacing: '0.05em',
          color: 'var(--us-text-secondary)',
          marginBottom: '6px',
        }}
      >
        {title}
      </div>
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '6px' }}>
        {entries.map(([key, val]) => (
          <span
            key={key}
            style={{
              padding: '3px 8px',
              borderRadius: '6px',
              background: 'var(--us-color-bg)',
              border: '1px solid var(--us-border)',
              fontSize: '0.73rem',
            }}
          >
            <span style={{ color: 'var(--us-text-secondary)' }}>{formatEnumLabel(key)}: </span>
            <strong style={{ fontFamily: 'var(--us-font-mono)', fontSize: '0.71rem' }}>
              {typeof val === 'object' ? JSON.stringify(val) : String(val)}
            </strong>
          </span>
        ))}
      </div>
    </div>
  );
}

/**
 * Displays authoritative human review status separately from automated risk signals.
 */
export function HumanReviewStatus({ status = null, reviewerName = null, reviewedAt = null }) {
  if (!status) {
    return (
      <div style={{ display: 'inline-flex', alignItems: 'center', gap: '6px', fontSize: '0.78rem' }}>
        <Badge variant="neutral">Human Review: Not Yet Reviewed</Badge>
      </div>
    );
  }
  const norm = String(status).toUpperCase();
  const variant =
    norm === 'VERIFIED' || norm === 'REVIEWED' || norm === 'CLOSED'
      ? 'success'
      : norm === 'REJECTED'
        ? 'danger'
        : 'warning';

  return (
    <div
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        gap: '8px',
        flexWrap: 'wrap',
        fontSize: '0.78rem',
      }}
    >
      <Badge variant={variant} style={{ display: 'inline-flex', alignItems: 'center', gap: '4px' }}>
        <ShieldCheck size={12} />
        <span>Human Review: {formatEnumLabel(status)}</span>
      </Badge>
      {reviewerName && (
        <span style={{ color: 'var(--us-text-secondary)' }}>by {reviewerName}</span>
      )}
      {reviewedAt && (
        <span style={{ color: 'var(--us-text-muted)' }}>({formatDateTimeReadable(reviewedAt)})</span>
      )}
    </div>
  );
}

/**
 * Accessible numeric + visual confidence and data coverage indicator.
 */
export function ConfidenceIndicator({
  label = 'Assessment Confidence',
  score = null,
  level = null,
  coveragePct = null,
}) {
  const numericScore = score !== null && score !== undefined ? Math.min(100, Math.max(0, Number(score))) : null;
  const numericCoverage =
    coveragePct !== null && coveragePct !== undefined
      ? Math.min(100, Math.max(0, Number(coveragePct)))
      : null;

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          gap: '8px',
          fontSize: '0.78rem',
        }}
      >
        <span style={{ fontWeight: 600, color: 'var(--us-text-secondary)' }}>{label}</span>
        <span style={{ fontWeight: 700, fontFamily: 'var(--us-font-mono)' }}>
          {numericScore !== null
            ? `${level ? `${formatEnumLabel(level)} · ` : ''}${numericScore.toFixed(1)}%`
            : 'Not Available'}
        </span>
      </div>
      {numericScore !== null && (
        <div
          role="progressbar"
          aria-label={label}
          aria-valuenow={Math.round(numericScore)}
          aria-valuemin={0}
          aria-valuemax={100}
          style={{
            height: '7px',
            borderRadius: '999px',
            background: 'var(--us-color-surface-subtle)',
            overflow: 'hidden',
          }}
        >
          <div
            style={{
              width: `${numericScore}%`,
              height: '100%',
              background:
                numericScore >= 75
                  ? 'var(--us-status-success-dot)'
                  : numericScore >= 45
                    ? 'var(--us-color-civic-teal)'
                    : 'var(--us-status-warning-dot)',
            }}
          />
        </div>
      )}
      {numericCoverage !== null && (
        <div style={{ fontSize: '0.72rem', color: 'var(--us-text-secondary)' }}>
          Engine Data Coverage: <strong>{numericCoverage}%</strong> (missing dimensions are disclosed
          rather than interpolated)
        </div>
      )}
    </div>
  );
}

/**
 * Explicit disclosure distinguishing missing/unavailable data from low-risk or failed results.
 */
export function DataAvailabilityNotice({
  statusLabel = 'Insufficient Data',
  message,
  tone = 'neutral',
}) {
  const styles =
    tone === 'warning'
      ? {
          bg: 'var(--us-status-warning-bg)',
          border: 'var(--us-status-warning-border)',
          text: 'var(--us-status-warning-text)',
        }
      : {
          bg: 'var(--us-status-neutral-bg)',
          border: 'var(--us-status-neutral-border)',
          text: 'var(--us-status-neutral-text)',
        };

  return (
    <div
      role="status"
      style={{
        display: 'flex',
        alignItems: 'flex-start',
        gap: '8px',
        padding: '10px 12px',
        borderRadius: '10px',
        background: styles.bg,
        border: `1px solid ${styles.border}`,
        color: styles.text,
        fontSize: '0.78rem',
        lineHeight: 1.45,
      }}
    >
      <Info size={15} style={{ flexShrink: 0, marginTop: '2px' }} />
      <div>
        <strong>{statusLabel}:</strong> {message}
      </div>
    </div>
  );
}
