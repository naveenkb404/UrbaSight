import React, { Suspense, lazy, useEffect, useState } from 'react';
import { Navbar } from './components/Navbar';
import { LandingHero } from './components/LandingHero';
import { PROJECTS_DATA, DEFAULT_USER_STATE } from './data/mockData';
import {
  fetchCurrentUserRequest,
  getStoredToken,
  logoutRequest,
  setStoredToken,
} from './api/authClient';
import { fetchProjectsRequest, mapApiProjectToUi } from './api/projectsClient';

const DashboardView = lazy(() =>
  import('./components/DashboardView').then((m) => ({ default: m.DashboardView }))
);
const ProjectIntelligenceView = lazy(() =>
  import('./components/ProjectIntelligenceView').then((m) => ({
    default: m.ProjectIntelligenceView,
  }))
);
const RiskInvestigationView = lazy(() =>
  import('./components/RiskInvestigationView').then((m) => ({
    default: m.RiskInvestigationView,
  }))
);
const GeoTemporalView = lazy(() =>
  import('./components/GeoTemporalView').then((m) => ({ default: m.GeoTemporalView }))
);
const FairCostView = lazy(() =>
  import('./components/FairCostView').then((m) => ({ default: m.FairCostView }))
);
const ProjectPulseView = lazy(() =>
  import('./components/ProjectPulseView').then((m) => ({ default: m.ProjectPulseView }))
);
const ExplainAuditView = lazy(() =>
  import('./components/ExplainAuditView').then((m) => ({ default: m.ExplainAuditView }))
);
const ProjectMapView = lazy(() =>
  import('./components/ProjectMapView').then((m) => ({ default: m.ProjectMapView }))
);
const EvidenceWorkflowView = lazy(() =>
  import('./components/EvidenceWorkflowView').then((m) => ({
    default: m.EvidenceWorkflowView,
  }))
);
const PublicPortalView = lazy(() =>
  import('./components/PublicPortalView').then((m) => ({ default: m.PublicPortalView }))
);
const AdminPanelView = lazy(() =>
  import('./components/AdminPanelView').then((m) => ({ default: m.AdminPanelView }))
);
const OnboardingModal = lazy(() =>
  import('./components/OnboardingModal').then((m) => ({ default: m.OnboardingModal }))
);
const AuthModal = lazy(() =>
  import('./components/AuthModal').then((m) => ({ default: m.AuthModal }))
);

const PUBLIC_VIEWS = new Set(['hero', 'public_portal', 'map']);
const OFFICIAL_VIEWS = new Set([
  'hero',
  'public_portal',
  'map',
  'dashboard',
  'intelligence',
  'risk',
  'geotemporal',
  'faircost',
  'projectpulse',
  'explainaudit',
  'workflow',
]);
const ADMIN_VIEWS = new Set([...OFFICIAL_VIEWS, 'admin_panel']);

function canAccessView(viewId, role) {
  if (PUBLIC_VIEWS.has(viewId)) return true;
  if (!role) return false;
  if (role === 'admin') return ADMIN_VIEWS.has(viewId);
  if (role === 'official') return OFFICIAL_VIEWS.has(viewId);
  return false;
}

export function App() {
  const [activeView, setActiveView] = useState('hero');
  const [selectedProject, setSelectedProject] = useState(PROJECTS_DATA[0]); // Default to Project P-1024
  
  // User & Audience State (Server-verified role when authenticated; 'public' when anonymous)
  const [userState, setUserState] = useState({
    ...DEFAULT_USER_STATE,
    audience: 'public',
  });
  const [authState, setAuthState] = useState(() => ({
    token: getStoredToken(),
    user: null,
    isChecking: Boolean(getStoredToken()),
  }));
  const [isAuthModalOpen, setIsAuthModalOpen] = useState(false);
  const [authModalMode, setAuthModalMode] = useState('login');
  const [authNotice, setAuthNotice] = useState('');

  const [isOnboardingOpen, setIsOnboardingOpen] = useState(false);
  const [onboardingInitialStep, setOnboardingInitialStep] = useState(1);

  // Live PostgreSQL-backed projects list
  const [projectsList, setProjectsList] = useState([]);
  const [projectsLoading, setProjectsLoading] = useState(true);
  const [projectsError, setProjectsError] = useState('');
  const [projectsReloadKey, setProjectsReloadKey] = useState(0);

  // Cinematic infrastructure background image URLs
  const bgImageUrl = "https://images.unsplash.com/photo-1545324418-cc1a3fa10c00?auto=format&fit=crop&w=2000&q=85";

  useEffect(() => {
    if (authState.isChecking) return;
    let cancelled = false;

    fetchProjectsRequest({
      token: authState.user ? authState.token : null,
      page: 1,
      pageSize: 100,
    })
      .then((res) => {
        if (cancelled) return;
        const mapped = (res.items || []).map(mapApiProjectToUi);
        setProjectsList(mapped);
        setProjectsError('');
        setSelectedProject((prev) => {
          if (mapped.length === 0) return PROJECTS_DATA[0];
          const existing = mapped.find((p) => p.dbId === prev?.dbId || p.shortId === prev?.shortId);
          return existing || mapped[0];
        });
      })
      .catch((err) => {
        if (cancelled) return;
        setProjectsError(err.message || 'Unable to load projects from backend.');
      })
      .finally(() => {
        if (!cancelled) setProjectsLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [authState.isChecking, authState.token, authState.user, projectsReloadKey]);

  const handleRefreshProjects = () => {
    setProjectsLoading(true);
    setProjectsReloadKey((k) => k + 1);
  };

  useEffect(() => {
    const token = getStoredToken();
    if (!token) return;

    let cancelled = false;
    fetchCurrentUserRequest(token)
      .then((user) => {
        if (cancelled) return;
        setAuthState({ token, user, isChecking: false });
        setUserState((prev) => ({
          ...prev,
          audience: user.role,
          fullName: user.full_name,
          email: user.email,
        }));
      })
      .catch(() => {
        if (cancelled) return;
        setStoredToken(null);
        setAuthState({ token: null, user: null, isChecking: false });
        setUserState((prev) => ({ ...prev, audience: 'public' }));
        setAuthNotice('Your session expired. Please sign in again.');
      });

    return () => {
      cancelled = true;
    };
  }, []);

  const openAuthModal = (mode = 'login', notice = '') => {
    setAuthModalMode(mode);
    setAuthNotice(notice);
    setIsAuthModalOpen(true);
  };

  const navigateToView = (targetView) => {
    const verifiedRole = authState.user?.role || null;
    if (!canAccessView(targetView, verifiedRole)) {
      if (!verifiedRole) {
        openAuthModal('login', 'Sign in with an authorized account to access this module.');
      } else {
        setAuthNotice(`Access denied: "${targetView}" requires elevated permissions.`);
        setActiveView(verifiedRole === 'official' ? 'dashboard' : 'public_portal');
      }
      return;
    }
    setAuthNotice('');
    setActiveView(targetView);
  };

  const handleAuthSuccess = (tokenResponse) => {
    const { access_token: token, user } = tokenResponse;
    setStoredToken(token);
    setAuthState({ token, user, isChecking: false });
    setAuthNotice('');
    setUserState((prev) => ({
      ...prev,
      audience: user.role,
      fullName: user.full_name,
      email: user.email,
    }));

    if (user.role === 'admin') {
      setActiveView('admin_panel');
    } else if (user.role === 'official') {
      setActiveView('dashboard');
    } else {
      setActiveView('public_portal');
    }
  };

  const handleLogout = async () => {
    const currentToken = authState.token;
    setStoredToken(null);
    setAuthState({ token: null, user: null, isChecking: false });
    setUserState((prev) => ({
      ...prev,
      audience: 'public',
    }));
    setActiveView('hero');
    if (currentToken) {
      try {
        await logoutRequest(currentToken);
      } catch {
        // Stateless JWT logout already cleared client token
      }
    }
  };

  const handleOpenOnboarding = (initialStep = 1) => {
    setOnboardingInitialStep(initialStep);
    setIsOnboardingOpen(true);
  };

  const handleSelectAudienceDirect = (audience) => {
    const verifiedRole = authState.user?.role || null;
    if (audience === 'public') {
      navigateToView('public_portal');
      return;
    }
    if (!verifiedRole) {
      openAuthModal(
        'login',
        `Please sign in with an authorized ${audience === 'admin' ? 'Administrator' : 'Government Official'} account.`
      );
      return;
    }
    if (audience === 'admin') {
      navigateToView('admin_panel');
    } else {
      navigateToView('dashboard');
    }
  };

  const handleAddProject = (newProj) => {
    setProjectsList((prev) => [newProj, ...prev]);
    setSelectedProject(newProj);
  };

  const renderView = () => {
    const effectiveView = canAccessView(activeView, authState.user?.role || null)
      ? activeView
      : 'hero';

    switch (effectiveView) {
      case 'hero':
        return (
          <LandingHero
            projects={projectsList}
            selectedProject={selectedProject}
            setSelectedProject={setSelectedProject}
            setActiveView={navigateToView}
            userState={userState}
            onOpenOnboarding={() => handleOpenOnboarding(1)}
            onSelectAudienceDirect={handleSelectAudienceDirect}
          />
        );

      case 'public_portal':
        return (
          <PublicPortalView
            projects={projectsList}
            projectsLoading={projectsLoading}
            projectsError={projectsError}
            onRefreshProjects={handleRefreshProjects}
            userState={userState}
            onChangeLocation={() => handleOpenOnboarding(3)}
            onSelectAudienceSwitch={() => handleOpenOnboarding(1)}
          />
        );

      case 'admin_panel':
        return (
          <AdminPanelView
            projects={projectsList}
            projectsLoading={projectsLoading}
            projectsError={projectsError}
            onRefreshProjects={handleRefreshProjects}
            userState={userState}
            authToken={authState.token}
            authUser={authState.user}
            onAddProject={handleAddProject}
            onInspectProject={(proj) => setSelectedProject(proj)}
            setActiveView={navigateToView}
          />
        );

      case 'dashboard':
        return (
          <DashboardView
            projects={projectsList}
            selectedProject={selectedProject}
            setSelectedProject={setSelectedProject}
            setActiveView={navigateToView}
            userState={userState}
            authToken={authState.token}
            authUser={authState.user}
            onChangeLocation={() => handleOpenOnboarding(3)}
          />
        );

      case 'intelligence':
        return (
          <ProjectIntelligenceView
            projects={projectsList}
            selectedProject={selectedProject}
            setSelectedProject={setSelectedProject}
            setActiveView={navigateToView}
            authToken={authState.token}
            authUser={authState.user}
          />
        );

      case 'risk':
        return (
          <RiskInvestigationView
            projects={projectsList}
            selectedProject={selectedProject}
            setSelectedProject={setSelectedProject}
            setActiveView={navigateToView}
            authToken={authState.token}
            authUser={authState.user}
          />
        );

      case 'geotemporal':
        return (
          <GeoTemporalView
            projects={projectsList}
            selectedProject={selectedProject}
            setSelectedProject={setSelectedProject}
            setActiveView={navigateToView}
            authToken={authState.token}
          />
        );

      case 'faircost':
        return (
          <FairCostView
            projects={projectsList}
            selectedProject={selectedProject}
            setSelectedProject={setSelectedProject}
            setActiveView={navigateToView}
            authToken={authState.token}
          />
        );

      case 'projectpulse':
        return (
          <ProjectPulseView
            projects={projectsList}
            selectedProject={selectedProject}
            setSelectedProject={setSelectedProject}
            setActiveView={navigateToView}
            authToken={authState.token}
          />
        );

      case 'explainaudit':
        return (
          <ExplainAuditView
            projects={projectsList}
            selectedProject={selectedProject}
            setSelectedProject={setSelectedProject}
            setActiveView={navigateToView}
            authToken={authState.token}
            authUser={authState.user}
          />
        );

      case 'map':
        return (
          <ProjectMapView
            projects={projectsList}
            selectedProject={selectedProject}
            setSelectedProject={setSelectedProject}
            setActiveView={navigateToView}
            authToken={authState.token}
            authUser={authState.user}
          />
        );

      case 'workflow':
        return (
          <EvidenceWorkflowView
            projects={projectsList}
            selectedProject={selectedProject}
            setSelectedProject={setSelectedProject}
            setActiveView={navigateToView}
            authToken={authState.token}
            authUser={authState.user}
          />
        );

      default:
        return (
          <LandingHero
            projects={projectsList}
            selectedProject={selectedProject}
            setSelectedProject={setSelectedProject}
            setActiveView={navigateToView}
            userState={userState}
            onOpenOnboarding={() => handleOpenOnboarding(1)}
            onSelectAudienceDirect={handleSelectAudienceDirect}
          />
        );
    }
  };

  return (
    <div className="app-container">
      {/* Outer Cinematic Frame (Matches Reference UI composition) */}
      <div className="outer-cinematic-frame">
        
        {/* Corner Accents */}
        <div className="frame-corner top-left" />
        <div className="frame-corner top-right" />
        <div className="frame-corner bottom-left" />
        <div className="frame-corner bottom-right" />

        {/* Atmospheric Infrastructure Background */}
        <div className="cinematic-bg-layer">
          <div 
            className="cinematic-bg-image" 
            style={{ 
              backgroundImage: `url(${bgImageUrl})`
            }} 
          />
          <div className="cinematic-bg-overlay" />
          <div className="cinematic-grid-overlay" />
        </div>

        {/* Global Top Navigation */}
        <Navbar 
          activeView={activeView} 
          setActiveView={navigateToView}
          userState={userState}
          authUser={authState.user}
          isCheckingAuth={authState.isChecking}
          onOpenAuth={() => openAuthModal('login')}
          onLogout={handleLogout}
          onOpenOnboarding={() => handleOpenOnboarding(1)}
          onChangeLocation={() => handleOpenOnboarding(3)}
        />

        {authNotice && !isAuthModalOpen && (
          <div
            style={{
              margin: '0 24px 12px',
              padding: '10px 14px',
              borderRadius: '8px',
              background: 'rgba(245, 158, 11, 0.14)',
              border: '1px solid rgba(245, 158, 11, 0.35)',
              color: '#fbbf24',
              fontSize: '0.82rem',
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
            }}
          >
            <span>{authNotice}</span>
            <button
              type="button"
              onClick={() => setAuthNotice('')}
              style={{ background: 'transparent', border: 'none', color: '#fbbf24', cursor: 'pointer', fontWeight: 700 }}
            >
              Dismiss
            </button>
          </div>
        )}

        {/* Active View Container */}
        <Suspense
          fallback={
            <div className="view-container">
              <div className="glass-panel" style={{ padding: '28px', textAlign: 'center', color: 'var(--text-secondary)' }}>
                Loading intelligence module...
              </div>
            </div>
          }
        >
          {renderView()}

          {/* 5-Step Cinematic Onboarding & Audience Access Wizard */}
          {isOnboardingOpen && (
            <OnboardingModal
              isOpen={isOnboardingOpen}
              onClose={() => setIsOnboardingOpen(false)}
              userState={userState}
              setUserState={(updater) => {
                setUserState((prev) => {
                  const next = typeof updater === 'function' ? updater(prev) : updater;
                  const serverRole = authState.user?.role || 'public';
                  return { ...next, audience: serverRole };
                });
              }}
              initialStep={onboardingInitialStep}
              onComplete={() => {
                const serverRole = authState.user?.role || 'public';
                if (serverRole === 'admin') navigateToView('admin_panel');
                else if (serverRole === 'official') navigateToView('dashboard');
                else navigateToView('public_portal');
              }}
            />
          )}

          {/* Backend-Verified Authentication Modal */}
          {isAuthModalOpen && (
            <AuthModal
              isOpen={isAuthModalOpen}
              onClose={() => setIsAuthModalOpen(false)}
              initialMode={authModalMode}
              noticeMessage={authNotice}
              onAuthSuccess={handleAuthSuccess}
            />
          )}
        </Suspense>

      </div>
    </div>
  );
}

export default App;
