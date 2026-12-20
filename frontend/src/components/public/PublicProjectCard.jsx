import React, { useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowRight, Bookmark, MapPin } from '../Icons';
import { Badge, StatusIndicator } from '../ui';
import { useAuth } from '../../context/useAuth';
import { formatCurrencyINR, getStatusTone } from '../../utils/formatters';

export function PublicProjectCard({ project, onSaveToggled }) {
  const navigate = useNavigate();
  const { isAuthenticated, savedProjectIds, toggleSaveProject } = useAuth();
  const [saving, setSaving] = useState(false);

  const isSaved = savedProjectIds.has(project.id);
  const progress = Math.min(100, Math.max(0, Number(project.reported_progress || 0)));
  const locationParts = [project.city || project.local_area, project.district, project.state]
    .filter(Boolean)
    .join(', ');

  const handleBookmarkClick = async (e) => {
    e.preventDefault();
    e.stopPropagation();
    if (!isAuthenticated) {
      navigate('/login', {
        state: {
          from: { pathname: `/projects/${project.id}` },
          notice: 'Sign in with a citizen account to bookmark projects to your watchlist.',
        },
      });
      return;
    }
    setSaving(true);
    try {
      const nextSaved = await toggleSaveProject(project.id);
      if (onSaveToggled) onSaveToggled(project.id, nextSaved);
    } catch {
      // Errors are surfaced cleanly by parent contexts if needed
    } finally {
      setSaving(false);
    }
  };

  return (
    <article className="us-project-card">
      <div className="us-project-card__top">
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px', alignItems: 'center' }}>
          <Badge variant="mint">{project.project_category}</Badge>
          <StatusIndicator
            label={project.project_status || 'Sanctioned'}
            tone={getStatusTone(project.project_status)}
          />
        </div>
        <button
          type="button"
          className={`us-bookmark-btn ${isSaved ? 'us-bookmark-btn--saved' : ''}`}
          onClick={handleBookmarkClick}
          disabled={saving}
          aria-label={isSaved ? 'Remove from saved projects' : 'Save project to watchlist'}
          title={isSaved ? 'Saved in your watchlist' : 'Save project'}
        >
          <Bookmark size={16} filled={isSaved} />
        </button>
      </div>

      <div className="us-project-card__body">
        <div>
          <div className="us-project-card__code">{project.project_code}</div>
          <h3 className="us-project-card__title">
            <Link to={`/projects/${project.id}`}>{project.project_name}</Link>
          </h3>
        </div>

        <div className="us-project-card__location">
          <MapPin size={14} />
          <span>{locationParts || project.project_location}</span>
        </div>

        <div>
          <div
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              fontSize: '0.8rem',
              marginBottom: '6px',
            }}
          >
            <span style={{ color: 'var(--us-text-secondary)' }}>Reported Progress</span>
            <strong style={{ fontVariantNumeric: 'tabular-nums' }}>{progress.toFixed(0)}%</strong>
          </div>
          <div
            className="us-progress-bar"
            role="progressbar"
            aria-valuenow={Math.round(progress)}
            aria-valuemin={0}
            aria-valuemax={100}
            aria-label={`${project.project_name} reported progress`}
          >
            <div className="us-progress-bar__fill" style={{ width: `${progress}%` }} />
          </div>
        </div>

        <div className="us-project-card__metrics">
          <div>
            <div className="us-metric-label">Sanctioned</div>
            <div className="us-metric-value">{formatCurrencyINR(project.sanctioned_amount)}</div>
          </div>
          <div>
            <div className="us-metric-label">Expenditure</div>
            <div className="us-metric-value">{formatCurrencyINR(project.expenditure_amount)}</div>
          </div>
        </div>
      </div>

      <div className="us-project-card__footer">
        <span style={{ fontSize: '0.78rem', color: 'var(--us-text-secondary)' }}>
          {project.implementing_authority || 'Public Authority'}
        </span>
        <Link
          to={`/projects/${project.id}`}
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: '5px',
            fontSize: '0.84rem',
            fontWeight: 600,
            color: 'var(--us-color-deep-teal)',
          }}
        >
          <span>View Details</span>
          <ArrowRight size={14} />
        </Link>
      </div>
    </article>
  );
}
