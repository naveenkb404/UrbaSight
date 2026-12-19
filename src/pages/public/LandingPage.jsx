import React, { useEffect, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Activity,
  ArrowRight,
  Compass,
  FileSearch,
  IndianRupee,
  Layers,
  MapIcon,
  MapPin,
  Search,
  ShieldCheck,
  Users,
} from '../../components/Icons';
import {
  Badge,
  Button,
  EmptyState,
  ErrorState,
  PageContainer,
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
  'https://images.unsplash.com/photo-1477959858617-67f85cf4f1df?auto=format&fit=crop&w=1800&q=85';

const ABOUT_CIVIC_IMAGE =
  'https://images.unsplash.com/photo-1486406146926-c627a92ad1ab?auto=format&fit=crop&w=1200&q=85';

const EDITORIAL_CIVIC_IMAGE =
  'https://images.unsplash.com/photo-1545324418-cc1a3fa10c00?auto=format&fit=crop&w=1200&q=85';

export function LandingPage() {
  const navigate = useNavigate();
  const { isAuthenticated } = useAuth();

  // Floating hero search bar state (mapped strictly to GET /api/v1/projects/public)
  const [searchQuery, setSearchQuery] = useState('');
  const [selectedCategory, setSelectedCategory] = useState('');
  const [selectedStatus, setSelectedStatus] = useState('');
  const [bottomLocalityQuery, setBottomLocalityQuery] = useState('');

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

  const handleBottomLocalitySubmit = (e) => {
    e.preventDefault();
    const trimmed = bottomLocalityQuery.trim();
    if (trimmed) {
      navigate(`/projects?search=${encodeURIComponent(trimmed)}`);
      return;
    }
    navigate(isAuthenticated ? '/citizen/profile' : '/register');
  };

  const handleRetryProjects = () => {
    setProjectsLoading(true);
    setProjectsError('');
    setReloadTick((t) => t + 1);
  };

  const activeProjectsCount = terraSummary
    ? terraSummary.total_active_projects
    : geoSummary
      ? geoSummary.total_projects
      : projectsTotal;
  const geocodedCount = terraSummary
    ? terraSummary.geocoded_projects
    : geoSummary
      ? geoSummary.geocoded_projects
      : null;
  const statesCount = terraSummary
    ? terraSummary.states_covered
    : geoSummary
      ? geoSummary.by_state.length
      : null;
  const districtsCount = terraSummary
    ? terraSummary.districts_covered
    : geoSummary
      ? geoSummary.by_district.length
      : null;

  return (
    <div className="us-landing">
      {/* 1. Dedicated Relative Hero Stage (Zero Clipping of Overlapping Search Card) */}
      <div className="us-hero-stage">
        <section className="us-hero-fullbleed">
          <div
            className="us-hero-fullbleed__bg"
            style={{ backgroundImage: `url(${HERO_INFRASTRUCTURE_IMAGE})` }}
            aria-hidden="true"
          />
          <div className="us-hero-fullbleed__scrim" aria-hidden="true" />

          <div className="us-hero-container us-hero-fullbleed__content">
            <div className="us-hero-fullbleed__copy">
              <h1 className="us-hero-fullbleed__title">
                <span className="us-hero-fullbleed__light">Track the</span>{' '}
                <strong>Public Projects</strong>
                <br />
                <span className="us-hero-fullbleed__light">that shape</span>{' '}
                <strong>Your City.</strong>
              </h1>
              <p className="us-hero-fullbleed__subtitle">
                Inspect government-funded civic works across districts and wards—sanctioned budgets,
                reported progress, geospatial mapping, and verified evidence, open to every citizen.
              </p>
              <div className="us-hero-fullbleed__links">
                <Link to="/projects" className="us-hero-fullbleed__cta">
                  <span>Browse Open Registry</span>
                  <ArrowRight size={16} />
                </Link>
                <Link to="/map" className="us-hero-fullbleed__ghost-link">
                  <MapIcon size={15} />
                  <span>Open Spatial Map</span>
                </Link>
              </div>
            </div>
          </div>
        </section>

        {/* 2. Floating White Search Card — Exact 50/50 Overlap Across Hero Bottom Edge */}
        <div className="us-float-search-band">
          <div className="us-hero-container">
            <form
              className="us-float-search-card"
              onSubmit={handleSearchSubmit}
              aria-label="Search public infrastructure projects"
            >
              <div className="us-float-search-field us-float-search-field--query">
                <label htmlFor="landing-search" className="us-float-search-field__label">
                  Project Search
                </label>
                <div className="us-float-search-field__control">
                  <MapPin size={15} className="us-float-search-field__icon" aria-hidden="true" />
                  <input
                    id="landing-search"
                    name="search"
                    type="search"
                    value={searchQuery}
                    onChange={(e) => setSearchQuery(e.target.value)}
                    placeholder="Search the public project you are looking for"
                    className="us-float-search-input"
                  />
                </div>
              </div>

              <div className="us-float-search-field us-float-search-field--divided">
                <label htmlFor="landing-category" className="us-float-search-field__label">
                  Category
                </label>
                <select
                  id="landing-category"
                  name="category"
                  value={selectedCategory}
                  onChange={(e) => setSelectedCategory(e.target.value)}
                  className="us-float-search-select"
                >
                  <option value="">All Infrastructure Categories</option>
                  {COMMON_PROJECT_CATEGORIES.map((c) => (
                    <option key={c} value={c}>
                      {c}
                    </option>
                  ))}
                </select>
              </div>

              <div className="us-float-search-field us-float-search-field--divided">
                <label htmlFor="landing-status" className="us-float-search-field__label">
                  Status
                </label>
                <select
                  id="landing-status"
                  name="status"
                  value={selectedStatus}
                  onChange={(e) => setSelectedStatus(e.target.value)}
                  className="us-float-search-select"
                >
                  <option value="">All Project Statuses</option>
                  {COMMON_PROJECT_STATUSES.map((s) => (
                    <option key={s} value={s}>
                      {s}
                    </option>
                  ))}
                </select>
              </div>

              <button
                type="submit"
                className="us-float-search-submit"
                aria-label="Search public projects"
                title="Search public projects"
              >
                <Search size={20} />
                <span className="us-float-search-submit__label">Search Projects</span>
              </button>
            </form>
          </div>
        </div>
      </div>

      {/* 3. Asymmetric "About UrbaSight" Architectural Showcase */}
      <section className="us-section us-section--white us-about-section">
        <PageContainer>
          <div className="us-about-showcase">
            <div className="us-about-media">
              <div className="us-about-media__frame">
                <img
                  src={ABOUT_CIVIC_IMAGE}
                  alt="Modern urban civic infrastructure representing open public oversight"
                />
              </div>

              {/* Floating Frosted Aqua Callout Card (Dribbble Signature) */}
              <div className="us-about-float-card">
                <div className="us-about-float-card__icon" aria-hidden="true">
                  <ShieldCheck size={18} />
                </div>
                <div>
                  <div className="us-about-float-card__title">Live PostGIS Registry</div>
                  <div className="us-about-float-card__meta">
                    {projectsLoading
                      ? 'Syncing PostgreSQL records...'
                      : projectsError
                        ? 'Connect backend for live counts'
                        : `${activeProjectsCount} active ${activeProjectsCount === 1 ? 'project' : 'projects'} indexed`}
                  </div>
                </div>
              </div>
            </div>

            <div className="us-about-copy">
              <div className="us-section__eyebrow">About UrbaSight</div>
              <h2 className="us-section__title us-about-copy__title">
                We are Delivering Transparent Civic Intelligence
              </h2>
              <p className="us-about-copy__body">
                UrbaSight pairs live public infrastructure records with deterministic geospatial,
                financial, and visual verification engines—giving citizens, officials, and auditors
                clear, traceable oversight without opaque paperwork.
              </p>

              <div className="us-about-metrics">
                <div className="us-about-metric">
                  <div className="us-about-metric__value">
                    {projectsError ? '—' : activeProjectsCount}
                  </div>
                  <div className="us-about-metric__label">Active Projects</div>
                </div>
                <div className="us-about-metric">
                  <div className="us-about-metric__value">
                    {geocodedCount !== null ? geocodedCount : '—'}
                  </div>
                  <div className="us-about-metric__label">Geocoded Sites</div>
                </div>
                <div className="us-about-metric">
                  <div className="us-about-metric__value">
                    {statesCount !== null ? statesCount : '—'}
                  </div>
                  <div className="us-about-metric__label">States Covered</div>
                </div>
                <div className="us-about-metric">
                  <div className="us-about-metric__value">
                    {districtsCount !== null ? districtsCount : '—'}
                  </div>
                  <div className="us-about-metric__label">Districts</div>
                </div>
              </div>

              <div style={{ display: 'flex', gap: '12px', flexWrap: 'wrap', marginTop: '24px' }}>
                <Button
                  variant="primary"
                  size="md"
                  rightIcon={<ArrowRight size={15} />}
                  onClick={() => navigate('/projects')}
                >
                  Explore Public Registry
                </Button>
                <Button
                  variant="secondary"
                  size="md"
                  leftIcon={<MapPin size={15} />}
                  onClick={() => navigate('/map')}
                >
                  Open PostGIS Map
                </Button>
              </div>
            </div>
          </div>
        </PageContainer>
      </section>

      {/* 4. Live Public Project Registry Snapshot */}
      <section className="us-section">
        <PageContainer>
          <div className="us-section__header">
            <div>
              <div className="us-section__eyebrow">Live Public Registry</div>
              <h2 className="us-section__title">Recently Updated Public Projects</h2>
              <p className="us-section__subtitle">
                Every record below is queried live from UrbaSight&apos;s PostgreSQL public
                transparency API.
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
              title="Public project registry is currently offline"
              description={projectsError}
              onRetry={handleRetryProjects}
            />
          ) : recentProjects.length === 0 ? (
            <EmptyState
              icon={<Compass size={22} />}
              title="No public infrastructure projects recorded yet"
              description="The live PostgreSQL registry currently contains 0 active public projects. Once administrators or government officials publish infrastructure projects, they appear here automatically."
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

      {/* 5. Editorial Split Section ("Find out more about monitoring public infrastructure") */}
      <section id="how-it-works" className="us-section us-section--white">
        <PageContainer>
          <div className="us-centered-header">
            <div className="us-section__eyebrow">Oversight &amp; Intelligence</div>
            <h2 className="us-section__title">
              Find out more about monitoring public infrastructure
            </h2>
            <p className="us-section__subtitle" style={{ marginInline: 'auto' }}>
              Deterministic intelligence engines support human review with explainable indicators—
              never automated accusations.
            </p>
          </div>

          <div className="us-editorial-split">
            <div className="us-editorial-list">
              <div className="us-editorial-item">
                <div className="us-editorial-item__thumb" aria-hidden="true">
                  <IndianRupee size={22} />
                </div>
                <div className="us-editorial-item__body">
                  <div className="us-editorial-item__meta">FairCost AI · ProjectPulse AI</div>
                  <h3 className="us-editorial-item__title">
                    Compare sanctioned budgets against physical timeline progress
                  </h3>
                  <p className="us-editorial-item__desc">
                    Track expenditure utilization, schedule variance, and cost concentration across
                    every active public work.
                  </p>
                </div>
              </div>

              <div className="us-editorial-item">
                <div className="us-editorial-item__thumb" aria-hidden="true">
                  <Layers size={22} />
                </div>
                <div className="us-editorial-item__body">
                  <div className="us-editorial-item__meta">GeoTemporal AI · TerraVerify AI</div>
                  <h3 className="us-editorial-item__title">
                    Verify spatial coordinates, proximity clusters, and regional coverage
                  </h3>
                  <p className="us-editorial-item__desc">
                    Powered directly by PostGIS WGS84 geometry to surface regional concentration and
                    coordinate anomalies cleanly.
                  </p>
                </div>
              </div>

              <div className="us-editorial-item">
                <div className="us-editorial-item__thumb" aria-hidden="true">
                  <FileSearch size={22} />
                </div>
                <div className="us-editorial-item__body">
                  <div className="us-editorial-item__meta">
                    VisionVerify AI · Risk Fusion · ExplainAudit AI
                  </div>
                  <h3 className="us-editorial-item__title">
                    Human-in-the-loop evidence verification and transparent audit trails
                  </h3>
                  <p className="us-editorial-item__desc">
                    Field photographs are SHA-256 checksummed, analyzed deterministically, and
                    always finalized by authorized human reviewers.
                  </p>
                </div>
              </div>
            </div>

            <div className="us-editorial-feature">
              <div className="us-editorial-feature__media">
                <img
                  src={EDITORIAL_CIVIC_IMAGE}
                  alt="Architectural view of civic design and transparent public works planning"
                />
              </div>
              <div className="us-editorial-feature__caption">
                <Badge variant="mint" style={{ marginBottom: '10px', alignSelf: 'flex-start' }}>
                  Open Civic Standard
                </Badge>
                <h3 className="us-editorial-feature__title">
                  Every citizen can inspect live public works without creating an account
                </h3>
                <p className="us-editorial-feature__desc">
                  Filter by state, district, category, and status—or view PostGIS coordinates on the
                  interactive infrastructure map.
                </p>
                <Link to="/map" className="us-editorial-feature__link">
                  <span>Inspect Interactive Map</span>
                  <ArrowRight size={15} />
                </Link>
              </div>
            </div>
          </div>
        </PageContainer>
      </section>

      {/* 6. Role Perspectives Section (Matching Clean 2-3 Column Cards) */}
      <section className="us-section">
        <PageContainer>
          <div className="us-centered-header">
            <div className="us-section__eyebrow">Designed for Accountability</div>
            <h2 className="us-section__title">Built for Citizens, Officials &amp; Oversight</h2>
          </div>

          <div className="us-grid-3">
            <div className="us-role-card">
              <div className="us-role-card__quote">
                &ldquo;Browse sanctioned infrastructure budgets, progress updates, and PostGIS map
                locations openly—or create an optional watchlist for your locality.&rdquo;
              </div>
              <div className="us-role-card__footer">
                <span className="us-role-card__avatar" aria-hidden="true">
                  <Users size={16} />
                </span>
                <div>
                  <div className="us-role-card__name">Public Citizens</div>
                  <div className="us-role-card__sub">Open access + optional watchlist</div>
                </div>
              </div>
            </div>

            <div className="us-role-card">
              <div className="us-role-card__quote">
                &ldquo;Jurisdiction-scoped workspace with all eight intelligence engines, private
                evidence preview, and mandatory human verification workflows.&rdquo;
              </div>
              <div className="us-role-card__footer">
                <span className="us-role-card__avatar" aria-hidden="true">
                  <Activity size={16} />
                </span>
                <div>
                  <div className="us-role-card__name">Government Officials</div>
                  <div className="us-role-card__sub">Verified accounts + TOTP MFA</div>
                </div>
              </div>
            </div>

            <div className="us-role-card">
              <div className="us-role-card__quote">
                &ldquo;Invitation-only governance console with officer verification review,
                step-up MFA enforcement, and append-only security audit trails.&rdquo;
              </div>
              <div className="us-role-card__footer">
                <span className="us-role-card__avatar" aria-hidden="true">
                  <ShieldCheck size={16} />
                </span>
                <div>
                  <div className="us-role-card__name">System Administrators</div>
                  <div className="us-role-card__sub">Governance &amp; audit oversight</div>
                </div>
              </div>
            </div>
          </div>
        </PageContainer>
      </section>

      {/* 7. Signature Soft Mint-Aqua Rounded Bottom Banner (Dribbble Newsletter Motif) */}
      <section className="us-section" style={{ paddingTop: '12px' }}>
        <PageContainer>
          <div className="us-mint-cta-card">
            <h2 className="us-mint-cta-card__title">Track Projects in Your Locality</h2>
            <p className="us-mint-cta-card__subtitle">
              Search a district, city, or project code right away—or create a free Citizen Workspace
              account to bookmark public works and receive status updates.
            </p>

            <form className="us-mint-cta-pill" onSubmit={handleBottomLocalitySubmit}>
              <input
                id="landing-locality-query"
                name="locality"
                type="text"
                value={bottomLocalityQuery}
                onChange={(e) => setBottomLocalityQuery(e.target.value)}
                placeholder="Enter your city, district, or project keyword..."
                aria-label="Enter your city, district, or project keyword"
                className="us-mint-cta-pill__input"
              />
              <button type="submit" className="us-mint-cta-pill__btn">
                {bottomLocalityQuery.trim()
                  ? 'Explore Projects'
                  : isAuthenticated
                    ? 'My Locality'
                    : 'Get Started'}
              </button>
            </form>
          </div>
        </PageContainer>
      </section>
    </div>
  );
}
