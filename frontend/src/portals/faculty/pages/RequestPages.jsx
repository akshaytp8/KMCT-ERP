import React, { useState } from 'react';
import { Send } from 'lucide-react';
import { api } from '../../../shared/api/client';
import { Header, ErrorBanner, useResource, Table, Field, Status } from '../components/Shared';
import { today } from '../utils';

export function MyLeave({refresh,changed}) {
  const balances=useResource('/api/faculty/leave-balances',refresh), requests=useResource('/api/faculty/leave-requests',refresh);
  const [form,setForm]=useState({leave_type_id:'',start_date:today(),end_date:today(),reason:''}),[error,setError]=useState(''),[busy,setBusy]=useState(false);
  async function submit(e){e.preventDefault();setBusy(true);setError('');try{const days=(new Date(form.end_date+'T00:00:00')-new Date(form.start_date+'T00:00:00'))/86400000+1;if(days<=0)throw new Error('End date must be on or after start date.');await api('/api/faculty/leave-requests',{method:'POST',body:JSON.stringify({...form,leave_type_id:Number(form.leave_type_id),days})});setForm({...form,reason:''});changed('Leave request submitted to HOD (Level 1).')}catch(e){setError(e.message)}finally{setBusy(false)}}
  return <><Header title="My Leave" desc="View your leave balances and apply for leave. Your request is checked against available balance."/>
    <ErrorBanner error={error||balances.error||requests.error}/><div className="faculty-balance-grid">{balances.data.map(b=><div className="stat-card" key={b.leave_type_id}><div className="stat-label">{b.leave_type} Leave balance</div><div className="stat-value">{b.available} days</div><div className="stat-hint">{b.used} used · {b.credited} credited</div></div>)}</div>
    <div className="panel faculty-form-panel"><div className="panel-head"><h3>Apply for Leave</h3><span className="panel-chip">Two-level approval</span></div><form className="form-grid" onSubmit={submit}><Field label="Leave type"><select required value={form.leave_type_id} onChange={e=>setForm({...form,leave_type_id:e.target.value})}><option value="">Select leave type</option>{balances.data.map(b=><option key={b.leave_type_id} value={b.leave_type_id}>{b.leave_type} · {b.available} available</option>)}</select></Field><Field label="From"><input type="date" required value={form.start_date} onChange={e=>setForm({...form,start_date:e.target.value})}/></Field><Field label="To"><input type="date" min={form.start_date} required value={form.end_date} onChange={e=>setForm({...form,end_date:e.target.value})}/></Field><Field label="Reason"><input required value={form.reason} onChange={e=>setForm({...form,reason:e.target.value})} placeholder="Reason for leave"/></Field><div className="span-two"><button className="primary-btn" disabled={busy}><Send size={15}/>{busy?'Submitting…':'Apply for leave'}</button></div></form></div>
    <h3 className="faculty-section-title">My Leave History</h3><Table columns={[{key:'leave_type',label:'TYPE'},{key:'start_date',label:'FROM'},{key:'end_date',label:'TO'},{key:'days',label:'DAYS'},{key:'reason',label:'REASON'},{key:'status',label:'STATUS',render:r=><Status value={r.status}/>}]} rows={requests.data}/>
  </>;
}

export function MyODCoff({refresh,changed}) {
  const {data,error}=useResource('/api/faculty/my-od-coff',refresh);
  const [form,setForm]=useState({kind:'OD',date:today(),location:'',days:1,reason:''}),[err,setErr]=useState('');
  async function submit(e){e.preventDefault();setErr('');try{await api('/api/faculty/my-od-coff',{method:'POST',body:JSON.stringify(form)});setForm({...form,reason:''});changed(`${form.kind} request submitted to HOD.`)}catch(e){setErr(e.message)}}
  return <><Header title="My OD / C-Off" desc="Apply for On Duty or Compensatory Off and track approval progress."/><ErrorBanner error={err||error}/><div className="panel faculty-form-panel"><form className="form-grid" onSubmit={submit}><Field label="Request type"><select value={form.kind} onChange={e=>setForm({...form,kind:e.target.value})}><option>OD</option><option>C-OFF</option></select></Field><Field label={form.kind==='OD'?'OD date':'Earned duty date'}><input type="date" required value={form.date} onChange={e=>setForm({...form,date:e.target.value})}/></Field>{form.kind==='OD'?<Field label="Location"><input value={form.location} onChange={e=>setForm({...form,location:e.target.value})}/></Field>:<Field label="Days"><input type="number" min="0.5" step="0.5" value={form.days} onChange={e=>setForm({...form,days:e.target.value})}/></Field>}<Field label="Purpose / reason"><input required value={form.reason} onChange={e=>setForm({...form,reason:e.target.value})}/></Field><div className="span-two"><button className="primary-btn"><Send size={15}/> Submit request</button></div></form></div><h3 className="faculty-section-title">OD Requests</h3><Table columns={[{key:'od_date',label:'DATE'},{key:'location',label:'LOCATION'},{key:'purpose',label:'PURPOSE'},{key:'status',label:'STATUS',render:r=><Status value={r.status}/>}]} rows={data.od||[]}/><h3 className="faculty-section-title">C-Off Credit Requests</h3><Table columns={[{key:'earned_date',label:'WORKED ON'},{key:'days',label:'DAYS'},{key:'reason',label:'REASON'},{key:'status',label:'STATUS',render:r=><Status value={r.status}/>}]} rows={data.coff||[]}/></>;
}


export function MyAppraisal({refresh,changed}) {
  const {data,error}=useResource('/api/faculty/my-appraisals',refresh);
  const [err,setErr]=useState('');
  async function submit(id) {
    const value=window.prompt('Enter your self-appraisal rating from 1 to 5:','4');
    if(value===null)return;
    const rating=Number(value);
    if(!Number.isFinite(rating)||rating<1||rating>5){setErr('Rating must be a number from 1 to 5.');return;}
    try {
      await api(`/api/faculty/my-appraisals/${id}/submit`,{method:'POST',body:JSON.stringify({self_rating:rating})});
      changed('Self-appraisal submitted to HOD.');
    } catch(e) {setErr(e.message);}
  }
  return <>
    <Header title="My Appraisal" desc="Submit your self-appraisal. It will move to the HOD for Level 1 evaluation, then to the Principal for review."/>
    <ErrorBanner error={err||error}/>
    <Table columns={[
      {key:'period',label:'APPRAISAL PERIOD'},
      {key:'self_rating',label:'SELF RATING'},
      {key:'hod_rating',label:'HOD RATING'},
      {key:'principal_rating',label:'PRINCIPAL RATING'},
      {key:'hr_rating',label:'HR RATING'},
      {key:'status',label:'STATUS',render:r=><Status value={r.status}/>},
      {key:'action',label:'ACTION',render:r=><button className="mark-present" disabled={!['Self Appraisal','Awaiting Self Appraisal'].includes(r.status)} onClick={()=>submit(r.id)}>Submit self-rating</button>}
    ]} rows={data||[]}/>
  </>;
}
