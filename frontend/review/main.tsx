import React,{useEffect,useState} from 'react';
import {createRoot} from 'react-dom/client';
import '../src/style.css';
import '../../packages/ui/src/components.css';
import './review.css';
import {Badge,CapabilityStatus,Confirmation,OperationProgress,PresentationSettings,ProvenanceDetails,StatePanel} from '../../packages/ui/src/components';
import {catalogProvenance,type StateCode,stateMessages} from '../../packages/ui/src/presentation';
import {applyPreferences,defaults,loadPreferences} from '../../packages/ui/src/preferences';
import {type Catalog,type Capability,type Operation,metadataSearch} from '../../packages/contracts/src/contracts';
import fixture from '../../docs/product/fixtures/alpha/catalog.json';

function Journey({platform}:{platform:'desktop'|'mobile'}) {
  const [query,setQuery]=useState(''),[source,setSource]=useState(''),[selected,setSelected]=useState<string|null>(null);
  const [unavailable,setUnavailable]=useState(false),[copyReady,setCopyReady]=useState(false);
  const [state,setState]=useState<StateCode|'ready'>('ready'),[confirm,setConfirm]=useState(false),[notice,setNotice]=useState('');
  const [cancelled,setCancelled]=useState(false);
  const [matches,setMatches]=useState<string[]>([]);
  const catalog=fixture as Catalog,item=catalog.items.find(i=>i.id===selected)||catalog.items[0];
  const capability:Capability={contract_version:1,target:{library_id:catalog.library_id,item_id:item.id,revision:item.revision},action:'read',
    locations:copyReady?['ssd','phone']:['ssd'],access:unavailable?(platform==='mobile'?'selection_required':'unavailable'):'readable',reader:'supported',copy_state:copyReady?'ready':'absent'};
  const operation:Operation={contract_version:1,id:`fixture-${platform}`,kind:platform==='desktop'?'download':'copy',destination:platform==='desktop'?'ssd':'phone',
    state:cancelled?'cancelled':'running',can_cancel:!cancelled,done_bytes:32,total_bytes:64,
    ...(cancelled?{error:{code:'cancelled',retryable:true,recovery:'retry' as const}}:{})};
  useEffect(()=>{let current=true;void metadataSearch([catalog],{contract_version:1,query}).then(result=>{if(current)setMatches(result.refs.map(ref=>ref.item_id));});return()=>{current=false;};},[query]);
  const filtered=catalog.items.filter(i=>(!source||i.source_kind===source)&&matches.includes(i.id));
  return <section className={`review-journey review-${platform}`} data-platform={platform} aria-label={`${platform} fixture journey`}>
    <header><h2>{platform==='desktop'?'Desktop layout':'Mobile layout'}</h2><Badge label="Synthetic review fixture"/></header>
    <label>Search fixture content<input value={query} onChange={e=>setQuery(e.target.value)}/></label>
    <label>Source kind<select value={source} onChange={e=>setSource(e.target.value)}><option value="">All sources</option><option value="personal">Personal files</option><option value="registered">Registered sources</option></select></label>
    <label>Review state<select value={state} onChange={e=>setState(e.target.value as StateCode|'ready')}><option value="ready">Ready</option>{Object.keys(stateMessages).map(code=><option key={code} value={code}>{code}</option>)}</select></label>
    {state!=='ready'&&<StatePanel code={state} actionLabel="Return to results" onAction={()=>setState('ready')}/>}
    <div className="ui-actions"><button className="ui-button" onClick={()=>setUnavailable(v=>!v)}>{unavailable?'Restore fixture source':'Simulate missing source'}</button>
    {platform==='mobile'&&<button className="ui-button" aria-pressed={copyReady} onClick={()=>setCopyReady(v=>!v)}>Fixture: verified phone copy</button>}</div>
    <CapabilityStatus capability={capability} onRecover={()=>setUnavailable(false)}/>
    {state==='ready'&&<><h3>Library</h3>{!filtered.length&&<StatePanel code="no_results"/>}<div className="review-results">{filtered.map(record=><button className="ui-button" key={record.id} aria-pressed={selected===record.id} onClick={()=>setSelected(record.id)}>{record.title}</button>)}</div></>}
    {selected&&<section aria-label="Selected item details"><h3>{item.title}</h3><ProvenanceDetails value={catalogProvenance(item)}/></section>}
    <section aria-label="Reader continuation boundary"><h3>Recently opened</h3><p>Native handoff and recent activity do not record a managed reading position. Reader resume needs UPI-03 / MOB-04.</p><button className="ui-button" disabled>Resume unavailable in this fixture</button></section>
    <OperationProgress operation={operation} onCancel={()=>setCancelled(true)} onRecover={()=>setCancelled(false)}/>
    <button className="ui-button ui-danger" onClick={()=>setConfirm(true)}>{platform==='desktop'?'Preview Delete memory':'Preview Remove device copy'}</button>
    <Confirmation open={confirm} title={platform==='desktop'?'Delete memory':'Remove device copy'} description="Fixture preview only. This review does not delete data. SSD source files remain."
      affected={platform==='desktop'?['Saved conversations and messages','Conversation-owned files','Recent items and activity']:['Selected phone copy (64 fixture bytes)']}
      confirmLabel="Confirm fixture preview" onCancel={()=>setConfirm(false)} onConfirm={()=>{setConfirm(false);setNotice('Fixture preview confirmed. No data was deleted.');}}/>
    {notice&&<p role="status">{notice}</p>}
    <StatePanel code="conflict" detail="This position refers to another content revision. Keep both candidates for review. State transfer is not implemented in this fixture."/>
    <p className="section-note">{platform==='desktop'?'Desktop extension: local AI, provisioning and native app setup.':'Desktop AI and provisioning are unavailable here. Mobile extensions require their own acceptance.'}</p>
  </section>;
}
function Review(){return <main className="review-main"><h1>Unified frontend foundation review</h1>
  <p>Fixture-only paired states. No content acquisition, file grants, storage copies, managed readers or state transfer. This page is excluded from the desktop production build.</p>
  <PresentationSettings/><div className="review-pair"><Journey platform="desktop"/><Journey platform="mobile"/></div></main>;}
try{applyPreferences(loadPreferences(window.localStorage));}catch{applyPreferences(defaults);}
createRoot(document.getElementById('root')!).render(<Review/>);
