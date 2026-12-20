import { useEffect, useState } from 'react';
import { isAbortError } from '../../api/httpClient';
import { fetchProjectsRequest } from '../../api/projectsClient';

export function getRiskVariant(value) {
  const norm = String(value || '').toUpperCase();
  if (
    [
      'CRITICAL',
      'HIGH',
      'HIGH_COST_ANOMALY',
      'OVERDUE',
      'SEVERELY_DELAYED',
      'REJECTED',
      'SUSPENDED',
      'CONFLICT',
    ].includes(norm)
  ) {
    return 'danger';
  }
  if (
    [
      'MEDIUM',
      'MODERATE',
      'ELEVATED',
      'ELEVATED_RISK',
      'MODERATE_VARIANCE',
      'DELAYED',
      'STALLED',
      'AT_RISK',
      'WATCH',
      'DEADLINE_APPROACHING',
      'PENDING_REVIEW',
      'UNDER_INVESTIGATION',
      'ADDITIONAL_INFORMATION_REQUIRED',
      'PARTIAL_DATA',
    ].includes(norm)
  ) {
    return 'warning';
  }
  if (
    [
      'LOW',
      'NORMAL',
      'ON_TRACK',
      'HEALTHY',
      'COMPLETED',
      'AVAILABLE',
      'VERIFIED',
      'APPROVED',
      'CONSISTENT',
      'CONSISTENT_BASIC_CHECKS',
    ].includes(norm)
  ) {
    return 'success';
  }
  if (['INSUFFICIENT_DATA', 'UNAVAILABLE', 'NOT_STARTED', 'INSUFFICIENT_PEERS'].includes(norm)) {
    return 'neutral';
  }
  return 'teal';
}

export function useAuthorizedProjects(initialProjectId = '') {
  const [projects, setProjects] = useState([]);
  const [selectedId, setSelectedId] = useState(initialProjectId ? String(initialProjectId) : '');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    const controller = new AbortController();
    fetchProjectsRequest({ authenticated: true, page: 1, pageSize: 100, signal: controller.signal })
      .then((res) => {
        if (controller.signal.aborted) return;
        const items = res.items || [];
        setProjects(items);
        setError('');
        setSelectedId((prev) => {
          if (initialProjectId && items.some((p) => String(p.id) === String(initialProjectId))) {
            return String(initialProjectId);
          }
          if (prev && items.some((p) => String(p.id) === String(prev))) {
            return prev;
          }
          return items.length > 0 ? String(items[0].id) : '';
        });
      })
      .catch((err) => {
        if (controller.signal.aborted || isAbortError(err)) return;
        setError(err.message || 'Unable to load authorized projects.');
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoading(false);
      });

    return () => {
      controller.abort();
    };
  }, [initialProjectId]);

  return { projects, selectedId, setSelectedId, loading, error };
}
