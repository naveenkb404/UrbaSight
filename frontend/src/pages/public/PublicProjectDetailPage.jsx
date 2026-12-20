import React, { useEffect, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  Activity,
  ArrowLeft,
  Bookmark,
  Building2,
  Calendar,
  IndianRupee,
  Info,
  MapPin,
} from '../../components/Icons';
import {
  Badge,
  Breadcrumbs,
  Button,
  Card,
  CardBody,
  CardHeader,
  CardTitle,
  ErrorState,
  PageContainer,
  SkeletonCard,
  StatusIndicator,
} from '../../components/ui';
import { PublicProjectCard } from '../../components/public/PublicProjectCard';
import {
  fetchPublicProjectById,
  fetchPublicProjectsRequest,
} from '../../api/projectsClient';
import {
  fetchPublicFairCost,
  fetchPublicProjectPulse,
} from '../../api/analyticsClient';
import { useAuth } from '../../context/useAuth';
import {
  formatCurrencyINR,
  formatDateReadable,
  formatDateTimeReadable,
  formatEnumLabel,
  formatExactINR,
  getStatusTone,
} from '../../utils/formatters';

export function PublicProjectDetailPage() {
  const { projectId } = useParams();
  const navigate = useNavigate();
  const { isAuthenticated, savedProjectIds, toggleSaveProject } = useAuth();

  const [project, setProject] = useState(null);
  const [pulse, setPulse] = useState(null);
  const [fairCost, setFairCost] = useState(null);
  const [relatedProjects, setRelatedProjects] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [notFound, setNotFound] = useState(false);
  const [saving, setSaving] = useState(false);
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    let cancelled = false;

    fetchPublicProjectById(projectId)
      .then((proj) => {
        if (cancelled) return;
        setProject(proj);
        setError('');
        setNotFound(false);

        // Fetch public-safe analytical summaries and related projects in parallel
        fetchPublicProjectPulse(proj.id)
          .then((res) => {
            if (!cancelled) setPulse(res);
          })
          .catch(() => {
            if (!cancelled) setPulse(null);
          });

        fetchPublicFairCost(proj.id)
          .then((res) => {
            if (!cancelled) setFairCost(res);
          })
          .catch(() => {
            if (!cancelled) setFairCost(null);
          });

        fetchPublicProjectsRequest({
          district: proj.district,
          page: 1,
          pageSize: 4,
        })
          .then((res) => {
            if (!cancelled) {
              setRelatedProjects((res.items || []).filter((item) => item.id !== proj.id).slice(0, 3));
            }
          })
          .catch(() => {
            if (!cancelled) setRelatedProjects([]);
          });
      })
      .catch((err) => {
        if (cancelled) return;
        if (err.status === 404 || err.status === 422) {
          setNotFound(true);
          setError('This public project record could not be found or is no longer active.');
        } else {
          setError(err.message || 'Unable to load public project details.');
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [projectId, reloadKey]);

  const isSaved = project ? savedProjectIds.has(project.id) : false;

  const handleToggleSave = async () => {
    if (!project) return;
    if (!isAuthenticated) {
      navigate('/login', {
        state: {
          from: { pathname: `/projects/${project.id}` },
          notice: 'Sign in with a citizen account to save this project to your watchlist.',
        },
      });
      return;
    }
    setSaving(true);
    try {
      await toggleSaveProject(project.id);
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return (
      <PageContainer style={{ paddingTop: '36px', paddingBottom: '64px' }}>
        <SkeletonCard lines={6} />
      </PageContainer>
    );
  }

  if (notFound || error || !project) {
    return (
      <PageContainer style={{ paddingTop: '48px', paddingBottom: '64px', maxWidth: '720px' }}>
        <ErrorState
          title={notFound ? 'Project Not Found' : 'Unable to load project'}
          description={error || 'The requested project record is unavailable.'}
          onRetry={
            notFound
              ? undefined
              : () => {
                  setLoading(true);
                  setError('');
                  setReloadKey((k) => k + 1);
                }
          }
        />
        <div style={{ textAlign: 'center', marginTop: '20px' }}>
          <Button variant="secondary" leftIcon={<ArrowLeft size={15} />} onClick={() => navigate('/projects')}>
            Back to Public Projects
          </Button>
        </div>
      </PageContainer>
    );
  }

  const progress = Math.min(100, Math.max(0, Number(project.reported_progress || 0)));
  const sanctionedNum = Number(project.sanctioned_amount || 0);
  const expenditureNum = Number(project.expenditure_amount || 0);
  const utilizationPct =
    fairCost?.expenditure_utilization_pct !== null && fairCost?.expenditure_utilization_pct !== undefined
      ? Number(fairCost.expenditure_utilization_pct)
      : sanctionedNum > 0
        ? (expenditureNum / sanctionedNum) * 100
        : null;

  return (
    <div style={{ padding: '32px 0 64px' }}>
      <PageContainer>
        <Breadcrumbs
          items={[
            { id: 'home', label: 'Home', onClick: () => navigate('/') },
            { id: 'projects', label: 'Explore Projects', onClick: () => navigate('/projects') },
            { id: 'current', label: project.project_code },
          ]}
          className=""
        />

        {/* Header Summary */}
        <div
          style={{
            marginTop: '20px',
            marginBottom: '28px',
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'flex-start',
            gap: '20px',
            flexWrap: 'wrap',
          }}
        >
          <div style={{ maxWidth: '760px' }}>
            <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap', marginBottom: '12px' }}>
              <Badge variant="mint">{project.project_category}</Badge>
              <StatusIndicator
                label={project.project_status || 'Sanctioned'}
                tone={getStatusTone(project.project_status)}
              />
              <Badge variant="neutral">{project.project_code}</Badge>
            </div>
            <h1 className="us-section__title" style={{ fontSize: 'clamp(1.6rem, 3vw, 2.25rem)' }}>
              {project.project_name}
            </h1>
            <div
              style={{
                display: 'flex',
                flexWrap: 'wrap',
                gap: '16px',
                marginTop: '10px',
                fontSize: '0.9rem',
                color: 'var(--us-text-secondary)',
              }}
            >
              <span style={{ display: 'inline-flex', alignItems: 'center', gap: '6px' }}>
                <MapPin size={15} />
                {[project.project_location, project.city, project.district, project.state]
                  .filter(Boolean)
                  .join(', ')}
              </span>
              <span style={{ display: 'inline-flex', alignItems: 'center', gap: '6px' }}>
                <Building2 size={15} />
                {project.implementing_authority || 'Implementing authority not specified'}
              </span>
            </div>
          </div>

          <div style={{ display: 'flex', gap: '10px', flexWrap: 'wrap' }}>
            <Button
              variant={isSaved ? 'mint' : 'secondary'}
              leftIcon={<Bookmark size={16} filled={isSaved} />}
              loading={saving}
              onClick={handleToggleSave}
            >
              {isSaved ? 'Saved in Watchlist' : 'Save Project'}
            </Button>
            <Button variant="ghost" onClick={() => navigate('/map')}>
              View on Map
            </Button>
          </div>
        </div>

        {/* Key Metric Cards */}
        <div className="us-stat-grid" style={{ marginBottom: '28px' }}>
          <Card>
            <CardBody style={{ padding: '20px' }}>
              <div className="us-metric-label">Sanctioned Budget</div>
              <div style={{ fontSize: '1.45rem', fontWeight: 800, marginTop: '6px' }}>
                {formatCurrencyINR(project.sanctioned_amount)}
              </div>
              <div style={{ fontSize: '0.78rem', color: 'var(--us-text-secondary)', marginTop: '4px' }}>
                {formatExactINR(project.sanctioned_amount)}
              </div>
            </CardBody>
          </Card>

          <Card>
            <CardBody style={{ padding: '20px' }}>
              <div className="us-metric-label">Recorded Expenditure</div>
              <div style={{ fontSize: '1.45rem', fontWeight: 800, marginTop: '6px' }}>
                {formatCurrencyINR(project.expenditure_amount)}
              </div>
              <div style={{ fontSize: '0.78rem', color: 'var(--us-text-secondary)', marginTop: '4px' }}>
                {utilizationPct !== null
                  ? `${utilizationPct.toFixed(1)}% of sanctioned amount`
                  : 'Utilization unavailable'}
              </div>
            </CardBody>
          </Card>

          <Card>
            <CardBody style={{ padding: '20px' }}>
              <div className="us-metric-label">Reported Progress</div>
              <div style={{ fontSize: '1.45rem', fontWeight: 800, marginTop: '6px' }}>
                {progress.toFixed(0)}%
              </div>
              <div className="us-progress-bar" style={{ marginTop: '10px' }}>
                <div className="us-progress-bar__fill" style={{ width: `${progress}%` }} />
              </div>
            </CardBody>
          </Card>

          <Card>
            <CardBody style={{ padding: '20px' }}>
              <div className="us-metric-label">Expected Completion</div>
              <div style={{ fontSize: '1.25rem', fontWeight: 800, marginTop: '6px' }}>
                {formatDateReadable(project.expected_completion_date)}
              </div>
              <div style={{ fontSize: '0.78rem', color: 'var(--us-text-secondary)', marginTop: '4px' }}>
                Start: {formatDateReadable(project.start_date)}
              </div>
            </CardBody>
          </Card>
        </div>

        {/* Main Detail Grid */}
        <div className="us-grid-2" style={{ marginBottom: '28px' }}>
          {/* Overview & Location */}
          <Card>
            <CardHeader>
              <CardTitle>Project Overview & Location</CardTitle>
            </CardHeader>
            <CardBody style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
              <p style={{ margin: 0, color: 'var(--us-text-secondary)', fontSize: '0.94rem' }}>
                {project.description || 'No additional public description has been recorded for this project yet.'}
              </p>

              <dl
                style={{
                  display: 'grid',
                  gridTemplateColumns: 'repeat(2, minmax(0, 1fr))',
                  gap: '12px',
                  margin: 0,
                  padding: '14px',
                  borderRadius: '10px',
                  background: 'var(--us-color-bg)',
                  border: '1px solid var(--us-border)',
                  fontSize: '0.86rem',
                }}
              >
                <div>
                  <dt className="us-metric-label">District / State</dt>
                  <dd style={{ margin: '2px 0 0', fontWeight: 600 }}>
                    {project.district}, {project.state}
                  </dd>
                </div>
                <div>
                  <dt className="us-metric-label">City / Local Area</dt>
                  <dd style={{ margin: '2px 0 0', fontWeight: 600 }}>
                    {[project.city, project.local_area].filter(Boolean).join(' · ') || 'Not specified'}
                  </dd>
                </div>
                <div>
                  <dt className="us-metric-label">Pincode</dt>
                  <dd style={{ margin: '2px 0 0', fontWeight: 600 }}>
                    {project.pincode || 'Not specified'}
                  </dd>
                </div>
                <div>
                  <dt className="us-metric-label">WGS84 Coordinates</dt>
                  <dd style={{ margin: '2px 0 0', fontWeight: 600, fontFamily: 'var(--us-font-mono)', fontSize: '0.8rem' }}>
                    {project.latitude !== null && project.longitude !== null
                      ? `${Number(project.latitude).toFixed(5)}, ${Number(project.longitude).toFixed(5)}`
                      : 'Coordinates not yet recorded'}
                  </dd>
                </div>
                <div>
                  <dt className="us-metric-label">Last Updated</dt>
                  <dd style={{ margin: '2px 0 0', fontWeight: 600 }}>
                    {formatDateTimeReadable(project.updated_at)}
                  </dd>
                </div>
                <div>
                  <dt className="us-metric-label">Record Created</dt>
                  <dd style={{ margin: '2px 0 0', fontWeight: 600 }}>
                    {formatDateReadable(project.created_at)}
                  </dd>
                </div>
              </dl>
            </CardBody>
          </Card>

          {/* Public Transparency Intelligence Summaries (ProjectPulse + FairCost Public Endpoints) */}
          <Card>
            <CardHeader>
              <CardTitle>Public Transparency Summary</CardTitle>
            </CardHeader>
            <CardBody style={{ display: 'flex', flexDirection: 'column', gap: '18px' }}>
              <div
                style={{
                  padding: '14px',
                  borderRadius: '10px',
                  background: 'var(--us-color-bg)',
                  border: '1px solid var(--us-border)',
                }}
              >
                <div
                  style={{
                    display: 'flex',
                    justifyContent: 'space-between',
                    alignItems: 'center',
                    gap: '10px',
                    marginBottom: '8px',
                  }}
                >
                  <span style={{ display: 'inline-flex', alignItems: 'center', gap: '6px', fontWeight: 700, fontSize: '0.9rem' }}>
                    <Activity size={16} />
                    Timeline & Progress (ProjectPulse)
                  </span>
                  {pulse ? (
                    <StatusIndicator
                      label={formatEnumLabel(pulse.timeline_condition)}
                      tone={getStatusTone(pulse.health_indicator)}
                    />
                  ) : (
                    <Badge variant="neutral">Unavailable</Badge>
                  )}
                </div>
                <p style={{ margin: 0, fontSize: '0.86rem', color: 'var(--us-text-secondary)' }}>
                  {pulse
                    ? pulse.explanation
                    : 'Public progress schedule summary is not currently available for this record.'}
                </p>
                {pulse?.expected_progress !== null && pulse?.expected_progress !== undefined && (
                  <div style={{ marginTop: '8px', fontSize: '0.8rem', color: 'var(--us-text-secondary)' }}>
                    <Calendar size={13} style={{ verticalAlign: 'middle', marginRight: '5px' }} />
                    Expected progress by schedule: <strong>{Number(pulse.expected_progress).toFixed(1)}%</strong>
                  </div>
                )}
              </div>

              <div
                style={{
                  padding: '14px',
                  borderRadius: '10px',
                  background: 'var(--us-color-bg)',
                  border: '1px solid var(--us-border)',
                }}
              >
                <div
                  style={{
                    display: 'flex',
                    justifyContent: 'space-between',
                    alignItems: 'center',
                    gap: '10px',
                    marginBottom: '8px',
                  }}
                >
                  <span style={{ display: 'inline-flex', alignItems: 'center', gap: '6px', fontWeight: 700, fontSize: '0.9rem' }}>
                    <IndianRupee size={16} />
                    Expenditure Review (FairCost)
                  </span>
                  {fairCost ? (
                    <StatusIndicator
                      label={formatEnumLabel(fairCost.risk_classification)}
                      tone={getStatusTone(fairCost.risk_classification)}
                    />
                  ) : (
                    <Badge variant="neutral">Unavailable</Badge>
                  )}
                </div>
                <p style={{ margin: 0, fontSize: '0.86rem', color: 'var(--us-text-secondary)' }}>
                  {fairCost
                    ? fairCost.explanation
                    : 'Public expenditure summary is not currently available for this record.'}
                </p>
              </div>

              <div
                style={{
                  display: 'flex',
                  gap: '10px',
                  padding: '12px 14px',
                  borderRadius: '10px',
                  background: 'var(--us-color-soft-mint)',
                  border: '1px solid var(--us-color-mint-accent)',
                  fontSize: '0.8rem',
                  color: 'var(--us-color-deep-teal)',
                }}
              >
                <Info size={16} style={{ flexShrink: 0, marginTop: '2px' }} />
                <span>
                  Only public transparency fields are displayed here. Internal audit dossiers,
                  contractor network graphs, and restricted evidence reviews are reserved for
                  authorized oversight personnel.
                </span>
              </div>
            </CardBody>
          </Card>
        </div>

        {/* Related Projects in Same District */}
        {relatedProjects.length > 0 && (
          <section style={{ marginTop: '40px' }}>
            <div className="us-section__header" style={{ marginBottom: '20px' }}>
              <div>
                <div className="us-section__eyebrow">Nearby Public Works</div>
                <h2 className="us-section__title" style={{ fontSize: '1.35rem' }}>
                  Other Public Projects in {project.district}
                </h2>
              </div>
              <Link
                to={`/projects?district=${encodeURIComponent(project.district)}`}
                className="us-btn us-btn--secondary us-btn--sm"
              >
                View District Projects
              </Link>
            </div>
            <div className="us-grid-3">
              {relatedProjects.map((item) => (
                <PublicProjectCard key={item.id} project={item} />
              ))}
            </div>
          </section>
        )}
      </PageContainer>
    </div>
  );
}
