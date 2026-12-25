import React, { useEffect, useState } from 'react';
import { Building2, Moon, Save, Server, Sun } from 'lucide-react';
import { apiRequest, getApiBaseUrl } from '../api';

export default function ProfilePage({ user, onProfileUpdate, theme, onToggleTheme }) {
  const [form, setForm] = useState({
    business_name: user?.business_name || '',
    gstin: user?.gstin || '',
    harbor: user?.harbor || 'Kasimedu Fishing Harbour, Chennai',
    city: user?.city || 'Chennai',
    phone: user?.phone || '',
  });
  const [apiUrl, setApiUrl] = useState(getApiBaseUrl());
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  useEffect(() => {
    apiRequest('/profile')
      .then((res) => {
        if (res.profile) {
          setForm({
            business_name: res.profile.business_name || '',
            gstin: res.profile.gstin || '',
            harbor: res.profile.harbor || '',
            city: res.profile.city || '',
            phone: res.profile.phone || '',
          });
        }
      })
      .catch(() => {});
  }, []);

  const saveProfile = async (e) => {
    e.preventDefault();
    setMsg('');
    setErr('');
    try {
      const res = await apiRequest('/profile', { method: 'PUT', body: form });
      onProfileUpdate(res.profile);
      setMsg('Business profile updated successfully.');
    } catch (error) {
      setErr(error.message);
    }
  };

  const saveEndpoint = () => {
    if (apiUrl.trim()) {
      localStorage.setItem('kadaltrade_api_override', apiUrl.trim());
    } else {
      localStorage.removeItem('kadaltrade_api_override');
    }
    setMsg('API endpoint preference saved. Refresh data to connect.');
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Business Profile &amp; Settings</h1>
          <p className="page-subtitle">Manage GSTIN details, default landing center, theme, and API mode.</p>
        </div>
      </div>

      {msg && <div className="alert alert-success">{msg}</div>}
      {err && <div className="alert alert-error">{err}</div>}

      <div className="grid-2">
        <div className="card">
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 14 }}>
            <Building2 size={19} style={{ color: 'var(--accent)' }} />
            <h3 style={{ margin: 0 }}>Business &amp; GSTIN Details</h3>
          </div>
          <form onSubmit={saveProfile} style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
            <div>
              <label className="field-label">Business Name</label>
              <input className="input" required value={form.business_name} onChange={(e) => setForm({ ...form, business_name: e.target.value })} />
            </div>
            <div>
              <label className="field-label">GSTIN (15-character alphanumeric)</label>
              <input className="input mono" maxLength={15} value={form.gstin} onChange={(e) => setForm({ ...form, gstin: e.target.value.toUpperCase() })} />
            </div>
            <div className="grid-2">
              <div>
                <label className="field-label">Default Landing Center / Hub</label>
                <input className="input" value={form.harbor} onChange={(e) => setForm({ ...form, harbor: e.target.value })} />
              </div>
              <div>
                <label className="field-label">City</label>
                <input className="input" value={form.city} onChange={(e) => setForm({ ...form, city: e.target.value })} />
              </div>
            </div>
            <div>
              <label className="field-label">Contact Phone</label>
              <input className="input" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} />
            </div>
            <button className="btn btn-primary" type="submit">
              <Save size={16} /> Save Business Profile
            </button>
          </form>
        </div>

        <div className="card" style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <Server size={19} style={{ color: 'var(--accent)' }} />
            <h3 style={{ margin: 0 }}>Appearance &amp; Environment</h3>
          </div>

          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: 12, borderRadius: 10, background: 'var(--bg-elevated)' }}>
            <div>
              <div style={{ fontWeight: 700 }}>Dashboard Theme</div>
              <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>Current: {theme.toUpperCase()}</div>
            </div>
            <button className="btn btn-outline" onClick={onToggleTheme}>
              {theme === 'light' ? <Moon size={16} /> : <Sun size={16} />}
              <span>Switch to {theme === 'light' ? 'Dark' : 'Light'}</span>
            </button>
          </div>

          <div>
            <label className="field-label">Active Backend API URL</label>
            <div style={{ display: 'flex', gap: 8 }}>
              <input className="input mono" value={apiUrl} onChange={(e) => setApiUrl(e.target.value)} />
              <button className="btn btn-outline" onClick={saveEndpoint}>Apply</button>
            </div>
            <div style={{ fontSize: '0.78rem', color: 'var(--text-muted)', marginTop: 6 }}>
              Point to deployed AWS Lambda/API Gateway URL or http://127.0.0.1:8000 for offline local dev.
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
