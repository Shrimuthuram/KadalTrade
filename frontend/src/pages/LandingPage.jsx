import React from 'react';
import { Anchor, ArrowRight, Fish, ShieldCheck, Snowflake, TrendingUp } from 'lucide-react';
import { formatINR, formatKg } from '../api';

export default function LandingPage({ catches, user, onNavigate }) {
  const openCatches = catches.filter((c) => c.lot_status === 'OPEN');
  const totalAvail = openCatches.reduce((sum, c) => sum + Number(c.available_kg || 0), 0);

  return (
    <div>
      <section className="hero">
        <div style={{ display: 'flex', flexWrap: 'wrap', justifyContent: 'space-between', gap: 24, alignItems: 'center' }}>
          <div style={{ maxWidth: 660 }}>
            <div className="badge" style={{ background: 'rgba(255,255,255,0.16)', color: '#99f6e4', marginBottom: 14 }}>
              <Anchor size={14} />
              <span>Coastal B2B Seafood Trading • IST Live Morning Catch</span>
            </div>
            <h1 style={{ fontSize: '2.35rem', fontWeight: 800, margin: '0 0 12px', lineHeight: 1.15 }}>
              Lock Morning Boat Landings Directly From Harbour Merchants
            </h1>
            <p style={{ fontSize: '1.02rem', color: '#dbeafe', margin: '0 0 22px', lineHeight: 1.6 }}>
              KadalTrade connects coastal fish merchants with hotels, restaurants, and retail buyers using
              atomic crate reservations, instant GST Delivery Challans, and cold-chain ice cost transparency in INR.
            </p>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12 }}>
              {user ? (
                <button className="btn btn-primary" style={{ background: '#f59e0b', color: '#072a42' }} onClick={() => onNavigate('dashboard')}>
                  <span>Open {user.role === 'MERCHANT_ADMIN' ? 'Merchant' : 'Buyer'} Dashboard</span>
                  <ArrowRight size={17} />
                </button>
              ) : (
                <>
                  <button className="btn btn-primary" style={{ background: '#f59e0b', color: '#072a42' }} onClick={() => onNavigate('login')}>
                    <span>Enter Merchant / Buyer Portal</span>
                    <ArrowRight size={17} />
                  </button>
                  <button
                    className="btn btn-outline"
                    style={{ borderColor: 'rgba(255,255,255,0.45)', color: '#fff' }}
                    onClick={() => onNavigate('register')}
                  >
                    Register Business (GSTIN)
                  </button>
                </>
              )}
              <button
                className="btn btn-outline"
                style={{ borderColor: 'rgba(255,255,255,0.35)', color: '#fff' }}
                onClick={() => onNavigate('catch-board')}
              >
                Browse Live Catch Board
              </button>
            </div>
          </div>

          <div
            style={{
              background: 'rgba(7, 42, 66, 0.55)',
              border: '1px solid rgba(255,255,255,0.2)',
              borderRadius: 14,
              padding: 20,
              minWidth: 250,
            }}
          >
            <div style={{ fontSize: '0.78rem', color: '#99f6e4', textTransform: 'uppercase', letterSpacing: '0.06em' }}>
              Today&apos;s Morning Dock Status
            </div>
            <div style={{ fontSize: '2rem', fontWeight: 800, marginTop: 6 }}>{openCatches.length} Active Lots</div>
            <div style={{ fontSize: '1.05rem', color: '#fde68a', fontWeight: 600, marginTop: 4 }}>
              {formatKg(totalAvail)} ready to lock
            </div>
            <div style={{ fontSize: '0.82rem', color: '#cbd5e1', marginTop: 10 }}>
              Kasimedu • Rameswaram • Kochi • Nagapattinam
            </div>
          </div>
        </div>
      </section>

      <div className="grid-3" style={{ marginBottom: 24 }}>
        <div className="card">
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 8, color: 'var(--accent)' }}>
            <ShieldCheck size={22} />
            <h3 style={{ margin: 0, fontSize: '1.05rem' }}>Zero-Oversell Atomic Locks</h3>
          </div>
          <p style={{ margin: 0, color: 'var(--text-secondary)', fontSize: '0.9rem', lineHeight: 1.55 }}>
            DynamoDB conditional updates guarantee that competing B2B buyers never oversell the final morning crates.
          </p>
        </div>

        <div className="card">
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 8, color: 'var(--accent)' }}>
            <Snowflake size={22} />
            <h3 style={{ margin: 0, fontSize: '1.05rem' }}>Crate &amp; Ice Cost Transparency</h3>
          </div>
          <p style={{ margin: 0, color: 'var(--text-secondary)', fontSize: '0.9rem', lineHeight: 1.55 }}>
            Exact landed calculation combining net catch weight, flake ice packaging, refundable crate deposit, and 5% GST.
          </p>
        </div>

        <div className="card">
          <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 8, color: 'var(--accent)' }}>
            <TrendingUp size={22} />
            <h3 style={{ margin: 0, fontSize: '1.05rem' }}>Instant GST Delivery Challans</h3>
          </div>
          <p style={{ margin: 0, color: 'var(--text-secondary)', fontSize: '0.9rem', lineHeight: 1.55 }}>
            Generate printable GST-ready PDF Delivery Challans stored privately in S3 and served via 15-minute Presigned URLs.
          </p>
        </div>
      </div>

      <div className="card">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 14 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <Fish size={20} style={{ color: 'var(--accent)' }} />
            <h2 style={{ margin: 0, fontSize: '1.15rem' }}>Live Morning Market Preview</h2>
          </div>
          <button className="btn btn-outline btn-sm" onClick={() => onNavigate('catch-board')}>
            View All Lots
          </button>
        </div>
        <div className="grid-3">
          {openCatches.slice(0, 3).map((lot) => (
            <div key={lot.catch_id} style={{ padding: 14, borderRadius: 12, border: '1px solid var(--border)', background: 'var(--bg-elevated)' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <strong>{lot.species}</strong>
                <span className="badge badge-teal">{lot.freshness_badge}</span>
              </div>
              <div style={{ fontSize: '0.82rem', color: 'var(--text-secondary)', marginTop: 4 }}>
                {lot.grade} • {lot.landing_center}
              </div>
              <div style={{ display: 'flex', justifyContent: 'space-between', marginTop: 12, alignItems: 'baseline' }}>
                <span className="mono" style={{ fontSize: '1.15rem', fontWeight: 700, color: 'var(--accent)' }}>
                  {formatINR(lot.rate_per_kg)}/kg
                </span>
                <span style={{ fontSize: '0.85rem', fontWeight: 600 }}>{formatKg(lot.available_kg)} left</span>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
