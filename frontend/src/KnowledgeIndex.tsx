import React, {useEffect, useState} from 'react';
import {Button, SearchInput} from '../../packages/ui/src/primitives';
import {Dropdown} from '../../packages/ui/src/Dropdown';
import {localApi} from './localApi';
import './knowledge-index.css';

const access = {reader:'Reader required',server:'Local server',download:'Download available',referral:'Provider catalog',review:'Availability unclear'};
type Library = {id:string;name:string;provider:string;subject:string;category:string;kind:string;
  format:string;finding:string;source_url:string;researched_on:string;access:keyof typeof access;status:string};
type Snapshot = {version:string;origin:string;categories:{id:string;name:string}[];libraries:Library[]};
type Preview = {sha256:string;version:string;count:number;newer:boolean;generated_at:string};
const endpoint='/api/knowledge-index';
const normalize=(s:string)=>s.normalize('NFKD').replace(/\p{M}/gu,'').toLowerCase();
function matches(data:Snapshot,q:string){
  const terms=normalize(q.trim()).split(/\s+/);
  return data.libraries.filter(l=>{
    const hay=normalize([l.name,l.provider,l.subject,l.kind,l.finding,l.format,access[l.access],l.id].join(' '));
    return terms.every(term=>hay.includes(term));
  }).sort((a,b)=>a.name.localeCompare(b.name));
}

function useSnapshot(){
  const [data,setData]=useState<Snapshot>();
  const [error,setError]=useState('');
  const [retry,reload]=useState(0);
  useEffect(()=>{
    const controller=new AbortController();
    setError('');
    void localApi(endpoint,{cache:'no-store',signal:controller.signal}).then(async r=>{
      if(!r.ok)throw Error();
      const value=await r.json();
      if(!controller.signal.aborted)setData(value);
    }).catch(()=>{if(!controller.signal.aborted)setError('Knowledge Index unavailable. Check the drive and reopen Offline Kit.');});
    return ()=>controller.abort();
  },[retry]);
  return {data,setData,error,retry:()=>reload(n=>n+1)};
}

function Profile({item:l}:{item:Library}){
  return <article className="oki-card">
    <small>{l.subject}</small><h3>{l.name}</h3>
    <p>{l.finding}</p><div className="oki-meta">{access[l.access]} · {l.format}</div>
    <details><summary>Provider details</summary>
      <p>{l.provider} · {l.kind}</p>
      <p>{l.status==='reviewed'?'Editorially reviewed':'Discovery listing'} · Researched {l.researched_on}</p>
      <p>{l.source_url}</p>
      <a href={l.source_url} rel="noreferrer noopener" target="_blank">Visit provider (online) ↗</a>
    </details>
  </article>;
}

export function KnowledgeMatches({query}:{query:string}){
  const {data}=useSnapshot();
  const [limit,setLimit]=useState(6);
  if(!data)return null;
  const items=matches(data,query);
  if(!items.length)return null;
  return <details className="oki-results panel"><summary>Knowledge Index · {items.length} {items.length===1?'matching library':'matching libraries'}</summary>
    <p>Directory profiles only. Browse all matches in Library → Knowledge Index.</p>
    <div className="oki-grid">{items.slice(0,limit).map(l=><Profile item={l} key={l.id}/>)}</div>
    {items.length>limit&&<Button onClick={()=>setLimit(limit+12)}>Show more matches</Button>}
  </details>;
}

function Update({onInstalled}:{onInstalled:(data:Snapshot)=>void}){
  const [preview,setPreview]=useState<Preview>();
  const [file,setFile]=useState<File>();
  const [busy,setBusy]=useState(false);
  const [message,setMessage]=useState('');
  async function send(zip:File,confirmed?:Preview){
    setMessage('');setBusy(true);
    try{
      if(zip.size>16*1024*1024)throw Error('Choose a ZIP up to 16 MiB.');
      const session=await localApi('/api/session',{cache:'no-store'});
      if(!session.ok)throw Error('Reopen Offline Kit to start a new session.');
      const response=await localApi(endpoint+(confirmed?'/apply':'/preview'),{method:'POST',body:zip,
        headers:{'Content-Type':'application/zip','X-CSRF-Token':(await session.json()).csrf_token,
          ...(confirmed?{'X-Catalog-SHA256':confirmed.sha256}:{})}});
      const result=await response.json();
      if(!response.ok)throw Error(result.detail||'Unable to check this ZIP.');
      if(confirmed){
        onInstalled(result);setPreview(undefined);setFile(undefined);setMessage('Installed version '+result.version+'.');
      }else{setFile(zip);setPreview(result);}
    }catch(e){setMessage(e instanceof Error?e.message:'Could not read the release.');}
    finally{setBusy(false);}
  }
  return <details className="oki-update"><summary>Update catalog</summary>
    <p>Choose an Offlink release ZIP from this device. Only directory metadata is installed.</p>
    <input type="file" accept=".zip" aria-label="Offlink release ZIP" disabled={busy} onChange={e=>{
      const zip=e.target.files?.[0];e.target.value='';setPreview(undefined);setFile(undefined);
      if(zip)void send(zip);
    }}/>
    {preview&&file&&<div><p><strong>Version {preview.version}</strong> · {preview.count} libraries · {preview.generated_at.slice(0,10)}</p>
      {preview.newer?<><p>File checks passed. Compare the ZIP SHA-256 with a trusted copy before installing.</p>
      <code>{preview.sha256}</code><Button variant="primary" disabled={busy} onClick={()=>void send(file,preview)}>Install version {preview.version}</Button></>:<p>This release is not newer than your current catalog.</p>}
      <Button disabled={busy} onClick={()=>{setPreview(undefined);setFile(undefined);}}>Cancel</Button>
    </div>}
    <p role="status">{busy?'Checking release…':message}</p>
  </details>;
}

export function KnowledgeIndex({back}:{back:()=>void}){
  const {data,error,retry,setData}=useSnapshot();
  const [q,setQ]=useState(''),[subject,setSubject]=useState(''),[route,setRoute]=useState(''),[kind,setKind]=useState('');
  const [limit,setLimit]=useState(12);
  const reset=()=>{setQ('');setSubject('');setRoute('');setKind('');setLimit(12);};
  const rows=data?matches(data,q).filter(l=>(!subject||subject===l.category)&&(!route||route===l.access)&&(!kind||kind===l.kind)):[];
  return <section className="oki-view">
    <Button variant="quiet" onClick={back}>← Back to Library</Button>
    <header className="oki-head"><h1 id="view-title" tabIndex={-1}>Knowledge Index</h1>
      <p>Find libraries and explore their access options offline. Provider sites and downloads require a connection.</p>
      {data&&<strong>Version {data.version} · {data.libraries.length} libraries · {data.categories.length} subjects</strong>}
    </header>
    {error?<p role="alert">{error} <Button onClick={retry}>Retry</Button></p>:!data?<p role="status">Reading the local catalog…</p>:<>
      {data.origin==='recovery'&&<p role="alert">The installed copy failed validation. Showing the bundled directory.</p>}
      <Update onInstalled={next=>{reset();setData(next);}}/>
      <div className="oki-tools">
        <SearchInput aria-label="Search the Knowledge Index" placeholder="Search names, topics or formats" maxLength={200} value={q} onChange={e=>{setQ(e.target.value);setLimit(12);}}/>
        <Dropdown aria-label="Subject" value={subject} onChange={e=>{setSubject(e.target.value);setLimit(12);}}><option value="">All subjects</option>
          {data.categories.map(c=><option key={c.id} value={c.id}>{c.name}</option>)}</Dropdown>
        <Dropdown aria-label="Access method" value={route} onChange={e=>{setRoute(e.target.value);setLimit(12);}}><option value="">All access methods</option>
          {Object.entries(access).map(([id,label])=><option key={id} value={id}>{label}</option>)}</Dropdown>
        <Dropdown aria-label="Library type" value={kind} onChange={e=>{setKind(e.target.value);setLimit(12);}}><option value="">All types</option>
          {['Collection','Dataset','Directory','Platform'].map(t=><option key={t} value={t.toLowerCase()}>{t}</option>)}</Dropdown>
        <Button onClick={reset}>Reset</Button>
      </div>
      <h2 aria-live="polite">{rows.length===1?'1 library':rows.length+' libraries'}</h2>
      {!rows.length&&<p>Try fewer search terms or reset the filters.</p>}
      <div className="oki-grid">{rows.slice(0,limit).map(l=><Profile key={l.id} item={l}/>)}</div>
      {rows.length>limit&&<Button onClick={()=>setLimit(limit+12)}>Show more libraries</Button>}
    </>}
  </section>;
}
