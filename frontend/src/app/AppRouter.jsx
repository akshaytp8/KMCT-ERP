import React, { useEffect, useState } from 'react';
import { api, clearToken, getToken } from '../shared/api/client';
import Login from '../shared/auth/Login';
import SuperAdminPortal from '../portals/super-admin/SuperAdminPortal';
import FinanceAdminPortal from '../portals/finance-admin/FinanceAdminPortal';
import HRAdminPortal from '../portals/hr-admin/HRAdminPortal';
import FacultyPortal from '../portals/faculty/FacultyPortal';
import StudentPortal from '../portals/student/StudentPortal';
import AdminPortal from '../portals/admin/AdminPortal';

export default function AppRouter() {
  const [authenticated, setAuthenticated] = useState(Boolean(getToken()));
  const [user, setUser] = useState(null);
  const [checking, setChecking] = useState(Boolean(getToken()));

  useEffect(() => {
    if (!authenticated) { setChecking(false); return; }
    api('/api/auth/me')
      .then(setUser)
      .catch(() => { clearToken(); setAuthenticated(false); setUser(null); })
      .finally(() => setChecking(false));
  }, [authenticated]);

  function handleLogin(nextUser) { setUser(nextUser); setAuthenticated(true); }
  function handleLogout() { clearToken(); setAuthenticated(false); setUser(null); }

  if (checking) return <div className="loading-screen">Loading your KMCT ERP workspace…</div>;
  if (!authenticated || !user) return <Login onLogin={handleLogin} />;
  if (user.role === 'SUPERADMIN') return <SuperAdminPortal user={user} onLogout={handleLogout} />;
  if (user.role === 'FINANCE_ADMIN') return <FinanceAdminPortal user={user} onLogout={handleLogout} />;
  if (user.role === 'HR_ADMIN') return <HRAdminPortal user={user} onLogout={handleLogout} />;
  if (user.role === 'ADMIN') return <AdminPortal user={user} onLogout={handleLogout} />;
  if (['FACULTY', 'HOD', 'PRINCIPAL'].includes(user.role)) return <FacultyPortal user={user} onLogout={handleLogout} />;
  if (user.role === 'STUDENT') return <StudentPortal user={user} onLogout={handleLogout} />;
  clearToken();
  return <Login onLogin={handleLogin} />;
}
