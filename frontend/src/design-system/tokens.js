/**
 * UrbaSight Design System — Programmatic Design Tokens (Stage A)
 * Mirrors src/design-system/tokens.css for JS/SVG/chart consumers.
 */

export const US_COLORS = Object.freeze({
  white: '#FFFFFF',
  background: '#FAFDF5',
  surface: '#FFFFFF',
  surfaceSubtle: '#F1FBF8',
  civicTeal: '#3FB8AE',
  deepTeal: '#23877F',
  cyanBright: '#7FD5CA',
  skyBadge: '#86CDEE',
  softMint: '#E8FAF6',
  mintAccent: '#AEEBD2',
  softYellow: '#F8ED99',
  textPrimary: '#14191F',
  textSecondary: '#53606C',
  textMuted: '#8F9BA6',
  border: '#DCEDEA',
  borderStrong: '#BCE0DA',
  status: Object.freeze({
    success: { bg: '#ECFDF5', text: '#065F46', border: '#A7F3D0', dot: '#10B981' },
    warning: { bg: '#FFFBEB', text: '#92400E', border: '#FDE68A', dot: '#F59E0B' },
    danger: { bg: '#FEF2F2', text: '#991B1B', border: '#FECACA', dot: '#EF4444' },
    info: { bg: '#E8F7FD', text: '#165E82', border: '#86CDEE', dot: '#4FB2E0' },
    neutral: { bg: '#F1F5F9', text: '#334155', border: '#CBD5E1', dot: '#64748B' },
  }),
});

export const US_TYPOGRAPHY = Object.freeze({
  sans: "'Plus Jakarta Sans', 'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif",
  mono: "'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, monospace",
});

export const US_RADII = Object.freeze({
  sm: '6px',
  md: '10px',
  lg: '14px',
  xl: '18px',
  full: '9999px',
});
