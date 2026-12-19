import React, { Suspense, lazy } from 'react';
import { Route, Routes } from 'react-router-dom';
import { PublicLayout } from '../layouts/PublicLayout';
import { CitizenLayout } from '../layouts/CitizenLayout';
import { RequireAuth, RequireRole } from './RouteGuards';
import { PageContainer, SkeletonCard } from '../components/ui';

const LandingPage = lazy(() =>
  import('../pages/public/LandingPage').then((m) => ({ default: m.LandingPage }))
);
const ProjectsDiscoveryPage = lazy(() =>
  import('../pages/public/ProjectsDiscoveryPage').then((m) => ({
    default: m.ProjectsDiscoveryPage,
  }))
);
const PublicProjectDetailPage = lazy(() =>
  import('../pages/public/PublicProjectDetailPage').then((m) => ({
    default: m.PublicProjectDetailPage,
  }))
);
const PublicMapPage = lazy(() =>
  import('../pages/public/PublicMapPage').then((m) => ({ default: m.PublicMapPage }))
);
const LoginPage = lazy(() =>
  import('../pages/public/LoginPage').then((m) => ({ default: m.LoginPage }))
);
const RegisterPage = lazy(() =>
  import('../pages/public/RegisterPage').then((m) => ({ default: m.RegisterPage }))
);
const CitizenDashboardPage = lazy(() =>
  import('../pages/citizen/CitizenDashboardPage').then((m) => ({
    default: m.CitizenDashboardPage,
  }))
);
const CitizenSavedPage = lazy(() =>
  import('../pages/citizen/CitizenSavedPage').then((m) => ({ default: m.CitizenSavedPage }))
);
const CitizenAlertsPage = lazy(() =>
  import('../pages/citizen/CitizenAlertsPage').then((m) => ({ default: m.CitizenAlertsPage }))
);
const CitizenProfilePage = lazy(() =>
  import('../pages/citizen/CitizenProfilePage').then((m) => ({
    default: m.CitizenProfilePage,
  }))
);
const GovernmentCompatShell = lazy(() =>
  import('../layouts/GovernmentCompatShell').then((m) => ({
    default: m.GovernmentCompatShell,
  }))
);
const NotFoundPage = lazy(() =>
  import('../pages/NotFoundPage').then((m) => ({ default: m.NotFoundPage }))
);

function RouteLoadingFallback() {
  return (
    <div className="us-theme-light" style={{ padding: '48px 0' }}>
      <PageContainer style={{ maxWidth: '840px' }}>
        <SkeletonCard lines={4} />
      </PageContainer>
    </div>
  );
}

export function AppRouter() {
  return (
    <Suspense fallback={<RouteLoadingFallback />}>
      <Routes>
        {/* Public Experience (Zero authentication required) */}
        <Route element={<PublicLayout />}>
          <Route index element={<LandingPage />} />
          <Route path="projects" element={<ProjectsDiscoveryPage />} />
          <Route path="projects/:projectId" element={<PublicProjectDetailPage />} />
          <Route path="map" element={<PublicMapPage />} />
          <Route path="login" element={<LoginPage />} />
          <Route path="register" element={<RegisterPage />} />
        </Route>

        {/* Citizen Workspace (Authenticated accounts) */}
        <Route
          path="citizen"
          element={
            <RequireAuth>
              <CitizenLayout />
            </RequireAuth>
          }
        >
          <Route index element={<CitizenDashboardPage />} />
          <Route path="saved" element={<CitizenSavedPage />} />
          <Route path="alerts" element={<CitizenAlertsPage />} />
          <Route path="profile" element={<CitizenProfilePage />} />
        </Route>

        {/* Government Official & Admin Compatibility Routes (All Phase 1-10 engines preserved) */}
        <Route
          path="gov/dashboard"
          element={
            <RequireRole allowedRoles={['official', 'admin']}>
              <GovernmentCompatShell activeView="dashboard" />
            </RequireRole>
          }
        />
        <Route
          path="gov/projects"
          element={
            <RequireRole allowedRoles={['official', 'admin']}>
              <GovernmentCompatShell activeView="intelligence" />
            </RequireRole>
          }
        />
        <Route
          path="gov/projects/:projectId"
          element={
            <RequireRole allowedRoles={['official', 'admin']}>
              <GovernmentCompatShell activeView="intelligence" />
            </RequireRole>
          }
        />
        <Route
          path="gov/risk"
          element={
            <RequireRole allowedRoles={['official', 'admin']}>
              <GovernmentCompatShell activeView="risk" />
            </RequireRole>
          }
        />
        <Route
          path="gov/geotemporal"
          element={
            <RequireRole allowedRoles={['official', 'admin']}>
              <GovernmentCompatShell activeView="geotemporal" />
            </RequireRole>
          }
        />
        <Route
          path="gov/faircost"
          element={
            <RequireRole allowedRoles={['official', 'admin']}>
              <GovernmentCompatShell activeView="faircost" />
            </RequireRole>
          }
        />
        <Route
          path="gov/projectpulse"
          element={
            <RequireRole allowedRoles={['official', 'admin']}>
              <GovernmentCompatShell activeView="projectpulse" />
            </RequireRole>
          }
        />
        <Route
          path="gov/evidence"
          element={
            <RequireRole allowedRoles={['official', 'admin']}>
              <GovernmentCompatShell activeView="workflow" />
            </RequireRole>
          }
        />
        <Route
          path="gov/audit"
          element={
            <RequireRole allowedRoles={['official', 'admin']}>
              <GovernmentCompatShell activeView="explainaudit" />
            </RequireRole>
          }
        />
        <Route
          path="gov/audit/:projectId"
          element={
            <RequireRole allowedRoles={['official', 'admin']}>
              <GovernmentCompatShell activeView="explainaudit" />
            </RequireRole>
          }
        />
        <Route
          path="gov/map"
          element={
            <RequireRole allowedRoles={['official', 'admin']}>
              <GovernmentCompatShell activeView="map" />
            </RequireRole>
          }
        />
        <Route
          path="admin"
          element={
            <RequireRole allowedRoles={['admin']}>
              <GovernmentCompatShell activeView="admin_panel" />
            </RequireRole>
          }
        />

        {/* Fallback 404 inside Public Layout */}
        <Route element={<PublicLayout />}>
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Routes>
    </Suspense>
  );
}
