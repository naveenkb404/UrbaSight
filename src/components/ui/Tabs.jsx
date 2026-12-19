import React from 'react';

/**
 * Accessible Tabs component.
 * tabs: [{ id, label, icon?: Component, badge?: string|number }]
 */
export const Tabs = ({
  tabs = [],
  activeTab,
  onChange,
  children,
  ariaLabel = 'Section tabs',
  className = '',
}) => (
  <div className={className}>
    <div className="us-tabs__list" role="tablist" aria-label={ariaLabel}>
      {tabs.map((tab) => {
        const Icon = tab.icon;
        const isActive = tab.id === activeTab;
        return (
          <button
            key={tab.id}
            type="button"
            role="tab"
            aria-selected={isActive}
            className={`us-tabs__tab ${isActive ? 'us-tabs__tab--active' : ''}`.trim()}
            onClick={() => onChange && onChange(tab.id)}
          >
            {Icon && <Icon size={15} />}
            <span>{tab.label}</span>
            {tab.badge !== undefined && tab.badge !== null && (
              <span className="us-badge us-badge--neutral">{tab.badge}</span>
            )}
          </button>
        );
      })}
    </div>
    {children && (
      <div className="us-tabs__panel" role="tabpanel">
        {children}
      </div>
    )}
  </div>
);
