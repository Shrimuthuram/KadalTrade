import React, { useState } from 'react';
import { Anchor, KeyRound, MailCheck, Shield, UserPlus } from 'lucide-react';
import { AUTH_MODE, apiRequest } from '../api';

export function LoginPage({ onLoginSuccess, onNavigate }) {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [mode, setMode] = useState('signin'); // signin | reset | verify
  const [newPassword, setNewPassword] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [info, setInfo] = useState('');

  const submitLogin = async (e) => {
    e.preventDefault();
    setError('');
    setInfo('');
    setLoading(true);
    try {
      const data = await apiRequest('/auth/login', {
        method: 'POST',
        body: { email, password },
      });
      onLoginSuccess(data.token, data.user);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const quickDemoLogin = async (demoEmail, demoPassword) => {
    setEmail(demoEmail);
    setPassword(demoPassword);
    setError('');
    setLoading(true);
    try {
      const data = await apiRequest('/auth/login', {
        method: 'POST',
        body: { email: demoEmail, password: demoPassword },
      });
      onLoginSuccess(data.token, data.user);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleReset = async (e) => {
    e.preventDefault();
    setError('');
    setInfo('');
    setLoading(true);
    try {
      const data = await apiRequest('/auth/forgot-password', {
        method: 'POST',
        body: { email, new_password: newPassword },
      });
      setInfo(data.message);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  const handleVerify = async (e) => {
    e.preventDefault();
    setError('');
    setInfo('');
    setLoading(true);
    try {
      await apiRequest('/auth/verify-email', { method: 'POST', body: { email } });
      setInfo('Email verified successfully. You may now sign in.');
      setMode('signin');
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ maxWidth: 500, margin: '24px auto' }}>
      <div className="card">
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 14 }}>
          <div className="brand-icon">
            <Anchor size={19} />
          </div>
          <div>
            <h2 style={{ margin: 0 }}>KadalTrade Portal Sign In</h2>
            <div style={{ fontSize: '0.82rem', color: 'var(--text-secondary)' }}>
              Auth Mode: <span className="mono">{AUTH_MODE.toUpperCase()}</span>
            </div>
          </div>
        </div>

        <div style={{ display: 'flex', gap: 8, marginBottom: 18 }}>
          <button className={`btn btn-sm ${mode === 'signin' ? 'btn-primary' : 'btn-outline'}`} onClick={() => setMode('signin')}>
            Sign In
          </button>
          <button className={`btn btn-sm ${mode === 'reset' ? 'btn-primary' : 'btn-outline'}`} onClick={() => setMode('reset')}>
            <KeyRound size={14} /> Reset Password
          </button>
          <button className={`btn btn-sm ${mode === 'verify' ? 'btn-primary' : 'btn-outline'}`} onClick={() => setMode('verify')}>
            <MailCheck size={14} /> Verify Email
          </button>
        </div>

        {error && <div className="alert alert-error">{error}</div>}
        {info && <div className="alert alert-success">{info}</div>}

        {mode === 'signin' && (
          <form onSubmit={submitLogin} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            <div>
              <label className="field-label">Business Email</label>
              <input className="input" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="buyer@marinahotel.in" />
            </div>
            <div>
              <label className="field-label">Password</label>
              <input className="input" type="password" required value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Enter password" />
            </div>
            <button className="btn btn-primary" type="submit" disabled={loading}>
              {loading ? 'Signing in...' : 'Sign In to KadalTrade'}
            </button>
          </form>
        )}

        {mode === 'reset' && (
          <form onSubmit={handleReset} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            <div>
              <label className="field-label">Account Email</label>
              <input className="input" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
            </div>
            <div>
              <label className="field-label">New Password (min 6 chars)</label>
              <input className="input" type="password" required minLength={6} value={newPassword} onChange={(e) => setNewPassword(e.target.value)} />
            </div>
            <button className="btn btn-primary" type="submit" disabled={loading}>
              Reset Password
            </button>
          </form>
        )}

        {mode === 'verify' && (
          <form onSubmit={handleVerify} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            <div>
              <label className="field-label">Registered Email</label>
              <input className="input" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} />
            </div>
            <button className="btn btn-primary" type="submit" disabled={loading}>
              Verify Email Address
            </button>
          </form>
        )}

        <div style={{ marginTop: 22, paddingTop: 16, borderTop: '1px solid var(--border)' }}>
          <div style={{ fontSize: '0.8rem', fontWeight: 700, color: 'var(--text-secondary)', marginBottom: 10 }}>
            <Shield size={13} style={{ verticalAlign: 'middle', marginRight: 5 }} />
            One-Click Demo / Local Dev Auth Accounts
          </div>
          <div className="grid-2" style={{ gap: 10 }}>
            <button
              type="button"
              className="btn btn-outline btn-sm"
              disabled={loading}
              onClick={() => quickDemoLogin('merchant@kadaltrade.in', 'KadalMerchant#2026')}
            >
              Demo Merchant Admin
            </button>
            <button
              type="button"
              className="btn btn-outline btn-sm"
              disabled={loading}
              onClick={() => quickDemoLogin('buyer@marinahotel.in', 'KadalBuyer#2026')}
            >
              Demo B2B Buyer
            </button>
          </div>
        </div>

        <div style={{ marginTop: 16, textAlign: 'center', fontSize: '0.86rem', color: 'var(--text-secondary)' }}>
          New wholesale business?{' '}
          <button
            type="button"
            onClick={() => onNavigate('register')}
            style={{ background: 'none', border: 'none', color: 'var(--accent)', fontWeight: 700, cursor: 'pointer' }}
          >
            Register Account
          </button>
        </div>
      </div>
    </div>
  );
}

export function RegisterPage({ onLoginSuccess, onNavigate }) {
  const [form, setForm] = useState({
    role: 'B2B_BUYER',
    business_name: '',
    email: '',
    password: '',
    harbor: 'Kasimedu Fishing Harbour, Chennai',
    city: 'Chennai',
    gstin: '',
    phone: '',
  });
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const data = await apiRequest('/auth/register', { method: 'POST', body: form });
      onLoginSuccess(data.token, data.user);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div style={{ maxWidth: 620, margin: '18px auto' }}>
      <div className="card">
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 16 }}>
          <UserPlus size={22} style={{ color: 'var(--accent)' }} />
          <div>
            <h2 style={{ margin: 0 }}>Register B2B Seafood Account</h2>
            <div style={{ fontSize: '0.84rem', color: 'var(--text-secondary)' }}>
              Choose Merchant Admin (Harbor Supplier) or B2B Buyer (Hotel / Restaurant / Retail)
            </div>
          </div>
        </div>

        {error && <div className="alert alert-error">{error}</div>}

        <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
          <div>
            <label className="field-label">Account Role</label>
            <div className="grid-2" style={{ gap: 10 }}>
              {[
                { id: 'B2B_BUYER', title: 'B2B Buyer', desc: 'Hotels, Restaurants & Retail Vendors' },
                { id: 'MERCHANT_ADMIN', title: 'Merchant Admin', desc: 'Harbor Auctioneers & Boat Suppliers' },
              ].map((opt) => (
                <button
                  key={opt.id}
                  type="button"
                  onClick={() => setForm({ ...form, role: opt.id })}
                  style={{
                    padding: 12,
                    borderRadius: 10,
                    border: form.role === opt.id ? '2px solid var(--accent)' : '1px solid var(--border)',
                    background: form.role === opt.id ? 'var(--accent-soft)' : 'var(--bg-elevated)',
                    textAlign: 'left',
                    cursor: 'pointer',
                    color: 'var(--text-primary)',
                  }}
                >
                  <div style={{ fontWeight: 700 }}>{opt.title}</div>
                  <div style={{ fontSize: '0.78rem', color: 'var(--text-secondary)', marginTop: 2 }}>{opt.desc}</div>
                </button>
              ))}
            </div>
          </div>

          <div className="grid-2">
            <div>
              <label className="field-label">Business Legal Name</label>
              <input
                className="input"
                required
                value={form.business_name}
                onChange={(e) => setForm({ ...form, business_name: e.target.value })}
                placeholder="Coromandel Coastal Kitchen"
              />
            </div>
            <div>
              <label className="field-label">GSTIN (15 chars, optional)</label>
              <input
                className="input mono"
                maxLength={15}
                value={form.gstin}
                onChange={(e) => setForm({ ...form, gstin: e.target.value.toUpperCase() })}
                placeholder="33AABCM5678G1Z9"
              />
            </div>
          </div>

          <div className="grid-2">
            <div>
              <label className="field-label">Primary Harbor / Cold Hub</label>
              <input
                className="input"
                required
                value={form.harbor}
                onChange={(e) => setForm({ ...form, harbor: e.target.value })}
              />
            </div>
            <div>
              <label className="field-label">City</label>
              <input
                className="input"
                required
                value={form.city}
                onChange={(e) => setForm({ ...form, city: e.target.value })}
              />
            </div>
          </div>

          <div className="grid-2">
            <div>
              <label className="field-label">Work Email</label>
              <input
                className="input"
                type="email"
                required
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
              />
            </div>
            <div>
              <label className="field-label">Password (min 6 chars)</label>
              <input
                className="input"
                type="password"
                minLength={6}
                required
                value={form.password}
                onChange={(e) => setForm({ ...form, password: e.target.value })}
              />
            </div>
          </div>

          <button className="btn btn-primary" type="submit" disabled={loading}>
            {loading ? 'Creating account...' : 'Create KadalTrade Account'}
          </button>
        </form>

        <div style={{ marginTop: 14, textAlign: 'center', fontSize: '0.86rem', color: 'var(--text-secondary)' }}>
          Already registered?{' '}
          <button
            type="button"
            onClick={() => onNavigate('login')}
            style={{ background: 'none', border: 'none', color: 'var(--accent)', fontWeight: 700, cursor: 'pointer' }}
          >
            Sign In
          </button>
        </div>
      </div>
    </div>
  );
}
