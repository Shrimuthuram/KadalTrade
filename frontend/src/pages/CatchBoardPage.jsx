import React, { useState } from 'react';
import { Anchor, Fish, RefreshCw, Search, ShoppingCart } from 'lucide-react';
import { formatINR, formatKg } from '../api';

export default function CatchBoardPage({ catches, user, onRefresh, onSelectLotForOrder, onNavigate }) {
  const [search, setSearch] = useState('');
  const [grade, setGrade] = useState('ALL');
  const [onlyAvailable, setOnlyAvailable] = useState(true);

  const filtered = catches.filter((lot) => {
    const matchText =
      !search ||
      lot.species?.toLowerCase().includes(search.toLowerCase()) ||
      lot.landing_center?.toLowerCase().includes(search.toLowerCase());
    const matchGrade = grade === 'ALL' || lot.grade === grade;
    const matchAvail = !onlyAvailable || (lot.lot_status === 'OPEN' && Number(lot.available_kg) > 0);
    return matchText && matchGrade && matchAvail;
  });

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Morning Catch Board</h1>
          <p className="page-subtitle">Live wholesale dock landings with real-time atomic kg availability.</p>
        </div>
        <button className="btn btn-outline" onClick={onRefresh}>
          <RefreshCw size={16} />
          <span>Refresh Live Stock</span>
        </button>
      </div>

      <div className="card" style={{ marginBottom: 20 }}>
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: 12, alignItems: 'center' }}>
          <div style={{ flex: 1, minWidth: 220, position: 'relative' }}>
            <Search size={16} style={{ position: 'absolute', left: 12, top: 12, color: 'var(--text-muted)' }} />
            <input
              className="input"
              style={{ paddingLeft: 36 }}
              placeholder="Search species (Vanjaram, Tiger Prawns, Pomfret) or harbor..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
          </div>
          <select className="select" style={{ width: 180 }} value={grade} onChange={(e) => setGrade(e.target.value)}>
            <option value="ALL">All Grades</option>
            <option value="Export Grade">Export Grade</option>
            <option value="A-Grade">A-Grade</option>
            <option value="Local">Local</option>
          </select>
          <label style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: '0.88rem', cursor: 'pointer' }}>
            <input type="checkbox" checked={onlyAvailable} onChange={(e) => setOnlyAvailable(e.target.checked)} />
            <span>In-stock &amp; Open only</span>
          </label>
        </div>
      </div>

      <div className="grid-3">
        {filtered.map((lot) => {
          const initial = Number(lot.initial_kg || lot.available_kg || 1);
          const avail = Number(lot.available_kg || 0);
          const pct = Math.max(0, Math.min(100, Math.round((avail / initial) * 100)));
          const barColor = pct <= 20 ? '#ef4444' : pct <= 50 ? '#f59e0b' : '#0d9488';

          return (
            <div key={lot.catch_id} className="card" style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: 8 }}>
                <div>
                  <h3 style={{ margin: 0, fontSize: '1.08rem' }}>{lot.species}</h3>
                  <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)', marginTop: 3 }}>
                    <Anchor size={12} style={{ verticalAlign: 'middle', marginRight: 4 }} />
                    {lot.landing_center} • {lot.boat_name}
                  </div>
                </div>
                <span className={`badge ${pct <= 25 ? 'badge-amber' : 'badge-teal'}`}>{lot.freshness_badge}</span>
              </div>

              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'baseline' }}>
                <div>
                  <span className="mono" style={{ fontSize: '1.35rem', fontWeight: 800, color: 'var(--accent)' }}>
                    {formatINR(lot.rate_per_kg)}
                  </span>
                  <span style={{ fontSize: '0.8rem', color: 'var(--text-muted)' }}> / kg</span>
                </div>
                <span className="badge badge-teal">{lot.grade}</span>
              </div>

              <div>
                <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.8rem', marginBottom: 5 }}>
                  <span>Remaining Stock</span>
                  <strong className="mono">
                    {formatKg(avail)} / {formatKg(initial)}
                  </strong>
                </div>
                <div className="progress-track">
                  <div className="progress-fill" style={{ width: `${pct}%`, background: barColor }} />
                </div>
              </div>

              <div style={{ fontSize: '0.78rem', color: 'var(--text-secondary)', display: 'flex', justifyContent: 'space-between' }}>
                <span>Crate: {lot.crate_weight_kg} kg</span>
                <span>Ice: ₹{lot.ice_charge_per_crate}/cr • Dep: ₹{lot.crate_deposit_per_crate}/cr</span>
              </div>

              <div style={{ marginTop: 'auto', paddingTop: 4 }}>
                {user?.role === 'B2B_BUYER' ? (
                  <button
                    className="btn btn-primary"
                    style={{ width: '100%' }}
                    disabled={avail <= 0 || lot.lot_status !== 'OPEN'}
                    onClick={() => onSelectLotForOrder(lot)}
                  >
                    <ShoppingCart size={16} />
                    <span>{avail > 0 ? 'Lock Crates in Checkout' : 'Sold Out'}</span>
                  </button>
                ) : !user ? (
                  <button className="btn btn-outline" style={{ width: '100%' }} onClick={() => onNavigate('login')}>
                    <Fish size={16} />
                    <span>Sign In as Buyer to Order</span>
                  </button>
                ) : (
                  <button className="btn btn-outline" style={{ width: '100%' }} onClick={() => onNavigate('manage-catches')}>
                    Edit Rate / Stock in Merchant Panel
                  </button>
                )}
              </div>
            </div>
          );
        })}
      </div>

      {filtered.length === 0 && (
        <div className="card" style={{ textAlign: 'center', padding: 40, color: 'var(--text-secondary)' }}>
          No catch lots match your current filter criteria.
        </div>
      )}
    </div>
  );
}
