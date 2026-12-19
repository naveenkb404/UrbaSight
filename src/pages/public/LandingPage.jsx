import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Activity,
  ArrowRight,
  Compass,
  IndianRupee,
  Layers,
  MapIcon,
  MapPin,
  Search,
  ShieldCheck,
} from '../../components/Icons';
import {
  Badge,
  Button,
  Card,
  CardBody,
  EmptyState,
  ErrorState,
  PageContainer,
  Select,
  SkeletonCard,
} from '../../components/ui';
import { PublicProjectCard } from '../../components/public/PublicProjectCard';
import { fetchPublicProjectsRequest } from '../../api/projectsClient';
import {
  fetchPublicGeoDistribution,
  fetchPublicTerraLocationSummary,
} from '../../api/analyticsClient';
import { useAuth } from '../../context/useAuth';
import {
  COMMON_PROJECT_CATEGORIES,
  COMMON_PROJECT_STATUSES,
} from '../../utils/formatters';

const HERO_INFRASTRUCTURE_IMAGE =
  'https://images.unsplash.com/photo-1486406146926-c627a92ad1ab?auto=format&fit=crop&w=1400&q=85';

export function LandingPage() {
  const navigate = useNavigate();
  const { isAuthenticated } = useAuth();

  // Search bar state (mapped strictly to supported GET /api/v1/projects/public params)
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedCategory, setSelectedCategory] = useState('');
  const [selectedStatus, setSelectedStatus] = useState('');

  // Live backend snapshots
  const [recentProjects, setRecentProjects] = useState([]);
  const [projectsTotal, setProjectsTotal] = useState(0);
  const [projectsLoading, setProjectsLoading] = useState(true);
  const [projectsError, setProjectsError] = useState('');
  const [reloadTick, setReloadTick] = useState(0);

  const [geoSummary, setGeoSummary] = useState(null);
  const [terraSummary, setTerraSummary] = useState(null);

  useEffect(() => {
    let cancelled = false;
    fetchPublicProjectsRequest({ page: 1, pageSize: 6, sortBy: 'updated_at', sortOrder: 'desc' })
      .then((res) => {
        if (cancelled) return;
        setRecentProjects(res.items || []);
        setProjectsTotal(Number(res.total || 0));
        setProjectsError('');
      })
      .catch((err) => {
        if (cancelled) return;
        setProjectsError(err.message || 'Unable to connect to the public project registry.');
      })
      .finally(() => {
        if (!cancelled) setProjectsLoading(false);
      });

    fetchPublicGeoDistribution()
      .then((res) => {
        if (!cancelled) setGeoSummary(res);
      })
      .catch(() => {
        if (!cancelled) setGeoSummary(null);
      });

    fetchPublicTerraLocationSummary()
      .then((res) => {
        if (!cancelled) setTerraSummary(res);
      })
      .catch(() => {
        if (!cancelled) setTerraSummary(null);
      });

    return () => {
      cancelled = true;
    };
  }, [reloadTick]);

  const handleSearchSubmit = (e) => {
    e.preventDefault();
    const qs = new URLSearchParams();
    if (searchQuery.trim()) qs.set('search', searchQuery.trim());
    if (selectedCategory) qs.set('category', selectedCategory);
    if (selectedStatus) qs.set('status', selectedStatus);
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    navigate(`/projects${suffix}`);
  };

  const handleRetryProjects = () => {
    setProjectsLoading(true);
    setProjectsError('');
    setReloadTick((t) => t + 1);
  };

  return (
    <div>
      {/* 1. Architectural Hero */}
      <section className="us-hero">
        <PageContainer>
          <div className="us-hero__grid">
            <div>
              <div className="us-hero__eyebrow">
                <ShieldCheck size={14} />
                <span>Open Public Infrastructure Registry</span>
              </div>
              <h1 className="us-hero__title">See the Reality Behind Public Projects.</h1>
              <p className="us-hero__subtitle">
                Explore publicly funded civic infrastructure across districts and wards. Inspect
                sanctioned budgets, recorded expenditure, reported physical progress, and
                geographical coverage—open to every citizen without signing in.
              </p>
              <div className="us-hero__cta-row">
                <Button
                  variant="primary"
                  size="lg"
                  rightIcon={<ArrowRight size={17} />}
                  onClick={() => navigate('/projects')}
                >
                  Explore Projects
                </Button>
                <Button
                  variant="secondary"
                  size="lg"
                  leftIcon={<MapIcon size={17} />}
                  onClick={() => navigate('/map')}
                >
                  View Infrastructure Map
                </Button>
              </div>
            </div>

            <div className="us-hero__media">
              <img
                src={HERO_INFRASTRUCTURE_IMAGE}
                alt="Modern civic infrastructure architecture representing public development transparency"
              />
              <div className="us-hero__media-caption">
                <div>
                  <div style={{ fontWeight: 700, color: 'var(--us-text-primary)' }}>
                    Live Public Registry
                  </div>
                  <div style={{ color: 'var(--us-text-secondary)', fontSize: '0.78rem' }}>
                    {projectsLoading
                      ? 'Checking PostgreSQL registry...'
                      : projectsError
                        ? 'Registry offline — retry below'
                        : `${projectsTotal} active public ${projectsTotal === 1 ? 'project' : 'projects'} indexed`}
                  </div>
                </div>
                <Badge variant="mint">PostGIS Verified</Badge>
              </div>
            </div>
          </div>
        </PageContainer>
      </section>

      {/* 2. Floating Civic Search Bar */}
      <div className="us-floating-search-wrap">
        <PageContainer>
          <form
            className="us-floating-search"
            onSubmit={handleSearchSubmit}
            aria-label="Search public infrastructure projects"
          >
            <div className="us-field">
              <label htmlFor="landing-search" className="us-field__label">
                Project, District, or Code
              </label>
              <div className="us-search">
                <span className="us-search__icon" aria-hidden="true">
                  <Search size={16} />
                </span>
                <input
                  id="landing-search"
                  type="search"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="e.g. Water Supply, Pune, PRJ-101..."
                  className="us-input us-search__input"
                />
              </div>
            </div>

            <Select
              label="Category"
              value={selectedCategory}
              onChange={(e) => setSelectedCategory(e.target.value)}
              options={[
                { value: '', label: 'All Categories' },
                ...COMMON_PROJECT_CATEGORIES.map((c) => ({ value: c, label: c })),
              ]}
            />

            <Select
              label="Status"
              value={selectedStatus}
              onChange={(e) => setSelectedStatus(e.target.value)}
              options={[
                { value: '', label: 'All Statuses' },
                ...COMMON_PROJECT_STATUSES.map((s) => ({ value: s, label: s })),
              ]}
            />

            <Button type="submit" variant="primary" size="md" leftIcon={<Search size={16} />}>
              Search
            </Button>
          </form>
        </PageContainer>
      </div>

      {/* 3. Value Proposition Section */}
      <section id="how-it-works" className="us-section">
        <PageContainer>
          <div className="us-section__header">
            <div>
              <div className="us-section__eyebrow">How UrbaSight Works</div>
              <h2 className="us-section__title">
                AI-Verified Transparency for Every Rupee Spent.
              </h2>
              <p className="us-section__subtitle">
                UrbaSight pairs open civic records with deterministic multi-engine analysis so
                citizens and public oversight teams can review infrastructure progress with clear
                evidence rather than opaque paperwork.
              </p>
            </div>
          </div>

          <div className="us-grid-3">
            <Card>
              <CardBody style={{ padding: '26px' }}>
                <div className="us-feature-icon" aria-hidden="true">
                  <Layers size={20} />
                </div>
                <h3 style={{ fontSize: '1.08rem', fontWeight: 700, margin: '0 0 8px' }}>
                  Geospatial & Ground Evidence
                </h3>
                <p style={{ margin: 0, fontSize: '0.9rem', color: 'var(--us-text-secondary)' }}>
                  PostGIS coordinate indexing maps active projects across states and districts while
                  authorized officials verify site photographs and visual progress records.
                </p>
              </CardBody>
            </Card>

            <Card>
              <CardBody style={{ padding: '26px' }}>
                <div className="us-feature-icon" aria-hidden="true">
                  <IndianRupee size={20} />
                </div>
                <h3 style={{ fontSize: '1.08rem', fontWeight: 700, margin: '0 0 8px' }}>
                  Budget vs Progress Audit
                </h3>
                <p style={{ margin: 0, fontSize: '0.9rem', color: 'var(--us-text-secondary)' }}>
                  FairCost and ProjectPulse compare sanctioned budgets, reported expenditure, and
                  scheduled timelines—flagging discrepancies as signals for review, never
                  unverified accusations.
                </p>
              </CardBody>
            </Card>

            <Card>
              <CardBody style={{ padding: '26px' }}>
                <div className="us-feature-icon" aria-hidden="true">
                  <Activity size={20} />
                </div>
                <h3 style={{ fontSize: '1.08rem', fontWeight: 700, margin: '0 0 8px' }}>
                  Transparent Project Monitoring
                </h3>
                <p style={{ margin: 0, fontSize: '0.9rem', color: 'var(--us-text-secondary)' }}>
                  Browse active projects openly without an account, or sign in as a Citizen to save
                  a personal watchlist and track recorded updates in your preferred locality.
                </p>
              </CardBody>
            </Card>
          </div>
        </PageContainer>
      </section>

      {/* 4. Live Public Project Snapshot */}
      <section className="us-section us-section--white">
        <PageContainer>
          <div className="us-section__header">
            <div>
              <div className="us-section__eyebrow">Live Public Registry</div>
              <h2 className="us-section__title">Recently Updated Public Projects</h2>
              <p className="us-section__subtitle">
                Every record below is queried live from the UrbaSight public transparency endpoint.
              </p>
            </div>
            <Button
              variant="secondary"
              rightIcon={<ArrowRight size={15} />}
              onClick={() => navigate('/projects')}
            >
              View All Projects
            </Button>
          </div>

          {projectsLoading ? (
            <div className="us-grid-3">
              <SkeletonCard lines={4} />
              <SkeletonCard lines={4} />
              <SkeletonCard lines={4} />
            </div>
          ) : projectsError ? (
            <ErrorState
              title="Public project registry is currently unreachable"
              description={projectsError}
              onRetry={handleRetryProjects}
            />
          ) : recentProjects.length === 0 ? (
            <EmptyState
              icon={<Compass size={22} />}
              title="No public infrastructure projects recorded yet"
              description="The live PostgreSQL registry currently contains 0 active public projects. Once administrators or government officials publish infrastructure projects, they will appear here automatically."
              action={
                <Button variant="secondary" onClick={() => navigate('/map')}>
                  Open Infrastructure Map
                </Button>
              }
            />
          ) : (
            <div className="us-grid-3">
              {recentProjects.map((project) => (
                <PublicProjectCard key={project.id} project={project} />
              ))}
            </div>
          )}
        </PageContainer>
      </section>

      {/* 5. Infrastructure Map Coverage Preview */}
      <section className="us-section">
        <PageContainer>
          <Card elevated>
            <CardBody style={{ padding: '32px' }}>
              <div className="us-grid-2" style={{ alignItems: 'center' }}>
                <div>
                  <div className="us-section__eyebrow">PostGIS Spatial Coverage</div>
                  <h2 className="us-section__title" style={{ marginBottom: '12px' }}>
                    Inspect Public Works on the Infrastructure Map
                  </h2>
                  <p style={{ color: 'var(--us-text-secondary)', margin: '0 0 22px', fontSize: '0.94rem' }}>
                    Explore geocoded project locations, regional distribution across states and
                    districts, and transparent coordinate completeness metrics powered directly by
                    PostGIS.
                  </p>
                  <div style={{ display: 'flex', gap: '12px', flexWrap: 'wrap' }}>
                    <Button
                      variant="primary"
                      leftIcon={<MapPin size={16} />}
                      onClick={() => navigate('/map')}
                    >
                      Open Interactive Map
                    </Button>
                    <Button variant="secondary" onClick={() => navigate('/projects')}>
                      Browse List View
                    </Button>
                  </div>
                </div>

                <div
                  style={{
                    background: 'var(--us-color-bg)',
                    border: '1px solid var(--us-border)',
                    borderRadius: '14px',
                    padding: '24px',
                    display: 'grid',
                    gridTemplateColumns: 'repeat(2, minmax(0, 1fr))',
                    gap: '16px',
                  }}
                >
                  <div>
                    <div className="us-metric-label">Active Projects</div>
                    <div style={{ fontSize: '1.6rem', fontWeight: 800, marginTop: '4px' }}>
                      {terraSummary ? terraSummary.total_active_projects : geoSummary ? geoSummary.total_projects : '—'}
                    </div>
                  </div>
                  <div>
                    <div className="us-metric-label">Geocoded Sites</div>
                    <div style={{ fontSize: '1.6rem', fontWeight: 800, marginTop: '4px' }}>
                      {terraSummary ? terraSummary.geocoded_projects : geoSummary ? geoSummary.geocoded_projects : '—'}
                    </div>
                  </div>
                  <div>
                    <div className="us-metric-label">States Covered</div>
                    <div style={{ fontSize: '1.6rem', fontWeight: 800, marginTop: '4px' }}>
                      {terraSummary ? terraSummary.states_covered : geoSummary ? geoSummary.by_state.length : '—'}
                    </div>
                  </div>
                  <div>
                    <div className="us-metric-label">Districts Covered</div>
                    <div style={{ fontSize: '1.6rem', fontWeight: 800, marginTop: '4px' }}>
                      {terraSummary ? terraSummary.districts_covered : geoSummary ? geoSummary.by_district.length : '—'}
                    </div>
                  </div>
                </div>
              </div>
            </CardBody>
          </Card>
        </PageContainer>
      </section>

      {/* 6. Soft-Mint Citizen Locality Banner */}
      <section className="us-section" style={{ paddingTop: 0 }}>
        <PageContainer>
          <div className="us-mint-banner">
            <div style={{ maxWidth: '600px' }}>
              <Badge variant="teal" style={{ marginBottom: '12px' }}>
                Optional Citizen Workspace
              </Badge>
              <h2 className="us-section__title" style={{ marginBottom: '8px' }}>
                Stay informed about the projects shaping your neighbourhood.
              </h2>
              <p style={{ margin: 0, color: 'var(--us-color-deep-teal)', fontSize: '0.95rem' }}>
                Save your state, district, or ward manually—never tracked without your consent—to
                bookmark local public projects and see real status updates in one place.
              </p>
            </div>
            <div style={{ display: 'flex', gap: '12px', flexWrap: 'wrap' }}>
              {isAuthenticated ? (
                <Button variant="primary" size="lg" onClick={() => navigate('/citizen/profile')}>
                  Manage Locality Preferences
                </Button>
              ) : (
                <>
                  <Button variant="primary" size="lg" onClick={() => navigate('/register')}>
                    Create Citizen Account
                  </Button>
                  <Link
                    to="/projects"
                    className="us-btn us-btn--secondary us-btn--lg"
                  >
                    Continue Anonymously
                  </Link>
                </>
              )}
            </div>
          </div>
        </PageContainer>
      </section>
    </div>
  );
}
