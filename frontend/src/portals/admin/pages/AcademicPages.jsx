import React, { useEffect, useState } from 'react';
import { api } from '../../../shared/api/client';
import { CalendarDays, Pencil, Plus, Save, RefreshCw, Trash2 } from 'lucide-react';

function Field({label,children,wide=false}){return <label className={`admin-field ${wide?'wide':''}`}><span>{label}</span>{children}</label>}
function Panel({title,subtitle,children,actions}){return <section className="panel admin-panel"><div className="admin-panel-head"><div><h3>{title}</h3>{subtitle&&<p>{subtitle}</p>}</div>{actions}</div>{children}</section>}
function Table({columns,rows,empty='No records found'}){return <div className="admin-table-scroll"><table className="admin-table"><thead><tr>{columns.map(c=><th key={c.key}>{c.label}</th>)}</tr></thead><tbody>{rows?.length?rows.map((r,i)=><tr key={r.id??i}>{columns.map(c=><td key={c.key}>{c.render?c.render(r):r[c.key]??'—'}</td>)}</tr>):<tr><td colSpan={columns.length} className="admin-empty">{empty}</td></tr>}</tbody></table></div>}
function Error({value}){return value?<div className="admin-error">{value}</div>:null}

export function AttendancePage({refresh}) {
  const [dateValue,setDateValue]=useState(new Date().toISOString().slice(0,10));
  const [rows,setRows]=useState([]),[error,setError]=useState('');
  async function load(){setError('');try{setRows(await api(`/api/admin-portal/attendance-monitoring?attendance_date=${dateValue}`));}catch(e){setError(e.message)}}
  useEffect(()=>{load()},[refresh]);
  return <>
    <div className="page-header"><div><div className="eyebrow">ACADEMIC OPERATIONS</div><h1>Attendance Monitoring</h1><p>Institution-wide student attendance entered by assigned faculty.</p></div></div>
    <Error value={error}/>
    <Panel title="Attendance register" subtitle="Filter records by attendance date. Faculty owns attendance entry; Admin monitors the register.">
      <div className="admin-toolbar"><label className="admin-inline-filter">Attendance date <input type="date" value={dateValue} onChange={e=>setDateValue(e.target.value)}/></label><button className="secondary-btn" onClick={load}><RefreshCw size={14}/> Apply filter</button><span className="admin-muted">{rows.length} entries</span></div>
      <Table columns={[{key:'date',label:'DATE'},{key:'student_no',label:'STUDENT ID'},{key:'student_name',label:'STUDENT'},{key:'class_name',label:'CLASS'},{key:'subject',label:'SUBJECT'},{key:'status',label:'STATUS',render:r=><span className={`admin-status ${r.status==='Present'?'active':''}`}>{r.status}</span>},{key:'note',label:'NOTE'}]} rows={rows}/>
    </Panel>
  </>;
}

export function TimetablePage({mode,refresh,changed,user}) {
  const [classes,setClasses]=useState([]),[faculty,setFaculty]=useState([]),[students,setStudents]=useState([]);
  const [error,setError]=useState(''),[editing,setEditing]=useState(null);
  const empty={title:'',course:'',batch:'',semester:'',subject:'',room:'',weekday:'Monday',start_time:'09:00',end_time:'10:00',faculty_user_id:'',student_ids:''};
  const [form,setForm]=useState(empty);
  async function load(){try{const [c,f,s]=await Promise.all([api('/api/admin-portal/classes'),api('/api/admin-portal/faculty'),api('/api/admin-portal/students')]);setClasses(c);setFaculty(f);setStudents(s);}catch(e){setError(e.message)}}
  useEffect(()=>{load()},[refresh]);
  async function save(e){e.preventDefault();setError('');const payload={...form,faculty_user_id:Number(form.faculty_user_id)};
    const studentIds=form.student_ids.split(',').map(x=>Number(x.trim())).filter(Boolean);
    if(studentIds.length) payload.student_ids=studentIds;
    try{if(editing) await api(`/api/admin-portal/classes/${editing}`,{method:'PATCH',body:JSON.stringify(payload)});else await api('/api/admin-portal/classes',{method:'POST',body:JSON.stringify(payload)});setForm(empty);setEditing(null);await load();changed(editing?'Class allocation updated.':'Class and faculty allocation created.');}
    catch(e){setError(e.message)}
  }
  function edit(row){setEditing(row.id);setForm({...row,faculty_user_id:String(row.faculty_user_id),student_ids:''});}
  async function remove(row){if(!window.confirm(`Delete ${row.title}?`))return;try{await api(`/api/admin-portal/classes/${row.id}`,{method:'DELETE'});await load();changed('Class deleted.')}catch(e){setError(e.message)}}
  const facultyMode=mode==='faculty-allocation';
  return <>
    <div className="page-header"><div><div className="eyebrow">ACADEMIC OPERATIONS</div><h1>{facultyMode?'Faculty Allocation':'Timetable Management'}</h1><p>{facultyMode?'Assign faculty members and enrolled students to academic classes.':'Create and maintain class schedules used by Faculty and Student portals.'}</p></div></div>
    <Error value={error}/>
    <Panel title={editing?'Edit class allocation':'Create academic class'} subtitle="A class assignment is shared with the relevant Faculty and Student views.">
      <form className="admin-form-grid" onSubmit={save}>
        <Field label="Institution"><input readOnly value={user?.institution_name||'Institution not assigned'}/></Field>
        <Field label="Class title *"><input required value={form.title} onChange={e=>setForm({...form,title:e.target.value})} placeholder="Pharmacology – B.Pharm S3"/></Field>
        <Field label="Subject *"><input required value={form.subject} onChange={e=>setForm({...form,subject:e.target.value})}/></Field>
        <Field label="Course *"><input required value={form.course} onChange={e=>setForm({...form,course:e.target.value})} placeholder="B.Pharm"/></Field>
        <Field label="Batch *"><input required value={form.batch} onChange={e=>setForm({...form,batch:e.target.value})} placeholder="2024"/></Field>
        <Field label="Semester *"><input required value={form.semester} onChange={e=>setForm({...form,semester:e.target.value})} placeholder="Semester 3"/></Field>
        <Field label="Room"><input value={form.room} onChange={e=>setForm({...form,room:e.target.value})}/></Field>
        <Field label="Weekday *"><select value={form.weekday} onChange={e=>setForm({...form,weekday:e.target.value})}>{['Monday','Tuesday','Wednesday','Thursday','Friday','Saturday','Sunday'].map(x=><option key={x}>{x}</option>)}</select></Field>
        <Field label="Start time *"><input type="time" required value={form.start_time} onChange={e=>setForm({...form,start_time:e.target.value})}/></Field>
        <Field label="End time *"><input type="time" required value={form.end_time} onChange={e=>setForm({...form,end_time:e.target.value})}/></Field>
        <Field label="Assigned faculty *"><select required value={form.faculty_user_id} onChange={e=>setForm({...form,faculty_user_id:e.target.value})}><option value="">Select faculty account</option>{faculty.map(f=><option key={f.id} value={f.id}>{f.full_name}</option>)}</select></Field>
        <Field label="Student IDs (comma separated)" wide><input value={form.student_ids} onChange={e=>setForm({...form,student_ids:e.target.value})} placeholder="1, 2, 3 (optional when editing; leave empty when no initial student allocation)"/></Field>
        <div className="admin-form-actions"><button className={`primary-btn ${editing?'save-btn':''}`}><Save size={15}/>{editing?'Save changes':'Create class'}</button>{editing&&<button type="button" className="secondary-btn" onClick={()=>{setEditing(null);setForm(empty)}}>Cancel edit</button>}</div>
      </form>
      <p className="admin-helper">Student IDs can be found in Student Master. Existing classes can be edited to update faculty assignment, schedule and student allocation.</p>
    </Panel>
    <Panel title="Class schedule and faculty allocations" subtitle={`${classes.length} class records`}>
      <Table columns={[
        {key:'title',label:'CLASS'},{key:'subject',label:'SUBJECT'},{key:'course',label:'COURSE'},{key:'batch',label:'BATCH'},
        {key:'semester',label:'SEMESTER'},{key:'faculty_name',label:'FACULTY'},{key:'weekday',label:'DAY'},
        {key:'start_time',label:'TIME',render:r=>`${r.start_time}–${r.end_time}`},{key:'student_count',label:'STUDENTS'},
        {key:'actions',label:'ACTIONS',render:r=><div className="admin-row-actions"><button type="button" className="row-icon edit" title={`Edit ${r.title}`} aria-label={`Edit ${r.title}`} onClick={()=>edit(r)}><Pencil size={14}/></button><button type="button" className="row-icon delete" title={`Delete ${r.title}`} aria-label={`Delete ${r.title}`} onClick={()=>remove(r)}><Trash2 size={14}/></button></div>}
      ]} rows={classes}/>
    </Panel>
  </>;
}
