import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Bookmark, Search } from '../../components/Icons';
import {
  Badge,
  Button,
  EmptyState,
  ErrorState,
  SkeletonCard,
} from '../../components/ui';
import { PublicProjectCard } from '../../components/public/PublicProjectCard';
import { fetchCitizenSavedProjects } from '../../api/citizenClient';
import { useAuth } from '../../context/useAuth';

export function CitizenSavedPage() {
  const { token, user } = useAuth();
  const navigate = useNavigate();

  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    if (!user) return;
    let cancelled = false;
    fetchCitizenSavedProjects(token)
      .then((res) => {
        if (cancelled) return;
        setItems(res.items || []);
        setError('');
      })
      .catch((err) => {
        if (cancelled) return;
        setError(err.message || 'Unable to load saved projects.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [token, user, reloadKey]);

  const handleSaveToggled = (projectId, nextSaved) => {
    if (!nextSaved) {
      setItems((prev) => prev.filter((item) => item.project_id !== projectId));
    } else {
      setReloadKey((k) => k + 1);
    }
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px' }}>
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'flex-start',
          gap: '16px',
          flexWrap: 'wrap',
        }}
      >
        <div>
          <div className="us-section__eyebrow">Citizen Watchlist</div>
          <h1 className="us-section__title" style={{ fontSize: '1.75rem' }}>
            Saved Public Projects
          </h1>
          <p className="us-section__subtitle" style={{ marginTop: '6px' }}>
            Projects you have bookmarked are persisted in PostgreSQL to your account.
          </p>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
          <Badge variant="mint">{items.length} Saved</Badge>
          <Button
            variant="primary"
            size="sm"
            leftIcon={<Search size={15} />}
            onClick={() => navigate('/projects')}
          >
            Discover More
          </Button>
        </div>
      </div>

      {loading ? (
        <div className="us-grid-3">
          <SkeletonCard lines={4} />
          <SkeletonCard lines={4} />
        </div>
      ) : error ? (
        <ErrorState
          title="Could not load saved projects"
          description={error}
          onRetry={() => {
            setLoading(true);
            setError('');
            setReloadKey((k) => k + 1);
          }}
        />
      ) : items.length === 0 ? (
        <EmptyState
          icon={<Bookmark size={22} />}
          title="Your saved watchlist is empty"
          description="Explore public infrastructure projects and click the bookmark icon on any project to track it here."
          action={
            <Button variant="primary" onClick={() => navigate('/projects')}>
              Explore Public Projects
            </Button>
          }
        />
      ) : (
        <div className="us-grid-3">
          {items.map((item) => (
            <PublicProjectCard
              key={item.saved_id}
              project={item.project}
              onSaveToggled={handleSaveToggled}
            />
          ))}
        </div>
      )}
    </div>
  );
}
