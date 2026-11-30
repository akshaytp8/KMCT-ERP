import React, { useState } from 'react';
import { api } from '../../../shared/api/client';
import { Header, ErrorBanner, useResource, Table, Status } from '../components/Shared';

export function Approvals({refresh,changed,role}) {
  const {data,error}=useResource('/api/faculty/approvals',refresh);
  const [err,setErr]=useState('');
  async function decide(kind,id,decision){setErr('');try{await api(`/api/faculty/approvals/${kind}/${id}/decision`,{method:'POST',body:JSON.stringify({decision})});changed(`${kind.toUpperCase()} ${decision.toLowerCase()}d.`)}catch(e){setErr(e.message)}}
  async function verify(id,decision){setErr('');try{await api(`/api/faculty/assessments/${id}/verify`,{method:'POST',body:JSON.stringify({decision})});changed(`Marks ${decision.toLowerCase()}d.`)}catch(e){setErr(e.message)}}
  const actions=(kind)=>(r)=><div className="faculty-action-pair"><button className="mark-present" onClick={()=>decide(kind,r.id,'Approve')}>Approve</button><button className="mark-absent" onClick={()=>decide(kind,r.id,'Reject')}>Reject</button></div>;
  return <><Header title={`Approvals · Level ${role==='HOD'?1:2}`} desc={role==='HOD'?'Review requests at Level 1. Approved requests move to the Principal.':'Final review of requests approved by the HOD.'}/><ErrorBanner error={err||error}/>
    <h3 className="faculty-section-title">Leave Approvals (Level {role==='HOD'?1:2})</h3><Table columns={[{key:'employee_name',label:'EMPLOYEE'},{key:'leave_type',label:'TYPE'},{key:'start_date',label:'FROM'},{key:'end_date',label:'TO'},{key:'days',label:'DAYS'},{key:'reason',label:'REASON'},{key:'status',label:'STATUS',render:r=><Status value={r.status}/ >},{key:'action',label:'ACTION',render:actions('leave')}]} rows={data.leaves||[]}/>
    <h3 className="faculty-section-title">OD Requests</h3><Table columns={[{key:'employee_name',label:'EMPLOYEE'},{key:'od_date',label:'DATE'},{key:'location',label:'LOCATION'},{key:'purpose',label:'PURPOSE'},{key:'status',label:'STATUS',render:r=><Status value={r.status}/ >},{key:'action',label:'ACTION',render:actions('od')}]} rows={data.od||[]}/>
    <h3 className="faculty-section-title">C-Off Credit Requests</h3><Table columns={[{key:'employee_name',label:'EMPLOYEE'},{key:'earned_date',label:'WORKED ON'},{key:'days',label:'DAYS'},{key:'reason',label:'REASON'},{key:'status',label:'STATUS',render:r=><Status value={r.status}/ >},{key:'action',label:'ACTION',render:actions('coff')}]} rows={data.coff||[]}/>
    {role==='HOD'&&<><h3 className="faculty-section-title">Attendance Correction Requests</h3><Table columns={[{key:'attendance_date',label:'DATE'},{key:'student_id',label:'STUDENT ID'},{key:'current_status',label:'CURRENT'},{key:'requested_status',label:'REQUESTED'},{key:'reason',label:'REASON'},{key:'action',label:'ACTION',render:actions('correction')}]} rows={data.corrections||[]}/><h3 className="faculty-section-title">Marks Verification</h3><Table columns={[{key:'title',label:'ASSESSMENT'},{key:'assessment_type',label:'TYPE'},{key:'assessment_date',label:'DATE'},{key:'max_marks',label:'MAX MARKS'},{key:'status',label:'STATUS',render:r=><Status value={r.status}/ >},{key:'action',label:'ACTION',render:r=><div className="faculty-action-pair"><button className="mark-present" onClick={()=>verify(r.id,'Verify')}>Verify</button><button className="mark-absent" onClick={()=>verify(r.id,'Reject')}>Reject</button></div>}]} rows={data.assessments||[]}/></>}
  </>;
}

export function EmployeesDirectory({refresh}) {
  const {data,error}=useResource('/api/faculty/employees',refresh);
  return <><Header title="Employees" desc="Institution employee directory for HOD / Principal review."/><ErrorBanner error={error}/><Table columns={[{key:'employee_no',label:'EMPLOYEE ID'},{key:'full_name',label:'EMPLOYEE'},{key:'department',label:'DEPARTMENT'},{key:'designation',label:'DESIGNATION'},{key:'status',label:'STATUS',render:r=><Status value={r.status}/>}]} rows={data}/></>;
}
