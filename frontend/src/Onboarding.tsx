import {localApi} from './localApi';
import {useCallback, useEffect, useRef, useState} from 'react';
import {Button} from '../../packages/ui/src/primitives';
import type {CatalogIntent} from './Catalog';
import brandIcon from './assets/brand/offline-kit-icon.svg';
import './onboarding.css';

export type WalkthroughStep = 'read'|'search'|'source';
export type OnboardingEvidence = Partial<Record<WalkthroughStep,string>>;
type ProgressAction = WalkthroughStep|'skip'|'replay'|'finish';
export type OnboardingStatus = {
  enabled:boolean;kit_id?:string;version?:number;
  sample?:{status:string;readiness:{files_verified:boolean;reading_available:boolean;search_checked:boolean};welcome_item_id:number|null;packing_item_id:number|null;query:string};
  completed?:WalkthroughStep[];skipped?:boolean;finished?:boolean;ai?:string;can_ask?:boolean;
};
const steps:WalkthroughStep[]=['read','search','source'];
const labels:Record<WalkthroughStep,string>={read:'Read an example',search:'Find something',source:'Check the source'};

function statusRequest(path:'/api/onboarding/ask', body:Record<string,never>, signal:AbortSignal):Promise<SampleAnswer>;
function statusRequest(path:'/api/onboarding'|'/api/onboarding/events'|'/api/onboarding/install', body?:unknown):Promise<OnboardingStatus>;
async function statusRequest(path:string, body?:unknown, signal?:AbortSignal):Promise<OnboardingStatus|SampleAnswer> {
  let headers:Record<string,string>|undefined;
  if(body!==undefined){
    const session=await localApi('/api/session',{cache:'no-store',signal});
    if(!session.ok)throw new Error('The local session is unavailable. Reopen the library from Offline Kit and try again.');
    const data=await session.json();
    headers={'Content-Type':'application/json','X-CSRF-Token':data.csrf_token};
  }
  const response=await localApi(path,{method:body===undefined?'GET':'POST',cache:'no-store',headers,signal,body:body===undefined?undefined:JSON.stringify(body)});
  if(response.status===404&&body===undefined)return {enabled:false};
  if(!response.ok){
    if(response.status===401)throw new Error('Reopen the library from Offline Kit to continue the guide.');
    if(path==='/api/onboarding/ask'){
      const failure=await response.json().catch(()=>null);
      const message=failure?.detail?.message ?? failure?.detail;
      throw new Error(typeof message==='string' ? message : 'Check that Ollama is running locally with gemma3:1b, then try again.');
    }
    if(response.status===409){
      const failure=await response.json().catch(()=>null);
      if(failure?.detail?.code==='catalog_too_large'&&typeof failure.detail.message==='string')throw new Error(failure.detail.message);
      throw new Error('The sample or saved step could not be verified. Your files were preserved. Refresh the guide and try the step again.');
    }
    throw new Error('The sample guide could not be updated. Keep the SSD connected and try again.');
  }
  return response.json();
}

export function useOnboarding() {
  const [status,setStatus]=useState<OnboardingStatus|null>(null);
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const mounted=useRef(true);
  const inFlight=useRef(false);
  const attempted=useRef(new Set<string>());
  const failedProof=useRef<{action:WalkthroughStep;proof:string}|null>(null);
  const refresh=useCallback(async()=>{
    try{const value=await statusRequest('/api/onboarding');if(mounted.current){setStatus(value);setError('');}}
    catch(reason){if(mounted.current)setError(reason instanceof Error?reason.message:'The guide is unavailable.');}
  },[]);
  useEffect(()=>{mounted.current=true;void refresh();return()=>{mounted.current=false;};},[refresh]);

  const update=useCallback(async(action:ProgressAction,proof?:string)=>{
    if(inFlight.current)return false;
    inFlight.current=true;setBusy(true);setError('');
    try{
      const value=await statusRequest('/api/onboarding/events',{action,...(proof?{proof}:{})});
      if(mounted.current){setStatus(value);failedProof.current=null;if(action==='replay')attempted.current.clear();}
      return true;
    }catch(reason){
      if(mounted.current){setError(reason instanceof Error?reason.message:'Progress could not be saved.');if(proof&&steps.includes(action as WalkthroughStep))failedProof.current={action:action as WalkthroughStep,proof};}
      return false;
    }finally{inFlight.current=false;if(mounted.current)setBusy(false);}
  },[]);
  const evidence=useCallback((value:OnboardingEvidence)=>{
    if(!status?.enabled||status.skipped||status.finished||inFlight.current)return;
    const next=steps.find(step=>!status.completed?.includes(step));
    const proof=next?value[next]:undefined;
    if(!next||!proof||attempted.current.has(proof))return;
    attempted.current.add(proof);void update(next,proof);
  },[status,update]);
  const install=useCallback(async()=>{
    if(inFlight.current)return;
    inFlight.current=true;setBusy(true);setError('');
    try{const value=await statusRequest('/api/onboarding/install',{});if(mounted.current){setStatus(value);attempted.current.clear();}}
    catch(reason){if(mounted.current)setError(reason instanceof Error?reason.message:'Samples could not be prepared.');}
    finally{inFlight.current=false;if(mounted.current)setBusy(false);}
  },[]);
  const retry=()=>{const failed=failedProof.current;if(failed)void update(failed.action,failed.proof);else void refresh();};
  return {status,busy,error,evidence,update,install,refresh,retry};
}

type SampleAnswer = {answer:string; model:string; source:string; excerpt:string};

function SampleQuestion({disabled}:{disabled:boolean}) {
  const [answer,setAnswer]=useState<SampleAnswer|null>(null);
  const [error,setError]=useState('');
  const [asking,setAsking]=useState(false);
  const pending=useRef<AbortController|null>(null);
  useEffect(()=>()=>pending.current?.abort(),[]);

  async function ask() {
    if(pending.current)return;
    const controller=new AbortController();
    pending.current=controller;
    const timeout=window.setTimeout(()=>{
      if(controller.signal.aborted)return;
      controller.abort();
      setAsking(false);
      setError('The local question timed out. Check Ollama and try again.');
    },60000);
    setAsking(true);
    setError('');
    setAnswer(null);
    try {
      const result=await statusRequest('/api/onboarding/ask',{},controller.signal);
      if(![result.answer,result.model,result.source,result.excerpt].every(field=>typeof field==='string' && field.trim())){
        throw new Error('The local answer or its source was incomplete. Try again.');
      }
      if(!controller.signal.aborted)setAnswer(result);
    } catch(reason) {
      if(!controller.signal.aborted)setError(reason instanceof Error ? reason.message : 'The local answer was unavailable. Try again.');
    } finally {
      window.clearTimeout(timeout);
      pending.current=null;
      if(!controller.signal.aborted)setAsking(false);
    }
  }

  return <details className="sample-question">
    <summary>Try local AI with the packing list (optional)</summary>
    <p>This check uses an already running Ollama service with gemma3:1b on your Mac.
      Keep the SSD connected. To try it offline, turn off Wi-Fi and disconnect Ethernet first.</p>
    <p><strong>What does the blue travel pouch hold?</strong></p>
    <Button variant="primary" disabled={disabled||asking} onClick={ask}>
      {asking?'Asking…':error?'Retry local question':answer?'Ask again':'Ask local AI'}
    </Button>
    {error&&<p role="alert">{error}</p>}
    <div role="status">
      {asking&&<p>Waiting for the local model…</p>}
      {answer&&<>
        <p><strong>Answer from {answer.model}</strong></p>
        <p>{answer.answer}</p>
        <p><strong>Compare with the packing list</strong></p>
        <blockquote>{answer.excerpt}</blockquote>
        <small>{answer.source}</small>
        <p>Check that the answer names both items and adds nothing else.</p>
      </>}
    </div>
  </details>;
}

type Guide = ReturnType<typeof useOnboarding>;
export function Onboarding({guide,home,onNavigate}:{guide:Guide;home:boolean;onNavigate:(view:'home'|'library'|'search',intent?:CatalogIntent)=>void}) {
  const {status,busy,error}=guide;
  if(!status?.enabled){
    return error?<section className="onboarding onboarding-error" aria-label="First-use guide"><p role="alert">{error}</p><Button disabled={busy} onClick={guide.retry}>Retry guide</Button></section>:null;
  }
  if(status.skipped||status.finished){
    if(!home)return null;
    return <section className="onboarding onboarding-collapsed" aria-label="Sample library guide">
      <div className="onboarding-summary">
        <div>
          <strong>{status.finished?'Sample walkthrough complete':'Try the sample library when you’re ready'}</strong>
          <p>{status.finished?'You read an example, searched the library and checked the source.':'Read, search and inspect a source using the included examples.'}</p>
        </div>
        <Button disabled={busy} onClick={()=>void guide.update('replay')}>{status.finished?'Replay walkthrough':'Start walkthrough'}</Button>
      </div>
      {status.finished&&status.can_ask&&status.sample?.status==='ready'&&<SampleQuestion key={status.kit_id} disabled={busy}/>}
      {error&&<p role="alert">{error}</p>}
    </section>;
  }
  const sample=status.sample;
  const readiness=sample?.readiness;
  const complete=status.completed||[];
  const next=steps.find(step=>!complete.includes(step));
  const ready=sample?.status==='ready';
  const action=()=>{
    if(next==='read'&&sample?.welcome_item_id!=null)onNavigate('library',{item:sample.welcome_item_id,preview:true});
    if(next==='search'&&sample)onNavigate('search',{query:sample.query});
    if(next==='source'&&sample?.packing_item_id!=null)onNavigate('search',{query:sample.query,item:sample.packing_item_id,preview:true});
    if(!next)void guide.update('finish').then(saved=>{if(saved)onNavigate('home');});
  };
  const actionLabel=next==='read'?'Read Welcome':next==='search'?'Search for “blue travel pouch”':next==='source'?'Check the result’s source':'Start exploring';
  const actionAvailable=!next||next==='search'||(next==='read'?sample?.welcome_item_id!=null:sample?.packing_item_id!=null);
  return <section className="onboarding" aria-labelledby="onboarding-title">
    <div className="onboarding-heading"><div><div className="onboarding-brand"><img src={brandIcon} alt="" />Offline Kit</div><h2 id="onboarding-title" tabIndex={-1}>Try your sample library</h2><p>Three short examples to help you read, search and check a source. No download or model needed.</p></div><Button disabled={busy} onClick={()=>void guide.update('skip')}>Skip for now</Button></div>
    <ol className="onboarding-steps" aria-label="Walkthrough progress">{steps.map((step,index)=><li key={step} className={complete.includes(step)?'is-complete':step===next?'is-current':''} aria-current={step===next?'step':undefined}><span aria-hidden="true">{complete.includes(step)?'✓':index+1}</span><div><strong>{labels[step]}</strong><small>{complete.includes(step)?'Checked in your library':step===next?'Next step':'Still to try'}</small></div></li>)}</ol>
    <ul className="onboarding-readiness" aria-label="Sample readiness">
      <li>{readiness?.files_verified?'✓':'○'} Sample files {readiness?.files_verified?'verified':'not verified'}</li>
      <li>{readiness?.reading_available?'✓':'○'} Reading {readiness?.reading_available?'available':'not checked'}</li>
      <li>{readiness?.search_checked?'✓':'○'} Search {readiness?.search_checked?'checked':'not checked'}</li>
      <li>{status.can_ask?'Optional local AI check after the walkthrough':'AI: '+(status.ai||'Not configured — optional')}</li>
    </ul>
    {!ready?<div className="onboarding-next"><p>{sample?.status==='conflict'?'Some sample files differ from the bundled examples. Setup preserves those files; choose a new workspace to try the original samples.':'Add the three bundled examples to a dedicated sample folder. Existing library files stay where they are.'}</p><Button variant="primary" disabled={busy} onClick={()=>void guide.install()}>{busy?'Preparing sample library…':sample?.status==='missing'?'Add sample library':'Retry sample setup'}</Button></div>:<div className="onboarding-next"><p role="status">{next==='read'?'Open the Welcome example below. This step is checked after its text is displayed.':next==='search'?'To try search offline, turn off Wi-Fi and disconnect Ethernet. Keep the SSD connected, then find the packing list.':next==='source'?'Open the matching packing list and review its text, source, license and version.':'You have read an example, found a search result and opened its source details.'}</p><Button variant={next==='read'?'signature':'primary'} disabled={busy||!actionAvailable} onClick={action}>{busy?'Saving progress…':actionLabel}</Button></div>}
    {error&&<div className="onboarding-error"><p role="alert">{error}</p><Button disabled={busy} onClick={guide.retry}>Retry saving progress</Button><Button disabled={busy} onClick={()=>void guide.refresh()}>Refresh guide</Button></div>}
    {!next&&ready&&<p className="onboarding-rehearsal">You can replay these steps offline from Home. This guide cannot verify every network connection.{status.can_ask&&' Choose Start exploring to try a local AI question on Home.'}</p>}
  </section>;
}
