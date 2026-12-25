import React, { useEffect, useState } from 'react';
import { Bot, Fish, IndianRupee, Package, Send, ShoppingBag, TrendingUp, Truck } from 'lucide-react';
import { apiRequest, formatINR, formatKg } from '../api';

export default function DashboardPage({ user, onNavigate }) {
  const [summary, setSummary] = useState(null);
  const [question, setQuestion] = useState("What is today's morning revenue and top selling species?");
  const [answer, setAnswer] = useState('');
  const [asking, setAsking] = useState(false);

  useEffect(() => {
    apiRequest('/dashboard/summary').then(setSummary).catch(() => {});
  }, []);

  const askAssistant = async (e) => {
    e.preventDefault();
    if (!question.trim()) return;
    setAsking(true);
    try {
      const res = await apiRequest('/assistant/query', { method: 'POST', body: { question } });
      setAnswer(res.answer);
    } catch (err) {
      setAnswer(`Assistant error: ${err.message}`);
    } finally {
      setAsking(false);
    }
  };

  const kpis = summary?.kpis || {};
  const isMerchant = user.role === 'MERCHANT_ADMIN';

  const cards = isMerchant
    ? [
        { label: 'Morning Revenue', value: formatINR(kpis.morning_revenue_inr || 0), icon: IndianRupee, tone: 'teal' },
        { label: 'Active Catch Lots', value: kpis.active_lots ?? 0, icon: Fish, tone: 'teal' },
        { label: 'Sell-Through Rate', value: `${kpis.sell_through_pct ?? 0}%`, icon: TrendingUp, tone: 'amber' },
        { label: 'Pending Dispatches', value: kpis.pending_dispatches ?? 0, icon: Truck, tone: 'amber' },
      ]
    : [
        { label: 'Active Orders', value: kpis.active_orders ?? 0, icon: Package, tone: 'teal' },
        { label: "Today's Spend", value: formatINR(kpis.today_spend_inr || 0), icon: IndianRupee, tone: 'teal' },
        { label: 'Available Catch', value: formatKg(kpis.available_catch_kg || 0), icon: Fish, tone: 'amber' },
        { label: 'Saved Suppliers', value: kpis.saved_suppliers_count ?? 1, icon: ShoppingBag, tone: 'teal' },
      ];

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Welcome, {user.business_name}</h1>
          <p className="page-subtitle">
            {isMerchant
              ? 'Monitor boat landings, live wholesale rates, and crate dispatches (IST).'
              : 'Browse fresh morning landings, lock insulated crates, and download GST challans.'}
          </p>
        </div>
        <div style={{ display: 'flex', gap: 10 }}>
          {isMerchant ? (
            <button className="btn btn-primary" onClick={() => onNavigate('manage-catches')}>
              Publish Boat Landing
            </button>
          ) : (
            <button className="btn btn-primary" onClick={() => onNavigate('catch-board')}>
              Order Morning Catch
            </button>
          )}
          <button className="btn btn-outline" onClick={() => onNavigate('analytics')}>
            Market Analytics
          </button>
        </div>
      </div>

      <div className="grid-4" style={{ marginBottom: 22 }}>
        {cards.map((c) => {
          const Icon = c.icon;
          return (
            <div key={c.label} className="card">
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                <span style={{ fontSize: '0.82rem', color: 'var(--text-secondary)', fontWeight: 600 }}>{c.label}</span>
                <span className={`badge ${c.tone === 'amber' ? 'badge-amber' : 'badge-teal'}`}>
                  <Icon size={15} />
                </span>
              </div>
              <div className="mono" style={{ fontSize: '1.55rem', fontWeight: 800, marginTop: 10 }}>
                {c.value}
              </div>
            </div>
          );
        })}
      </div>

      <div className="card">
        <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 12 }}>
          <span className="badge badge-teal">
            <Bot size={16} />
          </span>
          <div>
            <h3 style={{ margin: 0 }}>Kadal Market Assistant</h3>
            <div style={{ fontSize: '0.82rem', color: 'var(--text-secondary)' }}>
              Ask live questions about today&apos;s morning revenue, low-stock lots, or top-selling species
            </div>
          </div>
        </div>
        <form onSubmit={askAssistant} style={{ display: 'flex', gap: 10, flexWrap: 'wrap' }}>
          <input
            className="input"
            style={{ flex: 1, minWidth: 240 }}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="e.g. Which lots are low in stock?"
          />
          <button className="btn btn-primary" type="submit" disabled={asking}>
            <Send size={15} />
            <span>{asking ? 'Querying...' : 'Ask Kadal'}</span>
          </button>
        </form>
        <div style={{ display: 'flex', gap: 8, flexWrap: 'wrap', marginTop: 10 }}>
          {[
            "What is today's morning revenue?",
            'Which lots are running low on stock?',
            'What are the top selling species?',
            'Show live rates for Vanjaram and Tiger Prawns',
          ].map((preset) => (
            <button key={preset} type="button" className="btn btn-outline btn-sm" onClick={() => setQuestion(preset)}>
              {preset}
            </button>
          ))}
        </div>
        {answer && (
          <div className="alert alert-success" style={{ marginTop: 14, marginBottom: 0 }}>
            <strong>Kadal:</strong> {answer}
          </div>
        )}
      </div>
    </div>
  );
}
