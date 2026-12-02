import React, { useEffect, useState } from 'react';
import { api } from '../../../shared/api/client';
import { FileText, CheckCircle2, Wallet, CircleAlert } from 'lucide-react';
import { PageHeader, Panel, Table, Stat, ErrorLine, FeeBreakdown, useLoad, money, dateText, statusClass } from './shared';

export function Fees({refresh,mode}) {
  const {data,error,loading}=useLoad('/api/student/fees',refresh);
  const [search,setSearch]=useState('');
  if(loading)return <><PageHeader title={feeTitle(mode)} subtitle="View your student fee records."/><div className="panel student-loading">Loading fee information…</div></>;
  const assignments=data?.assignments||[];
  const filtered=assignments.filter(x=>(x.fee_head||'').toLowerCase().includes(search.toLowerCase()));
  const rows=mode==='fee-heads'?filtered:assignments;
  return <>
    <PageHeader title={feeTitle(mode)} subtitle="Your fee details are provided by the Finance Office."/>
    <ErrorLine error={error}/>
    <div className="stats-grid student-stats three">
      <Stat label="Total billed" value={money(data?.summary?.billed)} icon={FileText}/>
      <Stat label="Paid" value={money(data?.summary?.paid)} icon={CheckCircle2}/>
      <Stat label="Outstanding" value={money(data?.summary?.outstanding)} icon={Wallet}/>
    </div>
    <FeeBreakdown rows={data?.fee_breakdown||[]} title="Fee-wise balance"/>
    {mode==='opening-balance'?<Panel title="Opening balance">
      <div className="student-opening-value">{money(data?.opening_balance)}</div>
      <p className="student-helper">Opening balance is shown from Finance-posted ledger entries only.</p>
    </Panel>:mode==='fee-statement'?<Panel title="Fee statement">
      <Table columns={[
        {key:'entry_date',label:'Date',render:r=>dateText(r.entry_date)},
        {key:'entry_type',label:'Entry'},
        {key:'reference',label:'Reference'},
        {key:'narration',label:'Description'},
        {key:'debit',label:'Debit',render:r=>money(r.debit)},
        {key:'credit',label:'Credit',render:r=>money(r.credit)}
      ]} rows={data?.ledger||[]}/>
    </Panel>:mode==='fee-summary'?null:<Panel title={mode==='outstanding'?'Outstanding fee assignments':mode==='fee-heads'?'Fee head-wise details':'Fee assignments'} action={mode==='fee-heads'?<input className="student-search" placeholder="Search fee head" value={search} onChange={e=>setSearch(e.target.value)}/>:null}>
      <Table columns={[
        {key:'fee_head',label:'Fee Head'},
        {key:'amount',label:mode==='outstanding'?'Outstanding':'Amount',render:r=>money(mode==='outstanding'?r.outstanding_amount:r.assignment.amount)},
        {key:'due_date',label:'Due Date',render:r=>dateText(r.assignment.due_date)},
        {key:'status',label:'Status',render:r=><span className={`faculty-status ${statusClass(r.assignment.status)}`}>{r.assignment.status}</span>}
      ]} rows={mode==='outstanding'?rows.filter(x=>Number(x.outstanding_amount)>0):rows}/>
    </Panel>}
  </>;
}
function feeTitle(mode){return ({'fee-summary':'Fee Summary','fee-heads':'Fee Head-wise Details','outstanding':'Outstanding Fee','opening-balance':'Opening Balance Details','fee-statement':'Fee Statement'})[mode]}


export function Scholarship({refresh,changed,mode}){const {data,error,loading}=useLoad('/api/student/scholarships',refresh);const [scheme,setScheme]=useState(''),[reason,setReason]=useState(''),[busy,setBusy]=useState(false),[formError,setFormError]=useState('');async function submit(e){e.preventDefault();setBusy(true);setFormError('');try{await api('/api/student/scholarships/apply',{method:'POST',body:JSON.stringify({scheme_id:Number(scheme),reason})});setReason('');setScheme('');changed('Scholarship application submitted');}catch(err){setFormError(err.message)}finally{setBusy(false)}}return <><PageHeader title={mode==='scholarships'?'Scholarship Application':'Scholarship Status'} subtitle="Apply for available scholarship schemes and follow your application status."/><ErrorLine error={error}/>{loading?<div className="panel student-loading">Loading scholarship information…</div>:<>{mode==='scholarships'&&<Panel title="Apply for scholarship"><form className="student-form" onSubmit={submit}><label>Scholarship scheme<select required value={scheme} onChange={e=>setScheme(e.target.value)}><option value="">Select a scheme</option>{(data?.schemes||[]).map(s=><option key={s.id} value={s.id}>{s.name} · {s.category}</option>)}</select></label><label className="span-two">Reason for application<textarea rows="3" required minLength="10" value={reason} onChange={e=>setReason(e.target.value)} placeholder="Explain why you are applying for this scholarship"/></label>{formError&&<div className="student-error span-two">{formError}</div>}<button className="primary-btn" disabled={busy||!scheme}>{busy?'Submitting…':'Submit application'}</button></form></Panel>}<Panel title={mode==='scholarships'?'Available schemes':'My applications'}><Table columns={mode==='scholarships'?[{key:'name',label:'Scholarship'},{key:'category',label:'Category'},{key:'amount',label:'Benefit',render:r=>money(r.amount)},{key:'action',label:'Availability',render:()=> <span className="faculty-status good">Open</span>}]:[{key:'scheme_name',label:'Scholarship'},{key:'reason',label:'Reason'},{key:'submitted_at',label:'Applied on',render:r=>new Date(r.submitted_at).toLocaleDateString('en-IN')},{key:'status',label:'Status',render:r=><span className={`faculty-status ${statusClass(r.status)}`}>{r.status}</span>},{key:'reviewer_note',label:'Review note'}]} rows={mode==='scholarships'?data?.schemes||[]:data?.applications||[]}/></Panel></>}</>}


export function Payments({refresh,mode}) {
  const {data,error,loading}=useLoad('/api/student/fees',refresh);
  const [receipt,setReceipt]=useState(null);
  const [amount,setAmount]=useState('');
  const [amountEdited,setAmountEdited]=useState(false);
  const payments=data?.payments||[];
  const successful=payments.filter(p=>p.status==='Success');
  const outstanding=Number(data?.summary?.outstanding||0);
  useEffect(()=>{
    if(!amountEdited&&outstanding>0)setAmount(outstanding.toFixed(2));
  },[amountEdited,outstanding]);
  return <>
    <PageHeader title={paymentTitle(mode)} subtitle="Review payment information recorded by the Finance Office."/>
    <ErrorLine error={error}/>
    {loading?<div className="panel student-loading">Loading payment information…</div>:<>
      {mode==='online-payment'&&<>
      <Panel title="Pay fees">
        <div className="student-payment-notice"><CircleAlert size={20}/><div><b>Payment gateway is not connected</b><p>Pay now is a UI-only button. It will not submit or record a payment.</p></div></div>
        <FeeBreakdown rows={data?.fee_breakdown||[]} title="Outstanding by fee" embedded outstandingOnly/>
        <div className="student-form">
          <label className="span-two">
            Amount to pay (₹)
            <input required type="number" min="0.01" max={outstanding} step="0.01" value={amount} onChange={e=>{setAmountEdited(true);setAmount(e.target.value)}} disabled={outstanding<=0}/>
            <small className="student-payment-amount-hint">Prefilled with your outstanding amount; edit it to make a partial payment.</small>
          </label>
          <button type="button" className="primary-btn span-two" disabled={outstanding<=0}>
            Pay now
          </button>
        </div>
      </Panel>
      </>}
      <Panel title={mode==='receipts'?'Available receipts':mode==='payment-status'?'Payment status':'Payment history'}>
        <Table columns={[
          {key:'id',label:'Transaction ID'},
          {key:'receipt_number',label:'Receipt No.',render:r=>r.receipt_number||'—'},
          {key:'amount',label:'Amount',render:r=>money(r.amount)},
          {key:'payment_mode',label:'Payment mode',render:r=>r.payment_mode||'Online'},
          {key:'payment_reference',label:'Reference',render:r=>r.payment_reference||'—'},
          {key:'paid_at',label:'Date',render:r=>r.paid_at?new Date(r.paid_at).toLocaleString('en-IN'):'—'},
          {key:'status',label:'Status',render:r=><span className={`faculty-status ${statusClass(r.status)}`}>{r.status}</span>},
          ...(mode==='receipts'?[{key:'receipt',label:'Receipt',render:r=>r.status==='Success'?<button className="student-small-btn" onClick={()=>setReceipt(r)}>View / print</button>:'—'}]:[])
        ]} rows={mode==='receipts'?successful:payments}/>
      </Panel>
    </>}
    {receipt&&<div className="student-receipt-overlay" role="dialog" aria-modal="true" aria-label="Payment receipt">
      <section id="student-payment-receipt" className="student-receipt">
        <div className="student-receipt-heading">
          <strong>KMCT ERP</strong>
          <span>OFFICIAL PAYMENT RECEIPT</span>
        </div>
        <div className="student-receipt-amount">{money(receipt.amount)}</div>
        <div className="student-receipt-details">
          <span><small>Student</small><b>{receipt.student_name||'—'}</b></span>
          <span><small>Student number</small><b>{receipt.student_no||'—'}</b></span>
          <span><small>Institution</small><b>{receipt.institution_name||'—'}</b></span>
          <span><small>Receipt number</small><b>{receipt.receipt_number||'—'}</b></span>
          <span><small>Transaction ID</small><b>{receipt.id}</b></span>
          <span><small>Payment date</small><b>{receipt.paid_at?new Date(receipt.paid_at).toLocaleString('en-IN'):'—'}</b></span>
          <span><small>Payment mode</small><b>{receipt.payment_mode||'Online'}</b></span>
          <span><small>Reference</small><b>{receipt.payment_reference||'—'}</b></span>
          <span><small>Status</small><b>{receipt.status}</b></span>
          {receipt.remarks&&<span className="receipt-notes"><small>Notes</small><b>{receipt.remarks}</b></span>}
        </div>
        <p className="student-receipt-footnote">Payment recorded by the KMCT Finance Office.</p>
        <div className="student-receipt-actions">
          <button className="student-small-btn" onClick={()=>window.print()}>Print receipt</button>
          <button className="student-small-btn secondary" onClick={()=>setReceipt(null)}>Close</button>
        </div>
      </section>
    </div>}
  </>;
}
function paymentTitle(mode){return ({'online-payment':'Online Payment','payment-history':'Payment History','payment-status':'Payment Status','receipts':'Receipt Download'})[mode]}

