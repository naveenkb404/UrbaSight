export function formatCurrencyINR(amount) {
  if (amount === null || amount === undefined || Number.isNaN(Number(amount))) {
    return 'Not reported';
  }
  const value = Number(amount);
  if (value >= 10000000) {
    return `₹${(value / 10000000).toFixed(2)} Cr`;
  }
  if (value >= 100000) {
    return `₹${(value / 100000).toFixed(2)} Lakh`;
  }
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 0,
  }).format(value);
}

export function formatLakhs(amount) {
  if (amount === null || amount === undefined || Number.isNaN(Number(amount))) {
    return 'Not reported';
  }
  const value = Number(amount);
  return `₹${value.toLocaleString('en-IN', {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })} L`;
}

export function formatExactINR(amount) {
  if (amount === null || amount === undefined || Number.isNaN(Number(amount))) {
    return 'Not reported';
  }
  return new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 2,
  }).format(Number(amount));
}

export function formatDateReadable(dateStr) {
  if (!dateStr) return 'Not specified';
  const parsed = new Date(dateStr);
  if (Number.isNaN(parsed.getTime())) return String(dateStr);
  return parsed.toLocaleDateString('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  });
}

export function formatDateTimeReadable(dateStr) {
  if (!dateStr) return 'Not available';
  const parsed = new Date(dateStr);
  if (Number.isNaN(parsed.getTime())) return String(dateStr);
  return parsed.toLocaleString('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export function getStatusTone(status) {
  const s = String(status || '').toLowerCase();
  if (s.includes('complete') || s.includes('on_track') || s === 'healthy' || s === 'normal') {
    return 'success';
  }
  if (
    s.includes('delay') ||
    s.includes('overdue') ||
    s.includes('stall') ||
    s.includes('critical') ||
    s.includes('high') ||
    s.includes('at_risk')
  ) {
    return 'danger';
  }
  if (
    s.includes('progress') ||
    s.includes('watch') ||
    s.includes('moderate') ||
    s.includes('elevated') ||
    s.includes('approach')
  ) {
    return 'warning';
  }
  if (s.includes('sanction')) {
    return 'info';
  }
  return 'neutral';
}

export function formatEnumLabel(value) {
  if (!value) return 'Not available';
  return String(value)
    .toLowerCase()
    .split('_')
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(' ');
}

export const COMMON_PROJECT_CATEGORIES = [
  'Roads & Highways',
  'Water Supply',
  'Healthcare',
  'Education',
  'Sanitation',
  'Urban Mobility',
  'Energy & Streetlights',
  'Civic Infrastructure',
];

export const COMMON_PROJECT_STATUSES = [
  'Sanctioned',
  'In Progress',
  'Completed',
  'Delayed',
  'On Hold',
];
