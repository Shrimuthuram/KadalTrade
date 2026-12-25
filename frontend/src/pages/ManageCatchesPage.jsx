import React, { useState } from 'react';
import { Archive, Edit3, PlusCircle, Save } from 'lucide-react';
import { apiRequest, formatINR, formatKg } from '../api';

export default function ManageCatchesPage({ catches, onRefresh }) {
  const [form, setForm] = useState({
    species: 'Vanjaram / Seer Fish',
    grade: 'Export Grade',
    available_kg: '100',
    rate_per_kg: '910',
    landing_center: 'Kasimedu Fishing Harbour, Chennai',
    boat_name: 'FV Ocean Tide',
    crate_weight_kg: '20',
    ice_charge_per_crate: '85',
    crate_deposit_per_crate: '250',
    freshness_badge: 'Landed < 2h',
  });
  const [editingId, setEditingId] = useState(null);
  const [editRate, setEditRate] = useState('');
  const [editStock, setEditStock] = useState('');
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);

  const publishLot = async (e) => {
    e.preventDefault();
    setBusy(true);
    setMsg('');
    setErr('');
    try {
      await apiRequest('/catches', {
        method: 'POST',
        body: {
          ...form,
          available_kg: Number(form.available_kg),
          rate_per_kg: Number(form.rate_per_kg),
          crate_weight_kg: Number(form.crate_weight_kg),
          ice_charge_per_crate: Number(form.ice_charge_per_crate),
          crate_deposit_per_crate: Number(form.crate_deposit_per_crate),
        },
      });
      setMsg(`Published new morning catch lot: ${form.species}`);
      await onRefresh();
    } catch (error) {
      setErr(error.message);
    } finally {
      setBusy(false);
    }
  };

  const startEdit = (lot) => {
    setEditingId(lot.catch_id);
    setEditRate(String(lot.rate_per_kg));
    setEditStock(String(lot.available_kg));
  };

  const saveEdit = async (lot) => {
    setBusy(true);
    setErr('');
    setMsg('');
    try {
      await apiRequest(`/catches/${lot.catch_id}?date=${lot.market_date}`, {
        method: 'PUT',
        body: { rate_per_kg: Number(editRate), available_kg: Number(editStock) },
      });
      setEditingId(null);
      setMsg(`Updated rate & stock for ${lot.species}`);
      await onRefresh();
    } catch (error) {
      setErr(error.message);
    } finally {
      setBusy(false);
    }
  };

  const archiveLot = async (lot) => {
    setBusy(true);
    setErr('');
    try {
      await apiRequest(`/catches/${lot.catch_id}?date=${lot.market_date}`, { method: 'DELETE' });
      setMsg(`Closed lot ${lot.catch_id}`);
      await onRefresh();
    } catch (error) {
      setErr(error.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Manage Morning Catch Lots</h1>
          <p className="page-subtitle">Publish fresh boat landings, update live ₹/kg auction rates, or close lots.</p>
        </div>
      </div>

      {msg && <div className="alert alert-success">{msg}</div>}
      {err && <div className="alert alert-error">{err}</div>}

      <div className="card" style={{ marginBottom: 22 }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 14 }}>
          <PlusCircle size={19} style={{ color: 'var(--accent)' }} />
          <h3 style={{ margin: 0 }}>Publish New Boat Landing</h3>
        </div>
        <form onSubmit={publishLot} className="grid-3" style={{ gap: 12 }}>
          <div>
            <label className="field-label">Species</label>
            <input className="input" required value={form.species} onChange={(e) => setForm({ ...form, species: e.target.value })} />
          </div>
          <div>
            <label className="field-label">Grade</label>
            <select className="select" value={form.grade} onChange={(e) => setForm({ ...form, grade: e.target.value })}>
              <option value="Export Grade">Export Grade</option>
              <option value="A-Grade">A-Grade</option>
              <option value="Local">Local</option>
            </select>
          </div>
          <div>
            <label className="field-label">Landing Center / Harbor</label>
            <input className="input" required value={form.landing_center} onChange={(e) => setForm({ ...form, landing_center: e.target.value })} />
          </div>
          <div>
            <label className="field-label">Available Weight (kg)</label>
            <input className="input" type="number" step="0.5" min="1" required value={form.available_kg} onChange={(e) => setForm({ ...form, available_kg: e.target.value })} />
          </div>
          <div>
            <label className="field-label">Morning Rate (₹ / kg)</label>
            <input className="input" type="number" step="1" min="1" required value={form.rate_per_kg} onChange={(e) => setForm({ ...form, rate_per_kg: e.target.value })} />
          </div>
          <div>
            <label className="field-label">Boat Name</label>
            <input className="input" value={form.boat_name} onChange={(e) => setForm({ ...form, boat_name: e.target.value })} />
          </div>
          <div>
            <label className="field-label">Crate Size (kg)</label>
            <input className="input" type="number" min="1" value={form.crate_weight_kg} onChange={(e) => setForm({ ...form, crate_weight_kg: e.target.value })} />
          </div>
          <div>
            <label className="field-label">Ice Charge / Crate (₹)</label>
            <input className="input" type="number" min="0" value={form.ice_charge_per_crate} onChange={(e) => setForm({ ...form, ice_charge_per_crate: e.target.value })} />
          </div>
          <div>
            <label className="field-label">Crate Deposit / Crate (₹)</label>
            <input className="input" type="number" min="0" value={form.crate_deposit_per_crate} onChange={(e) => setForm({ ...form, crate_deposit_per_crate: e.target.value })} />
          </div>
          <div style={{ gridColumn: '1 / -1', display: 'flex', justifyContent: 'flex-end' }}>
            <button className="btn btn-primary" type="submit" disabled={busy}>
              <PlusCircle size={16} />
              <span>{busy ? 'Publishing...' : 'Publish Live Catch Lot'}</span>
            </button>
          </div>
        </form>
      </div>

      <div className="card table-wrap">
        <h3 style={{ marginTop: 0 }}>Today&apos;s Published Catch Lots ({catches.length})</h3>
        <table>
          <thead>
            <tr>
              <th>Species &amp; Boat</th>
              <th>Harbor</th>
              <th>Rate / kg</th>
              <th>Available</th>
              <th>Sold</th>
              <th>Status</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {catches.map((lot) => {
              const isEdit = editingId === lot.catch_id;
              return (
                <tr key={lot.catch_id}>
                  <td>
                    <strong>{lot.species}</strong>
                    <div style={{ fontSize: '0.78rem', color: 'var(--text-secondary)' }}>
                      {lot.grade} • {lot.boat_name}
                    </div>
                  </td>
                  <td>{lot.landing_center}</td>
                  <td className="mono">
                    {isEdit ? (
                      <input className="input" style={{ width: 95 }} type="number" value={editRate} onChange={(e) => setEditRate(e.target.value)} />
                    ) : (
                      formatINR(lot.rate_per_kg)
                    )}
                  </td>
                  <td className="mono">
                    {isEdit ? (
                      <input className="input" style={{ width: 95 }} type="number" value={editStock} onChange={(e) => setEditStock(e.target.value)} />
                    ) : (
                      formatKg(lot.available_kg)
                    )}
                  </td>
                  <td className="mono">{formatKg(lot.sold_kg)}</td>
                  <td>
                    <span className={`badge ${lot.lot_status === 'OPEN' ? 'badge-success' : 'badge-danger'}`}>
                      {lot.lot_status}
                    </span>
                  </td>
                  <td>
                    <div style={{ display: 'flex', gap: 6 }}>
                      {isEdit ? (
                        <button className="btn btn-primary btn-sm" onClick={() => saveEdit(lot)} disabled={busy}>
                          <Save size={14} /> Save
                        </button>
                      ) : (
                        <button className="btn btn-outline btn-sm" onClick={() => startEdit(lot)}>
                          <Edit3 size={14} /> Edit
                        </button>
                      )}
                      {lot.lot_status === 'OPEN' && (
                        <button className="btn btn-danger btn-sm" onClick={() => archiveLot(lot)} disabled={busy}>
                          <Archive size={14} /> Close
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}
