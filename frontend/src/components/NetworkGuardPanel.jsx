import React, { useEffect, useMemo, useState } from 'react';
import {
  AlertCircle,
  AlertTriangle,
  Building2,
  GitCompare,
  Info,
  RefreshCw,
  ShieldAlert,
  Users,
} from './Icons';
import {
  fetchNetworkGuardAuthorities,
  fetchNetworkGuardContractors,
  fetchNetworkGuardFindings,
  fetchNetworkGuardGraph,
  fetchNetworkGuardSummary,
  fetchProjectNetworkGuard,
} from '../api/analyticsClient';

const NODE_COLORS = {
  PROJECT: '#00f2fe',
  CONTRACTOR: '#fbbf24',
  IMPLEMENTING_AUTHORITY: '#a78bfa',
  DISTRICT: '#34d399',
};

function severityStyle(sev) {
  switch (sev) {
    case 'HIGH':
      return { bg: 'rgba(244, 63, 94, 0.16)', border: 'rgba(244, 63, 94, 0.4)', color: '#fb7185' };
    case 'MEDIUM':
      return { bg: 'rgba(245, 158, 11, 0.16)', border: 'rgba(245, 158, 11, 0.4)', color: '#fbbf24' };
    case 'LOW':
      return { bg: 'rgba(16, 185, 129, 0.16)', border: 'rgba(16, 185, 129, 0.4)', color: '#34d399' };
    default:
      return { bg: 'rgba(0, 242, 254, 0.12)', border: 'rgba(0, 242, 254, 0.35)', color: '#00f2fe' };
  }
}

function InteractiveNetworkSvg({ nodes = [], relationships = [], selectedNodeId, onSelectNode }) {
  const layout = useMemo(() => {
    const cappedNodes = nodes.slice(0, 32);
    const width = 680;
    const height = 300;
    const cx = width / 2;
    const cy = height / 2;

    const byType = {
      PROJECT: [],
      CONTRACTOR: [],
      IMPLEMENTING_AUTHORITY: [],
      DISTRICT: [],
    };
    cappedNodes.forEach((n) => {
      if (byType[n.node_type]) byType[n.node_type].push(n);
    });

    const positions = {};
    const placeRing = (items, rx, ry, angleOffset) => {
      const count = items.length;
      items.forEach((item, idx) => {
        const angle = angleOffset + (2 * Math.PI * idx) / Math.max(count, 1);
        positions[item.node_id] = {
          x: cx + rx * Math.cos(angle),
          y: cy + ry * Math.sin(angle),
          node: item,
        };
      });
    };

    placeRing(byType.PROJECT, 110, 62, 0);
    placeRing(byType.CONTRACTOR, 245, 112, 0.25);
    placeRing(byType.IMPLEMENTING_AUTHORITY, 285, 124, 1.2);
    placeRing(byType.DISTRICT, 195, 95, 0.7);

    const visibleEdges = relationships
      .filter((r) => positions[r.source_node_id] && positions[r.target_node_id])
      .slice(0, 80);

    return { width, height, positions, visibleEdges, cappedNodes };
  }, [nodes, relationships]);

  if (layout.cappedNodes.length === 0) {
    return (
      <div
        style={{
          padding: '24px',
          textAlign: 'center',
          borderRadius: '10px',
          border: '1px dashed var(--border-medium)',
          color: 'var(--text-secondary)',
          fontSize: '0.84rem',
        }}
      >
        No entity relationship graph nodes available yet. Add projects with contractor and authority metadata.
      </div>
    );
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
      <div
        style={{
          background: 'rgba(5, 12, 24, 0.85)',
          border: '1px solid var(--border-medium)',
          borderRadius: '12px',
          overflow: 'hidden',
        }}
      >
        <svg
          viewBox={`0 0 ${layout.width} ${layout.height}`}
          style={{ width: '100%', height: '290px', display: 'block' }}
        >
          {layout.visibleEdges.map((edge) => {
            const src = layout.positions[edge.source_node_id];
            const tgt = layout.positions[edge.target_node_id];
            const isHighlighted =
              selectedNodeId &&
              (edge.source_node_id === selectedNodeId || edge.target_node_id === selectedNodeId);
            return (
              <line
                key={edge.relationship_id}
                x1={src.x}
                y1={src.y}
                x2={tgt.x}
                y2={tgt.y}
                stroke={
                  isHighlighted
                    ? '#00f2fe'
                    : edge.relationship_type === 'GEOGRAPHICALLY_NEAR'
                    ? 'rgba(244, 63, 94, 0.45)'
                    : 'rgba(148, 163, 184, 0.25)'
                }
                strokeWidth={isHighlighted ? 2.2 : 1.1}
                strokeDasharray={edge.relationship_type === 'GEOGRAPHICALLY_NEAR' ? '4 3' : undefined}
              />
            );
          })}

          {layout.cappedNodes.map((node) => {
            const pos = layout.positions[node.node_id];
            const isSelected = node.node_id === selectedNodeId;
            const color = NODE_COLORS[node.node_type] || '#38bdf8';
            const r = Math.min(13, 6 + Math.min(node.degree, 7));
            return (
              <g
                key={node.node_id}
                style={{ cursor: 'pointer' }}
                onClick={() => onSelectNode(node.node_id)}
              >
                <circle
                  cx={pos.x}
                  cy={pos.y}
                  r={isSelected ? r + 3 : r}
                  fill={color}
                  fillOpacity={isSelected ? 0.95 : 0.78}
                  stroke={isSelected ? '#ffffff' : 'rgba(15, 23, 42, 0.9)'}
                  strokeWidth={isSelected ? 2 : 1.2}
                />
                <text
                  x={pos.x}
                  y={pos.y + r + 11}
                  textAnchor="middle"
                  fill="#cbd5e1"
                  fontSize="8.5"
                  fontFamily="var(--font-mono)"
                >
                  {node.label.length > 16 ? `${node.label.slice(0, 15)}…` : node.label}
                </text>
              </g>
            );
          })}
        </svg>
      </div>

      <div style={{ display: 'flex', gap: '14px', flexWrap: 'wrap', fontSize: '0.73rem', color: 'var(--text-secondary)' }}>
        {Object.entries(NODE_COLORS).map(([type, color]) => (
          <span key={type} style={{ display: 'inline-flex', alignItems: 'center', gap: '6px' }}>
            <span style={{ width: '9px', height: '9px', borderRadius: '50%', background: color }} />
            <span>{type.replace('_', ' ')}</span>
          </span>
        ))}
        <span style={{ marginLeft: 'auto', color: 'var(--text-tertiary)' }}>
          Click any node to inspect degree & connected projects
        </span>
      </div>
    </div>
  );
}

export const NetworkGuardPanel = ({ authToken, authUser, selectedProject }) => {
  const isAuthorized = Boolean(
    authToken && (authUser?.role === 'admin' || authUser?.role === 'official')
  );
  const projectDbId = selectedProject?.dbId || null;

  const [activeTab, setActiveTab] = useState('network'); // network | contractors | authorities | findings | project
  const [reloadTick, setReloadTick] = useState(0);
  const [loading, setLoading] = useState(isAuthorized);
  const [error, setError] = useState('');
  const [selectedNodeId, setSelectedNodeId] = useState(null);

  const [summary, setSummary] = useState(null);
  const [graph, setGraph] = useState(null);
  const [contractors, setContractors] = useState(null);
  const [authorities, setAuthorities] = useState(null);
  const [findings, setFindings] = useState(null);
  const [projectNet, setProjectNet] = useState(null);

  useEffect(() => {
    if (!isAuthorized) return;
    let cancelled = false;

    Promise.all([
      fetchNetworkGuardSummary(authToken),
      fetchNetworkGuardGraph(authToken),
      fetchNetworkGuardContractors(authToken, { page_size: 25 }),
      fetchNetworkGuardAuthorities(authToken, { page_size: 25 }),
      fetchNetworkGuardFindings(authToken, { page_size: 30 }),
    ])
      .then(([sumRes, grpRes, ctrRes, authRes, fndRes]) => {
        if (cancelled) return;
        setSummary(sumRes);
        setGraph(grpRes);
        setContractors(ctrRes);
        setAuthorities(authRes);
        setFindings(fndRes);
        setError('');
      })
      .catch((err) => {
        if (cancelled) return;
        setError(err.message || 'Unable to load NetworkGuard AI analytics.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [authToken, isAuthorized, reloadTick]);

  useEffect(() => {
    if (!isAuthorized || !projectDbId) return;
    let cancelled = false;
    fetchProjectNetworkGuard(authToken, projectDbId)
      .then((res) => {
        if (!cancelled) setProjectNet(res);
      })
      .catch(() => {
        if (!cancelled) setProjectNet(null);
      });
    return () => {
      cancelled = true;
    };
  }, [authToken, isAuthorized, projectDbId, reloadTick]);

  if (!isAuthorized) return null;

  const selectedNode = graph?.nodes?.find((n) => n.node_id === selectedNodeId) || null;

  const handleRefresh = () => {
    setLoading(true);
    setError('');
    setReloadTick((t) => t + 1);
  };

  return (
    <div className="glass-panel" style={{ display: 'flex', flexDirection: 'column', gap: '16px', marginTop: '8px' }}>
      <div className="glass-panel-header" style={{ flexWrap: 'wrap', gap: '12px' }}>
        <div className="panel-title">
          <GitCompare size={18} color="var(--accent-cyan)" />
          <span>NetworkGuard AI — Contractor, Authority & Relationship Intelligence</span>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
          {summary && (
            <span
              style={{
                fontFamily: 'var(--font-mono)',
                fontSize: '0.72rem',
                padding: '3px 8px',
                borderRadius: '999px',
                background: 'rgba(0, 242, 254, 0.12)',
                color: '#00f2fe',
              }}
            >
              {summary.analysis_status}
            </span>
          )}
          <button type="button" className="action-btn-secondary" onClick={handleRefresh} disabled={loading}>
            <RefreshCw size={14} />
            <span>Sync NetworkGuard</span>
          </button>
        </div>
      </div>

      {/* KPI Strip */}
      {summary && (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))', gap: '12px' }}>
          <div style={{ padding: '12px', borderRadius: '10px', background: 'rgba(6, 13, 24, 0.7)' }}>
            <span className="metric-label">CONTRACTORS</span>
            <div style={{ fontSize: '1.35rem', fontWeight: 700, color: '#fbbf24' }}>{summary.distinct_contractors}</div>
            <span style={{ fontSize: '0.71rem', color: 'var(--text-tertiary)' }}>
              Completeness: {summary.data_completeness.contractor_completeness_pct ?? 0}%
            </span>
          </div>
          <div style={{ padding: '12px', borderRadius: '10px', background: 'rgba(6, 13, 24, 0.7)' }}>
            <span className="metric-label">AUTHORITIES</span>
            <div style={{ fontSize: '1.35rem', fontWeight: 700, color: '#a78bfa' }}>{summary.distinct_authorities}</div>
            <span style={{ fontSize: '0.71rem', color: 'var(--text-tertiary)' }}>
              Completeness: {summary.data_completeness.authority_completeness_pct ?? 0}%
            </span>
          </div>
          <div style={{ padding: '12px', borderRadius: '10px', background: 'rgba(6, 13, 24, 0.7)' }}>
            <span className="metric-label">RELATIONSHIPS</span>
            <div style={{ fontSize: '1.35rem', fontWeight: 700, color: '#00f2fe' }}>{summary.total_relationships}</div>
            <span style={{ fontSize: '0.71rem', color: 'var(--text-tertiary)' }}>
              Across {summary.total_projects} project(s)
            </span>
          </div>
          <div style={{ padding: '12px', borderRadius: '10px', background: 'rgba(6, 13, 24, 0.7)' }}>
            <span className="metric-label">NETWORK FINDINGS</span>
            <div style={{ fontSize: '1.35rem', fontWeight: 700, color: summary.high_severity_findings_count > 0 ? '#fb7185' : '#34d399' }}>
              {summary.findings_count}
            </div>
            <span style={{ fontSize: '0.71rem', color: 'var(--text-tertiary)' }}>
              High severity: {summary.high_severity_findings_count}
            </span>
          </div>
        </div>
      )}

      {/* Navigation Tabs */}
      <div style={{ display: 'flex', gap: '8px', flexWrap: 'wrap' }}>
        {[
          { id: 'network', label: 'Relationship Graph' },
          { id: 'contractors', label: `Contractors (${contractors?.total ?? 0})` },
          { id: 'authorities', label: `Authorities (${authorities?.total ?? 0})` },
          { id: 'findings', label: `Anomaly Findings (${findings?.total ?? 0})` },
          { id: 'project', label: 'Selected Project Neighborhood' },
        ].map((tab) => (
          <button
            key={tab.id}
            type="button"
            className={`switcher-pill-btn ${activeTab === tab.id ? 'active' : ''}`}
            onClick={() => setActiveTab(tab.id)}
          >
            {tab.label}
          </button>
        ))}
      </div>

      {loading && (
        <div style={{ padding: '20px', textAlign: 'center', color: 'var(--text-secondary)', fontSize: '0.84rem' }}>
          Computing deterministic contractor, authority, and PostGIS relationship network...
        </div>
      )}

      {error && (
        <div
          style={{
            padding: '12px 14px',
            borderRadius: '8px',
            background: 'rgba(244, 63, 94, 0.12)',
            border: '1px solid rgba(244, 63, 94, 0.35)',
            color: '#fda4af',
            display: 'flex',
            justifyContent: 'space-between',
            alignItems: 'center',
            fontSize: '0.82rem',
          }}
        >
          <span style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <AlertCircle size={15} />
            {error}
          </span>
          <button type="button" className="action-btn-secondary" onClick={handleRefresh}>
            Retry
          </button>
        </div>
      )}

      {/* TAB 1: Interactive Network Graph */}
      {!loading && !error && activeTab === 'network' && graph && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
          <InteractiveNetworkSvg
            nodes={graph.nodes}
            relationships={graph.relationships}
            selectedNodeId={selectedNodeId}
            onSelectNode={setSelectedNodeId}
          />

          {selectedNode && (
            <div
              style={{
                padding: '12px 14px',
                borderRadius: '10px',
                background: 'rgba(8, 17, 30, 0.85)',
                border: '1px solid var(--accent-cyan)',
                fontSize: '0.8rem',
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <strong style={{ color: '#ffffff' }}>
                  {selectedNode.node_type}: {selectedNode.label}
                </strong>
                <span style={{ fontFamily: 'var(--font-mono)', color: 'var(--accent-cyan)', fontSize: '0.74rem' }}>
                  Degree: {selectedNode.degree} • Projects: {selectedNode.connected_project_ids.length}
                </span>
              </div>
              <div style={{ color: 'var(--text-secondary)', marginTop: '4px', fontSize: '0.75rem' }}>
                Node ID: <code>{selectedNode.node_id}</code> • Connected Project IDs:{' '}
                {selectedNode.connected_project_ids.join(', ') || 'None'}
              </div>
            </div>
          )}
        </div>
      )}

      {/* TAB 2: Contractors */}
      {!loading && !error && activeTab === 'contractors' && contractors && (
        contractors.items.length === 0 ? (
          <div style={{ fontSize: '0.84rem', color: 'var(--text-secondary)', padding: '16px' }}>
            No contractor assignments found across active projects. NetworkGuard does not invent missing contractor names.
          </div>
        ) : (
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '12px' }}>
            {contractors.items.map((c) => (
              <div
                key={c.contractor_id}
                style={{
                  padding: '14px',
                  borderRadius: '10px',
                  background: 'rgba(6, 13, 24, 0.75)',
                  border: '1px solid var(--border-subtle)',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: '6px',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '6px' }}>
                  <span style={{ fontWeight: 700, color: '#ffffff', fontSize: '0.88rem', display: 'flex', alignItems: 'center', gap: '6px' }}>
                    <Users size={14} color="#fbbf24" />
                    {c.contractor_name}
                  </span>
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.72rem', color: '#fbbf24' }}>
                    {c.project_count} proj ({c.portfolio_share_pct}%)
                  </span>
                </div>
                <div style={{ fontSize: '0.76rem', color: 'var(--text-secondary)' }}>
                  Districts: <strong>{c.district_count}</strong> • Authorities: <strong>{c.authority_count}</strong>
                </div>
                <div style={{ fontSize: '0.76rem', color: 'var(--text-secondary)' }}>
                  Delayed: <strong style={{ color: c.delayed_project_count > 0 ? '#fb7185' : '#34d399' }}>{c.delayed_project_count}</strong>
                  {' • '}
                  Cost Signals: <strong style={{ color: c.financial_anomaly_count > 0 ? '#fbbf24' : '#34d399' }}>{c.financial_anomaly_count}</strong>
                </div>
                <div style={{ fontSize: '0.72rem', color: 'var(--text-tertiary)', fontFamily: 'var(--font-mono)' }}>
                  Codes: {c.project_codes.join(', ')}
                </div>
              </div>
            ))}
          </div>
        )
      )}

      {/* TAB 3: Implementing Authorities */}
      {!loading && !error && activeTab === 'authorities' && authorities && (
        authorities.items.length === 0 ? (
          <div style={{ fontSize: '0.84rem', color: 'var(--text-secondary)', padding: '16px' }}>
            No implementing authority assignments found across active projects.
          </div>
        ) : (
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '12px' }}>
            {authorities.items.map((a) => (
              <div
                key={a.authority_id}
                style={{
                  padding: '14px',
                  borderRadius: '10px',
                  background: 'rgba(6, 13, 24, 0.75)',
                  border: '1px solid var(--border-subtle)',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: '6px',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '6px' }}>
                  <span style={{ fontWeight: 700, color: '#ffffff', fontSize: '0.88rem', display: 'flex', alignItems: 'center', gap: '6px' }}>
                    <Building2 size={14} color="#a78bfa" />
                    {a.authority_name}
                  </span>
                  <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.72rem', color: '#a78bfa' }}>
                    {a.project_count} proj ({a.portfolio_share_pct}%)
                  </span>
                </div>
                <div style={{ fontSize: '0.76rem', color: 'var(--text-secondary)' }}>
                  Completed: <strong>{a.completed_project_count}</strong> • Delayed: <strong>{a.delayed_project_count}</strong> • Contractors: <strong>{a.contractor_count}</strong>
                </div>
                {a.top_contractors.length > 0 && (
                  <div style={{ fontSize: '0.73rem', color: 'var(--text-tertiary)' }}>
                    Top contractor: {a.top_contractors[0].contractor_name} ({a.top_contractors[0].shared_projects} shared)
                  </div>
                )}
              </div>
            ))}
          </div>
        )
      )}

      {/* TAB 4: Network Anomaly Findings */}
      {!loading && !error && activeTab === 'findings' && findings && (
        findings.items.length === 0 ? (
          <div style={{ fontSize: '0.84rem', color: 'var(--text-secondary)', padding: '16px' }}>
            No statistically unusual contractor or authority network anomalies flagged under current thresholds.
          </div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
            {findings.items.map((f) => {
              const s = severityStyle(f.severity);
              return (
                <div
                  key={f.finding_id}
                  style={{
                    padding: '14px',
                    borderRadius: '10px',
                    background: 'rgba(6, 13, 24, 0.75)',
                    border: `1px solid ${s.border}`,
                    display: 'flex',
                    flexDirection: 'column',
                    gap: '6px',
                  }}
                >
                  <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
                    <span style={{ fontWeight: 700, color: '#ffffff', fontSize: '0.88rem', display: 'flex', alignItems: 'center', gap: '6px' }}>
                      {f.severity === 'HIGH' ? <ShieldAlert size={15} color={s.color} /> : <AlertTriangle size={15} color={s.color} />}
                      {f.title}
                    </span>
                    <span
                      style={{
                        padding: '2px 8px',
                        borderRadius: '999px',
                        fontSize: '0.68rem',
                        fontFamily: 'var(--font-mono)',
                        fontWeight: 700,
                        background: s.bg,
                        color: s.color,
                      }}
                    >
                      {f.severity} • {f.finding_type}
                    </span>
                  </div>
                  <p style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', lineHeight: 1.5 }}>{f.explanation}</p>
                  <div style={{ fontSize: '0.73rem', color: 'var(--text-tertiary)' }}>
                    <strong>Methodology:</strong> {f.calculation_methodology}
                  </div>
                  {f.recommended_actions?.length > 0 && (
                    <div style={{ fontSize: '0.75rem', color: '#cbd5e1' }}>
                      <strong>Recommended Action:</strong> {f.recommended_actions[0]}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )
      )}

      {/* TAB 5: Selected Project Neighborhood */}
      {!loading && !error && activeTab === 'project' && (
        !projectNet ? (
          <div style={{ fontSize: '0.84rem', color: 'var(--text-secondary)', padding: '14px' }}>
            Select a persisted PostgreSQL project above to view its shared-contractor, shared-authority, and nearby-project relationships.
          </div>
        ) : (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '10px', fontSize: '0.82rem' }}>
            <div style={{ color: '#ffffff', fontWeight: 700 }}>
              {projectNet.project_code} — {projectNet.project_name} ({projectNet.analysis_status})
            </div>
            <div style={{ color: 'var(--text-secondary)' }}>
              Contractor: <strong>{projectNet.contractor_name || 'Not recorded'}</strong> • Implementing Authority:{' '}
              <strong>{projectNet.implementing_authority || 'Not recorded'}</strong>
            </div>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '10px' }}>
              <div style={{ padding: '10px', borderRadius: '8px', background: 'rgba(6, 13, 24, 0.7)' }}>
                <span className="metric-label">SHARED CONTRACTOR PEERS</span>
                <div style={{ fontSize: '1.1rem', fontWeight: 700, color: '#fbbf24' }}>
                  {projectNet.shared_contractor_projects.length}
                </div>
              </div>
              <div style={{ padding: '10px', borderRadius: '8px', background: 'rgba(6, 13, 24, 0.7)' }}>
                <span className="metric-label">SHARED AUTHORITY PEERS</span>
                <div style={{ fontSize: '1.1rem', fontWeight: 700, color: '#a78bfa' }}>
                  {projectNet.shared_authority_projects.length}
                </div>
              </div>
              <div style={{ padding: '10px', borderRadius: '8px', background: 'rgba(6, 13, 24, 0.7)' }}>
                <span className="metric-label">NEARBY PROJECTS (1KM)</span>
                <div style={{ fontSize: '1.1rem', fontWeight: 700, color: '#00f2fe' }}>
                  {projectNet.nearby_projects.length}
                </div>
              </div>
            </div>
          </div>
        )
      )}

      {/* Non-Accusatory Disclaimer */}
      <div
        style={{
          display: 'flex',
          alignItems: 'flex-start',
          gap: '8px',
          padding: '10px 12px',
          borderRadius: '8px',
          background: 'rgba(0, 242, 254, 0.06)',
          border: '1px solid rgba(0, 242, 254, 0.2)',
          fontSize: '0.73rem',
          color: 'var(--text-secondary)',
        }}
      >
        <Info size={14} color="var(--accent-cyan)" style={{ flexShrink: 0, marginTop: '2px' }} />
        <span>
          {summary?.disclaimer ||
            'NetworkGuard findings are deterministic relationship indicators intended for human investigation, not proof of collusion or fraud.'}
        </span>
      </div>
    </div>
  );
};
