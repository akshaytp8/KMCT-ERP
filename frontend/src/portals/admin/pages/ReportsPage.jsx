import React, { useEffect, useState } from 'react';
import { api } from '../../../shared/api/client';
import { BarChart3, Users, GraduationCap } from 'lucide-react';

function Panel({title,subtitle,children}){return <section className="panel admin-panel"><div className="admin-panel-head"><div><h3>{title}</h3>{subtitle&&<p>{subtitle}</p>}</div></div>{children}</section>}
function Table({columns,rows}){return <div className="admin-table-scroll"><table className="admin-table"><thead><tr>{columns.map(c=><th key={c.key}>{c.label}</th>)}</tr></thead><tbody>{rows?.length?rows.map((r,i)=><tr key={i}>{columns.map(c=><td key={c.key}>{c.render?c.render(r):r[c.key]??'—'}</td>)}</tr>):<tr><td colSpan={columns.length} className="admin-empty">No report data available.</td></tr>}</tbody></table></div>}
export function ReportsPage({mode,refresh}) {
  const [data,setData]=useState(null),[error,setError]=useState('');
  const endpoint=mode==='student-reports'?'/api/admin-portal/reports/students':'/api/admin-portal/reports/academics';
  useEffect(()=>{api(endpoint).then(setData).catch(e=>setError(e.message));},[endpoint,refresh]);
  return <>
    <div className="page-header"><div><div className="eyebrow">INSTITUTION REPORTS</div><h1>{mode==='student-reports'?'Student Reports':'Academic Reports'}</h1><p>{mode==='student-reports'?'Student strength by status and programme.':'Academic class coverage and attendance summary.'}</p></div></div>
    {error&&<div className="admin-error">{error}</div>}
    {mode==='student-reports'?<div className="admin-report-grid"><Panel title="Student status summary"><Table columns={[{key:'status',label:'STATUS'},{key:'count',label:'STUDENTS'}]} rows={data?.by_status}/></Panel><Panel title="Students by course"><Table columns={[{key:'course',label:'COURSE'},{key:'count',label:'STUDENTS'}]} rows={data?.by_course}/><div className="admin-report-total">Total students <b>{data?.total??0}</b></div></Panel></div>:
    <><div className="stats-grid admin-stats three"><div className="stat-card admin-stat"><div className="stat-icon blue"><BarChart3 size={17}/></div><div className="stat-label">Attendance entries today</div><div className="stat-value">{data?.attendance_today??'—'}</div></div><div className="stat-card admin-stat"><div className="stat-icon violet"><GraduationCap size={17}/></div><div className="stat-label">Course / batch combinations</div><div className="stat-value">{data?.classes?.length??'—'}</div></div><div className="stat-card admin-stat"><div className="stat-icon green"><Users size={17}/></div><div className="stat-label">Scheduled classes</div><div className="stat-value">{data?.classes?.reduce((n,x)=>n+Number(x.classes||0),0)??'—'}</div></div></div><Panel title="Academic class coverage"><Table columns={[{key:'course',label:'COURSE'},{key:'batch',label:'BATCH'},{key:'classes',label:'CLASSES'}]} rows={data?.classes}/></Panel></>}
  </>;
}
