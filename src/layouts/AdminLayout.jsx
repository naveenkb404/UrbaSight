import React, { useState } from 'react';
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  Activity,
  FileCheck,
  Home,
  Layers,
  Lock,
  LogOut,
  Menu,
  Radio,
  ShieldCheck,
  UserCheck,
  Users,
} from '../components/Icons';
import { Badge, Button, Drawer } from '../components/ui';
import { NotificationBellDrawer } from '../components/shared/NotificationBellDrawer';
import { useAuth } from '../context/useAuth';

const ADMIN_NAV_ITEMS = [
  { to: '/admin/overview', label: 'Overview', icon: Home },
  { to: '/admin/applications', label: 'Officer Applications', icon: FileCheck },
  { to: '/admin/users', label: 'User Management', icon: Users },
  { to: '/admin/invitations', label: 'Admin Invitations', icon: UserCheck },
  { to: '/admin/audit-logs', label: 'Security Audit Logs', icon: Activity },
  { to: '/admin/sessions', label: 'Active Sessions', icon: Radio },
];

export function AdminLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  const handleLogout = () => {
    setMobileNavOpen(false);
    navigate('/', { replace: true });
    void logout();
  };

  const renderNavLinks = (onItemClick) => (
    <nav style={{ display: 'flex', flexDirection: 'column', gap: '4px' }} aria-label="Administrator navigation">
      {ADMIN_NAV_ITEMS.map((item) => {
        const Icon = item.icon;
        return (
          <NavLink
            key={item.to}
            to={item.to}
            onClick={onItemClick}
            className={({ isActive }) =>
              `us-pub-nav__link ${isActive ? 'us-pub-nav__link--active' : ''}`
            }
            style={{ display: 'flex', alignItems: 'center', gap: '10px' }}
          >
            <Icon size={16} />
            <span>{item.label}</span>
          </NavLink>
        );
      })}
      <hr style={{ border: 'none', borderTop: '1px solid var(--us-border)', margin: '10px 0' }} />
      <Link
        to="/gov/dashboard"
        onClick={onItemClick}
        className="us-pub-nav__link"
        style={{ display: 'flex', alignItems: 'center', gap: '10px' }}
      >
        <Layers size={16} />
        <span>Intelligence Engines</span>
      </Link>
      <Link
        to="/admin/projects"
        onClick={onItemClick}
        className="us-pub-nav__link"
        style={{ display: 'flex', alignItems: 'center', gap: '10px' }}
      >
        <ShieldCheck size={16} />
        <span>Projects Registry</span>
      </Link>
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
              aria-label="Open administrator menu"
              onClick={() => setMobileNavOpen(true)}
            >
              <Menu size={20} />
            </button>
            <Link to="/admin/overview" className="us-brand" aria-label="UrbaSight Admin Workspace">
              <span className="us-brand__mark" aria-hidden="true">
                <ShieldCheck size={19} />
              </span>
              <span>UrbaSight</span>
              <span className="us-brand__tag">Administrator Console</span>
            </Link>
          </div>

          <div className="us-pub-actions us-pub-actions--desktop">
            <NotificationBellDrawer portal="admin" />
            {user?.mfa_enabled && (
              <Badge variant="mint" style={{ display: 'inline-flex', alignItems: 'center', gap: '5px' }}>
                <Lock size={12} />
                <span>MFA Verified</span>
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
        <aside className="us-citizen-sidebar us-admin-sidebar" aria-label="Administrator sidebar">
          <div
            style={{
              padding: '14px',
              borderRadius: '12px',
              background: 'var(--us-color-bg)',
              border: '1px solid var(--us-border)',
            }}
          >
            <div style={{ fontWeight: 700, fontSize: '0.94rem', color: 'var(--us-text-primary)' }}>
              {user?.full_name || 'System Administrator'}
            </div>
            <div
              style={{
                fontSize: '0.78rem',
                color: 'var(--us-text-secondary)',
                wordBreak: 'break-all',
                marginTop: '2px',
              }}
            >
              {user?.email}
            </div>
            <div style={{ marginTop: '8px', display: 'flex', gap: '6px', flexWrap: 'wrap' }}>
              <Badge variant="teal">Administrator</Badge>
              {user?.mfa_enabled && <Badge variant="success">TOTP Active</Badge>}
            </div>
          </div>

          {renderNavLinks(undefined)}

          <div
            style={{
              marginTop: 'auto',
              padding: '12px',
              borderRadius: '10px',
              background: 'var(--us-color-soft-mint)',
              border: '1px solid var(--us-color-mint-accent)',
              fontSize: '0.76rem',
              color: 'var(--us-color-deep-teal)',
            }}
          >
            All administrative actions are logged to the append-only security audit trail. Sensitive
            operations enforce recent MFA step-up verification.
          </div>
        </aside>

        <main id="main-content" className="us-citizen-main" tabIndex={-1} style={{ maxWidth: '1240px', minWidth: 0 }}>
          <Outlet />
        </main>
      </div>

      <Drawer
        isOpen={mobileNavOpen}
        onClose={() => setMobileNavOpen(false)}
        title="Administrator Menu"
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
            <div style={{ fontWeight: 700 }}>{user?.full_name || 'System Administrator'}</div>
            <div style={{ color: 'var(--us-text-secondary)', fontSize: '0.76rem' }}>{user?.email}</div>
          </div>
          {renderNavLinks(() => setMobileNavOpen(false))}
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
