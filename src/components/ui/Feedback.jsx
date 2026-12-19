import React from 'react';
import { AlertCircle, Info, RefreshCw } from '../Icons';
import { Button } from './Button';

export const Skeleton = ({ width = '100%', height = '16px', className = '', style = {} }) => (
  <span
    className={`us-skeleton ${className}`.trim()}
    style={{ width, height, ...style }}
    aria-hidden="true"
  />
);

export const SkeletonCard = ({ lines = 3, className = '' }) => (
  <div className={`us-card ${className}`.trim()} aria-busy="true" aria-label="Loading content">
    <div className="us-card__body" style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
      <Skeleton width="45%" height="18px" />
      {Array.from({ length: lines }).map((_, idx) => (
        <Skeleton key={idx} width={idx === lines - 1 ? '65%' : '100%'} height="13px" />
      ))}
    </div>
  </div>
);

export const EmptyState = ({
  icon = null,
  title = 'Nothing to display yet',
  description = '',
  action = null,
  className = '',
}) => (
  <div className={`us-state-box ${className}`.trim()}>
    <div className="us-state-box__icon" aria-hidden="true">
      {icon || <Info size={20} />}
    </div>
    <h3 className="us-state-box__title">{title}</h3>
    {description && <p className="us-state-box__desc">{description}</p>}
    {action && <div>{action}</div>}
  </div>
);

export const ErrorState = ({
  title = 'Unable to load data',
  description = 'An unexpected error occurred while contacting the UrbaSight service.',
  onRetry = null,
  retryLabel = 'Try Again',
  className = '',
}) => (
  <div className={`us-state-box us-state-box--error ${className}`.trim()} role="alert">
    <div className="us-state-box__icon" aria-hidden="true">
      <AlertCircle size={20} />
    </div>
    <h3 className="us-state-box__title">{title}</h3>
    {description && <p className="us-state-box__desc">{description}</p>}
    {onRetry && (
      <Button variant="secondary" size="sm" onClick={onRetry} leftIcon={<RefreshCw size={14} />}>
        {retryLabel}
      </Button>
    )}
  </div>
);
