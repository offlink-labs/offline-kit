import React,{useState} from 'react';
import {createRoot} from 'react-dom/client';
import '../../packages/ui/src/tokens.css';
import '../../packages/ui/src/components.css';
import './style.css';
import {Button,ContentCard,FilterChip,SearchField,Surface} from '../../packages/ui/src/primitives';
import {Badge,CapabilityStatus,Confirmation,OperationProgress,ProvenanceDetails,StatePanel} from '../../packages/ui/src/components';
import {stateMessages,type StateCode} from '../../packages/ui/src/presentation';
import {applyPreferences,type Presentation} from '../../packages/ui/src/preferences';
import type {Capability,Operation} from '../../packages/contracts/src/contracts';
const capability:Capability={contract_version:1,target:{library_id:'br01',item_id:'notes',revision:'1'},action:'read',locations:['ssd'],access:'readable',reader:'supported',copy_state:'absent'};
function Review(){
  const [prefs,setPrefs]=useState<Presentation>({version:1,theme:'light',textSize:100,motion:'system'});
  const [query,setQuery]=useState(''),[searched,setSearched]=useState(''),[selected,setSelected]=useState(false);
  const [state,setState]=useState<StateCode>('empty'),[source,setSource]=useState(true),[notice,setNotice]=useState('');
  const [open,setOpen]=useState(false),[busy,setBusy]=useState(false),[error,setError]=useState('');
  const [operationState,setOperationState]=useState<Operation['state']>('running'),[known,setKnown]=useState(true);
  function update(next:Presentation){setPrefs(next);applyPreferences(next);}
  const cap:Capability={...capability,access:source?'readable':'unavailable'};
  const operation:Operation={contract_version:1,id:'review-operation',kind:'copy',destination:'phone',state:operationState,can_cancel:operationState==='running',done_bytes:operationState==='completed'?80:24,...(known?{total_bytes:80}:{}),...(operationState==='completed'?{verified:true}:{}),...(operationState==='cancelled'?{error:{code:'cancelled',retryable:true,recovery:'retry' as const}}:{}),...(operationState==='failed'?{error:{code:'integrity_failed',retryable:true,recovery:'retry' as const}}:{})};
  return <main><header><p className="eyebrow">OFFLINK / BR-01</p><h1>Shared foundations.</h1><p>Production React components. Synthetic states. Screen migration awaits review.</p></header>
    <section className="controls" aria-label="Review appearance"><label>Theme<select aria-label="Theme" value={prefs.theme} onChange={e=>update({...prefs,theme:e.target.value as Presentation['theme']})}><option value="light">Light</option><option value="dark">Dark</option><option value="contrast">High contrast</option></select></label>
      <label>Text size<select aria-label="Text size" value={prefs.textSize} onChange={e=>update({...prefs,textSize:Number(e.target.value) as Presentation['textSize']})}>{[100,125,150,200].map(v=><option key={v} value={v}>{v}%</option>)}</select></label>
      <label>Motion<select aria-label="Motion" value={prefs.motion} onChange={e=>update({...prefs,motion:e.target.value as Presentation['motion']})}><option value="system">System</option><option value="reduce">Reduce</option></select></label></section>
    <p className="note">Review appearance is session-only. No user data, downloads, or settings storage are accessed.</p>
    <Surface tone="tint" aria-label="Supporting surface"><p className="eyebrow">APPROVED DIRECTION / V0.3</p><h2>Your world. Available offline.</h2><p>Pale green supports the composition. Readiness and success keep their own explicit states.</p><Button variant="signature" onClick={()=>setNotice('Signature activated')}>Explore the library</Button></Surface>
    <section aria-label="Signature states"><h2>Signature actions</h2><div className="ui-actions"><Button variant="signature" onClick={()=>setNotice('Signature activated')}>Continue to your library</Button><Button variant="signature" disabled>Source unavailable</Button><Button variant="signature" busy busyLabel="Preparing library…">Continue</Button><Button variant="signature">A longer action label that can wrap comfortably</Button></div><p className="note">One target, one accessible name. Source unavailable is disabled; Preparing library is a synthetic busy state.</p></section>
    <section aria-label="Button states"><h2>Actions</h2><p>Hover, press and Tab through the controls to review native states.</p><div className="ui-actions">
      <Button variant="primary" onClick={()=>setNotice('Primary activated')}>Primary action</Button><Button onClick={()=>setNotice('Secondary activated')}>Secondary action</Button>
      <Button variant="quiet" onClick={()=>setNotice('Quiet activated')}>Quiet action</Button><Button variant="destructive" onClick={()=>setNotice('Destructive example only')}>Destructive action</Button>
      <Button disabled>Unavailable action</Button><Button busy busyLabel="Opening…" onClick={()=>setNotice('ERROR: busy activated')}>Open</Button></div>
      <p className="note">Unavailable action: source disconnected. Opening: busy example, duplicate activation blocked.</p>
      <div className="ui-actions"><FilterChip selected={selected} onClick={()=>setSelected(v=>!v)}>Documents</FilterChip><FilterChip selected disabled>Disabled selected filter</FilterChip></div></section>
    <section aria-label="Search and content"><h2>Discovery</h2><SearchField label="Search fixture titles" value={query} onChange={setQuery} onSearch={setSearched} description="Synthetic title search only. No online fallback."/>
      {searched&&<p role="status">Submitted locally: {searched}</p>}
      <Button onClick={()=>setSource(v=>!v)}>{source?'Disconnect fixture source':'Reconnect fixture source'}</Button>
      <div className="cards"><ContentCard title="Field notes" metadata="TXT · 24 KB · Synthetic fixture" capability={cap} onInspect={()=>setNotice('Field notes selected; no file opened')}/>
      <ContentCard title="Workshop handbook" metadata="PDF · Synthetic fixture" capability={{...capability,reader:'app_needed'}} onInspect={()=>setNotice('Reader setup required')}/></div>
      <CapabilityStatus capability={cap} onRecover={()=>setSource(true)}/></section>
    <section aria-label="Feedback states"><h2>Feedback &amp; provenance</h2><div className="ui-actions"><Badge label="Ready offline" tone="ready"/><Badge label="App needed" tone="warning"/><Badge label="Integrity failure" tone="danger"/><Badge label="On SSD"/></div>
      <label>State example<select aria-label="State example" value={state} onChange={e=>setState(e.target.value as StateCode)}>{Object.keys(stateMessages).map(s=><option key={s}>{s}</option>)}</select></label>
      <StatePanel code={state} actionLabel="Review details" onAction={()=>setNotice(`Review ${state}`)}/>
      <ProvenanceDetails value={{source:'Synthetic BR-01 fixture',path:'library/fixtures/notes.txt'}}/></section>
    <section aria-label="Operation states"><h2>Operations</h2><div className="controls"><label>Operation state<select aria-label="Operation state" value={operationState} onChange={e=>setOperationState(e.target.value as Operation['state'])}>{['queued','running','verifying','completed','cancelled','failed'].map(s=><option key={s}>{s}</option>)}</select></label>
      <label>Byte total<select aria-label="Byte total" value={String(known)} onChange={e=>setKnown(e.target.value==='true')}><option value="true">Known</option><option value="false">Unknown</option></select></label></div>
      <OperationProgress operation={operation} onCancel={()=>setOperationState('cancelled')} onRecover={()=>setOperationState('running')}/></section>
    <section><h2>Confirmations</h2><Button variant="destructive" onClick={()=>{setOpen(true);setError('');setBusy(false);}}>Preview clear activity</Button>
      <Confirmation open={open} title="Clear recent activity?" description="Synthetic preview only. Source content is unaffected." affected={['Three recent-item references']} confirmLabel="Confirm preview" busy={busy} error={error} onCancel={()=>setOpen(false)} onConfirm={()=>setBusy(true)}/>

      <p className="note">Confirmation enters a busy state. The review harness resolves it to failure after 1 second; no real operation runs.</p></section>
    <p role="status" className="notice">{notice}</p>
    <BusyResolver active={busy&&open} resolve={()=>{setBusy(false);setError('Preview failed. Nothing was changed. Retry or cancel.');}}/>
  </main>;
}
function BusyResolver({active,resolve}:{active:boolean;resolve:()=>void}){React.useEffect(()=>{if(!active)return;const id=setTimeout(resolve,1000);return()=>clearTimeout(id);},[active]);return null;}
createRoot(document.getElementById('root')!).render(<Review/>);
