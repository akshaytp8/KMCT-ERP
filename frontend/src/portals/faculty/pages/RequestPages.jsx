import React, { useState } from 'react';
import { Send } from 'lucide-react';
import { api } from '../../../shared/api/client';
import { Header, ErrorBanner, useResource, Table, Field, Status } from '../components/Shared';
import { today } from '../utils';

function dateDaysAgo(days) {
  const date = new Date();
  date.setDate(date.getDate() - days);
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`;
}

export function MyLeave({refresh,changed}) {
  const balances=useResource('/api/faculty/leave-balances',refresh);
  const requests=useResource('/api/faculty/leave-requests',refresh);
  const odCoff=useResource('/api/faculty/my-od-coff',refresh);
  const [form,setForm]=useState({leave_type_id:'',start_date:today(),end_date:today(),reason:''}),[error,setError]=useState(''),[busy,setBusy]=useState(false);
  const special=Array.isArray(odCoff.data)?{}:odCoff.data||{};
  const coffBalance=special.coff_balance||{};
  const regularRemaining=balances.data.reduce((sum,b)=>sum+Number(b.available||0),0);
  const coffRemaining=Number(coffBalance.available_days||0);
  const totalRemaining=regularRemaining+coffRemaining;
  const history=[
    ...requests.data.map(r=>({...r,id:`leave-${r.id}`})),
    ...(special.od||[]).map(r=>({id:`od-${r.id}`,leave_type:'On Duty (OD)',start_date:r.od_date,end_date:r.od_date,days:1,reason:r.purpose,status:r.status})),
    ...(special.coff||[]).map(r=>({id:`coff-${r.id}`,leave_type:'C-Off leave',start_date:r.earned_date,end_date:r.earned_date,days:r.days,reason:r.reason,status:r.status})),
    ...(special.coff_usage||[]).map(r=>({id:`coff-use-${r.id}`,leave_type:'C-Off leave taken',start_date:r.utilisation_date,end_date:r.utilisation_date,days:r.days,reason:r.reason,status:r.status}))
  ].sort((a,b)=>String(b.start_date||'').localeCompare(String(a.start_date||'')));
  async function submit(e){e.preventDefault();setBusy(true);setError('');try{const days=(new Date(form.end_date+'T00:00:00')-new Date(form.start_date+'T00:00:00'))/86400000+1;if(days<=0)throw new Error('End date must be on or after start date.');await api('/api/faculty/leave-requests',{method:'POST',body:JSON.stringify({...form,leave_type_id:Number(form.leave_type_id),days})});setForm({...form,reason:''});changed('Leave request submitted to HOD (Level 1).')}catch(e){setError(e.message)}finally{setBusy(false)}}
  return <><Header title="My Leave" desc="View leave balances, OD and C-Off history, and apply for leave."/>
    <ErrorBanner error={error||balances.error||requests.error||odCoff.error}/>
    <div className="faculty-balance-grid">
      <div className="stat-card"><div className="stat-label">Total leave remaining</div><div className="stat-value">{totalRemaining.toLocaleString('en-IN',{maximumFractionDigits:2})} days</div><div className="stat-hint">Regular leave plus unexpired C-Off; OD is shown separately</div></div>
      {balances.data.map(b=><div className="stat-card" key={b.leave_type_id}><div className="stat-label">{b.leave_type} leave balance</div><div className="stat-value">{b.available} days</div><div className="stat-hint">{b.used} used · {b.credited} credited</div></div>)}
      <div className="stat-card"><div className="stat-label">Approved On Duty</div><div className="stat-value">{special.od_approved_days||0} days</div><div className="stat-hint">Approved OD days; no quota balance</div></div>
      <div className="stat-card"><div className="stat-label">C-Off leave remaining</div><div className="stat-value">{coffRemaining.toLocaleString('en-IN',{maximumFractionDigits:2})} days</div><div className="stat-hint">{coffBalance.expired_days||0} expired · {coffBalance.pending_days||0} pending approval</div></div>
    </div>
    <div className="panel faculty-form-panel"><div className="panel-head"><h3>Apply for Leave</h3><span className="panel-chip">Two-level approval</span></div><form className="form-grid" onSubmit={submit}><Field label="Leave type"><select required value={form.leave_type_id} onChange={e=>setForm({...form,leave_type_id:e.target.value})}><option value="">Select leave type</option>{balances.data.map(b=><option key={b.leave_type_id} value={b.leave_type_id}>{b.leave_type} · {b.available} available</option>)}</select></Field><Field label="From"><input type="date" required value={form.start_date} onChange={e=>setForm({...form,start_date:e.target.value})}/></Field><Field label="To"><input type="date" min={form.start_date} required value={form.end_date} onChange={e=>setForm({...form,end_date:e.target.value})}/></Field><Field label="Reason"><input required value={form.reason} onChange={e=>setForm({...form,reason:e.target.value})} placeholder="Reason for leave"/></Field><div className="span-two"><button className="primary-btn" disabled={busy}><Send size={15}/>{busy?'Submitting…':'Apply for leave'}</button></div></form></div>
    <h3 className="faculty-section-title">My Leave History</h3><Table columns={[{key:'leave_type',label:'TYPE'},{key:'start_date',label:'FROM'},{key:'end_date',label:'TO'},{key:'days',label:'DAYS'},{key:'reason',label:'REASON'},{key:'status',label:'STATUS',render:r=><Status value={r.status}/>}]} rows={history}/>
  </>;
}

export function MyODCoff({refresh,changed}) {
  const resource=useResource('/api/faculty/my-od-coff',refresh);
  const data=resource.data||{},error=resource.error;
  const [form,setForm]=useState({kind:'OD',date:today(),location:'',days:1,reason:''}),[err,setErr]=useState('');
  const balance=data.coff_balance||{};
  const earliestClaimDate=dateDaysAgo(30);
  async function submit(e){
    e.preventDefault();setErr('');
    try{
      await api('/api/faculty/my-od-coff',{method:'POST',body:JSON.stringify(form)});
      setForm({...form,reason:''});
      changed(`${form.kind==='C-OFF'?'C-Off leave':form.kind} request submitted to HOD.`);
    }catch(e){setErr(e.message)}
  }
  const dateLabel=form.kind==='OD'?'OD date':'Extra-duty date';
  return <>
    <Header title="My OD / C-Off Leave" desc="Apply for On Duty or C-Off leave and track approval progress."/>
    <ErrorBanner error={err||error}/>
    <div className="faculty-balance-grid">
      <div className="stat-card">
        <div className="stat-label">Approved On Duty</div>
        <div className="stat-value">{data.od_approved_days||0} days</div>
        <div className="stat-hint">Recorded as On Duty on approved dates</div>
      </div>
      <div className="stat-card">
        <div className="stat-label">C-Off leave remaining</div>
        <div className="stat-value">{balance.available_days||0} days</div>
        <div className="stat-hint">{balance.expired_days||0} expired · {balance.pending_days||0} pending approval</div>
      </div>
    </div>
    <div className="panel faculty-form-panel">
      <div className="panel-head"><h3>Apply for OD / C-Off</h3><span className="panel-chip">Two-level approval</span></div>
      <form className="form-grid" onSubmit={submit}>
        <Field label="Request type">
          <select value={form.kind} onChange={e=>setForm({...form,kind:e.target.value})}>
            <option value="OD">On Duty</option>
            <option value="C-OFF">C-Off leave</option>
          </select>
        </Field>
        <Field label={dateLabel}>
          <input type="date" required min={form.kind==='C-OFF'?earliestClaimDate:undefined} max={form.kind==='C-OFF'?today():undefined} value={form.date} onChange={e=>setForm({...form,date:e.target.value})}/>
        </Field>
        {form.kind==='OD'
          ? <Field label="Location"><input value={form.location} onChange={e=>setForm({...form,location:e.target.value})}/></Field>
          : <Field label="Days">
              <input type="number" min="0.5" step="0.5" required value={form.days} onChange={e=>setForm({...form,days:e.target.value})}/>
              {form.kind==='C-OFF-USE'&&<small>{balance.available_days||0} C-Off days currently available</small>}
            </Field>}
        <Field label="Purpose / reason"><input required value={form.reason} onChange={e=>setForm({...form,reason:e.target.value})}/></Field>
        <div className="span-two"><button className="primary-btn"><Send size={15}/> Submit request</button></div>
      </form>
      <p className="muted">Claim C-Off leave within 30 calendar days of the extra-duty date. Late claims are rejected.</p>
    </div>
    <h3 className="faculty-section-title">OD Requests</h3>
    <Table columns={[
      {key:'od_date',label:'DATE'},
      {key:'location',label:'LOCATION'},
      {key:'purpose',label:'PURPOSE'},
      {key:'status',label:'STATUS',render:r=><Status value={r.status}/>}
    ]} rows={data.od||[]}/>
    <h3 className="faculty-section-title">C-Off Leave Requests</h3>
    <Table columns={[
      {key:'earned_date',label:'EXTRA DUTY DATE'},
      {key:'days',label:'DAYS'},
      {key:'expires_on',label:'CLAIM BY / EXPIRES'},
      {key:'remaining_days',label:'REMAINING'},
      {key:'expired_days',label:'EXPIRED'},
      {key:'reason',label:'REASON'},
      {key:'status',label:'STATUS',render:r=><Status value={r.status}/>}
    ]} rows={data.coff||[]}/>
    <h3 className="faculty-section-title">C-Off Leave Usage History</h3>
    <Table columns={[
      {key:'utilisation_date',label:'LEAVE DATE'},
      {key:'days',label:'DAYS'},
      {key:'reason',label:'REASON'},
      {key:'status',label:'STATUS',render:r=><Status value={r.status}/>}
    ]} rows={data.coff_usage||[]}/>
  </>;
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
