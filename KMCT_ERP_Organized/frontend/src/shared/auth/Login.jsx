import React, { useState } from 'react';
import { AlertCircle, ChevronRight } from 'lucide-react';
import { api, setToken } from '../api/client';

function Login({ onLogin }) {
  const [username,setUsername] = useState('admin');
  const [password,setPassword] = useState('');
  const [busy,setBusy] = useState(false);
  const [error,setError] = useState('');
  async function submit(e) {
    e.preventDefault(); setBusy(true); setError('');
    try { const result = await api('/api/auth/login',{method:'POST',body:JSON.stringify({username,password})}); setToken(result.access_token); onLogin(result.user); }
    catch (err) { setError(err.message); }
    finally { setBusy(false); }
  }
  return <div className="login-screen"><div className="login-card">
    <div className="brand-mark large">KMCT <span>ERP</span></div>
    <div className="eyebrow">SECURE PORTAL ACCESS</div>
    <h1>Welcome back</h1><p className="muted">Sign in to your authorised KMCT ERP portal.</p>
    <form onSubmit={submit} className="login-form">
      <label>Username<input autoComplete="username" value={username} onChange={e=>setUsername(e.target.value)} required /></label>
      <label>Password<input type="password" autoComplete="current-password" value={password} onChange={e=>setPassword(e.target.value)} required /></label>
      {error && <div className="error-line"><AlertCircle size={16}/>{error}</div>}
      <button className="primary-btn full" disabled={busy}>{busy?'Signing in…':'Sign in'} <ChevronRight size={17}/></button>
    </form>
    <div className="login-foot">KMCT ERP · Centralised institution management</div>
  </div></div>;
}


export default Login;
