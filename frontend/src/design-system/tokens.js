/**
 * UrbaSight Design System — Programmatic Design Tokens (Stage A)
 * Mirrors src/design-system/tokens.css for JS/SVG/chart consumers.
 */

export const US_COLORS = Object.freeze({
  white: '#FFFFFF',
  background: '#F8FAFC',
  surface: '#FFFFFF',
  surfaceSubtle: '#F1F5F9',
  civicTeal: '#0D9488',
  deepTeal: '#0F766E',
  softMint: '#ECFDF5',
  mintAccent: '#CCFBF1',
  textPrimary: '#111827',
  textSecondary: '#64748B',
  textMuted: '#94A3B8',
  border: '#E5E7EB',
  borderStrong: '#CBD5E1',
  status: Object.freeze({
    success: { bg: '#ECFDF5', text: '#065F46', border: '#A7F3D0', dot: '#10B981' },
    warning: { bg: '#FFFBEB', text: '#92400E', border: '#FDE68A', dot: '#F59E0B' },
    danger: { bg: '#FEF2F2', text: '#991B1B', border: '#FECACA', dot: '#EF4444' },
    info: { bg: '#F0FDFA', text: '#115E59', border: '#99F6E4', dot: '#0D9488' },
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
