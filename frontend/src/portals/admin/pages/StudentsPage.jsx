import React, { useEffect, useMemo, useState } from 'react';
import { api, apiUpload, apiDownload } from '../../../shared/api/client';
import { FileText, Plus, Search, Upload, ArrowUpRight, Save, RefreshCw } from 'lucide-react';

const money = value => `₹${Number(value||0).toLocaleString('en-IN')}`;
function Field({label,children,wide=false}) { return <label className={`admin-field ${wide?'wide':''}`}><span>{label}</span>{children}</label>; }
function Panel({title,subtitle,children,actions}) { return <section className="panel admin-panel"><div className="admin-panel-head"><div><h3>{title}</h3>{subtitle&&<p>{subtitle}</p>}</div>{actions}</div>{children}</section>; }
function Table({columns,rows,empty='No records found'}) { return <div className="admin-table-scroll"><table className="admin-table"><thead><tr>{columns.map(c=><th key={c.key}>{c.label}</th>)}</tr></thead><tbody>{rows?.length?rows.map((r,i)=><tr key={r.id??i}>{columns.map(c=><td key={c.key}>{c.render?c.render(r):r[c.key]??'—'}</td>)}</tr>):<tr><td colSpan={columns.length} className="admin-empty">{empty}</td></tr>}</tbody></table></div>; }
function Error({value}) { return value?<div className="admin-error">{value}</div>:null; }



export function StudentsPage({mode,refresh,changed,user}) {
  const [students,setStudents]=useState([]),[masters,setMasters]=useState({institutions:[],academic_years:[],courses:[],batches:[],semesters:[]});
  const [error,setError]=useState(''),[loading,setLoading]=useState(false),[search,setSearch]=useState('');
  const [selected,setSelected]=useState(''),[detail,setDetail]=useState(null);
  const [form,setForm]=useState({institution_id:user?.institution_id||'',student_no:'',full_name:'',course:'',batch:'',status:'Active',email:'',phone:'',guardian_name:'',guardian_phone:'',address:'',admission_date:''});
  const [promotion,setPromotion]=useState({student_id:'',academic_year_id:'',course_id:'',batch_id:'',semester_id:'',effective_date:new Date().toISOString().slice(0,10),remarks:''});
  const [bulk,setBulk]=useState('');
  const [bulkInstitution,setBulkInstitution]=useState(user?.institution_id||'');
  const [docType,setDocType]=useState('Aadhaar / ID Proof');
  const [docFile,setDocFile]=useState(null);
  const [account,setAccount]=useState({username:'',email:'',password:''});
  const [editForm,setEditForm]=useState({student_no:'',full_name:'',course:'',batch:'',status:'Active',email:'',phone:'',guardian_name:'',guardian_phone:'',address:''});
  const [statusValue,setStatusValue]=useState('Active');

  async function load() {
    setLoading(true); setError('');
    try {
      const [s,m]=await Promise.all([api('/api/admin-portal/students'),api('/api/admin-portal/masters')]);
      setStudents(s); setMasters(m);
    } catch(e) { setError(e.message); }
    finally { setLoading(false); }
  }
  useEffect(()=>{load();},[refresh]);
  useEffect(()=>{if(selected) api(`/api/admin-portal/students/${selected}`).then(setDetail).catch(e=>setError(e.message)); else setDetail(null);},[selected,refresh]);
  useEffect(()=>{if(selectedStudent){setEditForm({student_no:selectedStudent.student_no||'',full_name:selectedStudent.full_name||'',course:selectedStudent.course||'',batch:selectedStudent.batch||'',status:selectedStudent.status||'Active',email:selectedStudent.profile?.email||'',phone:selectedStudent.profile?.phone||'',guardian_name:selectedStudent.profile?.guardian_name||'',guardian_phone:selectedStudent.profile?.guardian_phone||'',address:selectedStudent.profile?.address||''});}},[selected]);

  const filtered=useMemo(()=>students.filter(s=>{
    const q=search.toLowerCase();
    return !q || `${s.student_no} ${s.full_name} ${s.course||''} ${s.batch||''}`.toLowerCase().includes(q);
  }),[students,search]);
  function set(k,v){setForm(old=>({...old,[k]:v}));}
  async function admit(e) {
    e.preventDefault(); setError('');
    try {
      const result=await api('/api/admin-portal/students',{method:'POST',body:JSON.stringify({...form,institution_id:form.institution_id||user?.institution_id||null})});
      setForm({institution_id:user?.institution_id||'',student_no:'',full_name:'',course:'',batch:'',status:'Active',email:'',phone:'',guardian_name:'',guardian_phone:'',address:'',admission_date:''});
      await load(); setSelected(String(result.id)); changed('Student admission saved successfully.');
    } catch(e) {setError(e.message);}
  }
  async function importRows(e) {
    e.preventDefault(); setError('');
    const lines=bulk.split(/\r?\n/).map(x=>x.trim()).filter(Boolean);
    if(lines.length && lines[0].toLowerCase().includes('student') && lines[0].toLowerCase().includes('name')) lines.shift();
    const rows=lines.map(line=>{
      const cols=line.split(',').map(x=>x.trim());
      return {student_no:cols[0],full_name:cols[1],course:cols[2]||null,batch:cols[3]||null,status:cols[4]||'Active'};
    });
    try {
      const r=await api('/api/admin-portal/students/bulk-import',{method:'POST',body:JSON.stringify({rows,institution_id:user?.institution_id||bulkInstitution||null})});
      setBulk(''); await load(); changed(`Imported ${r.created_count} student(s); skipped ${r.skipped_count}.`);
      if(r.skipped_count) setError(r.skipped.map(x=>`Row ${x.row}: ${x.reason}`).join(' | '));
    } catch(e) {setError(e.message);}
  }
  async function uploadDocument(e) {
    e.preventDefault(); setError('');
    if(!selected || !docFile){setError('Select a student and a document file.');return;}
    const data=new FormData(); data.append('document_type',docType); data.append('file',docFile);
    try {await apiUpload(`/api/admin-portal/students/${selected}/documents?document_type=${encodeURIComponent(docType)}`,data);setDocFile(null);e.target.reset();const d=await api(`/api/admin-portal/students/${selected}`);setDetail(d);changed('Student document uploaded.');}
    catch(e){setError(e.message);}
  }
  async function promote(e) {
    e.preventDefault(); setError('');
    try {await api(`/api/admin-portal/students/${promotion.student_id}/promote`,{method:'POST',body:JSON.stringify(promotion)});await load();setSelected(promotion.student_id);changed('Student academic mapping / promotion saved.');}
    catch(e){setError(e.message);}
  }
  async function setStatus(student) {
    try {await api(`/api/admin-portal/students/${student.id}`,{method:'PATCH',body:JSON.stringify({status:statusValue})});await load();changed(`Status updated for ${student.student_no}.`);}
    catch(e){setError(e.message);}
  }
  async function saveStudentEdit(e){
    e.preventDefault();setError('');
    try{await api(`/api/admin-portal/students/${selected}`,{method:'PATCH',body:JSON.stringify(editForm)});await load();const d=await api(`/api/admin-portal/students/${selected}`);setDetail(d);changed('Student master record updated.');}
    catch(e){setError(e.message);}
  }
  async function downloadDocument(row){
    try{const blob=await apiDownload(`/api/admin-portal/documents/${row.id}/download`);const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download=row.original_name;a.click();URL.revokeObjectURL(url);}
    catch(e){setError(e.message);}
  }
  async function createAccount(e) {
    e.preventDefault();setError('');
    try {const r=await api(`/api/admin-portal/students/${selected}/portal-account`,{method:'POST',body:JSON.stringify(account)});setAccount({username:'',email:'',password:''});changed(`Student portal account created: ${r.username}`);}
    catch(e){setError(e.message);}
  }
  const showList=['students','status','course-batch'].includes(mode);
  const selectedInstitutionId = form.institution_id || user?.institution_id || '';
  const availableCourses = masters.courses.filter(x => !selectedInstitutionId || Number(x.institution_id) === Number(selectedInstitutionId));
  const selectedCourse = availableCourses.find(x => x.name === form.course);
  const availableBatches = masters.batches.filter(x =>
    (!selectedInstitutionId || Number(x.institution_id) === Number(selectedInstitutionId)) &&
    (!form.course || !selectedCourse || !x.course_id || Number(x.course_id) === Number(selectedCourse.id))
  );
  const selectedStudent=students.find(x=>String(x.id)===String(selected));
  return <>
    <div className="page-header"><div><div className="eyebrow">STUDENT ADMINISTRATION</div><h1>{({admission:'Student Admission',students:'Student Master','bulk-import':'Student Bulk Import',documents:'Student Document Management','course-batch':'Course & Batch Mapping','academic-year':'Academic Year Mapping',semester:'Semester / Year Mapping',promotion:'Student Promotion',status:'Student Status Management'})[mode]}</h1><p>Maintain institution student records and academic information.</p></div><span className="live-pill"><i/> Institution data</span></div>
    <Error value={error}/>
    {mode==='admission'&&<Panel title="New student admission" subtitle="Create a student master record and optional contact details."><form className="admin-form-grid" onSubmit={admit}>
      <Field label="Institution *"><select className="institution-course-select" required value={form.institution_id||''} disabled={Boolean(user?.institution_id)} onChange={e=>setForm(old=>({...old,institution_id:e.target.value,course:'',batch:''}))}><option value="">Select institution</option>{masters.institutions.map(institution=><option key={institution.id} value={institution.id}>{[institution.code,institution.name].filter(Boolean).join(' · ')}</option>)}</select></Field>
      <Field label="Student number *"><input required value={form.student_no} onChange={e=>set('student_no',e.target.value)} placeholder="NCP2026001"/></Field>
      <Field label="Full name *"><input required value={form.full_name} onChange={e=>set('full_name',e.target.value)} placeholder="Student full name"/></Field>
      <Field label="Course"><select className="institution-course-select" value={form.course} onChange={e=>set('course',e.target.value)}><option value="">Select course</option>{availableCourses.map(x=><option key={x.id} value={x.name}>{x.code ? `${x.code} · ` : ''}{x.name}</option>)}</select></Field>
      <Field label="Batch"><select value={form.batch} onChange={e=>set('batch',e.target.value)}><option value="">Select batch</option>{availableBatches.map(x=><option key={x.id} value={x.label}>{x.label}</option>)}</select></Field>
      <Field label="Admission date"><input type="date" value={form.admission_date} onChange={e=>set('admission_date',e.target.value)}/></Field>
      <Field label="Initial status"><select value={form.status} onChange={e=>set('status',e.target.value)}><option>Active</option><option>Inactive</option><option>On Hold</option></select></Field>
      <Field label="Email"><input type="email" value={form.email} onChange={e=>set('email',e.target.value)}/></Field>
      <Field label="Phone"><input value={form.phone} onChange={e=>set('phone',e.target.value)}/></Field>
      <Field label="Guardian name"><input value={form.guardian_name} onChange={e=>set('guardian_name',e.target.value)}/></Field>
      <Field label="Guardian phone"><input value={form.guardian_phone} onChange={e=>set('guardian_phone',e.target.value)}/></Field>
      <Field label="Address" wide><textarea rows="3" value={form.address} onChange={e=>set('address',e.target.value)}/></Field>
      <div className="admin-form-actions"><button className="primary-btn save-btn" type="submit"><Plus size={15}/> Save admission</button></div>
    </form></Panel>}
    {showList&&<Panel title={mode==='status'?'Student status register':mode==='course-batch'?'Student course and batch mapping':'Student master'} subtitle="Search student records for this institution." actions={<span className="admin-muted">{filtered.length} records</span>}>
      <div className="admin-toolbar"><div className="search-box"><Search size={15}/><input value={search} onChange={e=>setSearch(e.target.value)} placeholder="Search student number, name, course…"/></div><button className="secondary-btn" onClick={load}><RefreshCw size={14}/> Refresh</button></div>
      <Table columns={[
        {key:'student_no',label:'STUDENT ID'},{key:'full_name',label:'STUDENT'},{key:'institution_name',label:'INSTITUTION'},
        {key:'course',label:'COURSE'},{key:'batch',label:'BATCH'},
        {key:'status',label:'STATUS',render:r=><span className={`admin-status ${r.status==='Active'?'active':''}`}>{r.status}</span>},
        {key:'action',label:'ACTION',render:r=><button className="admin-link" onClick={()=>setSelected(String(r.id))}>{mode==='status'?'Update status':'View / edit'}</button>}
      ]} rows={filtered}/>
      {mode==='status'&&selectedStudent&&<div className="admin-inline-editor"><b>Update {selectedStudent.student_no} – {selectedStudent.full_name}</b><select value={statusValue} onChange={e=>setStatusValue(e.target.value)}><option>Active</option><option>Inactive</option><option>On Hold</option><option>Graduated</option><option>Transferred</option></select><button className="primary-btn save-btn" onClick={()=>setStatus(selectedStudent)}>Save status</button></div>}
      {selectedStudent&&mode!=='status'&&<div className="admin-selected-note">Selected: <b>{selectedStudent.student_no}</b> · {selectedStudent.full_name} <button className="admin-link" onClick={()=>setSelected('')}>Clear</button></div>}
    </Panel>}
    {mode==='bulk-import'&&<Panel title="Bulk student import" subtitle="Paste CSV rows in this order: student_no, full_name, course, batch, status. The first row may be a header."><form className="admin-form-grid" onSubmit={e=>{e.preventDefault();const text=bulk.split(/\r?\n/);const first=text[0]?.toLowerCase()||'';if(first.includes('student')&&first.includes('name'))setBulk(text.slice(1).join('\n'));else importRows(e);}}>
      <Field label="Institution *"><select className="institution-course-select" required value={user?.institution_id||bulkInstitution} disabled={Boolean(user?.institution_id)} onChange={e=>setBulkInstitution(e.target.value)}><option value="">Select institution</option>{masters.institutions.map(institution=><option key={institution.id} value={institution.id}>{[institution.code,institution.name].filter(Boolean).join(' · ')}</option>)}</select></Field>
      <Field label="CSV data" wide><textarea rows="10" value={bulk} onChange={e=>setBulk(e.target.value)} placeholder={"NCP2026001,Ananya Das,B.Pharm,2026,Active\nNCP2026002,Rahul Nair,D.Pharm,2026,Active"}/></Field>
      <div className="admin-form-actions"><button className="primary-btn" type="button" onClick={importRows}><Upload size={15}/> Import students</button></div>
    </form></Panel>}
    {mode==='documents'&&<><Panel title="Student documents" subtitle="Select a student and upload PDF, JPG, PNG or DOCX records (maximum 10 MB)."><div className="admin-toolbar"><select className="filter-select" value={selected} onChange={e=>setSelected(e.target.value)}><option value="">Select student</option>{students.map(s=><option value={s.id} key={s.id}>{s.student_no} · {s.full_name}</option>)}</select></div>
      <form className="admin-form-grid" onSubmit={uploadDocument}><Field label="Document type"><select value={docType} onChange={e=>setDocType(e.target.value)}><option>Aadhaar / ID Proof</option><option>Photo</option><option>Transfer Certificate</option><option>Marksheet</option><option>Admission Form</option><option>Other</option></select></Field><Field label="Choose file"><input type="file" accept=".pdf,.jpg,.jpeg,.png,.docx" onChange={e=>setDocFile(e.target.files?.[0]||null)}/></Field><div className="admin-form-actions"><button className="primary-btn" type="submit" disabled={!selected||!docFile}><Upload size={15}/> Upload document</button></div></form>
    </Panel>{detail&&<Panel title={`Documents · ${detail.student?.student_no}`}><Table columns={[{key:'document_type',label:'TYPE'},{key:'original_name',label:'FILE NAME'},{key:'size_bytes',label:'SIZE',render:r=>`${(r.size_bytes/1024).toFixed(1)} KB`},{key:'uploaded_at',label:'UPLOADED'},{key:'download',label:'ACTION',render:r=><button className="admin-link" onClick={()=>downloadDocument(r)}>Download</button>}]} rows={detail.documents}/></Panel>}</>}
    {['course-batch','academic-year','semester'].includes(mode)&&<><Panel title={mode==='course-batch'?'Available courses and batches':mode==='academic-year'?'Academic year master':'Semester / year master'} subtitle="These master records are maintained by Super Admin; Institution Admin maps students to them."><Table columns={mode==='course-batch'?[{key:'code',label:'COURSE CODE'},{key:'name',label:'COURSE'},{key:'programme_type',label:'TYPE'},{key:'duration_years',label:'DURATION',render:r=>`${r.duration_years} years`},{key:'is_active',label:'ACTIVE',render:r=>r.is_active?'Yes':'No'}]:mode==='academic-year'?[{key:'label',label:'ACADEMIC YEAR'},{key:'start_date',label:'START DATE'},{key:'end_date',label:'END DATE'},{key:'is_current',label:'CURRENT',render:r=>r.is_current?'Yes':'No'}]:[{key:'label',label:'SEMESTER / YEAR'},{key:'sequence',label:'SEQUENCE'},{key:'course_id',label:'COURSE ID'}]} rows={mode==='course-batch'?masters.courses.concat(masters.batches.map(x=>({...x,code:'—',name:x.label,programme_type:'Batch',duration_years:'—'}))):mode==='academic-year'?masters.academic_years:masters.semesters}/></Panel></>}
    {mode==='promotion'&&<><Panel title="Student academic mapping / promotion" subtitle="Record the student's academic year, course, batch and semester progression."><form className="admin-form-grid" onSubmit={promote}>
      <Field label="Student *"><select required value={promotion.student_id} onChange={e=>setPromotion({...promotion,student_id:e.target.value})}><option value="">Select student</option>{students.map(s=><option key={s.id} value={s.id}>{s.student_no} · {s.full_name}</option>)}</select></Field>
      <Field label="Academic year"><select value={promotion.academic_year_id} onChange={e=>setPromotion({...promotion,academic_year_id:e.target.value})}><option value="">Select year</option>{masters.academic_years.map(x=><option key={x.id} value={x.id}>{x.label}</option>)}</select></Field>
      <Field label="Course"><select className="institution-course-select" value={promotion.course_id} onChange={e=>setPromotion({...promotion,course_id:e.target.value})}><option value="">Keep current course</option>{masters.courses.map(x=><option key={x.id} value={x.id}>{x.name}</option>)}</select></Field>
      <Field label="Batch"><select value={promotion.batch_id} onChange={e=>setPromotion({...promotion,batch_id:e.target.value})}><option value="">Keep current batch</option>{masters.batches.map(x=><option key={x.id} value={x.id}>{x.label}</option>)}</select></Field>
      <Field label="Semester / year"><select value={promotion.semester_id} onChange={e=>setPromotion({...promotion,semester_id:e.target.value})}><option value="">Select semester</option>{masters.semesters.map(x=><option key={x.id} value={x.id}>{x.label}</option>)}</select></Field>
      <Field label="Effective date"><input type="date" value={promotion.effective_date} onChange={e=>setPromotion({...promotion,effective_date:e.target.value})}/></Field>
      <Field label="Remarks" wide><textarea rows="3" value={promotion.remarks} onChange={e=>setPromotion({...promotion,remarks:e.target.value})}/></Field>
      <div className="admin-form-actions"><button className="primary-btn save-btn" type="submit" disabled={!promotion.student_id}><ArrowUpRight size={15}/> Save academic progression</button></div>
    </form></Panel><Panel title="Academic progression history" subtitle="Choose a student to inspect recorded promotion history."><div className="admin-toolbar"><select className="filter-select" value={selected} onChange={e=>setSelected(e.target.value)}><option value="">Select student</option>{students.map(s=><option value={s.id} key={s.id}>{s.student_no} · {s.full_name}</option>)}</select></div><Table columns={[{key:'effective_date',label:'EFFECTIVE DATE'},{key:'course_label',label:'COURSE'},{key:'batch_label',label:'BATCH'},{key:'semester_label',label:'SEMESTER'},{key:'remarks',label:'REMARKS'}]} rows={detail?.academic_history||[]}/></Panel></>}
    {selectedStudent&&mode==='students'&&<><Panel title={`Student profile · ${selectedStudent.student_no}`} subtitle="Edit the student master and contact details."><form className="admin-form-grid" onSubmit={saveStudentEdit}>
      <Field label="Student number"><input required value={editForm.student_no} onChange={e=>setEditForm({...editForm,student_no:e.target.value})}/></Field>
      <Field label="Full name"><input required value={editForm.full_name} onChange={e=>setEditForm({...editForm,full_name:e.target.value})}/></Field>
      <Field label="Course"><input value={editForm.course} onChange={e=>setEditForm({...editForm,course:e.target.value})}/></Field>
      <Field label="Batch"><input value={editForm.batch} onChange={e=>setEditForm({...editForm,batch:e.target.value})}/></Field>
      <Field label="Status"><select value={editForm.status} onChange={e=>setEditForm({...editForm,status:e.target.value})}><option>Active</option><option>Inactive</option><option>On Hold</option><option>Graduated</option><option>Transferred</option></select></Field>
      <Field label="Email"><input type="email" value={editForm.email} onChange={e=>setEditForm({...editForm,email:e.target.value})}/></Field>
      <Field label="Phone"><input value={editForm.phone} onChange={e=>setEditForm({...editForm,phone:e.target.value})}/></Field>
      <Field label="Guardian name"><input value={editForm.guardian_name} onChange={e=>setEditForm({...editForm,guardian_name:e.target.value})}/></Field>
      <Field label="Guardian phone"><input value={editForm.guardian_phone} onChange={e=>setEditForm({...editForm,guardian_phone:e.target.value})}/></Field>
      <Field label="Address" wide><textarea rows="2" value={editForm.address} onChange={e=>setEditForm({...editForm,address:e.target.value})}/></Field>
      <div className="admin-form-actions"><button className="primary-btn save-btn"><Save size={15}/> Save student details</button></div>
    </form></Panel><Panel title="Student Portal access" subtitle="Create a separate student login using the STUDENT role."><div className="admin-inline-editor"><form onSubmit={createAccount} className="admin-account-form"><input placeholder="Username" required value={account.username} onChange={e=>setAccount({...account,username:e.target.value})}/><input type="email" placeholder="Email" required value={account.email} onChange={e=>setAccount({...account,email:e.target.value})}/><input type="password" placeholder="Temporary password (8+ chars)" required minLength={8} value={account.password} onChange={e=>setAccount({...account,password:e.target.value})}/><button className="primary-btn">Create account</button></form></div></Panel></>}
  </>;
}
