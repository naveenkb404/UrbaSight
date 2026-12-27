import React, { useEffect, useState } from 'react';
import { Check, Info, MapPin } from '../../components/Icons';
import {
  Badge,
  Button,
  Card,
  CardBody,
  CardHeader,
  CardTitle,
  ErrorState,
  Input,
  SkeletonCard,
} from '../../components/ui';
import {
  fetchCitizenPreferences,
  updateCitizenPreferences,
} from '../../api/citizenClient';
import { useAuth } from '../../context/useAuth';
import { COMMON_PROJECT_CATEGORIES, formatDateTimeReadable } from '../../utils/formatters';

export function CitizenProfilePage() {
  const { token, user } = useAuth();

  const [stateVal, setStateVal] = useState('');
  const [districtVal, setDistrictVal] = useState('');
  const [cityVal, setCityVal] = useState('');
  const [wardVal, setWardVal] = useState('');
  const [pincodeVal, setPincodeVal] = useState('');
  const [selectedCategories, setSelectedCategories] = useState([]);
  const [updatedAt, setUpdatedAt] = useState(null);

  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [saveMessage, setSaveMessage] = useState('');
  const [reloadKey, setReloadKey] = useState(0);

  useEffect(() => {
    if (!user) return;
    let cancelled = false;
    fetchCitizenPreferences(token)
      .then((pref) => {
        if (cancelled) return;
        setStateVal(pref.state || '');
        setDistrictVal(pref.district || '');
        setCityVal(pref.city || '');
        setWardVal(pref.ward || '');
        setPincodeVal(pref.pincode || '');
        setSelectedCategories(pref.preferred_categories || []);
        setUpdatedAt(pref.updated_at || null);
        setError('');
      })
      .catch((err) => {
        if (cancelled) return;
        setError(err.message || 'Unable to load your locality preferences.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [token, user, reloadKey]);

  const toggleCategory = (category) => {
    setSaveMessage('');
    setSelectedCategories((prev) =>
      prev.includes(category) ? prev.filter((item) => item !== category) : [...prev, category]
    );
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!user) return;
    setSaving(true);
    setError('');
    setSaveMessage('');
    try {
      const saved = await updateCitizenPreferences(token, {
        state: stateVal || null,
        district: districtVal || null,
        city: cityVal || null,
        ward: wardVal || null,
        pincode: pincodeVal || null,
        preferred_categories: selectedCategories,
      });
      setUpdatedAt(saved.updated_at || null);
      setSaveMessage('Your locality preferences have been saved to your account.');
    } catch (err) {
      setError(err.message || 'Unable to save locality preferences.');
    } finally {
      setSaving(false);
    }
  };

  const handleClearPreferences = async () => {
    if (!user) return;
    setStateVal('');
    setDistrictVal('');
    setCityVal('');
    setWardVal('');
    setPincodeVal('');
    setSelectedCategories([]);
    setSaving(true);
    setError('');
    setSaveMessage('');
    try {
      const saved = await updateCitizenPreferences(token, {
        state: null,
        district: null,
        city: null,
        ward: null,
        pincode: null,
        preferred_categories: [],
      });
      setUpdatedAt(saved.updated_at || null);
      setSaveMessage('Locality preferences cleared.');
    } catch (err) {
      setError(err.message || 'Unable to clear preferences.');
    } finally {
      setSaving(false);
    }
  };

  if (loading) {
    return <SkeletonCard lines={6} />;
  }

  if (error && !saving && !saveMessage && !stateVal && !districtVal) {
    return (
      <ErrorState
        title="Could not load preferences"
        description={error}
        onRetry={() => {
          setLoading(true);
          setError('');
          setReloadKey((k) => k + 1);
        }}
      />
    );
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '24px', maxWidth: '820px' }}>
      <div className="us-page-banner">
        <div>
          <div className="us-section__eyebrow">Citizen Account & Locality</div>
          <h1 className="us-section__title" style={{ fontSize: '1.75rem' }}>
            Locality Preferences & Profile
          </h1>
          <p className="us-section__subtitle" style={{ marginTop: '6px' }}>
            Manually enter your preferred state, district, city, ward, or categories to tailor your
            Citizen Dashboard and Project Alerts.
          </p>
        </div>
      </div>

      {/* Account Summary Card */}
      <Card>
        <CardHeader>
          <CardTitle>Account Profile</CardTitle>
        </CardHeader>
        <CardBody
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))',
            gap: '16px',
          }}
        >
          <div>
            <div className="us-metric-label">Full Name</div>
            <div style={{ fontWeight: 700, marginTop: '4px' }}>{user?.full_name}</div>
          </div>
          <div>
            <div className="us-metric-label">Email Address</div>
            <div style={{ fontWeight: 700, marginTop: '4px' }}>{user?.email}</div>
          </div>
          <div>
            <div className="us-metric-label">Account Role</div>
            <div style={{ marginTop: '6px' }}>
              <Badge variant="mint">{user?.role}</Badge>
            </div>
          </div>
        </CardBody>
      </Card>

      {/* Locality Preferences Form */}
      <Card elevated>
        <CardHeader>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '10px' }}>
            <CardTitle>Preferred Locality</CardTitle>
            {updatedAt && (
              <span style={{ fontSize: '0.78rem', color: 'var(--us-text-secondary)' }}>
                Last saved: {formatDateTimeReadable(updatedAt)}
              </span>
            )}
          </div>
        </CardHeader>
        <CardBody>
          <div
            style={{
              display: 'flex',
              gap: '10px',
              padding: '12px 14px',
              borderRadius: '10px',
              background: 'var(--us-color-soft-mint)',
              border: '1px solid var(--us-color-mint-accent)',
              color: 'var(--us-color-deep-teal)',
              fontSize: '0.82rem',
              marginBottom: '20px',
            }}
          >
            <Info size={16} style={{ flexShrink: 0, marginTop: '2px' }} />
            <span>
              UrbaSight never automatically requests or tracks your device GPS location. Enter any
              locality fields manually below to filter matching public infrastructure projects.
            </span>
          </div>

          {saveMessage && (
            <div
              role="status"
              style={{
                padding: '10px 14px',
                borderRadius: '10px',
                background: '#ecfdf5',
                border: '1px solid #a7f3d0',
                color: '#065f46',
                fontSize: '0.86rem',
                marginBottom: '16px',
                display: 'flex',
                alignItems: 'center',
                gap: '8px',
              }}
            >
              <Check size={16} />
              <span>{saveMessage}</span>
            </div>
          )}

          {error && (
            <div
              role="alert"
              style={{
                padding: '10px 14px',
                borderRadius: '10px',
                background: '#fef2f2',
                border: '1px solid #fecaca',
                color: '#b91c1c',
                fontSize: '0.86rem',
                marginBottom: '16px',
              }}
            >
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '18px' }}>
            <div className="us-grid-2">
              <Input
                label="State"
                placeholder="e.g. Maharashtra"
                value={stateVal}
                onChange={(e) => setStateVal(e.target.value)}
              />
              <Input
                label="District"
                placeholder="e.g. Pune"
                value={districtVal}
                onChange={(e) => setDistrictVal(e.target.value)}
              />
              <Input
                label="City / Town"
                placeholder="e.g. Pune"
                value={cityVal}
                onChange={(e) => setCityVal(e.target.value)}
              />
              <Input
                label="Ward / Local Area"
                placeholder="e.g. Shivajinagar"
                value={wardVal}
                onChange={(e) => setWardVal(e.target.value)}
              />
              <Input
                label="Pincode"
                placeholder="e.g. 411005"
                maxLength={16}
                value={pincodeVal}
                onChange={(e) => setPincodeVal(e.target.value)}
              />
            </div>

            <div>
              <div className="us-field__label" style={{ marginBottom: '10px' }}>
                Preferred Infrastructure Categories (Optional)
              </div>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px' }}>
                {COMMON_PROJECT_CATEGORIES.map((category) => {
                  const selected = selectedCategories.includes(category);
                  return (
                    <button
                      key={category}
                      type="button"
                      onClick={() => toggleCategory(category)}
                      className={`us-btn us-btn--sm ${selected ? 'us-btn--mint' : 'us-btn--secondary'}`}
                      aria-pressed={selected}
                    >
                      {selected && <Check size={13} />}
                      <span>{category}</span>
                    </button>
                  );
                })}
              </div>
            </div>

            <div style={{ display: 'flex', gap: '12px', flexWrap: 'wrap', paddingTop: '8px' }}>
              <Button
                type="submit"
                variant="primary"
                loading={saving}
                leftIcon={<MapPin size={15} />}
              >
                Save Preferences
              </Button>
              <Button
                type="button"
                variant="ghost"
                disabled={saving}
                onClick={handleClearPreferences}
              >
                Clear Locality Filters
              </Button>
            </div>
          </form>
        </CardBody>
      </Card>
    </div>
  );
}
