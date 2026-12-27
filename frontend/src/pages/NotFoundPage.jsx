import React from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowLeft, Search } from '../components/Icons';
import { Button, PageContainer } from '../components/ui';

export function NotFoundPage() {
  const navigate = useNavigate();

  return (
    <PageContainer style={{ paddingTop: '72px', paddingBottom: '72px', maxWidth: '640px' }}>
      <div className="us-auth-card" style={{ maxWidth: '100%', textAlign: 'center', padding: '44px 36px' }}>
        <div
          style={{
            display: 'inline-block',
            padding: '4px 12px',
            borderRadius: '999px',
            background: 'linear-gradient(135deg, rgba(248, 237, 153, 0.5) 0%, rgba(174, 235, 210, 0.55) 100%)',
            border: '1px solid rgba(150, 222, 216, 0.7)',
            fontFamily: 'var(--us-font-mono)',
            fontSize: '0.78rem',
            fontWeight: 700,
            color: 'var(--us-color-deep-teal)',
            marginBottom: '14px',
          }}
        >
          404 — PAGE NOT FOUND
        </div>
        <h1 style={{ fontSize: '1.85rem', fontWeight: 800, margin: '0 0 12px' }}>
          We could not find that page
        </h1>
        <p style={{ color: 'var(--us-text-secondary)', margin: '0 0 28px', fontSize: '0.95rem' }}>
          The link may be outdated or the project route may not exist. Return to the UrbaSight
          public portal or search active public infrastructure projects.
        </p>
        <div style={{ display: 'flex', justifyContent: 'center', gap: '12px', flexWrap: 'wrap' }}>
          <Button variant="primary" leftIcon={<Search size={16} />} onClick={() => navigate('/projects')}>
            Explore Projects
          </Button>
          <Button variant="secondary" leftIcon={<ArrowLeft size={16} />} onClick={() => navigate('/')}>
            Back to Home
          </Button>
        </div>
      </div>
    </PageContainer>
  );
}
