import React from 'react';

/**
 * Reusable UrbaSight Button primitive.
 * Variants: primary | secondary | mint | ghost | danger
 * Sizes: sm | md | lg
 */
export const Button = ({
  children,
  variant = 'primary',
  size = 'md',
  fullWidth = false,
  loading = false,
  disabled = false,
  type = 'button',
  className = '',
  leftIcon = null,
  rightIcon = null,
  ...rest
}) => {
  const classes = [
    'us-btn',
    `us-btn--${variant}`,
    `us-btn--${size}`,
    fullWidth ? 'us-btn--full' : '',
    className,
  ]
    .filter(Boolean)
    .join(' ');

  return (
    <button
      type={type}
      className={classes}
      disabled={disabled || loading}
      aria-busy={loading || undefined}
      {...rest}
    >
      {leftIcon}
      <span>{loading ? 'Loading...' : children}</span>
      {rightIcon}
    </button>
  );
};
