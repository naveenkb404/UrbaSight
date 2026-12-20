import React, { useMemo, useState } from 'react';
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import {
  Activity,
  BarChart3,
  Briefcase,
  Camera,
  DollarSign,
  FileSearch,
  Globe,
  Home,
  Layers,
  Lock,
  LogOut,
  MapPin,
  Menu,
  Network,
  ShieldAlert,
  ShieldCheck,
  User,
} from '../components/Icons';
import { Badge, Button, Drawer } from '../components/ui';
import { NotificationBellDrawer } from '../components/shared/NotificationBellDrawer';
import { useAuth } from '../context/useAuth';

const NAV_GROUPS = [
  {
    title: 'Operations',
    items: [
      { to: '/gov/dashboard', label: 'Operations Dashboard', icon: Home },
      { to: '/gov/projects', label: 'Project Portfolio', icon: Briefcase },
      { to: '/gov/map', label: 'Infrastructure Map', icon: MapPin },
    ],
  },
  {
    title: 'Intelligence Engines',
    items: [
      { to: '/gov/projectpulse', label: 'ProjectPulse AI', icon: Activity },
      { to: '/gov/faircost', label: 'FairCost AI', icon: DollarSign },
      { to: '/gov/geotemporal', label: 'GeoTemporal AI', icon: Globe },
      { to: '/gov/evidence', label: 'VisionVerify & Evidence', icon: Camera },
      { to: '/gov/networkguard', label: 'NetworkGuard AI', icon: Network },
      { to: '/gov/terraverify', label: 'TerraVerify AI', icon: Layers },
      { to: '/gov/risk', label: 'Risk Fusion (rf-v1.0)', icon: ShieldAlert },
      { to: '/gov/audit', label: 'ExplainAudit AI', icon: FileSearch },
    ],
  },
  {
    title: 'Official Account',
    items: [
      { to: '/gov/profile', label: 'Official Profile', icon: User },
      { to: '/gov/security', label: 'Security & Sessions', icon: Lock },
    ],
  },
];

const ROUTE_BREADCRUMB_LABELS = {
  dashboard: 'Operations Dashboard',
  projects: 'Project Portfolio',
  map: 'Infrastructure Map',
  projectpulse: 'ProjectPulse AI',
  faircost: 'FairCost AI',
  geotemporal: 'GeoTemporal AI',
  evidence: 'VisionVerify & Evidence',
  networkguard: 'NetworkGuard AI',
  terraverify: 'TerraVerify AI',
  risk: 'Risk Fusion Engine',
  audit: 'ExplainAudit AI',
  investigations: 'Risk Investigations',
  reviews: 'Audit Reviews',
  profile: 'Official Profile',
  security: 'Security & Sessions',
};

export function GovernmentLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  const breadcrumbs = useMemo(() => {
    const parts = location.pathname.split('/').filter(Boolean);
    const crumbs = [{ label: 'Government Workspace', to: '/gov/dashboard' }];
    if (parts.length >= 2) {
      const section = parts[1];
      const sectionLabel = ROUTE_BREADCRUMB_LABELS[section] || section;
      crumbs.push({ label: sectionLabel, to: `/gov/${section}` });
    }
    if (parts.length >= 3) {
      crumbs.push({ label: `Project #${parts[2]}`, to: null });
    }
    return crumbs;
  }, [location.pathname]);

  const jurisdictionLabel = useMemo(() => {
    const parts = [user?.jurisdiction_district, user?.jurisdiction_state].filter(Boolean);
    if (parts.length > 0) return parts.join(', ');
    if (user?.role === 'admin') return 'All Jurisdictions (Admin)';
    return 'Assigned Scope';
  }, [user]);

  const handleLogout = () => {
    setMobileNavOpen(false);
    navigate('/', { replace: true });
    void logout();
  };

  const renderNav = (onItemClick) => (
    <nav
      style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}
      aria-label="Government workspace navigation"
    >
      {NAV_GROUPS.map((group) => (
        <div key={group.title} style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
          <div
            style={{
              fontSize: '0.7rem',
              fontWeight: 700,
              textTransform: 'uppercase',
              letterSpacing: '0.06em',
              color: 'var(--us-text-muted)',
              padding: '0 10px 4px',
            }}
          >
            {group.title}
          </div>
          {group.items.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                onClick={onItemClick}
                className={({ isActive }) =>
                  `us-pub-nav__link ${isActive ? 'us-pub-nav__link--active' : ''}`
                }
                style={{ display: 'flex', alignItems: 'center', gap: '10px', fontSize: '0.86rem' }}
              >
                <Icon size={15} />
                <span>{item.label}</span>
              </NavLink>
            );
          })}
        </div>
      ))}

      {user?.role === 'admin' && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
          <hr style={{ border: 'none', borderTop: '1px solid var(--us-border)', margin: '2px 0 8px' }} />
          <Link
            to="/admin/overview"
            onClick={onItemClick}
            className="us-pub-nav__link"
            style={{ display: 'flex', alignItems: 'center', gap: '10px', fontSize: '0.86rem' }}
          >
            <ShieldCheck size={15} />
            <span>Administrator Console</span>
          </Link>
        </div>
      )}
    </nav>
  );

  return (
    <div className="us-theme-light">
      <a href="#main-content" className="us-skip-link">
        Skip to main content
      </a>
      <header className="us-pub-header us-admin-header">
        <div className="us-pub-header__inner" style={{ maxWidth: '100%' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '12px', minWidth: 0 }}>
            <button
              type="button"
              className="us-mobile-menu-btn"
              aria-label="Open government menu"
              onClick={() => setMobileNavOpen(true)}
            >
              <Menu size={20} />
            </button>
            <Link to="/gov/dashboard" className="us-brand" aria-label="UrbaSight Government Workspace">
              <span className="us-brand__mark" aria-hidden="true">
                <BarChart3 size={19} />
              </span>
              <span>UrbaSight</span>
              <span className="us-brand__tag">Government Operations</span>
            </Link>
          </div>

          <div className="us-pub-actions us-pub-actions--desktop">
            <NotificationBellDrawer portal="gov" />
            <Badge variant="teal" style={{ maxWidth: '240px', overflow: 'hidden', textOverflow: 'ellipsis' }}>
              {jurisdictionLabel}
            </Badge>
            {user?.mfa_enabled && (
              <Badge variant="mint" style={{ display: 'inline-flex', alignItems: 'center', gap: '5px' }}>
                <Lock size={12} />
                <span>MFA Active</span>
              </Badge>
            )}
            <Button variant="ghost" size="sm" onClick={() => navigate('/')}>
              Public Portal
            </Button>
            <Button
              variant="secondary"
              size="sm"
              leftIcon={<LogOut size={14} />}
              onClick={handleLogout}
            >
              Sign Out
            </Button>
          </div>
        </div>
      </header>

      <div className="us-citizen-shell">
        <aside className="us-citizen-sidebar us-admin-sidebar" aria-label="Government sidebar">
          <div
            style={{
              padding: '14px',
              borderRadius: '12px',
              background: 'var(--us-color-bg)',
              border: '1px solid var(--us-border)',
            }}
          >
            <div style={{ fontWeight: 700, fontSize: '0.92rem', color: 'var(--us-text-primary)' }}>
              {user?.full_name || 'Government Official'}
            </div>
            <div
              style={{
                fontSize: '0.76rem',
                color: 'var(--us-text-secondary)',
                wordBreak: 'break-all',
                marginTop: '2px',
              }}
            >
              {user?.email}
            </div>
            <div style={{ marginTop: '8px', display: 'flex', gap: '6px', flexWrap: 'wrap' }}>
              <Badge variant="teal">{user?.role === 'admin' ? 'Administrator' : 'Verified Official'}</Badge>
              {user?.officer_status === 'APPROVED' && <Badge variant="success">Approved</Badge>}
            </div>
          </div>

          {renderNav(undefined)}

          <div
            style={{
              marginTop: 'auto',
              padding: '12px',
              borderRadius: '10px',
              background: 'var(--us-color-soft-mint)',
              border: '1px solid var(--us-color-mint-accent)',
              fontSize: '0.75rem',
              color: 'var(--us-color-deep-teal)',
              lineHeight: 1.45,
            }}
          >
            Intelligence outputs are deterministic decision-support signals for human investigation,
            never automated proof of misconduct.
          </div>
        </aside>

        <main id="main-content" className="us-citizen-main" tabIndex={-1} style={{ maxWidth: '1280px', minWidth: 0 }}>
          <nav
            aria-label="Breadcrumb"
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '6px',
              flexWrap: 'wrap',
              fontSize: '0.78rem',
              color: 'var(--us-text-secondary)',
              marginBottom: '16px',
            }}
          >
            {breadcrumbs.map((crumb, idx) => (
              <React.Fragment key={`${crumb.label}-${idx}`}>
                {idx > 0 && <span aria-hidden="true">/</span>}
                {crumb.to && idx < breadcrumbs.length - 1 ? (
                  <Link
                    to={crumb.to}
                    style={{ color: 'var(--us-color-deep-teal)', fontWeight: 600 }}
                  >
                    {crumb.label}
                  </Link>
                ) : (
                  <span style={{ color: 'var(--us-text-primary)', fontWeight: 600 }}>
                    {crumb.label}
                  </span>
                )}
              </React.Fragment>
            ))}
          </nav>

          <Outlet />
        </main>
      </div>

      <Drawer
        isOpen={mobileNavOpen}
        onClose={() => setMobileNavOpen(false)}
        title="Government Operations Menu"
      >
        <div style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
          <div
            style={{
              padding: '12px',
              borderRadius: '10px',
              background: 'var(--us-color-bg)',
              border: '1px solid var(--us-border)',
              fontSize: '0.84rem',
            }}
          >
            <div style={{ fontWeight: 700 }}>{user?.full_name || 'Government Official'}</div>
            <div style={{ color: 'var(--us-text-secondary)', fontSize: '0.76rem' }}>
              {jurisdictionLabel}
            </div>
          </div>

          {renderNav(() => setMobileNavOpen(false))}

          <hr style={{ border: 'none', borderTop: '1px solid var(--us-border)', margin: '4px 0' }} />
          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
            <Button
              variant="secondary"
              fullWidth
              onClick={() => {
                setMobileNavOpen(false);
                navigate('/');
              }}
            >
              Public Portal
            </Button>
            <Button variant="danger" fullWidth leftIcon={<LogOut size={14} />} onClick={handleLogout}>
              Sign Out
            </Button>
          </div>
        </div>
      </Drawer>
    </div>
  );
}
