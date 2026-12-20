import React from 'react';
import { Link } from 'react-router-dom';
import { ArrowRight, Info, ShieldAlert } from '../Icons';
import { Badge, Button, Card, CardBody, Select } from '../ui';
import { formatEnumLabel } from '../../utils/formatters';
import { getRiskVariant } from './govHelpers';

export function GovRiskBadge({ value, prefix = '' }) {
  if (!value) return <Badge variant="neutral">Not Assessed</Badge>;
  return (
    <Badge variant={getRiskVariant(value)}>
      {prefix ? `${prefix}: ` : ''}
      {formatEnumLabel(value)}
    </Badge>
  );
}

export function GovPageHeader({ eyebrow, title, subtitle, actions = null }) {
  return (
    <div
      style={{
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'flex-start',
        gap: '16px',
        flexWrap: 'wrap',
      }}
    >
      <div style={{ minWidth: 0, flex: '1 1 320px' }}>
        {eyebrow && <div className="us-section__eyebrow">{eyebrow}</div>}
        <h1 className="us-section__title" style={{ fontSize: '1.75rem' }}>
          {title}
        </h1>
        {subtitle && (
          <p className="us-section__subtitle" style={{ marginTop: '6px' }}>
            {subtitle}
          </p>
        )}
      </div>
      {actions && (
        <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap', alignItems: 'center' }}>
          {actions}
        </div>
      )}
    </div>
  );
}

export function GovDisclaimerBanner({ text }) {
  return (
    <div
      role="note"
      style={{
        display: 'flex',
        alignItems: 'flex-start',
        gap: '10px',
        padding: '12px 14px',
        borderRadius: '10px',
        background: 'var(--us-color-soft-mint)',
        border: '1px solid var(--us-color-mint-accent)',
        fontSize: '0.8rem',
        color: 'var(--us-color-deep-teal)',
        lineHeight: 1.5,
      }}
    >
      <Info size={16} style={{ flexShrink: 0, marginTop: '2px' }} />
      <span>{text}</span>
    </div>
  );
}

export function GovProjectSelectorBar({
  projects = [],
  selectedProjectId = '',
  onSelectProject,
  loading = false,
  label = 'Inspect Authorized Project',
}) {
  return (
    <Card>
      <CardBody
        style={{
          padding: '14px 16px',
          display: 'flex',
          alignItems: 'flex-end',
          justifyContent: 'space-between',
          gap: '12px',
          flexWrap: 'wrap',
        }}
      >
        <div style={{ flex: '1 1 300px', minWidth: '220px' }}>
          <Select
            id="gov-active-project-select"
            label={label}
            value={selectedProjectId ? String(selectedProjectId) : ''}
            onChange={(e) => onSelectProject(e.target.value)}
            disabled={loading || projects.length === 0}
          >
            {projects.length === 0 ? (
              <option value="">No authorized projects available</option>
            ) : (
              projects.map((p) => (
                <option key={p.id} value={String(p.id)}>
                  {p.project_code} — {p.project_name} ({p.district}, {p.state})
                </option>
              ))
            )}
          </Select>
        </div>

        {selectedProjectId && (
          <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
            <Link to={`/gov/projects/${selectedProjectId}`}>
              <Button variant="secondary" size="sm" rightIcon={<ArrowRight size={14} />}>
                Project Workspace
              </Button>
            </Link>
            <Link to={`/gov/audit/${selectedProjectId}`}>
              <Button variant="ghost" size="sm">
                ExplainAudit Dossier
              </Button>
            </Link>
          </div>
        )}
      </CardBody>
    </Card>
  );
}

export class GovEngineErrorBoundary extends React.Component {
  constructor(props) {
    super(props);
    this.state = { hasError: false, message: '' };
  }

  static getDerivedStateFromError(error) {
    return { hasError: true, message: error?.message || 'Unexpected rendering error.' };
  }

  render() {
    if (this.state.hasError) {
      return (
        <Card>
          <CardBody style={{ padding: '18px', display: 'flex', gap: '10px', alignItems: 'center' }}>
            <ShieldAlert size={18} style={{ color: 'var(--us-status-danger-text)' }} />
            <div>
              <div style={{ fontWeight: 700, fontSize: '0.9rem' }}>
                {this.props.title || 'Module unavailable'}
              </div>
              <div style={{ fontSize: '0.8rem', color: 'var(--us-text-secondary)' }}>
                {this.state.message}
              </div>
            </div>
          </CardBody>
        </Card>
      );
    }
    return this.props.children;
  }
}
