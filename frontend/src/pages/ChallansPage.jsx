import React, { useState } from 'react';
import { Download, ExternalLink, FileText, ShieldCheck } from 'lucide-react';
import { apiRequest, formatINR, formatKg } from '../api';

export default function ChallansPage({ orders }) {
  const [loadingId, setLoadingId] = useState('');
  const [challanResult, setChallanResult] = useState(null);
  const [err, setErr] = useState('');

  const generateChallan = async (orderId) => {
    setLoadingId(orderId);
    setErr('');
    try {
      const data = await apiRequest(`/orders/${orderId}/challan`);
      setChallanResult(data);
    } catch (error) {
      setErr(error.message);
    } finally {
      setLoadingId('');
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">GST Delivery Challans &amp; Invoices</h1>
          <p className="page-subtitle">
            Generate printable GST-ready PDF Delivery Challans stored in private Amazon S3 via 15-minute Presigned URLs.
          </p>
        </div>
      </div>

      {err && <div className="alert alert-error">{err}</div>}
      {challanResult && (
        <div className="alert alert-success" style={{ justifyContent: 'space-between', flexWrap: 'wrap' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
            <ShieldCheck size={18} />
            <span>
              Challan <strong>{challanResult.challan_number}</strong> ready ({challanResult.storage_mode}, expires in{' '}
              {challanResult.expires_in_seconds}s).
            </span>
          </div>
          <a
            href={challanResult.presigned_url}
            target="_blank"
            rel="noreferrer"
            download={`${challanResult.challan_number}.pdf`}
            className="btn btn-primary btn-sm"
            style={{ textDecoration: 'none' }}
          >
            <ExternalLink size={14} /> Open / Download PDF
          </a>
        </div>
      )}

      <div className="grid-2">
        {orders.map((o) => (
          <div key={o.order_id} className="card" style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                <FileText size={18} style={{ color: 'var(--accent)' }} />
                <strong className="mono">{o.challan_number}</strong>
              </div>
              <span className="badge badge-teal">{o.status}</span>
            </div>

            <div style={{ fontSize: '0.9rem' }}>
              <strong>{o.species}</strong> • {formatKg(o.weight_kg)} ({o.crates} crates)
            </div>
            <div style={{ fontSize: '0.82rem', color: 'var(--text-secondary)' }}>
              Consignor: {o.merchant_name} ({o.merchant_gstin})
              <br />
              Consignee: {o.buyer_business_name} ({o.buyer_gstin})
            </div>

            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: 6, paddingTop: 10, borderTop: '1px solid var(--border)' }}>
              <div>
                <div style={{ fontSize: '0.75rem', color: 'var(--text-muted)' }}>Total incl. 5% GST</div>
                <div className="mono" style={{ fontWeight: 800, fontSize: '1.08rem' }}>{formatINR(o.grand_total)}</div>
              </div>
              <button
                className="btn btn-primary btn-sm"
                disabled={loadingId === o.order_id}
                onClick={() => generateChallan(o.order_id)}
              >
                <Download size={14} />
                <span>{loadingId === o.order_id ? 'Generating...' : 'Get S3 PDF Challan'}</span>
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
