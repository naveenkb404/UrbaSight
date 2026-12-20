import React from 'react';

/**
 * Semantic Badge primitive.
 * Variants: teal | mint | success | warning | danger | info | neutral
 */
export const Badge = ({ children, variant = 'teal', className = '', ...rest }) => (
  <span className={`us-badge us-badge--${variant} ${className}`.trim()} {...rest}>
    {children}
  </span>
);

/**
 * StatusIndicator pairs a semantic colored dot with concise status text.
 * Tone: success | warning | danger | info | neutral
 */
export const StatusIndicator = ({ label, tone = 'neutral', className = '', ...rest }) => (
  <span className={`us-badge us-badge--${tone} ${className}`.trim()} {...rest}>
    <span className={`us-status-dot us-status-dot--${tone}`} aria-hidden="true" />
    <span>{label}</span>
  </span>
);
