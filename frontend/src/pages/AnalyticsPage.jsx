import React, { useEffect, useState } from 'react';
import { Download, ExternalLink, TrendingUp } from 'lucide-react';
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { apiRequest, formatINR } from '../api';

const PIE_COLORS = ['#0d9488', '#f59e0b'];

export default function AnalyticsPage() {
  const [data, setData] = useState(null);
  const [csvExport, setCsvExport] = useState(null);
  const [exporting, setExporting] = useState(false);

  useEffect(() => {
    apiRequest('/analytics/market').then(setData).catch(() => {});
  }, []);

  const exportCsv = async () => {
    setExporting(true);
    try {
      const res = await apiRequest('/reports/export');
      setCsvExport(res);
    } finally {
      setExporting(false);
    }
  };

  const summary = data?.summary || {};
  const speciesData = data?.species_demand || [];
  const hourlyData = data?.hourly_revenue || [];
  const pieData = data?.sell_vs_unsold || [];

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Wholesale Market Analytics</h1>
          <p className="page-subtitle">Species demand, hourly wholesale revenue, sell-through vs. unsold wastage metrics.</p>
        </div>
        <button className="btn btn-primary" onClick={exportCsv} disabled={exporting}>
          <Download size={16} />
          <span>{exporting ? 'Exporting CSV...' : 'Export Daily Ledger (CSV)'}</span>
        </button>
      </div>

      {csvExport && (
        <div className="alert alert-success" style={{ justifyContent: 'space-between', flexWrap: 'wrap' }}>
          <span>Daily CSV Ledger ready: <strong>{csvExport.filename}</strong> ({csvExport.storage_mode})</span>
          <a
            href={csvExport.presigned_url}
            target="_blank"
            rel="noreferrer"
            download={csvExport.filename}
            className="btn btn-primary btn-sm"
            style={{ textDecoration: 'none' }}
          >
            <ExternalLink size={14} /> Download CSV
          </a>
        </div>
      )}

      <div className="grid-4" style={{ marginBottom: 22 }}>
        <div className="card">
          <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>Daily Wholesale Revenue</div>
          <div className="mono" style={{ fontSize: '1.45rem', fontWeight: 800, marginTop: 6 }}>
            {formatINR(summary.total_revenue_inr || 0)}
          </div>
        </div>
        <div className="card">
          <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>Sell-Through Rate</div>
          <div className="mono" style={{ fontSize: '1.45rem', fontWeight: 800, marginTop: 6, color: 'var(--success)' }}>
            {summary.sell_through_pct ?? 0}%
          </div>
        </div>
        <div className="card">
          <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>Unsold / Wastage Risk</div>
          <div className="mono" style={{ fontSize: '1.45rem', fontWeight: 800, marginTop: 6, color: 'var(--amber)' }}>
            {summary.unsold_wastage_pct ?? 0}%
          </div>
        </div>
        <div className="card">
          <div style={{ fontSize: '0.8rem', color: 'var(--text-secondary)' }}>Active Orders Today</div>
          <div className="mono" style={{ fontSize: '1.45rem', fontWeight: 800, marginTop: 6 }}>
            {summary.active_orders ?? 0}
          </div>
        </div>
      </div>

      <div className="grid-2" style={{ marginBottom: 20 }}>
        <div className="card" style={{ height: 340 }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, marginBottom: 12 }}>
            <TrendingUp size={18} style={{ color: 'var(--accent)' }} />
            <h3 style={{ margin: 0 }}>Species Demand (Sold vs Available kg)</h3>
          </div>
          <ResponsiveContainer width="100%" height="85%">
            <BarChart data={speciesData}>
              <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
              <XAxis dataKey="species" tick={{ fontSize: 11 }} />
              <YAxis tick={{ fontSize: 11 }} />
              <Tooltip />
              <Legend />
              <Bar dataKey="sold_kg" name="Sold (kg)" fill="#0d9488" radius={[6, 6, 0, 0]} />
              <Bar dataKey="available_kg" name="Remaining (kg)" fill="#f59e0b" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>

        <div className="card" style={{ height: 340 }}>
          <h3 style={{ margin: '0 0 12px' }}>Sell-Through vs Unsold Stock</h3>
          <ResponsiveContainer width="100%" height="85%">
            <PieChart>
              <Pie data={pieData} dataKey="value" nameKey="name" cx="50%" cy="50%" innerRadius={58} outerRadius={96} label>
                {pieData.map((_, idx) => (
                  <Cell key={idx} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                ))}
              </Pie>
              <Tooltip />
              <Legend />
            </PieChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="card" style={{ height: 300 }}>
        <h3 style={{ margin: '0 0 12px' }}>Morning Revenue Flow by Hour (IST)</h3>
        <ResponsiveContainer width="100%" height="82%">
          <AreaChart data={hourlyData}>
            <CartesianGrid strokeDasharray="3 3" stroke="var(--border)" />
            <XAxis dataKey="hour" tick={{ fontSize: 11 }} />
            <YAxis tick={{ fontSize: 11 }} />
            <Tooltip />
            <Area type="monotone" dataKey="revenue_inr" name="Revenue (INR)" stroke="#0d9488" fill="#0d9488" fillOpacity={0.22} />
          </AreaChart>
        </ResponsiveContainer>
      </div>
    </div>
  );
}
