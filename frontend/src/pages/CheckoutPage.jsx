import React, { useEffect, useState } from 'react';
import { Calculator, CheckCircle2, Lock, Snowflake } from 'lucide-react';
import { apiRequest, formatINR, formatKg } from '../api';

export default function CheckoutPage({ catches, selectedLot, onSelectLot, onOrderSuccess, onNavigate }) {
  const openLots = catches.filter((c) => c.lot_status === 'OPEN' && Number(c.available_kg) > 0);
  const activeLot = selectedLot || openLots[0] || null;

  const [crates, setCrates] = useState(1);
  const [weightKg, setWeightKg] = useState(activeLot ? Number(activeLot.crate_weight_kg || 20) : 20);
  const [notes, setNotes] = useState('Deliver chilled before 09:00 AM IST');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [confirmedOrder, setConfirmedOrder] = useState(null);

  useEffect(() => {
    if (activeLot) {
      setCrates(1);
      setWeightKg(Math.min(Number(activeLot.available_kg), Number(activeLot.crate_weight_kg || 20)));
    }
  }, [activeLot?.catch_id]);

  if (!activeLot) {
    return (
      <div className="card" style={{ textAlign: 'center', padding: 36 }}>
        <h3>No Open Catch Lots Available</h3>
        <p style={{ color: 'var(--text-secondary)' }}>Check back shortly or browse the Morning Catch Board.</p>
        <button className="btn btn-primary" onClick={() => onNavigate('catch-board')}>
          Go to Catch Board
        </button>
      </div>
    );
  }

  const rate = Number(activeLot.rate_per_kg || 0);
  const iceRate = Number(activeLot.ice_charge_per_crate || 80);
  const depRate = Number(activeLot.crate_deposit_per_crate || 200);
  const w = Math.max(0, Number(weightKg || 0));
  const c = Math.max(1, parseInt(crates || 1, 10));

  const netFishCost = Math.round(w * rate * 100) / 100;
  const iceCharge = Math.round(c * iceRate * 100) / 100;
  const crateDeposit = Math.round(c * depRate * 100) / 100;
  const subtotal = Math.round((netFishCost + iceCharge + crateDeposit) * 100) / 100;
  const gstAmount = Math.round(subtotal * 0.05 * 100) / 100;
  const grandTotal = Math.round((subtotal + gstAmount) * 100) / 100;

  const handleCrateChange = (val) => {
    const numCrates = Math.max(1, parseInt(val || 1, 10));
    setCrates(numCrates);
    const stdWeight = Number(activeLot.crate_weight_kg || 20) * numCrates;
    setWeightKg(Math.min(Number(activeLot.available_kg), stdWeight));
  };

  const lockOrder = async (e) => {
    e.preventDefault();
    setError('');
    setConfirmedOrder(null);
    setSubmitting(true);
    try {
      const res = await apiRequest('/orders', {
        method: 'POST',
        body: {
          catch_id: activeLot.catch_id,
          market_date: activeLot.market_date,
          crates: c,
          weight_kg: w,
          delivery_notes: notes,
        },
      });
      setConfirmedOrder(res.order);
      await onOrderSuccess();
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Crate &amp; Ice Weight Checkout</h1>
          <p className="page-subtitle">Calculate landed wholesale cost and lock stock atomically without overselling.</p>
        </div>
      </div>

      {error && <div className="alert alert-error">{error}</div>}
      {confirmedOrder && (
        <div className="alert alert-success" style={{ justifyContent: 'space-between', flexWrap: 'wrap' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <CheckCircle2 size={18} />
            <span>
              Order <strong>{confirmedOrder.order_id}</strong> locked atomically! Total:{' '}
              <strong>{formatINR(confirmedOrder.grand_total)}</strong>
            </span>
          </div>
          <button className="btn btn-primary btn-sm" onClick={() => onNavigate('challans')}>
            Download GST Challan
          </button>
        </div>
      )}

      <div className="grid-2">
        <div className="card">
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 14 }}>
            <Calculator size={19} style={{ color: 'var(--accent)' }} />
            <h3 style={{ margin: 0 }}>Configure Catch &amp; Insulated Crates</h3>
          </div>

          <form onSubmit={lockOrder} style={{ display: 'flex', flexDirection: 'column', gap: 14 }}>
            <div>
              <label className="field-label">Select Open Catch Lot</label>
              <select
                className="select"
                value={activeLot.catch_id}
                onChange={(e) => {
                  const found = openLots.find((l) => l.catch_id === e.target.value);
                  if (found) onSelectLot(found);
                }}
              >
                {openLots.map((l) => (
                  <option key={l.catch_id} value={l.catch_id}>
                    {l.species} ({l.grade}) — ₹{l.rate_per_kg}/kg • {formatKg(l.available_kg)} left
                  </option>
                ))}
              </select>
            </div>

            <div className="grid-2">
              <div>
                <label className="field-label">Number of Insulated Crates</label>
                <input
                  className="input"
                  type="number"
                  min="1"
                  max="50"
                  value={crates}
                  onChange={(e) => handleCrateChange(e.target.value)}
                />
              </div>
              <div>
                <label className="field-label">Net Fish Weight (kg) • Max {formatKg(activeLot.available_kg)}</label>
                <input
                  className="input"
                  type="number"
                  step="0.5"
                  min="1"
                  max={Number(activeLot.available_kg)}
                  value={weightKg}
                  onChange={(e) => setWeightKg(e.target.value)}
                />
              </div>
            </div>

            <div>
              <label className="field-label">Dispatch &amp; Cold-Chain Notes</label>
              <input className="input" value={notes} onChange={(e) => setNotes(e.target.value)} />
            </div>

            <button className="btn btn-primary" type="submit" disabled={submitting || w <= 0}>
              <Lock size={16} />
              <span>{submitting ? 'Locking Stock...' : `Lock Order Atomically (${formatINR(grandTotal)})`}</span>
            </button>
          </form>
        </div>

        <div className="card" style={{ background: 'var(--bg-elevated)' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 14 }}>
            <Snowflake size={19} style={{ color: 'var(--accent)' }} />
            <h3 style={{ margin: 0 }}>Landed Wholesale Invoice Breakdown</h3>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', gap: 11, fontSize: '0.92rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between' }}>
              <span style={{ color: 'var(--text-secondary)' }}>
                Net Fish Cost ({formatKg(w)} × {formatINR(rate)}/kg)
              </span>
              <strong className="mono">{formatINR(netFishCost)}</strong>
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between' }}>
              <span style={{ color: 'var(--text-secondary)' }}>
                Flake Ice Packaging ({c} crates × {formatINR(iceRate)})
              </span>
              <strong className="mono">{formatINR(iceCharge)}</strong>
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between' }}>
              <span style={{ color: 'var(--text-secondary)' }}>
                Returnable Crate Deposit ({c} crates × {formatINR(depRate)})
              </span>
              <strong className="mono">{formatINR(crateDeposit)}</strong>
            </div>
            <div style={{ borderTop: '1px dashed var(--border)', paddingTop: 10, display: 'flex', justifyContent: 'space-between' }}>
              <span>Taxable Subtotal</span>
              <strong className="mono">{formatINR(subtotal)}</strong>
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between' }}>
              <span>GST (5.0%)</span>
              <strong className="mono">{formatINR(gstAmount)}</strong>
            </div>
            <div
              style={{
                borderTop: '2px solid var(--accent)',
                paddingTop: 12,
                marginTop: 4,
                display: 'flex',
                justifyContent: 'space-between',
                fontSize: '1.18rem',
                fontWeight: 800,
                color: 'var(--accent)',
              }}
            >
              <span>Grand Total (INR)</span>
              <span className="mono">{formatINR(grandTotal)}</span>
            </div>
          </div>

          <div style={{ marginTop: 18, fontSize: '0.8rem', color: 'var(--text-secondary)' }}>
            Supplier: <strong>{activeLot.merchant_name}</strong> ({activeLot.landing_center})
          </div>
        </div>
      </div>
    </div>
  );
}
