
import React, { useEffect, useState } from 'react';
import { X, AlertCircle } from 'lucide-react';
import { api } from '../../../shared/api/client';

export function Status({ value }) {
  const v = String(value || 'Pending');
  const lower = v.toLowerCase();

  const cls =
    lower.includes('approved') || lower === 'verified' || lower === 'present'
      ? 'good'
      : lower.includes('reject') || lower === 'absent'
      ? 'bad'
      : lower.includes('pending') || lower === 'not marked'
      ? 'warn'
      : 'info';

  return (
    <span className={`faculty-status ${cls}`}>
      {v.replaceAll('_', ' ')}
    </span>
  );
}

export function Header({ title, desc, action }) {
  return (
    <div className="page-header faculty-page-header">
      <div>
        <div className="eyebrow">KMCT ERP · FACULTY & ACADEMIC</div>
        <h1>{title}</h1>
        <p>{desc}</p>
      </div>
      {action}
    </div>
  );
}

export function Table({ columns, rows = [], empty = 'No records found.' }) {
  return (
    <div className="panel faculty-table-panel">
      <div className="table-scroll">
        <table>
          <thead>
            <tr>
              {columns.map(c => (
                <th key={c.key}>{c.label}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.length ? (
              rows.map((r, i) => (
                <tr key={r.id || r.student_id || r.employee_id || i}>
                  {columns.map(c => (
                    <td key={c.key}>
                      {c.render ? c.render(r) : r[c.key] ?? '—'}
                    </td>
                  ))}
                </tr>
              ))
            ) : (
              <tr>
                <td colSpan={columns.length}>
                  <div className="empty-state">{empty}</div>
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function Field({ label, children, wide = false }) {
  return (
    <label className={`field ${wide ? 'span-two' : ''}`}>
      <span>{label}</span>
      {children}
    </label>
  );
}

export function ErrorBanner({ error }) {
  return error ? (
    <div className="banner error-banner">
      <AlertCircle size={16} />
      {error}
    </div>
  ) : null;
}

export function useResource(path, refresh) {
  const [data, setData] = useState([]);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let live = true;

    setLoading(true);

    api(path)
      .then(v => {
        if (live) {
          setData(v);
          setError('');
        }
      })
      .catch(e => {
        if (live) setError(e.message);
      })
      .finally(() => {
        if (live) setLoading(false);
      });

    return () => {
      live = false;
    };
  }, [path, refresh]);

  return { data, setData, error, loading };
}

export function Modal({ title, close, children }) {
  return (
    <div
      className="modal-backdrop"
      onMouseDown={e => {
        if (e.target === e.currentTarget) close();
      }}
    >
      <div className="modal-card">
        <div className="modal-head">
          <h2>{title}</h2>
          <button className="icon-btn" onClick={close}>
            <X size={18} />
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}
