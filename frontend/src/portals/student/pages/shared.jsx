import React, { useEffect, useState } from 'react';
import { api } from '../../../shared/api/client';
import { CircleAlert, FileText } from 'lucide-react';

export const money = v => new Intl.NumberFormat('en-IN',{style:'currency',currency:'INR',maximumFractionDigits:0}).format(Number(v||0));
export const dateText = v => v ? new Date(`${v}`.slice(0,10)+'T00:00:00').toLocaleDateString('en-IN',{day:'2-digit',month:'short',year:'numeric'}) : '—';
export const statusClass = v => ['paid','success','present','approved','verified','published','resolved'].includes(String(v||'').toLowerCase())?'good':['pending','open','under review','unpaid'].includes(String(v||'').toLowerCase())?'warn':['absent','rejected','failed','overdue'].includes(String(v||'').toLowerCase())?'bad':'info';
export function PageHeader({title,subtitle,action}){return <div className="page-header student-page-header"><div><div className="eyebrow">STUDENT PORTAL</div><h1>{title}</h1><p>{subtitle}</p></div>{action&&<div className="header-actions">{action}</div>}</div>}
export function Panel({title,children,action}){return <section className="panel student-panel"><div className="panel-head"><h3>{title}</h3>{action}</div>{children}</section>}
export function Empty({text='No records available yet.'}){return <div className="student-empty"><FileText size={23}/><span>{text}</span></div>}
export function Table({columns,rows,empty}){return <div className="table-wrap"><table className="data-table"><thead><tr>{columns.map(c=><th key={c.key}>{c.label}</th>)}</tr></thead><tbody>{rows.length?rows.map((r,i)=><tr key={r.id||i}>{columns.map(c=><td key={c.key}>{c.render?c.render(r):r[c.key]??'—'}</td>)}</tr>):<tr><td colSpan={columns.length}><Empty text={empty}/></td></tr>}</tbody></table></div>}
export function Stat({label,value,hint,icon:Icon}){return <div className="stat-card student-stat"><div className="student-stat-top"><span>{label}</span><Icon size={17}/></div><div className="stat-value">{value}</div>{hint&&<div className="stat-hint">{hint}</div>}</div>}
export function useLoad(path,refresh){const [data,setData]=useState(null),[error,setError]=useState(''),[loading,setLoading]=useState(true);useEffect(()=>{setLoading(true);api(path).then(x=>{setData(x);setError('')}).catch(e=>setError(e.message)).finally(()=>setLoading(false))},[path,refresh]);return {data,error,loading,setData};}
export function ErrorLine({error}){return error?<div className="student-error"><CircleAlert size={15}/>{error}</div>:null}
