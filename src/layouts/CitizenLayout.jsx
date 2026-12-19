import React from 'react';
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  Bell,
  Bookmark,
  Home,
  LogOut,
  MapIcon,
  Search,
  ShieldCheck,
  Sliders,
} from '../components/Icons';
import { Badge, Button } from '../components/ui';
import { useAuth } from '../context/useAuth';

const CITIZEN_NAV_ITEMS = [
  { to: '/citizen', end: true, label: 'Dashboard', icon: Home },
  { to: '/citizen/saved', end: false, label: 'Saved Projects', icon: Bookmark },
  { to: '/citizen/alerts', end: false, label: 'Project Alerts', icon: Bell },
  { to: '/citizen/profile', end: false, label: 'Locality Preferences', icon: Sliders },
];

export function CitizenLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();

  const handleLogout = () => {
    navigate('/', { replace: true });
    void logout();
  };

  return (
    <div className="us-theme-light">
      <header className="us-pub-header">
        <div className="us-pub-header__inner" style={{ maxWidth: '100%' }}>
          <Link to="/" className="us-brand" aria-label="UrbaSight Home">
            <span className="us-brand__mark" aria-hidden="true">
              <ShieldCheck size={19} />
            </span>
            <span>UrbaSight</span>
            <span className="us-brand__tag">Citizen Workspace</span>
          </Link>

          <div className="us-pub-actions">
            <Button
              variant="ghost"
              size="sm"
              leftIcon={<Search size={14} />}
              onClick={() => navigate('/projects')}
            >
              Explore Projects
            </Button>
            <Button
              variant="ghost"
              size="sm"
              leftIcon={<MapIcon size={14} />}
              onClick={() => navigate('/map')}
            >
              Map
            </Button>
            {(user?.role === 'official' || user?.role === 'admin') && (
              <Button
                variant="mint"
                size="sm"
                onClick={() => navigate(user.role === 'admin' ? '/admin' : '/gov/dashboard')}
              >
                {user.role === 'admin' ? 'Admin Console' : 'Official Portal'}
              </Button>
            )}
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
        <aside className="us-citizen-sidebar" aria-label="Citizen workspace navigation">
          <div
            style={{
              padding: '14px',
              borderRadius: '12px',
              background: 'var(--us-color-bg)',
              border: '1px solid var(--us-border)',
            }}
          >
            <div style={{ fontWeight: 700, fontSize: '0.94rem', color: 'var(--us-text-primary)' }}>
              {user?.full_name || 'Citizen Member'}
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
            <div style={{ marginTop: '8px' }}>
              <Badge variant="mint">
                {user?.role === 'admin'
                  ? 'Administrator'
                  : user?.role === 'official'
                    ? 'Government Official'
                    : 'Public Citizen'}
              </Badge>
            </div>
          </div>

          <nav style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
            {CITIZEN_NAV_ITEMS.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  end={item.end}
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
          </nav>

          <div
            style={{
              marginTop: 'auto',
              padding: '12px',
              borderRadius: '10px',
              background: 'var(--us-color-soft-mint)',
              border: '1px solid var(--us-color-mint-accent)',
              fontSize: '0.78rem',
              color: 'var(--us-color-deep-teal)',
            }}
          >
            Your saved projects and locality preferences are persisted securely to your UrbaSight
            account.
          </div>
        </aside>

        <main className="us-citizen-main">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
