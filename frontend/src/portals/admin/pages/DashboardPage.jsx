import React, { useEffect, useState } from 'react';
import { api } from '../../../shared/api/client';
import { Users, GraduationCap, BookOpen, ClipboardCheck } from 'lucide-react';

function Stat({label,value,hint,Icon,tone='blue'}) {
  return <div className="stat-card admin-stat"><div className={`stat-icon ${tone}`}><Icon size={17}/></div><div className="stat-label">{label}</div><div className="stat-value">{value ?? '—'}</div><div className="stat-hint">{hint}</div></div>;
}
export function DashboardPage({refresh,go}) {
  const [data,setData]=useState(null),[error,setError]=useState('');
  useEffect(()=>{api('/api/admin-portal/dashboard').then(setData).catch(e=>setError(e.message));},[refresh]);
  const links=[['admission','Admit a student','Create a new student record'],['students','Student master','Search and update student details'],['timetable','Timetable management','Create class schedules'],['notices','Notices','Publish student and faculty notices']];
  return <>
    <div className="page-header"><div><div className="eyebrow">INSTITUTION ADMINISTRATION</div><h1>Admin Dashboard</h1><p>Manage admissions, student records and academic operations for your institution.</p></div><span className="live-pill"><i/> Live institution data</span></div>
    {error&&<div className="admin-error">{error}</div>}
    <div className="stats-grid admin-stats">
      <Stat label="Total Students" value={data?.students} hint={`${data?.active_students??0} active students`} Icon={Users}/>
      <Stat label="Active Courses" value={data?.courses} hint="Institution programmes" Icon={GraduationCap} tone="violet"/>
      <Stat label="Active Batches" value={data?.batches} hint="Available student batches" Icon={BookOpen} tone="green"/>
      <Stat label="Classes" value={data?.classes} hint={`${data?.attendance_today??0} attendance entries today`} Icon={ClipboardCheck} tone="amber"/>
    </div>
    <div className="admin-dashboard-grid">
      <section className="panel admin-quick-panel"><div className="panel-head"><div><h3>Quick actions</h3><p>Common academic administration tasks</p></div></div><div className="admin-quick-grid">{links.map(([id,title,desc])=><button key={id} onClick={()=>go(id)}><b>{title}</b><span>{desc}</span><strong>Open →</strong></button>)}</div></section>
      <section className="panel admin-info-panel"><div className="panel-head"><div><h3>Portal responsibilities</h3><p>Institution Admin scope</p></div></div><ul><li>Student admission and master records</li><li>Academic year, course and batch mapping</li><li>Student promotion and status management</li><li>Timetable and faculty allocation</li><li>Attendance monitoring and academic reports</li></ul><div className="admin-note">Finance configuration and transactions remain with Finance Admin unless separately authorised.</div></section>
    </div>
  </>;
}
