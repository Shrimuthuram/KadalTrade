import React from 'react';
import { Bell, CheckCheck, RefreshCw } from 'lucide-react';
import { apiRequest } from '../api';

export default function NotificationsPage({ notifications, onRefresh }) {
  const markRead = async (id) => {
    await apiRequest(`/notifications/${id}/read`, { method: 'PUT' });
    await onRefresh();
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Notifications &amp; Live Alerts</h1>
          <p className="page-subtitle">Order confirmations, dispatch transitions, price drops, and low-stock triggers.</p>
        </div>
        <button className="btn btn-outline" onClick={onRefresh}>
          <RefreshCw size={16} /> Refresh
        </button>
      </div>

      <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
        {notifications.map((n) => (
          <div
            key={n.notification_id}
            className="card"
            style={{
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              gap: 14,
              borderLeft: n.read ? '1px solid var(--border)' : '4px solid var(--accent)',
              opacity: n.read ? 0.78 : 1,
            }}
          >
            <div style={{ display: 'flex', gap: 12, alignItems: 'flex-start' }}>
              <span className={`badge ${n.type?.includes('LOW') || n.type?.includes('SOLD') ? 'badge-amber' : 'badge-teal'}`}>
                <Bell size={14} />
              </span>
              <div>
                <div style={{ fontWeight: 700 }}>{n.title}</div>
                <div style={{ fontSize: '0.88rem', color: 'var(--text-secondary)', marginTop: 3 }}>{n.message}</div>
                <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)', marginTop: 4 }}>{n.created_at}</div>
              </div>
            </div>

            {!n.read ? (
              <button className="btn btn-outline btn-sm" onClick={() => markRead(n.notification_id)}>
                <CheckCheck size={14} /> Mark Read
              </button>
            ) : (
              <span className="badge badge-success">Read</span>
            )}
          </div>
        ))}

        {notifications.length === 0 && (
          <div className="card" style={{ textAlign: 'center', padding: 36, color: 'var(--text-secondary)' }}>
            No notifications yet.
          </div>
        )}
      </div>
    </div>
  );
}
