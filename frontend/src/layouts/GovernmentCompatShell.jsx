import React, { Suspense, lazy, useEffect, useState } from 'react';
import { useNavigate, useParams } from 'react-router-dom';
import { Navbar } from '../components/Navbar';
import { PROJECTS_DATA, DEFAULT_USER_STATE } from '../data/mockData';
import { fetchProjectsRequest, mapApiProjectToUi } from '../api/projectsClient';
import { useAuth } from '../context/useAuth';

const DashboardView = lazy(() =>
  import('../components/DashboardView').then((m) => ({ default: m.DashboardView }))
);
const ProjectIntelligenceView = lazy(() =>
  import('../components/ProjectIntelligenceView').then((m) => ({
    default: m.ProjectIntelligenceView,
  }))
);
const RiskInvestigationView = lazy(() =>
  import('../components/RiskInvestigationView').then((m) => ({
    default: m.RiskInvestigationView,
  }))
);
const GeoTemporalView = lazy(() =>
  import('../components/GeoTemporalView').then((m) => ({ default: m.GeoTemporalView }))
);
const FairCostView = lazy(() =>
  import('../components/FairCostView').then((m) => ({ default: m.FairCostView }))
);
const ProjectPulseView = lazy(() =>
  import('../components/ProjectPulseView').then((m) => ({ default: m.ProjectPulseView }))
);
const ExplainAuditView = lazy(() =>
  import('../components/ExplainAuditView').then((m) => ({ default: m.ExplainAuditView }))
);
const ProjectMapView = lazy(() =>
  import('../components/ProjectMapView').then((m) => ({ default: m.ProjectMapView }))
);
const EvidenceWorkflowView = lazy(() =>
  import('../components/EvidenceWorkflowView').then((m) => ({
    default: m.EvidenceWorkflowView,
  }))
);
const AdminPanelView = lazy(() =>
  import('../components/AdminPanelView').then((m) => ({ default: m.AdminPanelView }))
);

const VIEW_TO_ROUTE = {
  hero: '/',
  public_portal: '/projects',
  map: '/gov/map',
  dashboard: '/gov/dashboard',
  intelligence: '/gov/projects',
  risk: '/gov/risk',
  geotemporal: '/gov/geotemporal',
  faircost: '/gov/faircost',
  projectpulse: '/gov/projectpulse',
  explainaudit: '/gov/audit',
  workflow: '/gov/evidence',
  admin_panel: '/admin',
};

/**
 * Compatibility wrapper preserving all Phase 1-10 Official & Admin intelligence modules
 * under URL routes without redesigning the government workspace in Stage B.
 */
export function GovernmentCompatShell({ activeView }) {
  const { token, user, logout, isChecking } = useAuth();
  const navigate = useNavigate();
  const { projectId } = useParams();

  const [projectsList, setProjectsList] = useState([]);
  const [selectedProject, setSelectedProject] = useState(PROJECTS_DATA[0]);
  const [projectsLoading, setProjectsLoading] = useState(true);
  const [projectsError, setProjectsError] = useState('');
  const [reloadKey, setReloadKey] = useState(0);

  const userState = {
    ...DEFAULT_USER_STATE,
    audience: user?.role || 'public',
    fullName: user?.full_name || '',
    email: user?.email || '',
  };

  useEffect(() => {
    if (isChecking || !user) return;
    let cancelled = false;
    fetchProjectsRequest({ token, authenticated: Boolean(user), page: 1, pageSize: 100 })
      .then((res) => {
        if (cancelled) return;
        const mapped = (res.items || []).map(mapApiProjectToUi);
        setProjectsList(mapped);
        setProjectsError('');
        setSelectedProject((prev) => {
          if (mapped.length === 0) return PROJECTS_DATA[0];
          if (projectId) {
            const byUrl = mapped.find((p) => String(p.dbId) === String(projectId));
            if (byUrl) return byUrl;
          }
          const existing = mapped.find((p) => p.dbId === prev?.dbId);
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
  }, [isChecking, token, user, reloadKey, projectId]);

  const handleNavigateView = (targetView) => {
    const route = VIEW_TO_ROUTE[targetView] || '/gov/dashboard';
    navigate(route);
  };

  const handleLogout = () => {
    navigate('/', { replace: true });
    void logout();
  };

  const handleAddProject = (newProj) => {
    setProjectsList((prev) => [newProj, ...prev]);
    setSelectedProject(newProj);
  };

  const handleRefreshProjects = () => {
    setProjectsLoading(true);
    setReloadKey((k) => k + 1);
  };

  const bgImageUrl =
    'https://images.unsplash.com/photo-1545324418-cc1a3fa10c00?auto=format&fit=crop&w=2000&q=85';

  const renderInnerView = () => {
    switch (activeView) {
      case 'admin_panel':
        return (
          <AdminPanelView
            projects={projectsList}
            projectsLoading={projectsLoading}
            projectsError={projectsError}
            onRefreshProjects={handleRefreshProjects}
            userState={userState}
            authToken={token}
            authUser={user}
            onAddProject={handleAddProject}
            onInspectProject={(proj) => setSelectedProject(proj)}
            setActiveView={handleNavigateView}
          />
        );
      case 'intelligence':
        return (
          <ProjectIntelligenceView
            projects={projectsList}
            selectedProject={selectedProject}
            setSelectedProject={setSelectedProject}
            setActiveView={handleNavigateView}
            authToken={token}
            authUser={user}
          />
        );
      case 'risk':
        return (
          <RiskInvestigationView
            projects={projectsList}
            selectedProject={selectedProject}
            setSelectedProject={setSelectedProject}
            setActiveView={handleNavigateView}
            authToken={token}
            authUser={user}
          />
        );
      case 'geotemporal':
        return (
          <GeoTemporalView
            projects={projectsList}
            selectedProject={selectedProject}
            setSelectedProject={setSelectedProject}
            setActiveView={handleNavigateView}
            authToken={token}
          />
        );
      case 'faircost':
        return (
          <FairCostView
            projects={projectsList}
            selectedProject={selectedProject}
            setSelectedProject={setSelectedProject}
            setActiveView={handleNavigateView}
            authToken={token}
          />
        );
      case 'projectpulse':
        return (
          <ProjectPulseView
            projects={projectsList}
            selectedProject={selectedProject}
            setSelectedProject={setSelectedProject}
            setActiveView={handleNavigateView}
            authToken={token}
          />
        );
      case 'explainaudit':
        return (
          <ExplainAuditView
            projects={projectsList}
            selectedProject={selectedProject}
            setSelectedProject={setSelectedProject}
            setActiveView={handleNavigateView}
            authToken={token}
            authUser={user}
          />
        );
      case 'workflow':
        return (
          <EvidenceWorkflowView
            projects={projectsList}
            selectedProject={selectedProject}
            setSelectedProject={setSelectedProject}
            setActiveView={handleNavigateView}
            authToken={token}
            authUser={user}
          />
        );
      case 'map':
        return (
          <ProjectMapView
            projects={projectsList}
            selectedProject={selectedProject}
            setSelectedProject={setSelectedProject}
            setActiveView={handleNavigateView}
            authToken={token}
            authUser={user}
          />
        );
      case 'dashboard':
      default:
        return (
          <DashboardView
            projects={projectsList}
            selectedProject={selectedProject}
            setSelectedProject={setSelectedProject}
            setActiveView={handleNavigateView}
            userState={userState}
            authToken={token}
            authUser={user}
            onChangeLocation={() => navigate('/citizen/profile')}
          />
        );
    }
  };

  return (
    <div className="app-container">
      <div className="outer-cinematic-frame">
        <div className="frame-corner top-left" />
        <div className="frame-corner top-right" />
        <div className="frame-corner bottom-left" />
        <div className="frame-corner bottom-right" />

        <div className="cinematic-bg-layer">
          <div className="cinematic-bg-image" style={{ backgroundImage: `url(${bgImageUrl})` }} />
          <div className="cinematic-bg-overlay" />
          <div className="cinematic-grid-overlay" />
        </div>

        <Navbar
          activeView={activeView}
          setActiveView={handleNavigateView}
          userState={userState}
          authUser={user}
          isCheckingAuth={isChecking}
          onOpenAuth={() => navigate('/login')}
          onLogout={handleLogout}
          onOpenOnboarding={() => navigate('/')}
          onChangeLocation={() => navigate('/citizen/profile')}
        />

        <Suspense
          fallback={
            <div className="view-container">
              <div
                className="glass-panel"
                style={{ padding: '28px', textAlign: 'center', color: 'var(--text-secondary)' }}
              >
                Loading intelligence module...
              </div>
            </div>
          }
        >
          {renderInnerView()}
        </Suspense>
      </div>
    </div>
  );
}
