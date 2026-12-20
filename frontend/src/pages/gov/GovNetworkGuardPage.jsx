import React, { useEffect, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { Network } from '../../components/Icons';
import {
  Badge,
  Card,
  CardBody,
  CardHeader,
  CardTitle,
  EmptyState,
  ErrorState,
  SkeletonCard,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableHeaderCell,
  TableRow,
} from '../../components/ui';
import {
  GovDisclaimerBanner,
  GovPageHeader,
  GovProjectSelectorBar,
  GovRiskBadge,
} from '../../components/government/GovernmentPrimitives';
import { useAuthorizedProjects } from '../../components/government/govHelpers';
import {
  fetchNetworkGuardAuthorities,
  fetchNetworkGuardContractors,
  fetchNetworkGuardFindings,
  fetchNetworkGuardSummary,
  fetchProjectNetworkGuard,
} from '../../api/analyticsClient';
import { formatEnumLabel, formatLakhs } from '../../utils/formatters';

export function GovNetworkGuardPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const urlProjectId = searchParams.get('projectId') || '';

  const { projects, selectedId, setSelectedId, loading: projLoading } =
    useAuthorizedProjects(urlProjectId);

  const [summary, setSummary] = useState(null);
  const [contractors, setContractors] = useState([]);
  const [authorities, setAuthorities] = useState([]);
  const [findings, setFindings] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const [projectNet, setProjectNet] = useState(null);
  const [projectNetLoading, setProjectNetLoading] = useState(false);

  useEffect(() => {
    let cancelled = false;
    Promise.all([
      fetchNetworkGuardSummary(),
      fetchNetworkGuardContractors(null, { page: 1, page_size: 20 }),
      fetchNetworkGuardAuthorities(null, { page: 1, page_size: 20 }),
      fetchNetworkGuardFindings(null, { page: 1, page_size: 25 }),
    ])
      .then(([sumRes, ctrRes, authRes, findRes]) => {
        if (cancelled) return;
        setSummary(sumRes);
        setContractors(ctrRes.items || []);
        setAuthorities(authRes.items || []);
        setFindings(findRes.items || []);
        setError('');
      })
      .catch((err) => {
        if (!cancelled) setError(err.message || 'Unable to load NetworkGuard AI analytics.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, []);

  useEffect(() => {
    if (!selectedId) return;
    let cancelled = false;
    fetchProjectNetworkGuard(null, selectedId)
      .then((res) => {
        if (!cancelled) setProjectNet(res);
      })
      .catch(() => {
        if (!cancelled) setProjectNet(null);
      })
      .finally(() => {
        if (!cancelled) setProjectNetLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedId]);

  const handleSelectProject = (nextId) => {
    setProjectNetLoading(Boolean(nextId));
    setSelectedId(nextId);
    if (nextId) setSearchParams({ projectId: nextId });
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
      <GovPageHeader
        eyebrow="Intelligence Engine 5 · Contractor & Authority Relationships"
        title="NetworkGuard AI"
        subtitle="Entity relationship graph, portfolio concentration statistics, and multi-project network investigation leads."
      />

      <GovDisclaimerBanner
        text={
          summary?.disclaimer ||
          'NetworkGuard findings are deterministic observed relationships and statistical concentration signals to guide human audit review. Graph proximity or repeated contractor-authority links are never proof of collusion or misconduct.'
        }
      />

      {loading ? (
        <SkeletonCard lines={4} />
      ) : error ? (
        <ErrorState title="NetworkGuard Unavailable" description={error} />
      ) : (
        <>
          <div className="us-stat-grid">
            <Card>
              <CardBody style={{ padding: '16px' }}>
                <div className="us-metric-label">Analysis Status</div>
                <div style={{ marginTop: '6px' }}>
                  <GovRiskBadge value={summary?.analysis_status || 'INSUFFICIENT_DATA'} />
                </div>
                <div style={{ fontSize: '0.74rem', color: 'var(--us-text-secondary)', marginTop: '6px' }}>
                  Projects: {summary?.data_completeness?.total_projects ?? 0}
                </div>
              </CardBody>
            </Card>
            <Card>
              <CardBody style={{ padding: '16px' }}>
                <div className="us-metric-label">Observed Contractors</div>
                <div style={{ fontSize: '1.5rem', fontWeight: 800 }}>
                  {summary?.distinct_contractors ?? contractors.length}
                </div>
                <div style={{ fontSize: '0.74rem', color: 'var(--us-text-secondary)' }}>
                  Completeness: {summary?.data_completeness?.contractor_completeness_pct ?? 0}%
                </div>
              </CardBody>
            </Card>
            <Card>
              <CardBody style={{ padding: '16px' }}>
                <div className="us-metric-label">Implementing Authorities</div>
                <div style={{ fontSize: '1.5rem', fontWeight: 800 }}>
                  {summary?.distinct_authorities ?? authorities.length}
                </div>
                <div style={{ fontSize: '0.74rem', color: 'var(--us-text-secondary)' }}>
                  Completeness: {summary?.data_completeness?.authority_completeness_pct ?? 0}%
                </div>
              </CardBody>
            </Card>
            <Card>
              <CardBody style={{ padding: '16px' }}>
                <div className="us-metric-label">Statistical Signals / Leads</div>
                <div style={{ fontSize: '1.5rem', fontWeight: 800 }}>{findings.length}</div>
                <div style={{ fontSize: '0.74rem', color: 'var(--us-text-secondary)' }}>
                  Relationships: {summary?.total_relationships ?? 0}
                </div>
              </CardBody>
            </Card>
          </div>

          <GovProjectSelectorBar
            projects={projects}
            selectedProjectId={selectedId}
            onSelectProject={handleSelectProject}
            loading={projLoading}
            label="Inspect Relationship Neighborhood for Project"
          />

          {projectNetLoading ? (
            <SkeletonCard lines={3} />
          ) : projectNet ? (
            <Card>
              <CardHeader>
                <div style={{ width: '100%', display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
                  <CardTitle>
                    Observed Project Neighborhood — {projectNet.project_code}
                  </CardTitle>
                  <Badge variant="teal">Observed Relationships: {projectNet.relationships?.length ?? 0}</Badge>
                </div>
              </CardHeader>
              <CardBody>
                {projectNet.relationships?.length > 0 ? (
                  <TableContainer>
                    <Table>
                      <TableHead>
                        <TableRow>
                          <TableHeaderCell>Signal Type</TableHeaderCell>
                          <TableHeaderCell>Source Entity</TableHeaderCell>
                          <TableHeaderCell>Relationship</TableHeaderCell>
                          <TableHeaderCell>Target Entity</TableHeaderCell>
                        </TableRow>
                      </TableHead>
                      <TableBody>
                        {projectNet.relationships.map((rel) => (
                          <TableRow key={rel.relationship_id}>
                            <TableCell>
                              <Badge variant="neutral">Observed Relationship</Badge>
                            </TableCell>
                            <TableCell style={{ fontWeight: 600 }}>{rel.source_label}</TableCell>
                            <TableCell style={{ fontFamily: 'var(--us-font-mono)', fontSize: '0.76rem' }}>
                              {formatEnumLabel(rel.relationship_type)}
                            </TableCell>
                            <TableCell style={{ fontWeight: 600 }}>{rel.target_label}</TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  </TableContainer>
                ) : (
                  <EmptyState
                    icon={<Network size={18} />}
                    title="No entity links recorded for this project"
                    description="Contractor or implementing authority fields may be incomplete or unique to this project."
                  />
                )}
              </CardBody>
            </Card>
          ) : null}

          <Card>
            <CardHeader>
              <CardTitle>Statistical Signals & Investigation Leads</CardTitle>
            </CardHeader>
            <CardBody>
              {findings.length === 0 ? (
                <EmptyState
                  icon={<Network size={18} />}
                  title="No concentration or pattern signals detected"
                  description="All observed contractor-authority networks fall within documented deterministic thresholds."
                />
              ) : (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                  {findings.map((f) => (
                    <div
                      key={f.finding_id}
                      style={{
                        padding: '12px 14px',
                        borderRadius: '10px',
                        border: '1px solid var(--us-border)',
                        background: 'var(--us-color-bg)',
                      }}
                    >
                      <div style={{ display: 'flex', justifyContent: 'space-between', gap: '8px', flexWrap: 'wrap' }}>
                        <div style={{ display: 'flex', gap: '8px', alignItems: 'center', flexWrap: 'wrap' }}>
                          <Badge variant="teal">
                            {f.severity === 'HIGH' ? 'Investigation Lead' : 'Statistical Signal'}
                          </Badge>
                          <strong style={{ fontSize: '0.88rem' }}>{f.title}</strong>
                        </div>
                        <GovRiskBadge value={f.severity} />
                      </div>
                      <p style={{ fontSize: '0.82rem', color: 'var(--us-text-secondary)', margin: '6px 0 0' }}>
                        {f.explanation}
                      </p>
                      <div style={{ fontSize: '0.74rem', color: 'var(--us-text-muted)', marginTop: '6px' }}>
                        Methodology: {f.calculation_methodology}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </CardBody>
          </Card>

          <div className="us-grid-2">
            <Card>
              <CardHeader>
                <CardTitle>Contractor Participation Table</CardTitle>
              </CardHeader>
              <CardBody style={{ padding: 0 }}>
                {contractors.length === 0 ? (
                  <div style={{ padding: '16px' }}>
                    <EmptyState
                      icon={<Network size={18} />}
                      title="No contractors recorded"
                      description="Contractor concentration metrics appear once authorized projects include contractor metadata."
                    />
                  </div>
                ) : (
                  <TableContainer>
                    <Table>
                      <TableHead>
                        <TableRow>
                          <TableHeaderCell>Contractor</TableHeaderCell>
                          <TableHeaderCell>Projects</TableHeaderCell>
                          <TableHeaderCell>Share</TableHeaderCell>
                          <TableHeaderCell>Sanctioned</TableHeaderCell>
                        </TableRow>
                      </TableHead>
                      <TableBody>
                        {contractors.map((c) => (
                          <TableRow key={c.contractor_id}>
                            <TableCell>
                              <strong>{c.contractor_name}</strong>
                              <div style={{ fontSize: '0.72rem', color: 'var(--us-text-secondary)' }}>
                                {c.district_count} district(s) · {c.authority_count} authority(ies)
                              </div>
                            </TableCell>
                            <TableCell>{c.project_count}</TableCell>
                            <TableCell>{c.portfolio_share_pct}%</TableCell>
                            <TableCell>{formatLakhs(c.total_sanctioned)}</TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  </TableContainer>
                )}
              </CardBody>
            </Card>

            <Card>
              <CardHeader>
                <CardTitle>Implementing Authorities Table</CardTitle>
              </CardHeader>
              <CardBody style={{ padding: 0 }}>
                {authorities.length === 0 ? (
                  <div style={{ padding: '16px' }}>
                    <EmptyState
                      icon={<Network size={18} />}
                      title="No implementing authorities recorded"
                      description="Authority analytics appear once projects specify an implementing authority."
                    />
                  </div>
                ) : (
                  <TableContainer>
                    <Table>
                      <TableHead>
                        <TableRow>
                          <TableHeaderCell>Authority</TableHeaderCell>
                          <TableHeaderCell>Projects</TableHeaderCell>
                          <TableHeaderCell>Delayed</TableHeaderCell>
                          <TableHeaderCell>Sanctioned</TableHeaderCell>
                        </TableRow>
                      </TableHead>
                      <TableBody>
                        {authorities.map((a) => (
                          <TableRow key={a.authority_id}>
                            <TableCell>
                              <strong>{a.authority_name}</strong>
                              <div style={{ fontSize: '0.72rem', color: 'var(--us-text-secondary)' }}>
                                {a.contractor_count} contractor(s)
                              </div>
                            </TableCell>
                            <TableCell>{a.project_count}</TableCell>
                            <TableCell>{a.delayed_project_count}</TableCell>
                            <TableCell>{formatLakhs(a.total_sanctioned)}</TableCell>
                          </TableRow>
                        ))}
                      </TableBody>
                    </Table>
                  </TableContainer>
                )}
              </CardBody>
            </Card>
          </div>
        </>
      )}
    </div>
  );
}
