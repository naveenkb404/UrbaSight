import React from 'react';
import { ChevronRight } from '../Icons';

export const PageContainer = ({ children, fluid = false, className = '', ...rest }) => (
  <div
    className={`us-page-container ${fluid ? 'us-page-container--fluid' : ''} ${className}`.trim()}
    {...rest}
  >
    {children}
  </div>
);

export const Header = ({ left, center, right, className = '', ...rest }) => (
  <header className={`us-header ${className}`.trim()} {...rest}>
    <div className="us-header__left">{left}</div>
    {center && <div>{center}</div>}
    <div className="us-header__right">{right}</div>
  </header>
);

export const Navigation = ({
  items = [],
  activeId,
  onSelect,
  orientation = 'horizontal',
  ariaLabel = 'Primary navigation',
  className = '',
}) => (
  <nav
    aria-label={ariaLabel}
    className={`us-nav us-nav--${orientation} ${className}`.trim()}
  >
    {items.map((item) => {
      const Icon = item.icon;
      const isActive = item.id === activeId;
      return (
        <button
          key={item.id}
          type="button"
          className={`us-nav__item ${isActive ? 'us-nav__item--active' : ''}`.trim()}
          aria-current={isActive ? 'page' : undefined}
          onClick={() => onSelect && onSelect(item.id)}
        >
          {Icon && <Icon size={16} />}
          <span>{item.label}</span>
        </button>
      );
    })}
  </nav>
);

export const Sidebar = ({ sections = [], activeId, onSelect, footer = null, className = '' }) => (
  <aside className={`us-sidebar ${className}`.trim()}>
    {sections.map((section) => (
      <div key={section.label}>
        <div className="us-sidebar__section-label">{section.label}</div>
        <Navigation
          items={section.items}
          activeId={activeId}
          onSelect={onSelect}
          orientation="vertical"
          ariaLabel={section.label}
        />
      </div>
    ))}
    {footer && <div style={{ marginTop: 'auto' }}>{footer}</div>}
  </aside>
);

export const Breadcrumbs = ({ items = [], className = '' }) => (
  <nav aria-label="Breadcrumb" className={`us-breadcrumbs ${className}`.trim()}>
    {items.map((item, idx) => {
      const isLast = idx === items.length - 1;
      return (
        <React.Fragment key={item.id || item.label}>
          {idx > 0 && (
            <span className="us-breadcrumbs__sep" aria-hidden="true">
              <ChevronRight size={13} />
            </span>
          )}
          {isLast || !item.onClick ? (
            <span className="us-breadcrumbs__current" aria-current={isLast ? 'page' : undefined}>
              {item.label}
            </span>
          ) : (
            <button type="button" className="us-breadcrumbs__btn" onClick={item.onClick}>
              {item.label}
            </button>
          )}
        </React.Fragment>
      );
    })}
  </nav>
);
