import {localApi} from './localApi';
import {Button} from '../../packages/ui/src/primitives';
import {useConfirmation} from '../../packages/ui/src/confirm';
import React, { useEffect, useRef, useState } from 'react';
import {OperationProgress} from '../../packages/ui/src/components';
import {adaptJob} from '../../packages/contracts/src/contracts';

type Job = {id:string; kind:string; state:string; progress?:number; done?:number; total?:number; error?:string};
async function read<T>(path:string):Promise<T> { const response=await localApi(path,{cache:'no-store'}); if(!response.ok) throw new Error(`${path}: ${response.status}`); return response.json(); }
async function write<T>(path:string, method:string, body?:unknown):Promise<T> {
  const session=await read<{csrf_token:string}>('/api/session');
  const response=await localApi(path,{method,cache:'no-store',headers:{'Content-Type':'application/json','X-CSRF-Token':session.csrf_token},body:body===undefined?undefined:JSON.stringify(body)});
  if(!response.ok) {let detail=`Request failed (${response.status})`;try {detail=(await response.json()).detail||detail;}catch {/* empty */}throw new Error(detail);}
  if(response.status===204)return {} as T;
  return response.json();
}

export function IndexControl({onComplete}:{onComplete?:()=>void}={}){
  const confirmAction = useConfirmation();
const [job,setJob]=useState<Job|null>(null),[notice,setNotice]=useState('');
  useEffect(()=>{if(!job||['done','completed','cancelled','error','failed'].includes(job.state.toLowerCase()))return;const timer=window.setInterval(()=>read<Job>(`/api/jobs/${encodeURIComponent(job.id)}`).then(setJob).catch(x=>setNotice(String(x))),1000);return()=>window.clearInterval(timer);},[job?.id,job?.state]);
  const completion=useRef(onComplete);completion.current=onComplete;
  const notified=useRef<string|null>(null);
  useEffect(()=>{if(job&&['done','completed'].includes(job.state.toLowerCase())&&notified.current!==job.id){notified.current=job.id;completion.current?.();}},[job?.id,job?.state]);
  let operation;try{if(job)operation=adaptJob(job);}catch{/* Unknown states remain visible, never successful. */}
  return <section className="panel index-control"><h2>Catalog maintenance</h2><p>Update the search index after files change.</p><Button onClick={async()=>{if(!(await confirmAction("Reindex now", 'Reindex local SSD files now?')))return;try{setJob(await write<Job>('/api/jobs/index','POST',{confirm:true}));}catch(x){setNotice(String(x));}}}>Reindex now</Button>
    {operation&&<OperationProgress operation={operation} onCancel={()=>{void write<Job>(`/api/jobs/${encodeURIComponent(job!.id)}/cancel`,'POST',{}).then(setJob).catch(x=>setNotice(String(x)));}}/>}
    {job&&<p role="status">{job.done??0}{job.total!=null?` / ${job.total}`:''} records processed</p>}
    {job&&!operation&&<p role="alert">Unrecognized operation state. Refresh the catalog status before continuing.</p>}
    {notice&&<p role="alert">{notice}</p>}</section>;
}
