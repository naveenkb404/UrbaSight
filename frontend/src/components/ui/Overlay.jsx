import React, { useEffect, useState } from 'react';
import { X } from '../Icons';
import { Button } from './Button';

export const Dialog = ({
  isOpen,
  onClose,
  title,
  description,
  children,
  footer = null,
  className = '',
}) => {
  useEffect(() => {
    if (!isOpen) return undefined;
    const onKey = (e) => {
      if (e.key === 'Escape' && onClose) onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  return (
    <div
      className="us-overlay-backdrop"
      role="dialog"
      aria-modal="true"
      aria-label={title || 'Dialog'}
      onClick={onClose}
    >
      <div className={`us-dialog ${className}`.trim()} onClick={(e) => e.stopPropagation()}>
        <div className="us-overlay__header">
          <div>
            {title && <h2 className="us-card__title">{title}</h2>}
            {description && <p className="us-card__description">{description}</p>}
          </div>
          {onClose && (
            <Button variant="ghost" size="sm" onClick={onClose} aria-label="Close dialog">
              <X size={16} />
            </Button>
          )}
        </div>
        <div className="us-overlay__body">{children}</div>
        {footer && <div className="us-overlay__footer">{footer}</div>}
      </div>
    </div>
  );
};

export const Drawer = ({
  isOpen,
  onClose,
  title,
  description,
  children,
  footer = null,
  className = '',
}) => {
  useEffect(() => {
    if (!isOpen) return undefined;
    const onKey = (e) => {
      if (e.key === 'Escape' && onClose) onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  return (
    <div
      className="us-drawer-backdrop"
      role="dialog"
      aria-modal="true"
      aria-label={title || 'Drawer'}
      onClick={onClose}
    >
      <aside className={`us-drawer ${className}`.trim()} onClick={(e) => e.stopPropagation()}>
        <div className="us-overlay__header">
          <div>
            {title && <h2 className="us-card__title">{title}</h2>}
            {description && <p className="us-card__description">{description}</p>}
          </div>
          {onClose && (
            <Button variant="ghost" size="sm" onClick={onClose} aria-label="Close drawer">
              <X size={16} />
            </Button>
          )}
        </div>
        <div className="us-overlay__body">{children}</div>
        {footer && <div className="us-overlay__footer">{footer}</div>}
      </aside>
    </div>
  );
};

export const Tooltip = ({ content, children, className = '' }) => {
  const [visible, setVisible] = useState(false);

  return (
    <span
      className={`us-tooltip-wrap ${className}`.trim()}
      onMouseEnter={() => setVisible(true)}
      onMouseLeave={() => setVisible(false)}
      onFocus={() => setVisible(true)}
      onBlur={() => setVisible(false)}
    >
      {children}
      {visible && content && (
        <span className="us-tooltip" role="tooltip">
          {content}
        </span>
      )}
    </span>
  );
};
