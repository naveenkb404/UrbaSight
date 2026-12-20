import React from 'react';
import { useNavigate } from 'react-router-dom';
import { ArrowLeft, Search } from '../components/Icons';
import { Button, Card, CardBody, PageContainer } from '../components/ui';

export function NotFoundPage() {
  const navigate = useNavigate();

  return (
    <PageContainer style={{ paddingTop: '72px', paddingBottom: '72px', maxWidth: '640px' }}>
      <Card elevated>
        <CardBody style={{ padding: '40px 32px', textAlign: 'center' }}>
          <div
            style={{
              fontFamily: 'var(--us-font-mono)',
              fontSize: '0.85rem',
              fontWeight: 700,
              color: 'var(--us-color-civic-teal)',
              marginBottom: '8px',
            }}
          >
            404 — PAGE NOT FOUND
          </div>
          <h1 style={{ fontSize: '1.75rem', fontWeight: 800, margin: '0 0 12px' }}>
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
        </CardBody>
      </Card>
    </PageContainer>
  );
}
