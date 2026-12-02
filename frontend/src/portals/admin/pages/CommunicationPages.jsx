import React, { useEffect, useState } from 'react';
import { api } from '../../../shared/api/client';
import { Bell, Plus, RefreshCw, ShieldCheck, Trash2, Users } from 'lucide-react';

function Field({label,children,wide=false}){return <label className={`admin-field ${wide?'wide':''}`}><span>{label}</span>{children}</label>}
function Panel({title,subtitle,children}){return <section className="panel admin-panel"><div className="admin-panel-head"><div><h3>{title}</h3>{subtitle&&<p>{subtitle}</p>}</div></div>{children}</section>}
function Table({columns,rows,empty='No records found'}){return <div className="admin-table-scroll"><table className="admin-table"><thead><tr>{columns.map(c=><th key={c.key}>{c.label}</th>)}</tr></thead><tbody>{rows?.length?rows.map((r,i)=><tr key={r.id??i}>{columns.map(c=><td key={c.key}>{c.render?c.render(r):r[c.key]??'—'}</td>)}</tr>):<tr><td colSpan={columns.length} className="admin-empty">{empty}</td></tr>}</tbody></table></div>}
function Error({value}){return value?<div className="admin-error">{value}</div>:null}

export function NoticesPage({refresh,changed}) {
  const [rows,setRows]=useState([]),[error,setError]=useState('');
  const [form,setForm]=useState({title:'',message:'',audience:'All'});
  async function load(){try{setRows(await api('/api/admin-portal/notices'));}catch(e){setError(e.message)}}
  useEffect(()=>{load()},[refresh]);
  async function submit(e){e.preventDefault();setError('');try{await api('/api/admin-portal/notices',{method:'POST',body:JSON.stringify(form)});setForm({title:'',message:'',audience:'All'});await load();changed('Notice published.');}catch(e){setError(e.message)}}
  async function toggle(row){try{await api(`/api/admin-portal/notices/${row.id}`,{method:'PATCH',body:JSON.stringify({is_active:!row.is_active})});await load();changed('Notice status updated.')}catch(e){setError(e.message)}}
  async function remove(row){if(!window.confirm(`Delete notice “${row.title}”?`))return;try{await api(`/api/admin-portal/notices/${row.id}`,{method:'DELETE'});await load();changed('Notice deleted.')}catch(e){setError(e.message)}}
  return <>
    <div className="page-header"><div><div className="eyebrow">COMMUNICATION</div><h1>Notices & Communication</h1><p>Publish institution notices to Students, Faculty or everyone.</p></div></div><Error value={error}/>
    <Panel title="Publish a notice" subtitle="Student and Faculty portals display notices according to the selected audience."><form className="admin-form-grid" onSubmit={submit}>
      <Field label="Notice title *"><input required value={form.title} onChange={e=>setForm({...form,title:e.target.value})}/></Field>
      <Field label="Audience"><select value={form.audience} onChange={e=>setForm({...form,audience:e.target.value})}><option>All</option><option>Student</option><option>Faculty</option></select></Field>
      <Field label="Message *" wide><textarea required rows="4" value={form.message} onChange={e=>setForm({...form,message:e.target.value})}/></Field>
      <div className="admin-form-actions"><button className="primary-btn"><Plus size={15}/> Publish notice</button></div>
    </form></Panel>
    <Panel title="Published notices" subtitle={`${rows.length} notices`}>
      <Table columns={[{key:'title',label:'TITLE'},{key:'audience',label:'AUDIENCE'},{key:'published_at',label:'PUBLISHED'},{key:'is_active',label:'STATUS',render:r=><span className={`admin-status ${r.is_active?'active':''}`}>{r.is_active?'Active':'Inactive'}</span>},{key:'actions',label:'ACTIONS',render:r=><div className="admin-row-actions"><button type="button" className="admin-link" onClick={()=>toggle(r)}>{r.is_active?'Deactivate':'Activate'}</button><button type="button" className="row-icon delete" title={`Delete ${r.title}`} aria-label={`Delete ${r.title}`} onClick={()=>remove(r)}><Trash2 size={14}/></button></div>}]} rows={rows}/>
    </Panel>
  </>;
}

export function UserAccessPage({refresh,changed}) {
  const [rows,setRows]=useState([]),[students,setStudents]=useState([]),[error,setError]=useState('');
  const [studentId,setStudentId]=useState(''),[form,setForm]=useState({username:'',email:'',password:''});
  async function load(){try{const [u,s]=await Promise.all([api('/api/admin-portal/user-access'),api('/api/admin-portal/students')]);setRows(u);setStudents(s);}catch(e){setError(e.message)}}
  useEffect(()=>{load()},[refresh]);
  async function create(e){e.preventDefault();setError('');try{const r=await api(`/api/admin-portal/students/${studentId}/portal-account`,{method:'POST',body:JSON.stringify(form)});setForm({username:'',email:'',password:''});setStudentId('');await load();changed(`Student login created for ${r.username}.`);}catch(e){setError(e.message)}}
  return <>
    <div className="page-header"><div><div className="eyebrow">ACCESS CONTROL</div><h1>User Access Management</h1><p>Review institution user accounts and provision Student Portal logins.</p></div></div><Error value={error}/>
    <Panel title="Create a Student Portal account" subtitle="Create a login for an admitted student. The account inherits the STUDENT role and institution."><form className="admin-form-grid" onSubmit={create}>
      <Field label="Student"><select required value={studentId} onChange={e=>{const s=students.find(x=>String(x.id)===e.target.value);setStudentId(e.target.value);setForm({...form,email:s?.profile?.email||form.email,username:s?.student_no?.toLowerCase()||form.username})}}><option value="">Select student</option>{students.map(s=><option key={s.id} value={s.id}>{s.student_no} · {s.full_name}</option>)}</select></Field>
      <Field label="Username"><input required value={form.username} onChange={e=>setForm({...form,username:e.target.value})}/></Field>
      <Field label="Email"><input type="email" required value={form.email} onChange={e=>setForm({...form,email:e.target.value})}/></Field>
      <Field label="Temporary password (8+ characters)"><input type="password" minLength={8} required value={form.password} onChange={e=>setForm({...form,password:e.target.value})}/></Field>
      <div className="admin-form-actions"><button className="primary-btn"><Plus size={15}/> Create student login</button></div>
    </form></Panel>
    <Panel title="Institution user accounts" subtitle={`${rows.length} accounts visible in this institution`}>
      <Table columns={[{key:'username',label:'USERNAME'},{key:'full_name',label:'USER'},{key:'email',label:'EMAIL'},{key:'role',label:'ROLE'},{key:'is_active',label:'STATUS',render:r=><span className={`admin-status ${r.is_active?'active':''}`}>{r.is_active?'Active':'Inactive'}</span>}]} rows={rows}/>
    </Panel>
  </>;
}
