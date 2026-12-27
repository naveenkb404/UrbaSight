import React from 'react';
import { Badge } from '../ui';
import { formatLakhs } from '../../utils/formatters';

/**
 * Accessible financial comparison bar distinguishing recorded values
 * from calculated utilization and optional peer benchmark medians.
 */
export function FinancialComparisonBar({
  sanctionedAmount,
  expenditureAmount,
  remainingBudget,
  utilizationPct = null,
  peerMedianSanctioned = null,
}) {
  const sanctioned = Number(sanctionedAmount || 0);
  const expenditure = Number(expenditureAmount || 0);
  const peerMedian =
    peerMedianSanctioned !== null && peerMedianSanctioned !== undefined
      ? Number(peerMedianSanctioned)
      : null;

  const maxScale = Math.max(sanctioned, expenditure, peerMedian || 0, 1);
  const sanctionedPct = (sanctioned / maxScale) * 100;
  const expenditurePct = (expenditure / maxScale) * 100;
  const peerPct = peerMedian !== null ? (peerMedian / maxScale) * 100 : null;
  const isOverrun = sanctioned > 0 && expenditure > sanctioned;

  return (
    <div
      role="img"
      aria-label={`Recorded sanctioned budget ${formatLakhs(sanctioned)}, recorded expenditure ${formatLakhs(expenditure)}${
        utilizationPct !== null ? `, utilization ${utilizationPct}%` : ''
      }${peerMedian !== null ? `, category peer median ${formatLakhs(peerMedian)}` : ''}`}
      style={{
        padding: '14px',
        borderRadius: '10px',
        border: '1px solid var(--us-border)',
        background: '#ffffff',
        display: 'flex',
        flexDirection: 'column',
        gap: '10px',
      }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '8px' }}>
        <strong style={{ fontSize: '0.84rem' }}>Budget vs Expenditure Scale (₹ Lakhs)</strong>
        <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap' }}>
          <Badge variant="neutral">Recorded Values</Badge>
          {utilizationPct !== null && (
            <Badge variant={isOverrun ? 'danger' : 'teal'}>
              Utilization: {utilizationPct}%
            </Badge>
          )}
        </div>
      </div>

      {/* Recorded Sanctioned */}
      <div>
        <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.76rem', marginBottom: '4px' }}>
          <span>Sanctioned Budget (Recorded)</span>
          <strong style={{ fontFamily: 'var(--us-font-mono)' }}>{formatLakhs(sanctioned)}</strong>
        </div>
        <div style={{ height: '10px', borderRadius: '6px', background: 'var(--us-color-surface-subtle)', overflow: 'hidden' }}>
          <div style={{ width: `${sanctionedPct}%`, height: '100%', background: 'linear-gradient(90deg, #23877f 0%, #3fb8ae 100%)' }} />
        </div>
      </div>

      {/* Recorded Expenditure */}
      <div>
        <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.76rem', marginBottom: '4px' }}>
          <span>Reported Expenditure (Recorded)</span>
          <strong style={{ fontFamily: 'var(--us-font-mono)' }}>{formatLakhs(expenditure)}</strong>
        </div>
        <div style={{ height: '10px', borderRadius: '6px', background: 'var(--us-color-surface-subtle)', overflow: 'hidden' }}>
          <div
            style={{
              width: `${expenditurePct}%`,
              height: '100%',
              background: isOverrun ? '#dc2626' : 'linear-gradient(90deg, #4bc4b8 0%, #86cdee 100%)',
            }}
          />
        </div>
      </div>

      {/* Optional Peer Median Benchmark */}
      {peerPct !== null && (
        <div>
          <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.76rem', marginBottom: '4px' }}>
            <span style={{ color: 'var(--us-text-secondary)' }}>
              Same-Category Peer Median (Benchmark)
            </span>
            <strong style={{ fontFamily: 'var(--us-font-mono)', color: 'var(--us-text-secondary)' }}>
              {formatLakhs(peerMedian)}
            </strong>
          </div>
          <div style={{ height: '8px', borderRadius: '6px', background: 'var(--us-color-surface-subtle)', overflow: 'hidden' }}>
            <div style={{ width: `${peerPct}%`, height: '100%', background: '#64748b' }} />
          </div>
        </div>
      )}

      <div style={{ fontSize: '0.74rem', color: 'var(--us-text-secondary)' }}>
        Remaining Balance: <strong>{formatLakhs(remainingBudget)}</strong> (zero-based scale; no truncated axes)
      </div>
    </div>
  );
}

/**
 * Accessible progress comparison bar distinguishing reported completion from expected schedule.
 */
export function ProgressVarianceBar({
  reportedProgress,
  expectedProgress = null,
  progressGap = null,
}) {
  const reported = Math.min(100, Math.max(0, Number(reportedProgress || 0)));
  const expected =
    expectedProgress !== null && expectedProgress !== undefined
      ? Math.min(100, Math.max(0, Number(expectedProgress)))
      : null;

  return (
    <div
      role="img"
      aria-label={`Reported physical progress ${reported}%${
        expected !== null ? ` versus expected schedule progress ${expected}%` : '; expected progress unavailable'
      }`}
      style={{
        padding: '14px',
        borderRadius: '10px',
        border: '1px solid var(--us-border)',
        background: '#ffffff',
        display: 'flex',
        flexDirection: 'column',
        gap: '10px',
      }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '8px' }}>
        <strong style={{ fontSize: '0.84rem' }}>Physical Progress vs Schedule Timeline (0–100%)</strong>
        {progressGap !== null && progressGap !== undefined ? (
          <Badge variant={Number(progressGap) < -15 ? 'danger' : Number(progressGap) < 0 ? 'warning' : 'success'}>
            Variance: {progressGap}%
          </Badge>
        ) : (
          <Badge variant="neutral">Schedule Baseline Unavailable</Badge>
        )}
      </div>

      <div>
        <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.76rem', marginBottom: '4px' }}>
          <span>Reported Physical Progress (Recorded)</span>
          <strong style={{ fontFamily: 'var(--us-font-mono)' }}>{reported}%</strong>
        </div>
        <div style={{ height: '10px', borderRadius: '6px', background: 'var(--us-color-surface-subtle)', overflow: 'hidden' }}>
          <div style={{ width: `${reported}%`, height: '100%', background: 'linear-gradient(90deg, #4bc4b8 0%, #86cdee 100%)' }} />
        </div>
      </div>

      <div>
        <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.76rem', marginBottom: '4px' }}>
          <span style={{ color: 'var(--us-text-secondary)' }}>Expected Timeline Progress (Backend Computed)</span>
          <strong style={{ fontFamily: 'var(--us-font-mono)', color: 'var(--us-text-secondary)' }}>
            {expected !== null ? `${expected}%` : 'Not Available'}
          </strong>
        </div>
        {expected !== null ? (
          <div style={{ height: '10px', borderRadius: '6px', background: 'var(--us-color-surface-subtle)', overflow: 'hidden' }}>
            <div style={{ width: `${expected}%`, height: '100%', background: '#64748b' }} />
          </div>
        ) : (
          <div style={{ fontSize: '0.74rem', color: 'var(--us-text-muted)' }}>
            Missing start or expected completion dates — baseline progress is not fabricated.
          </div>
        )}
      </div>
    </div>
  );
}

/**
 * Horizontal 0–100 bar visualization of all six rf-v1.0 Risk Fusion dimensions.
 * Strictly renders backend scores without recalculating any weights or formulas.
 */
export function RiskDimensionChart({ dimensions = [] }) {
  if (!dimensions || dimensions.length === 0) return null;

  return (
    <div
      role="img"
      aria-label="Risk Fusion six-dimension breakdown on a 0 to 100 scale"
      style={{
        padding: '14px',
        borderRadius: '10px',
        border: '1px solid var(--us-border)',
        background: '#ffffff',
        display: 'flex',
        flexDirection: 'column',
        gap: '10px',
      }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '8px' }}>
        <strong style={{ fontSize: '0.84rem' }}>rf-v1.0 Dimension Scores (0–100 Scale)</strong>
        <span style={{ fontSize: '0.72rem', color: 'var(--us-text-secondary)' }}>
          Unavailable dimensions are explicitly separated from zero scores
        </span>
      </div>

      <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
        {dimensions.map((dim) => {
          const isAvail = dim.available && dim.raw_score !== null && dim.raw_score !== undefined;
          const score = isAvail ? Math.min(100, Math.max(0, Number(dim.raw_score))) : 0;
          const barColor =
            score >= 70 ? '#dc2626' : score >= 45 ? '#d97706' : '#3fb8ae';

          return (
            <div key={dim.dimension}>
              <div
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  gap: '8px',
                  fontSize: '0.76rem',
                  marginBottom: '3px',
                  flexWrap: 'wrap',
                }}
              >
                <span style={{ fontWeight: 600 }}>
                  {dim.label}{' '}
                  <span style={{ color: 'var(--us-text-muted)', fontWeight: 400 }}>
                    (wt {dim.configured_weight_pct}%
                    {dim.effective_weight_pct !== null ? ` → eff ${dim.effective_weight_pct}%` : ''})
                  </span>
                </span>
                <span style={{ fontFamily: 'var(--us-font-mono)', fontWeight: 700 }}>
                  {isAvail ? `${score}/100` : 'Unavailable'}
                </span>
              </div>
              {isAvail ? (
                <div
                  style={{
                    height: '8px',
                    borderRadius: '6px',
                    background: 'var(--us-color-surface-subtle)',
                    overflow: 'hidden',
                  }}
                >
                  <div style={{ width: `${score}%`, height: '100%', background: barColor }} />
                </div>
              ) : (
                <div
                  style={{
                    height: '8px',
                    borderRadius: '6px',
                    background:
                      'repeating-linear-gradient(45deg, #f1f5f9, #f1f5f9 6px, #e2e8f0 6px, #e2e8f0 12px)',
                  }}
                />
              )}
            </div>
          );
        })}
      </div>
    </div>
  );
}

/**
 * Responsive zero-based SVG column chart for GeoTemporal temporal activity buckets.
 */
export function TemporalActivityChart({ buckets = [], granularity = 'monthly' }) {
  if (!buckets || buckets.length === 0) return null;
  const recent = buckets.slice(-12);
  const maxVal = Math.max(
    ...recent.map((b) =>
      Math.max(b.started_count || 0, b.expected_completion_count || 0, b.delayed_or_overdue_count || 0)
    ),
    1
  );

  return (
    <div
      role="img"
      aria-label={`Temporal project activity (${granularity}) across ${recent.length} periods`}
      style={{
        padding: '14px',
        borderRadius: '10px',
        border: '1px solid var(--us-border)',
        background: '#ffffff',
        display: 'flex',
        flexDirection: 'column',
        gap: '10px',
      }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '8px' }}>
        <strong style={{ fontSize: '0.84rem' }}>
          Temporal Activity Overview ({granularity}, count of projects)
        </strong>
        <div style={{ display: 'flex', gap: '10px', fontSize: '0.72rem', color: 'var(--us-text-secondary)', flexWrap: 'wrap' }}>
          <span>
            <span style={{ display: 'inline-block', width: '9px', height: '9px', borderRadius: '2px', background: '#3fb8ae', marginRight: '4px' }} />
            Started
          </span>
          <span>
            <span style={{ display: 'inline-block', width: '9px', height: '9px', borderRadius: '2px', background: '#64748b', marginRight: '4px' }} />
            Expected Completion
          </span>
          <span>
            <span style={{ display: 'inline-block', width: '9px', height: '9px', borderRadius: '2px', background: '#d97706', marginRight: '4px' }} />
            Delayed/Overdue
          </span>
        </div>
      </div>

      <div style={{ overflowX: 'auto' }}>
        <div
          style={{
            display: 'flex',
            alignItems: 'flex-end',
            gap: '12px',
            minHeight: '128px',
            paddingTop: '12px',
            borderBottom: '1px solid var(--us-border)',
          }}
        >
          {recent.map((b) => {
            const hStart = Math.round(((b.started_count || 0) / maxVal) * 96);
            const hExp = Math.round(((b.expected_completion_count || 0) / maxVal) * 96);
            const hDelay = Math.round(((b.delayed_or_overdue_count || 0) / maxVal) * 96);
            return (
              <div
                key={b.period}
                style={{
                  flex: '1 0 56px',
                  display: 'flex',
                  flexDirection: 'column',
                  alignItems: 'center',
                  gap: '6px',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'flex-end', gap: '3px', height: '98px' }}>
                  <div
                    title={`Started: ${b.started_count}`}
                    style={{ width: '10px', height: `${Math.max(2, hStart)}px`, background: 'linear-gradient(180deg, #7fd5ca 0%, #3fb8ae 100%)', borderRadius: '3px 3px 0 0' }}
                  />
                  <div
                    title={`Expected completion: ${b.expected_completion_count}`}
                    style={{ width: '10px', height: `${Math.max(2, hExp)}px`, background: '#64748b', borderRadius: '3px 3px 0 0' }}
                  />
                  <div
                    title={`Delayed/Overdue: ${b.delayed_or_overdue_count}`}
                    style={{ width: '10px', height: `${Math.max(2, hDelay)}px`, background: '#d97706', borderRadius: '3px 3px 0 0' }}
                  />
                </div>
                <span style={{ fontSize: '0.68rem', fontFamily: 'var(--us-font-mono)', color: 'var(--us-text-secondary)' }}>
                  {b.period}
                </span>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
