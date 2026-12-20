import React, { useEffect, useState } from 'react';
import { Download, FileText, Lock } from '../Icons';
import { Badge, Button, Drawer, ErrorState, SkeletonCard } from '../ui';
import { fetchAdminOfficerDocumentBlob } from '../../api/adminClient';
import { formatEnumLabel } from '../../utils/formatters';

/**
 * Authorized private document preview/download drawer.
 * Streams bytes strictly through the authenticated admin endpoint into a short-lived
 * in-memory Blob URL revoked immediately on close/unmount (never persisted or cached).
 */
export function DocumentPreviewDrawer({ isOpen, onClose, applicationId, documentMeta }) {
  const [objectUrl, setObjectUrl] = useState(null);
  const [contentType, setContentType] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    if (!isOpen || !applicationId || !documentMeta) return;
    let cancelled = false;
    let createdUrl = null;

    Promise.resolve()
      .then(() => {
        if (!cancelled) {
          setLoading(true);
          setError('');
          setObjectUrl(null);
        }
        return fetchAdminOfficerDocumentBlob(applicationId, documentMeta.id);
      })
      .then(({ blob, contentType: ct }) => {
        if (cancelled) return;
        createdUrl = URL.createObjectURL(blob);
        setObjectUrl(createdUrl);
        setContentType(ct);
      })
      .catch((err) => {
        if (cancelled) return;
        setError(err.message || 'Unable to load private verification document.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
      if (createdUrl) {
        URL.revokeObjectURL(createdUrl);
      }
    };
  }, [isOpen, applicationId, documentMeta]);

  const handleDownload = () => {
    if (!objectUrl || !documentMeta) return;
    const anchor = document.createElement('a');
    anchor.href = objectUrl;
    anchor.download = documentMeta.original_filename || 'verification-document';
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();
  };

  const isImage = contentType.startsWith('image/');
  const isPdf = contentType === 'application/pdf';

  return (
    <Drawer
      isOpen={isOpen}
      onClose={onClose}
      title={documentMeta ? documentMeta.original_filename : 'Verification Document'}
    >
      {documentMeta && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '16px' }}>
          <div
            style={{
              padding: '12px',
              borderRadius: '10px',
              background: 'var(--us-color-bg)',
              border: '1px solid var(--us-border)',
              fontSize: '0.82rem',
              display: 'flex',
              flexDirection: 'column',
              gap: '6px',
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <Badge variant="mint">{formatEnumLabel(documentMeta.document_type)}</Badge>
              <span style={{ color: 'var(--us-text-secondary)' }}>
                {(documentMeta.file_size_bytes / 1024).toFixed(1)} KB
              </span>
            </div>
            <div style={{ color: 'var(--us-text-secondary)', fontFamily: 'var(--us-font-mono)', fontSize: '0.72rem', wordBreak: 'break-all' }}>
              SHA-256: {documentMeta.sha256_checksum}
            </div>
            <div style={{ color: 'var(--us-color-deep-teal)', display: 'flex', alignItems: 'center', gap: '6px' }}>
              <Lock size={13} />
              <span>Private stream · Audited access · No caching</span>
            </div>
          </div>

          {loading ? (
            <SkeletonCard lines={5} />
          ) : error ? (
            <ErrorState title="Document retrieval failed" description={error} />
          ) : objectUrl ? (
            <>
              <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
                <Button
                  variant="primary"
                  size="sm"
                  leftIcon={<Download size={14} />}
                  onClick={handleDownload}
                >
                  Download Copy
                </Button>
              </div>

              {isImage ? (
                <div
                  style={{
                    borderRadius: '12px',
                    border: '1px solid var(--us-border)',
                    overflow: 'hidden',
                    background: '#f8fafc',
                    padding: '12px',
                    textAlign: 'center',
                  }}
                >
                  <img
                    src={objectUrl}
                    alt={documentMeta.original_filename}
                    style={{ maxWidth: '100%', maxHeight: '60vh', objectFit: 'contain' }}
                  />
                </div>
              ) : isPdf ? (
                <iframe
                  title={documentMeta.original_filename}
                  src={objectUrl}
                  style={{
                    width: '100%',
                    height: '62vh',
                    border: '1px solid var(--us-border)',
                    borderRadius: '10px',
                    background: '#ffffff',
                  }}
                />
              ) : (
                <div
                  style={{
                    padding: '24px',
                    borderRadius: '12px',
                    border: '1px solid var(--us-border)',
                    textAlign: 'center',
                    color: 'var(--us-text-secondary)',
                  }}
                >
                  <FileText size={24} />
                  <p style={{ margin: '8px 0 0', fontSize: '0.88rem' }}>
                    Inline preview is not supported for this format. Use Download Copy above.
                  </p>
                </div>
              )}
            </>
          ) : null}
        </div>
      )}
    </Drawer>
  );
}
