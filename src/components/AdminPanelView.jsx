import React, { useEffect, useState } from 'react';
import { 
  Building2, 
  Layers, 
  CheckCircle2, 
  Plus, 
  ArrowRight,
  Users,
  UserCheck,
  AlertCircle
} from './Icons';
import {
  createOfficialAccountRequest,
  listUsersRequest,
  updateUserStatusRequest,
} from '../api/authClient';
import {
  archiveProjectRequest,
  createProjectRequest,
  mapApiProjectToUi,
  updateProjectRequest,
} from '../api/projectsClient';

export const AdminPanelView = ({
  projects = [],
  projectsLoading = false,
  projectsError = '',
  onRefreshProjects,
  userState,
  authToken,
  authUser,
  onAddProject,
  onInspectProject,
  setActiveView,
}) => {
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [editingProject, setEditingProject] = useState(null);
  const [isSavingProject, setIsSavingProject] = useState(false);
  const [projectActionError, setProjectActionError] = useState('');
  const [managedUsers, setManagedUsers] = useState([]);
  const [usersLoading, setUsersLoading] = useState(
    Boolean(authToken && authUser?.role === 'admin')
  );
  const [usersError, setUsersError] = useState('');
  const [officialForm, setOfficialForm] = useState({
    full_name: '',
    email: '',
    password: '',
  });
  const [officialStatusMsg, setOfficialStatusMsg] = useState('');

  useEffect(() => {
    if (!authToken || authUser?.role !== 'admin') return;
    let cancelled = false;

    listUsersRequest(authToken)
      .then((data) => {
        if (!cancelled) setManagedUsers(data);
      })
      .catch((err) => {
        if (!cancelled) setUsersError(err.message || 'Unable to load user accounts.');
      })
      .finally(() => {
        if (!cancelled) setUsersLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [authToken, authUser]);

  const handleProvisionOfficial = async (e) => {
    e.preventDefault();
    setUsersError('');
    setOfficialStatusMsg('');
    try {
      const created = await createOfficialAccountRequest(authToken, {
        ...officialForm,
        is_active: true,
        is_verified: true,
      });
      setManagedUsers((prev) => [created, ...prev]);
      setOfficialForm({ full_name: '', email: '', password: '' });
      setOfficialStatusMsg(`Government Official account provisioned for ${created.email}.`);
    } catch (err) {
      setUsersError(err.message || 'Failed to provision official account.');
    }
  };

  const handleToggleUserStatus = async (targetUser) => {
    setUsersError('');
    try {
      const updated = await updateUserStatusRequest(authToken, targetUser.id, {
        is_active: !targetUser.is_active,
      });
      setManagedUsers((prev) => prev.map((u) => (u.id === updated.id ? updated : u)));
    } catch (err) {
      setUsersError(err.message || 'Failed to update user status.');
    }
  };
  
  // New / Edit project form state
  const buildDefaultForm = () => ({
    id: `P-${Math.floor(1000 + Math.random() * 9000)}`,
    name: '',
    category: 'Roadways & Urban Mobility',
    location: `${userState.location?.localArea || 'Sector 4'}, ${userState.location?.city || 'Coimbatore'}`,
    contractor: '',
    budgetValue: '55.0',
    expenditureValue: '0.0',
    progress: '0',
    plannedCompletion: '2026-12-31',
    publicDescription: '',
  });

  const [newProject, setNewProject] = useState(buildDefaultForm);

  const [creationSuccessMsg, setCreationSuccessMsg] = useState('');

  const openCreateModal = () => {
    setEditingProject(null);
    setProjectActionError('');
    setNewProject(buildDefaultForm());
    setShowCreateModal(true);
  };

  const openEditModal = (proj) => {
    setEditingProject(proj);
    setProjectActionError('');
    setNewProject({
      id: proj.shortId,
      name: proj.name,
      category: proj.category,
      location: proj.location,
      contractor: proj.contractor,
      budgetValue: String(proj.budgetValue ?? 0),
      expenditureValue: String(proj.expenditureValue ?? 0),
      progress: String(proj.progress ?? 0),
      plannedCompletion: /^\d{4}-\d{2}-\d{2}$/.test(String(proj.plannedCompletion || ''))
        ? proj.plannedCompletion
        : '',
      publicDescription: proj.publicDescription || '',
    });
    setShowCreateModal(true);
  };

  const handleArchiveProject = async (proj) => {
    if (!authToken || !proj.dbId) return;
    setProjectActionError('');
    try {
      await archiveProjectRequest(authToken, proj.dbId);
      setCreationSuccessMsg(`Project ${proj.shortId} archived safely.`);
      if (onRefreshProjects) onRefreshProjects();
      setTimeout(() => setCreationSuccessMsg(''), 5000);
    } catch (err) {
      setProjectActionError(err.message || 'Unable to archive project.');
    }
  };

  const handleCreateSubmit = async (e) => {
    e.preventDefault();
    setProjectActionError('');
    if (!newProject.name.trim() || !newProject.contractor.trim()) {
      setProjectActionError('Please provide project name and contractor details.');
      return;
    }

    const sanitizedCode = newProject.id.replace(/^PROJECT\s+/i, '').trim().toUpperCase();
    const budgetNum = Number(newProject.budgetValue);
    const expenditureNum = Number(newProject.expenditureValue || 0);
    const progressNum = Number(newProject.progress || 0);
    if (Number.isNaN(budgetNum) || budgetNum < 0) {
      setProjectActionError('Sanctioned budget must be a non-negative number (in Lakhs).');
      return;
    }

    const payload = {
      project_code: sanitizedCode,
      project_name: newProject.name.trim(),
      project_category: newProject.category,
      project_location: newProject.location.trim(),
      district: userState.location?.district || 'Coimbatore',
      state: userState.location?.state || 'Tamil Nadu',
      city: userState.location?.city || 'Coimbatore',
      local_area: userState.location?.localArea || 'Sector 4',
      pincode: userState.location?.pincode || '641012',
      contractor_name: newProject.contractor.trim(),
      implementing_authority: `${userState.location?.city || 'Coimbatore'} Municipal Corporation`,
      sanctioned_amount: budgetNum.toFixed(2),
      expenditure_amount: Math.max(0, expenditureNum).toFixed(2),
      reported_progress: Math.min(100, Math.max(0, progressNum)).toFixed(2),
      expected_completion_date: /^\d{4}-\d{2}-\d{2}$/.test(newProject.plannedCompletion)
        ? newProject.plannedCompletion
        : null,
      project_status: editingProject ? editingProject.publicStatus : 'Sanctioned',
      description: newProject.publicDescription.trim() || 'New municipal infrastructure project.',
    };

    setIsSavingProject(true);
    try {
      if (editingProject?.dbId) {
        const updatedApi = await updateProjectRequest(authToken, editingProject.dbId, payload);
        setCreationSuccessMsg(`Project ${updatedApi.project_code} updated in PostgreSQL.`);
        if (onRefreshProjects) onRefreshProjects();
      } else {
        const createdApi = await createProjectRequest(authToken, payload);
        const mapped = mapApiProjectToUi(createdApi);
        if (onAddProject) onAddProject(mapped);
        if (onRefreshProjects) onRefreshProjects();
        setCreationSuccessMsg(
          `Project ${createdApi.project_code} persisted to PostgreSQL and published across views.`
        );
      }

      setShowCreateModal(false);
      setEditingProject(null);
      setNewProject(buildDefaultForm());
      setTimeout(() => setCreationSuccessMsg(''), 5000);
    } catch (err) {
      setProjectActionError(err.message || 'Failed to save project record.');
    } finally {
      setIsSavingProject(false);
    }
  };

  return (
    <div className="view-container">
      
      {/* Header */}
      <div className="view-header-section">
        <div className="view-title-group">
          <h2 className="view-heading">Admin Project Control Panel</h2>
          <p className="view-subheading">
            Register, configure, and manage municipal project records for your designated administrative jurisdiction.
          </p>
        </div>

        <div className="view-header-actions">
          <button 
            className="action-btn-primary"
            onClick={openCreateModal}
          >
            <Plus size={16} />
            <span>Create New Public Project</span>
          </button>
        </div>
      </div>

      {(projectsError || projectActionError) && (
        <div style={{
          background: 'rgba(244, 63, 94, 0.14)',
          border: '1px solid rgba(244, 63, 94, 0.35)',
          borderRadius: '10px',
          padding: '12px 18px',
          color: '#fb7185',
          fontSize: '0.85rem',
          display: 'flex',
          alignItems: 'center',
          gap: '8px'
        }}>
          <AlertCircle size={18} />
          <span>{projectActionError || projectsError}</span>
        </div>
      )}

      {creationSuccessMsg && (
        <div style={{
          background: 'rgba(16, 185, 129, 0.15)',
          border: '1px solid rgba(16, 185, 129, 0.4)',
          borderRadius: '10px',
          padding: '12px 18px',
          color: '#34d399',
          fontSize: '0.85rem',
          display: 'flex',
          alignItems: 'center',
          gap: '8px'
        }}>
          <CheckCircle2 size={18} />
          <span>{creationSuccessMsg}</span>
        </div>
      )}

      {/* Administrative Area Summary Card (Section 3) */}
      <div className="summary-area-card" style={{ background: 'linear-gradient(135deg, rgba(13, 27, 48, 0.9), rgba(7, 15, 26, 0.95))' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '14px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <Building2 size={18} color="var(--accent-cyan)" />
            <span style={{ fontFamily: 'var(--font-display)', fontWeight: 800, fontSize: '1.05rem', color: '#ffffff' }}>
              ADMINISTRATIVE JURISDICTION SUMMARY
            </span>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <span style={{ fontSize: '0.72rem', color: 'var(--text-tertiary)' }}>ADMIN ID:</span>
            <span className="project-id-badge">{userState.adminId || 'ADM-TN-772'}</span>
          </div>
        </div>

        <div className="summary-area-grid">
          <div className="summary-field">
            <span className="summary-field-label">STATE</span>
            <span className="summary-field-value">{userState.location?.state || 'Tamil Nadu'}</span>
          </div>

          <div className="summary-field">
            <span className="summary-field-label">DISTRICT</span>
            <span className="summary-field-value">{userState.location?.district || 'Coimbatore'}</span>
          </div>

          <div className="summary-field">
            <span className="summary-field-label">CITY / LOCAL BODY</span>
            <span className="summary-field-value">{userState.location?.city || 'Coimbatore'} Municipal Corporation</span>
          </div>

          <div className="summary-field">
            <span className="summary-field-label">OFFICER / DESIGNATION</span>
            <span className="summary-field-value">{userState.fullName || 'Admin Officer'} ({userState.designation || 'Project Admin'})</span>
          </div>
        </div>
      </div>

      {/* Managed Projects Inventory Table */}
      <div className="glass-panel">
        <div className="glass-panel-header">
          <div className="panel-title">
            <Layers size={18} color="var(--accent-cyan)" />
            <span>Active Project Records Under Your Administration</span>
          </div>
          <span style={{ fontFamily: 'var(--font-mono)', fontSize: '0.75rem', color: 'var(--accent-cyan)' }}>
            {projects.length} MANAGED PROJECTS
          </span>
        </div>

        <div className="project-table-container">
          <table className="intelligence-table">
            <thead>
              <tr>
                <th>Project ID & Name</th>
                <th>Category</th>
                <th>Sanctioned Budget</th>
                <th>Contractor Entity</th>
                <th>Physical Progress</th>
                <th>Health / Risk Status</th>
                <th>Administrative Action</th>
              </tr>
            </thead>
            <tbody>
              {projectsLoading ? (
                <tr>
                  <td colSpan={7} style={{ textAlign: 'center', padding: '24px', color: 'var(--text-tertiary)' }}>
                    Loading persisted project records from PostgreSQL...
                  </td>
                </tr>
              ) : projects.length === 0 ? (
                <tr>
                  <td colSpan={7} style={{ textAlign: 'center', padding: '24px', color: 'var(--text-tertiary)' }}>
                    No active projects registered in PostgreSQL yet. Use &ldquo;Create New Public Project&rdquo; to register one.
                  </td>
                </tr>
              ) : projects.map((proj) => (
                <tr key={proj.id}>
                  <td>
                    <div className="project-name-cell">
                      <span className="project-id-sub">{proj.id}</span>
                      <span className="project-name-title">{proj.name}</span>
                    </div>
                  </td>

                  <td>
                    <span style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
                      {proj.category}
                    </span>
                  </td>

                  <td>
                    <div style={{ fontFamily: 'var(--font-mono)', fontWeight: 700, color: '#ffffff' }}>
                      {proj.budget}
                    </div>
                  </td>

                  <td>
                    <span style={{ fontSize: '0.82rem', color: 'var(--text-secondary)' }}>
                      {proj.contractor}
                    </span>
                  </td>

                  <td style={{ minWidth: '130px' }}>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '4px' }}>
                      <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.75rem', fontFamily: 'var(--font-mono)' }}>
                        <span>{proj.progress}%</span>
                      </div>
                      <div className="progress-bar-track">
                        <div className="progress-bar-fill emerald" style={{ width: `${proj.progress}%` }} />
                      </div>
                    </div>
                  </td>

                  <td>
                    <div className={`status-badge ${proj.riskLevel === 'Healthy' ? 'healthy' : proj.riskLevel === 'High Risk' ? 'high-risk' : 'attention-required'}`}>
                      <span>{proj.riskLevel}</span>
                    </div>
                  </td>

                  <td>
                    <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap' }}>
                      <button
                        className="secondary-ghost-btn"
                        style={{ padding: '6px 10px', fontSize: '0.74rem' }}
                        onClick={() => {
                          if (onInspectProject) onInspectProject(proj);
                          if (setActiveView) setActiveView('intelligence');
                        }}
                      >
                        <span>Inspect</span>
                        <ArrowRight size={13} />
                      </button>
                      {authToken && proj.dbId && (
                        <button
                          type="button"
                          className="secondary-ghost-btn"
                          style={{ padding: '6px 10px', fontSize: '0.74rem' }}
                          onClick={() => openEditModal(proj)}
                        >
                          Edit
                        </button>
                      )}
                      {authToken && authUser?.role === 'admin' && proj.dbId && (
                        <button
                          type="button"
                          className="secondary-ghost-btn"
                          style={{ padding: '6px 10px', fontSize: '0.74rem', color: '#fb7185' }}
                          onClick={() => handleArchiveProject(proj)}
                        >
                          Archive
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      {/* User & Official Account Governance (Phase 3 RBAC) */}
      {authToken && authUser?.role === 'admin' && (
        <div className="summary-area-card" style={{ marginTop: '20px', padding: '22px' }}>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '16px', flexWrap: 'wrap', gap: '10px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <Users size={16} color="var(--accent-cyan)" />
              <span className="summary-card-title">User &amp; Official Account Governance</span>
            </div>
            <span style={{ fontSize: '0.75rem', color: 'var(--text-tertiary)' }}>
              {usersLoading ? 'Loading accounts...' : `${managedUsers.length} registered accounts`}
            </span>
          </div>

          {usersError && (
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', padding: '10px 12px', borderRadius: '8px', background: 'rgba(244, 63, 94, 0.14)', border: '1px solid rgba(244, 63, 94, 0.35)', color: '#fb7185', fontSize: '0.8rem', marginBottom: '12px' }}>
              <AlertCircle size={15} />
              <span>{usersError}</span>
            </div>
          )}

          {officialStatusMsg && (
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', padding: '10px 12px', borderRadius: '8px', background: 'rgba(16, 185, 129, 0.14)', border: '1px solid rgba(16, 185, 129, 0.35)', color: '#34d399', fontSize: '0.8rem', marginBottom: '12px' }}>
              <CheckCircle2 size={15} />
              <span>{officialStatusMsg}</span>
            </div>
          )}

          <form onSubmit={handleProvisionOfficial} style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))', gap: '10px', marginBottom: '18px' }}>
            <input
              type="text"
              className="form-input"
              placeholder="Official Full Name"
              value={officialForm.full_name}
              onChange={(e) => setOfficialForm((prev) => ({ ...prev, full_name: e.target.value }))}
              required
              minLength={2}
            />
            <input
              type="email"
              className="form-input"
              placeholder="official@gov.in"
              value={officialForm.email}
              onChange={(e) => setOfficialForm((prev) => ({ ...prev, email: e.target.value }))}
              required
            />
            <input
              type="password"
              className="form-input"
              placeholder="Initial Password (8+ chars)"
              value={officialForm.password}
              onChange={(e) => setOfficialForm((prev) => ({ ...prev, password: e.target.value }))}
              required
              minLength={8}
            />
            <button type="submit" className="action-btn-primary" style={{ justifyContent: 'center' }}>
              <UserCheck size={15} />
              <span>Provision Official</span>
            </button>
          </form>

          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
            {managedUsers.map((u) => (
              <div
                key={u.id}
                style={{
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  padding: '10px 14px',
                  borderRadius: '8px',
                  background: 'rgba(255,255,255,0.03)',
                  border: '1px solid rgba(255,255,255,0.08)',
                  gap: '12px',
                  flexWrap: 'wrap',
                }}
              >
                <div>
                  <div style={{ color: '#ffffff', fontWeight: 700, fontSize: '0.88rem' }}>{u.full_name}</div>
                  <div style={{ color: 'var(--text-tertiary)', fontSize: '0.76rem' }}>
                    {u.email} • Role: <strong style={{ color: 'var(--accent-cyan)' }}>{u.role}</strong>
                  </div>
                </div>
                <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
                  <span className={`status-badge ${u.is_active ? 'healthy' : 'high-risk'}`}>
                    {u.is_active ? 'Active' : 'Deactivated'}
                  </span>
                  {u.id !== authUser.id && (
                    <button
                      type="button"
                      className="secondary-ghost-btn"
                      style={{ padding: '5px 10px', fontSize: '0.75rem' }}
                      onClick={() => handleToggleUserStatus(u)}
                    >
                      {u.is_active ? 'Deactivate' : 'Activate'}
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Create Project Modal */}
      {showCreateModal && (
        <div className="onboarding-modal-overlay">
          <div className="onboarding-modal-card" style={{ maxWidth: '640px' }}>
            
            <div className="onboarding-modal-header">
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                <Plus size={18} color="var(--accent-cyan)" />
                <span style={{ fontFamily: 'var(--font-display)', fontSize: '1.1rem', fontWeight: 800, color: '#ffffff' }}>
                  Register New Public Infrastructure Project
                </span>
              </div>
              <button className="modal-close-btn" onClick={() => setShowCreateModal(false)}>
                ✕
              </button>
            </div>

            <form onSubmit={handleCreateSubmit}>
              <div className="onboarding-modal-body" style={{ padding: '24px', display: 'flex', flexDirection: 'column', gap: '14px' }}>
                
                <div className="form-grid-2col">
                  <div className="form-group">
                    <label className="form-label">Project Identifier *</label>
                    <input type="text" className="form-input" value={newProject.id} readOnly />
                  </div>

                  <div className="form-group">
                    <label className="form-label">Category / Sector *</label>
                    <select
                      className="form-input form-select"
                      value={newProject.category}
                      onChange={(e) => setNewProject({ ...newProject, category: e.target.value })}
                    >
                      <option value="Roadways & Urban Mobility">Roadways & Urban Mobility</option>
                      <option value="Bridges & Flyovers">Bridges & Flyovers</option>
                      <option value="Water & Sanitation">Water & Sanitation</option>
                      <option value="Public Buildings & Health">Public Buildings & Health</option>
                      <option value="Environmental & Utilities">Environmental & Utilities</option>
                    </select>
                  </div>
                </div>

                <div className="form-group">
                  <label className="form-label">Project Name / Title *</label>
                  <input
                    type="text"
                    className="form-input"
                    placeholder="e.g. Construction of Concrete Road Sector 4"
                    value={newProject.name}
                    onChange={(e) => setNewProject({ ...newProject, name: e.target.value })}
                    required
                  />
                </div>

                <div className="form-grid-2col">
                  <div className="form-group">
                    <label className="form-label">Location / Sector *</label>
                    <input
                      type="text"
                      className="form-input"
                      value={newProject.location}
                      onChange={(e) => setNewProject({ ...newProject, location: e.target.value })}
                      required
                    />
                  </div>

                  <div className="form-group">
                    <label className="form-label">Contractor Entity *</label>
                    <input
                      type="text"
                      className="form-input"
                      placeholder="e.g. Apex InfraTech & Roadways Corp"
                      value={newProject.contractor}
                      onChange={(e) => setNewProject({ ...newProject, contractor: e.target.value })}
                      required
                    />
                  </div>

                  <div className="form-group">
                    <label className="form-label">Sanctioned Budget (₹ Lakhs) *</label>
                    <input
                      type="number"
                      step="0.1"
                      min="0"
                      className="form-input"
                      value={newProject.budgetValue}
                      onChange={(e) => setNewProject({ ...newProject, budgetValue: e.target.value })}
                      required
                    />
                  </div>

                  <div className="form-group">
                    <label className="form-label">Target Completion Date</label>
                    <input
                      type="date"
                      className="form-input"
                      value={newProject.plannedCompletion}
                      onChange={(e) => setNewProject({ ...newProject, plannedCompletion: e.target.value })}
                    />
                  </div>

                  <div className="form-group">
                    <label className="form-label">Reported Progress (%)</label>
                    <input
                      type="number"
                      min="0"
                      max="100"
                      className="form-input"
                      value={newProject.progress}
                      onChange={(e) => setNewProject({ ...newProject, progress: e.target.value })}
                    />
                  </div>

                  <div className="form-group">
                    <label className="form-label">Expenditure (₹ Lakhs)</label>
                    <input
                      type="number"
                      step="0.1"
                      min="0"
                      className="form-input"
                      value={newProject.expenditureValue}
                      onChange={(e) => setNewProject({ ...newProject, expenditureValue: e.target.value })}
                    />
                  </div>
                </div>

                <div className="form-group">
                  <label className="form-label">Technical Scope & Citizen Description</label>
                  <textarea
                    className="form-input"
                    rows={3}
                    placeholder="Provide technical scope and public citizen summary..."
                    value={newProject.publicDescription}
                    onChange={(e) => setNewProject({ ...newProject, publicDescription: e.target.value })}
                    style={{ resize: 'vertical' }}
                  />
                </div>

              </div>

              <div className="onboarding-modal-footer">
                <button
                  type="button"
                  className="action-btn-secondary"
                  onClick={() => {
                    setShowCreateModal(false);
                    setEditingProject(null);
                  }}
                >
                  Cancel
                </button>
                <button type="submit" className="action-btn-primary" disabled={isSavingProject}>
                  <CheckCircle2 size={16} />
                  <span>
                    {isSavingProject
                      ? 'Saving...'
                      : editingProject
                      ? 'Update Record'
                      : 'Register & Save Record'}
                  </span>
                </button>
              </div>
            </form>

          </div>
        </div>
      )}

    </div>
  );
};
