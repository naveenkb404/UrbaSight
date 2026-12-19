import React, { Suspense, lazy } from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';
import { PublicLayout } from '../layouts/PublicLayout';
import { CitizenLayout } from '../layouts/CitizenLayout';
import { AdminLayout } from '../layouts/AdminLayout';
import { GovernmentLayout } from '../layouts/GovernmentLayout';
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
const OfficerApplyPage = lazy(() =>
  import('../pages/official/OfficerApplyPage').then((m) => ({ default: m.OfficerApplyPage }))
);
const OfficerStatusPage = lazy(() =>
  import('../pages/official/OfficerStatusPage').then((m) => ({ default: m.OfficerStatusPage }))
);
const OfficerLoginPage = lazy(() =>
  import('../pages/official/OfficerLoginPage').then((m) => ({ default: m.OfficerLoginPage }))
);
const OfficerMfaSetupPage = lazy(() =>
  import('../pages/official/OfficerMfaSetupPage').then((m) => ({ default: m.OfficerMfaSetupPage }))
);
const OfficerMfaVerifyPage = lazy(() =>
  import('../pages/official/OfficerMfaVerifyPage').then((m) => ({
    default: m.OfficerMfaVerifyPage,
  }))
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
// Stage D Administrator Workspace Pages
const AdminOverviewPage = lazy(() =>
  import('../pages/admin/AdminOverviewPage').then((m) => ({ default: m.AdminOverviewPage }))
);
const AdminApplicationsPage = lazy(() =>
  import('../pages/admin/AdminApplicationsPage').then((m) => ({ default: m.AdminApplicationsPage }))
);
const AdminApplicationDetailPage = lazy(() =>
  import('../pages/admin/AdminApplicationDetailPage').then((m) => ({
    default: m.AdminApplicationDetailPage,
  }))
);
const AdminUsersPage = lazy(() =>
  import('../pages/admin/AdminUsersPage').then((m) => ({ default: m.AdminUsersPage }))
);
const AdminUserDetailPage = lazy(() =>
  import('../pages/admin/AdminUserDetailPage').then((m) => ({ default: m.AdminUserDetailPage }))
);
const AdminInvitationsPage = lazy(() =>
  import('../pages/admin/AdminInvitationsPage').then((m) => ({ default: m.AdminInvitationsPage }))
);
const AdminInvitationCreatePage = lazy(() =>
  import('../pages/admin/AdminInvitationCreatePage').then((m) => ({
    default: m.AdminInvitationCreatePage,
  }))
);
const AcceptAdminInvitePage = lazy(() =>
  import('../pages/admin/AcceptAdminInvitePage').then((m) => ({ default: m.AcceptAdminInvitePage }))
);
const AdminAuditLogsPage = lazy(() =>
  import('../pages/admin/AdminAuditLogsPage').then((m) => ({ default: m.AdminAuditLogsPage }))
);
const AdminSessionsPage = lazy(() =>
  import('../pages/admin/AdminSessionsPage').then((m) => ({ default: m.AdminSessionsPage }))
);
// Stage E Government Official Workspace Pages
const GovDashboardPage = lazy(() =>
  import('../pages/gov/GovDashboardPage').then((m) => ({ default: m.GovDashboardPage }))
);
const GovProjectsPage = lazy(() =>
  import('../pages/gov/GovProjectsPage').then((m) => ({ default: m.GovProjectsPage }))
);
const GovProjectDetailPage = lazy(() =>
  import('../pages/gov/GovProjectDetailPage').then((m) => ({ default: m.GovProjectDetailPage }))
);
const GovProjectPulsePage = lazy(() =>
  import('../pages/gov/GovProjectPulsePage').then((m) => ({ default: m.GovProjectPulsePage }))
);
const GovFairCostPage = lazy(() =>
  import('../pages/gov/GovFairCostPage').then((m) => ({ default: m.GovFairCostPage }))
);
const GovGeoTemporalPage = lazy(() =>
  import('../pages/gov/GovGeoTemporalPage').then((m) => ({ default: m.GovGeoTemporalPage }))
);
const GovEvidencePage = lazy(() =>
  import('../pages/gov/GovEvidencePage').then((m) => ({ default: m.GovEvidencePage }))
);
const GovNetworkGuardPage = lazy(() =>
  import('../pages/gov/GovNetworkGuardPage').then((m) => ({ default: m.GovNetworkGuardPage }))
);
const GovTerraVerifyPage = lazy(() =>
  import('../pages/gov/GovTerraVerifyPage').then((m) => ({ default: m.GovTerraVerifyPage }))
);
const GovRiskFusionPage = lazy(() =>
  import('../pages/gov/GovRiskFusionPage').then((m) => ({ default: m.GovRiskFusionPage }))
);
const GovExplainAuditPage = lazy(() =>
  import('../pages/gov/GovExplainAuditPage').then((m) => ({ default: m.GovExplainAuditPage }))
);
const GovMapPage = lazy(() =>
  import('../pages/gov/GovMapPage').then((m) => ({ default: m.GovMapPage }))
);
const GovProfilePage = lazy(() =>
  import('../pages/gov/GovProfilePage').then((m) => ({ default: m.GovProfilePage }))
);
const GovSecurityPage = lazy(() =>
  import('../pages/gov/GovSecurityPage').then((m) => ({ default: m.GovSecurityPage }))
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
        {/* Public Experience, Officer Verification & Admin Invitation Acceptance */}
        <Route element={<PublicLayout />}>
          <Route index element={<LandingPage />} />
          <Route path="projects" element={<ProjectsDiscoveryPage />} />
          <Route path="projects/:projectId" element={<PublicProjectDetailPage />} />
          <Route path="map" element={<PublicMapPage />} />
          <Route path="login" element={<LoginPage />} />
          <Route path="register" element={<RegisterPage />} />

          {/* Stage C Officer Verification & MFA Routes */}
          <Route path="official/apply" element={<OfficerApplyPage />} />
          <Route path="official/login" element={<OfficerLoginPage />} />
          <Route
            path="official/status"
            element={
              <RequireAuth loginPath="/official/login">
                <OfficerStatusPage />
              </RequireAuth>
            }
          />
          <Route path="official/mfa/setup" element={<OfficerMfaSetupPage />} />
          <Route path="official/mfa/verify" element={<OfficerMfaVerifyPage />} />

          {/* Stage D Recipient-Bound Administrator Invitation Acceptance */}
          <Route path="admin/accept-invite/:token" element={<AcceptAdminInvitePage />} />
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

        {/* Stage D Civic Light Administrator Workspace */}
        <Route
          path="admin"
          element={
            <RequireRole allowedRoles={['admin']}>
              <AdminLayout />
            </RequireRole>
          }
        >
          <Route index element={<Navigate to="/admin/overview" replace />} />
          <Route path="overview" element={<AdminOverviewPage />} />
          <Route path="applications" element={<AdminApplicationsPage />} />
          <Route path="applications/:applicationId" element={<AdminApplicationDetailPage />} />
          <Route path="users" element={<AdminUsersPage />} />
          <Route path="users/:userId" element={<AdminUserDetailPage />} />
          <Route path="invitations" element={<AdminInvitationsPage />} />
          <Route path="invitations/create" element={<AdminInvitationCreatePage />} />
          <Route path="audit-logs" element={<AdminAuditLogsPage />} />
          <Route path="sessions" element={<AdminSessionsPage />} />
        </Route>

        {/* Legacy Project Registry Console compatibility route for Admins */}
        <Route
          path="admin/projects"
          element={
            <RequireRole allowedRoles={['admin']}>
              <GovernmentCompatShell activeView="admin_panel" />
            </RequireRole>
          }
        />

        {/* Stage E Civic Light Government Official Operations Workspace */}
        <Route
          path="gov"
          element={
            <RequireRole allowedRoles={['official', 'admin']}>
              <GovernmentLayout />
            </RequireRole>
          }
        >
          <Route index element={<Navigate to="/gov/dashboard" replace />} />
          <Route path="dashboard" element={<GovDashboardPage />} />
          <Route path="projects" element={<GovProjectsPage />} />
          <Route path="projects/:projectId" element={<GovProjectDetailPage />} />
          <Route path="projectpulse" element={<GovProjectPulsePage />} />
          <Route path="faircost" element={<GovFairCostPage />} />
          <Route path="geotemporal" element={<GovGeoTemporalPage />} />
          <Route path="evidence" element={<GovEvidencePage />} />
          <Route path="networkguard" element={<GovNetworkGuardPage />} />
          <Route path="terraverify" element={<GovTerraVerifyPage />} />
          <Route path="risk" element={<GovRiskFusionPage />} />
          <Route path="audit" element={<GovExplainAuditPage />} />
          <Route path="audit/:projectId" element={<GovExplainAuditPage />} />
          <Route path="map" element={<GovMapPage />} />
          <Route path="investigations" element={<Navigate to="/gov/risk" replace />} />
          <Route path="reviews" element={<Navigate to="/gov/audit" replace />} />
          <Route path="profile" element={<GovProfilePage />} />
          <Route path="security" element={<GovSecurityPage />} />
        </Route>

        {/* Fallback 404 inside Public Layout */}
        <Route element={<PublicLayout />}>
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Routes>
    </Suspense>
  );
}
