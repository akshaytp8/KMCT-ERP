import React, { useEffect, useState } from 'react';
import { Activity, BookOpen, Users, FileCheck2, CalendarDays, ClipboardCheck, GraduationCap, CalendarClock, ChevronRight } from 'lucide-react';
import { api } from '../../../shared/api/client';
import { Header, ErrorBanner, useResource, Table, Status } from '../components/Shared';
import { money, roleLabel, today } from '../utils';

export function Dashboard({user,refresh,go}) {
  const {data:d,error}=useResource('/api/faculty/dashboard',refresh);
  const isFaculty=user.role==='FACULTY';
  const cards=isFaculty?[
    ['My Classes',d.classes,BookOpen,'blue'],['Students',d.students,Users,'violet'],['Pending Corrections',d.pending_corrections,FileCheck2,'amber']
  ]:[
    ['Pending Leave Requests',d.pending_leaves,CalendarDays,'amber'],['Pending OD Requests',d.pending_od,BriefcaseIcon,'blue'],['Pending C-Off Requests',d.pending_coff,ClipboardCheck,'green']
  ];
  return <><Header title={isFaculty?'Faculty dashboard':`${roleLabel(user.role)} dashboard`} desc={isFaculty?'Your classes, students and academic work at a glance.':'Review institutional requests and complete your approval actions.'} action={isFaculty?<button className="primary-btn" onClick={()=>go('student-attendance')}><ClipboardCheck size={16}/> Mark attendance</button>:<button className="primary-btn" onClick={()=>go('approvals')}><ClipboardCheck size={16}/> Open approvals</button>}/>
    <ErrorBanner error={error}/><div className="stats-grid faculty-stats">{cards.map(([label,value,Icon,color])=><div className="stat-card" key={label}><div className={`stat-icon ${color}`}><Icon size={18}/></div><div className="stat-label">{label}</div><div className="stat-value">{value??'—'}</div><div className="stat-hint">{user?.institution_name||'Institution workspace'}</div></div>)}</div>
    {isFaculty?<div className="faculty-quick-grid">
      {[
        ['timetable','My timetable','Review the classes assigned to you.',CalendarDays],
        ['students','Student list','Open authorised student profiles.',Users],
        ['assessments','Internal assessment','Create an assessment and upload marks.',GraduationCap],
        ['leave','My leave','View leave balances and apply for leave.',CalendarClock],
      ].map(([key,title,desc,Icon])=><button className="panel faculty-quick-card" key={key} onClick={()=>go(key)}><Icon size={21}/><b>{title}</b><span>{desc}</span><ChevronRight size={16}/></button>)}
    </div>:<div className="panel faculty-welcome"><div className="panel-head"><h3>{user.role==='HOD'?'Level 1 review':'Level 2 final approval'}</h3><Status value={user.role==='HOD'?'Pending L1':'Pending L2'}/></div><p>{user.role==='HOD'?'As HOD, review a request first. Approved requests move to the Principal.':'As Principal, review only requests already approved at Level 1.'}</p><button className="primary-btn" onClick={()=>go('approvals')}>Review requests <ChevronRight size={15}/></button></div>}
  </>;
}

export function BriefcaseIcon(props){return <Activity {...props}/>}

export function Profile({refresh}) {
  const {data,error}=useResource('/api/faculty/profile',refresh);
  return <><Header title="My Profile" desc="Your employee and faculty information."/><ErrorBanner error={error}/>{data.employee?<div className="panel faculty-profile-card"><div className="faculty-profile-avatar">{(data.employee.full_name||'F')[0]}</div><div><h2>{data.employee.full_name}</h2><p>{data.employee.designation||'Faculty'} · {data.employee.department||'Department not set'}</p><div className="faculty-profile-grid"><span><small>Employee code</small><b>{data.employee.employee_no}</b></span><span><small>Account email</small><b>{data.user?.email||'—'}</b></span><span><small>Employment status</small><b>{data.employee.status}</b></span></div></div></div>:<div className="panel empty-state">Loading profile…</div>}</>;
}

export function MyAttendance({refresh}) {
  const [data,setData]=useState([]),[error,setError]=useState('');
  useEffect(()=>{api('/api/faculty/my-attendance').then(rows=>setData(rows)).catch(e=>setError(e.message))},[refresh]);
  return <><Header title="Faculty Attendance" desc="Personal employee attendance for the current day. HR manages the official attendance record."/><ErrorBanner error={error}/><Table columns={[{key:'employee_no',label:'EMPLOYEE ID'},{key:'full_name',label:'EMPLOYEE'},{key:'in_time',label:'IN'},{key:'out_time',label:'OUT'},{key:'status',label:'STATUS',render:r=><Status value={r.status}/>}]} rows={data}/><p className="faculty-helper">This view reads your HR attendance entry; it does not let Faculty modify employee attendance.</p></>;
}
