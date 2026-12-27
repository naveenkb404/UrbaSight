import React, { useEffect, useState } from 'react';
import { Link, NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import { LogOut, Menu, ShieldCheck, User, X } from '../components/Icons';
import { Button, Drawer, PageContainer } from '../components/ui';
import { useAuth } from '../context/useAuth';

export function PublicLayout() {
  const { isAuthenticated, user, logout, authNotice, clearAuthNotice } = useAuth();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [isScrolled, setIsScrolled] = useState(false);
  const navigate = useNavigate();
  const location = useLocation();
  const isLanding = location.pathname === '/';
  const isFixedLanding = isLanding && !authNotice;
  const useHeroOverlay = isFixedLanding && !isScrolled;

  useEffect(() => {
    const onScroll = () => setIsScrolled(window.scrollY > 64);
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  const workspacePath =
    user?.role === 'admin'
      ? '/admin'
      : user?.role === 'official'
        ? '/gov/dashboard'
        : user?.officer_status
          ? '/official/status'
          : '/citizen';

  const workspaceLabel =
    user?.role === 'admin'
      ? 'Admin Console'
      : user?.role === 'official'
        ? 'Official Workspace'
        : user?.officer_status
          ? 'Application Status'
          : 'Citizen Workspace';

  const handleLogout = async () => {
    setMobileMenuOpen(false);
    await logout();
    navigate('/');
  };

  return (
    <div className="us-theme-light">
      <a href="#main-content" className="us-skip-link">
        Skip to main content
      </a>
      <header
        className={`us-pub-header ${
          isFixedLanding
            ? useHeroOverlay
              ? 'us-pub-header--overlay'
              : 'us-pub-header--landing-scrolled'
            : ''
        }`.trim()}
      >
        <div className="us-pub-header__inner">
          <Link to="/" className="us-brand" aria-label="UrbaSight Home">
            <span className="us-brand__mark" aria-hidden="true">
              <ShieldCheck size={19} />
            </span>
            <span>UrbaSight</span>
          </Link>

          <nav className="us-pub-nav" aria-label="Primary public navigation">
            <NavLink
              to="/"
              end
              className={({ isActive }) =>
                `us-pub-nav__link ${isActive ? 'us-pub-nav__link--active' : ''}`
              }
            >
              Home
            </NavLink>
            <NavLink
              to="/projects"
              className={({ isActive }) =>
                `us-pub-nav__link ${isActive ? 'us-pub-nav__link--active' : ''}`
              }
            >
              Projects
            </NavLink>
            <NavLink
              to="/map"
              className={({ isActive }) =>
                `us-pub-nav__link ${isActive ? 'us-pub-nav__link--active' : ''}`
              }
            >
              Infrastructure Map
            </NavLink>
            <a href="/#how-it-works" className="us-pub-nav__link">
              How It Works
            </a>
          </nav>

          <div className="us-pub-actions us-pub-actions--desktop">
            {isAuthenticated ? (
              <>
                <Button
                  variant={useHeroOverlay ? 'secondary' : 'mint'}
                  size="sm"
                  leftIcon={<User size={15} />}
                  onClick={() => navigate(workspacePath)}
                >
                  {workspaceLabel}
                </Button>
                <Button
                  variant="ghost"
                  size="sm"
                  className={useHeroOverlay ? 'us-overlay-ghost-btn' : ''}
                  leftIcon={<LogOut size={15} />}
                  onClick={handleLogout}
                >
                  Sign Out
                </Button>
              </>
            ) : (
              <>
                <Button
                  variant="ghost"
                  size="sm"
                  className={useHeroOverlay ? 'us-overlay-ghost-btn' : ''}
                  onClick={() => navigate('/login')}
                >
                  Sign In
                </Button>
                <button
                  type="button"
                  className={
                    useHeroOverlay
                      ? 'us-overlay-outline-btn'
                      : 'us-overlay-outline-btn us-overlay-outline-btn--scrolled'
                  }
                  onClick={() => navigate('/register')}
                >
                  Get Started
                </button>
              </>
            )}
          </div>

          <button
            type="button"
            className="us-mobile-menu-btn"
            aria-label="Open navigation menu"
            onClick={() => setMobileMenuOpen(true)}
          >
            <Menu size={20} />
          </button>
        </div>
      </header>

      {authNotice && (
        <div
          role="status"
          style={{
            background: '#fffbeb',
            borderBottom: '1px solid #fde68a',
            color: '#92400e',
            padding: '10px 24px',
            fontSize: '0.86rem',
          }}
        >
          <PageContainer
            style={{
              padding: 0,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              gap: '12px',
            }}
          >
            <span>{authNotice}</span>
            <button
              type="button"
              onClick={clearAuthNotice}
              aria-label="Dismiss notice"
              style={{
                background: 'transparent',
                border: 'none',
                color: '#92400e',
                cursor: 'pointer',
                display: 'inline-flex',
              }}
            >
              <X size={16} />
            </button>
          </PageContainer>
        </div>
      )}

      <main id="main-content" tabIndex={-1}>
        <Outlet />
      </main>

      <footer className="us-pub-footer">
        <PageContainer>
          <div className="us-pub-footer__grid">
            <div style={{ maxWidth: '460px' }}>
              <div className="us-brand" style={{ marginBottom: '10px' }}>
                <span className="us-brand__mark" aria-hidden="true">
                  <ShieldCheck size={17} />
                </span>
                <span>UrbaSight</span>
              </div>
              <p style={{ margin: 0, fontSize: '0.86rem', color: 'var(--us-text-secondary)' }}>
                Public infrastructure monitoring and civic transparency platform. Analytical
                indicators support independent review and do not constitute legal findings or
                confirmed proof of irregularities.
              </p>
            </div>

            <div style={{ display: 'flex', gap: '40px', flexWrap: 'wrap' }}>
              <div>
                <div
                  style={{
                    fontSize: '0.76rem',
                    fontWeight: 700,
                    textTransform: 'uppercase',
                    letterSpacing: '0.06em',
                    color: 'var(--us-text-primary)',
                    marginBottom: '10px',
                  }}
                >
                  Public Access
                </div>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', fontSize: '0.88rem', color: 'var(--us-text-secondary)' }}>
                  <Link to="/">Home</Link>
                  <Link to="/projects">Explore Projects</Link>
                  <Link to="/map">Infrastructure Map</Link>
                </div>
              </div>

              <div>
                <div
                  style={{
                    fontSize: '0.76rem',
                    fontWeight: 700,
                    textTransform: 'uppercase',
                    letterSpacing: '0.06em',
                    color: 'var(--us-text-primary)',
                    marginBottom: '10px',
                  }}
                >
                  Account & Portals
                </div>
                <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', fontSize: '0.88rem', color: 'var(--us-text-secondary)' }}>
                  <Link to="/register">Register as Citizen</Link>
                  <Link to="/login">Sign In</Link>
                  <Link to="/citizen">Citizen Workspace</Link>
                  <Link to="/official/apply">Officer Verification</Link>
                  <Link to="/official/login">Officer Sign In</Link>
                </div>
              </div>
            </div>
          </div>
          <div
            style={{
              marginTop: '28px',
              paddingTop: '18px',
              borderTop: '1px solid var(--us-border)',
              fontSize: '0.8rem',
              color: 'var(--us-text-secondary)',
              display: 'flex',
              justifyContent: 'space-between',
              flexWrap: 'wrap',
              gap: '12px',
            }}
          >
            <span>UrbaSight — Civic Infrastructure Transparency</span>
            <span>Public registry data served directly from PostgreSQL + PostGIS</span>
          </div>
        </PageContainer>
      </footer>

      <Drawer
        isOpen={mobileMenuOpen}
        onClose={() => setMobileMenuOpen(false)}
        title="Navigation"
      >
        <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
          <Link
            to="/"
            className="us-pub-nav__link"
            onClick={() => setMobileMenuOpen(false)}
          >
            Home
          </Link>
          <Link
            to="/projects"
            className="us-pub-nav__link"
            onClick={() => setMobileMenuOpen(false)}
          >
            Explore Projects
          </Link>
          <Link
            to="/map"
            className="us-pub-nav__link"
            onClick={() => setMobileMenuOpen(false)}
          >
            Infrastructure Map
          </Link>
          <hr style={{ border: 'none', borderTop: '1px solid var(--us-border)', margin: '8px 0' }} />
          {isAuthenticated ? (
            <>
              <Button
                variant="mint"
                fullWidth
                onClick={() => {
                  setMobileMenuOpen(false);
                  navigate(workspacePath);
                }}
              >
                {workspaceLabel}
              </Button>
              <Button variant="secondary" fullWidth onClick={handleLogout}>
                Sign Out
              </Button>
            </>
          ) : (
            <>
              <Button
                variant="secondary"
                fullWidth
                onClick={() => {
                  setMobileMenuOpen(false);
                  navigate('/login');
                }}
              >
                Sign In
              </Button>
              <Button
                variant="primary"
                fullWidth
                onClick={() => {
                  setMobileMenuOpen(false);
                  navigate('/register');
                }}
              >
                Create Citizen Account
              </Button>
            </>
          )}
        </div>
      </Drawer>
    </div>
  );
}
