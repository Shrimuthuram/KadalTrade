import React, { useState } from 'react';
import { FileText, RefreshCw } from 'lucide-react';
import { apiRequest, formatINR, formatKg } from '../api';

const STATUS_BADGE = {
  CONFIRMED: 'badge-teal',
  PACKED: 'badge-amber',
  DISPATCHED: 'badge-amber',
  DELIVERED: 'badge-success',
  CANCELLED: 'badge-danger',
};

const NEXT_STEPS = {
  CONFIRMED: ['PACKED', 'CANCELLED'],
  PACKED: ['DISPATCHED', 'CANCELLED'],
  DISPATCHED: ['DELIVERED'],
  DELIVERED: [],
  CANCELLED: [],
};

export default function OrdersPage({ orders, user, onRefresh, onNavigate }) {
  const [busyId, setBusyId] = useState('');
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const updateStatus = async (orderId, nextStatus) => {
    setBusyId(orderId);
    setMsg('');
    setErr('');
    try {
      await apiRequest(`/orders/${orderId}/status`, {
        method: 'PUT',
        body: { status: nextStatus },
      });
      setMsg(
        nextStatus === 'CANCELLED'
          ? `Order ${orderId} cancelled and catch stock restored automatically.`
          : `Order ${orderId} updated to ${nextStatus}.`
      );
      await onRefresh();
    } catch (error) {
      setErr(error.message);
    } finally {
      setBusyId('');
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Orders &amp; Dispatch Management</h1>
          <p className="page-subtitle">
            {user.role === 'MERCHANT_ADMIN'
              ? 'Confirm packing, dispatch chilled crates, or cancel with automatic stock restoration.'
              : 'Track your locked morning crate orders from dock confirmation to delivery.'}
          </p>
        </div>
        <button className="btn btn-outline" onClick={onRefresh}>
          <RefreshCw size={16} /> Refresh Orders
        </button>
      </div>

      {msg && <div className="alert alert-success">{msg}</div>}
      {err && <div className="alert alert-error">{err}</div>}

      <div className="card table-wrap">
        <table>
          <thead>
            <tr>
              <th>Order / Challan</th>
              <th>Species &amp; Buyer</th>
              <th>Weight / Crates</th>
              <th>Grand Total</th>
              <th>Status</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {orders.map((o) => {
              const actions = user.role === 'MERCHANT_ADMIN' ? NEXT_STEPS[o.status] || [] : [];
              return (
                <tr key={o.order_id}>
                  <td>
                    <strong className="mono">{o.order_id}</strong>
                    <div style={{ fontSize: '0.78rem', color: 'var(--text-secondary)' }}>{o.challan_number}</div>
                  </td>
                  <td>
                    <strong>{o.species}</strong>
                    <div style={{ fontSize: '0.78rem', color: 'var(--text-secondary)' }}>
                      {o.buyer_business_name} • {o.landing_center}
                    </div>
                  </td>
                  <td className="mono">
                    {formatKg(o.weight_kg)} ({o.crates} cr)
                  </td>
                  <td className="mono">
                    <strong>{formatINR(o.grand_total)}</strong>
                  </td>
                  <td>
                    <span className={`badge ${STATUS_BADGE[o.status] || 'badge-teal'}`}>{o.status}</span>
                  </td>
                  <td>
                    <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap' }}>
                      {actions.map((st) => (
                        <button
                          key={st}
                          className={`btn btn-sm ${st === 'CANCELLED' ? 'btn-danger' : 'btn-primary'}`}
                          disabled={busyId === o.order_id}
                          onClick={() => updateStatus(o.order_id, st)}
                        >
                          {st === 'CANCELLED' ? 'Cancel & Restore' : `Mark ${st}`}
                        </button>
                      ))}
                      <button className="btn btn-outline btn-sm" onClick={() => onNavigate('challans')}>
                        <FileText size={14} /> Challan
                      </button>
                    </div>
                  </td>
                </tr>
              );
            })}
            {orders.length === 0 && (
              <tr>
                <td colSpan={6} style={{ textAlign: 'center', padding: 28, color: 'var(--text-secondary)' }}>
                  No orders found yet.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
