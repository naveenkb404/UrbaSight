const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL?.replace(/\/+$/, '') || 'http://127.0.0.1:8000';

async function projectsApiRequest(path, options = {}) {
  const { token, body, headers = {}, ...rest } = options;

  const requestHeaders = {
    'Content-Type': 'application/json',
    ...headers,
  };

  if (token) {
    requestHeaders.Authorization = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...rest,
    headers: requestHeaders,
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });

  let data = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }

  if (!response.ok) {
    const message =
      (data && (typeof data.detail === 'string' ? data.detail : data.detail?.[0]?.msg)) ||
      `Request failed (${response.status})`;
    const error = new Error(message);
    error.status = response.status;
    throw error;
  }

  return data;
}

function buildQueryString(params = {}) {
  const qs = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== null && value !== '') {
      qs.set(key, String(value));
    }
  });
  const encoded = qs.toString();
  return encoded ? `?${encoded}` : '';
}

export function fetchProjectsRequest({
  token = null,
  search,
  state,
  district,
  city,
  category,
  status,
  includeArchived = false,
  sortBy = 'created_at',
  sortOrder = 'desc',
  page = 1,
  pageSize = 50,
} = {}) {
  const isAuthenticated = Boolean(token);
  const query = buildQueryString({
    search,
    state,
    district,
    city,
    category,
    status,
    ...(isAuthenticated ? { include_archived: includeArchived } : {}),
    sort_by: sortBy,
    sort_order: sortOrder,
    page,
    page_size: pageSize,
  });

  const endpoint = isAuthenticated ? `/api/v1/projects${query}` : `/api/v1/projects/public${query}`;
  return projectsApiRequest(endpoint, { method: 'GET', token });
}

export function fetchPublicProjectsRequest({
  search,
  state,
  district,
  city,
  category,
  status,
  minBudget,
  maxBudget,
  sortBy = 'created_at',
  sortOrder = 'desc',
  page = 1,
  pageSize = 12,
} = {}) {
  const query = buildQueryString({
    search,
    state,
    district,
    city,
    category,
    status,
    min_budget: minBudget,
    max_budget: maxBudget,
    sort_by: sortBy,
    sort_order: sortOrder,
    page,
    page_size: pageSize,
  });
  return projectsApiRequest(`/api/v1/projects/public${query}`, { method: 'GET' });
}

export function fetchPublicProjectById(projectId) {
  return projectsApiRequest(`/api/v1/projects/public/${encodeURIComponent(projectId)}`, {
    method: 'GET',
  });
}

export function createProjectRequest(token, payload) {
  return projectsApiRequest('/api/v1/projects', {
    method: 'POST',
    token,
    body: payload,
  });
}

export function updateProjectRequest(token, projectId, payload) {
  return projectsApiRequest(`/api/v1/projects/${projectId}`, {
    method: 'PATCH',
    token,
    body: payload,
  });
}

export function archiveProjectRequest(token, projectId) {
  return projectsApiRequest(`/api/v1/projects/${projectId}`, {
    method: 'DELETE',
    token,
  });
}

function formatLakhs(amount) {
  const num = Number(amount || 0);
  return `₹${num.toFixed(1)} Lakhs`;
}

export function mapApiProjectToUi(apiProj) {
  const budgetValue = Number(apiProj.sanctioned_amount || 0);
  const expenditureValue = Number(apiProj.expenditure_amount || 0);
  const progress = Math.round(Number(apiProj.reported_progress || 0));
  const lat = apiProj.latitude !== null && apiProj.latitude !== undefined ? Number(apiProj.latitude) : 11.0168;
  const lng = apiProj.longitude !== null && apiProj.longitude !== undefined ? Number(apiProj.longitude) : 76.9558;

  // Deterministic viewport placement for the geospatial command map overlay
  const seed = Number(apiProj.id || 1);
  const mapX = 22 + ((seed * 19) % 56);
  const mapY = 22 + ((seed * 23) % 54);

  return {
    dbId: apiProj.id,
    id: `PROJECT ${apiProj.project_code}`,
    shortId: apiProj.project_code,
    name: apiProj.project_name,
    category: apiProj.project_category,
    location: apiProj.project_location,
    state: apiProj.state,
    district: apiProj.district,
    city: apiProj.city || apiProj.district,
    localArea: apiProj.local_area || apiProj.project_location,
    pincode: apiProj.pincode || '',
    geoTier: 'near',
    coordinates: { lat, lng, x: mapX, y: mapY },
    contractor: apiProj.contractor_name || 'Assigned Municipal Contractor',
    contractorNetworkRisk: 'Low',
    contractorCluster: 'Standard Registry Record',
    budget: formatLakhs(budgetValue),
    budgetValue,
    expenditure: formatLakhs(expenditureValue),
    expenditureValue,
    progress,
    plannedProgress: Math.min(100, Math.max(progress, 10)),
    expectedProgress: progress,
    healthScore: 88,
    riskScore: 18,
    riskLevel: 'Healthy',
    verificationStatus: apiProj.project_status || 'Sanctioned',
    plannedCompletion: apiProj.expected_completion_date || 'TBD',
    startDate: apiProj.start_date || 'TBD',
    financialHealth: 92,
    scheduleHealth: 90,
    physicalProgress: progress,
    compliance: 95,
    publicDescription: apiProj.description || 'Sanctioned public infrastructure project.',
    publicStatus: apiProj.project_status || 'Sanctioned',
    publicCitizenBenefits: apiProj.description || 'Public civic infrastructure improvement.',
    publicAuthority:
      apiProj.implementing_authority || `${apiProj.city || apiProj.district} Municipal Corporation`,
    primaryRiskFactors: [],
    evidenceItems: [],
    isArchived: Boolean(apiProj.is_archived),
    archivedAt: apiProj.archived_at || null,
    createdByUserId: apiProj.created_by_user_id ?? null,
    raw: apiProj,
  };
}
