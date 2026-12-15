import {Discover} from './Discover';
import {hasLauncherSession, localApi} from './localApi';
import {Button} from '../../packages/ui/src/primitives';
import {useConfirmation} from '../../packages/ui/src/confirm';
import {useNetworkStatus} from "./useNetworkStatus";
import React, {useEffect, useRef, useState} from 'react';
import {Icon, type Health} from './Home';
import {DownloadChooser} from './DownloadChooser';
import type {WorkspaceView} from './useWorkspace';
import {availableBytes,date,packCategory,planTerms,size,sourceName,storageState,title,transferWarning,
        type Pack,type StorageStatus} from './downloadPlan';
import './downloads.css';
import {InstalledPacks} from './InstalledPacks';
import {MapSourceBrowser,MapDownloadJobs} from './MapSourceBrowser';

const RegionalViewer=React.lazy(async()=>({default:(await import('./Maps')).OverviewMaps}));
type Job = {id:string; kind:string; state:string; progress:number; done:number; total:number; error?:string|null};
type Transfer = {job:Job; pack:Pack};
// Keep an active transfer visible when moving between tabs; nothing is stored in the browser.
let currentTransfer:Transfer|null=null;
const terminal=(job:Job)=>['completed','failed','cancelled'].includes(job.state);
async function read<T>(path:string,signal?:AbortSignal):Promise<T>{
  const response=await localApi(path,{cache:'no-store',redirect:'error',signal});
  if(!response.ok)throw new Error(`Local download information is unavailable (${response.status}). Reconnect the drive and retry.`);
  return response.json();
}

class JobFailure extends Error {
  constructor(message:string,readonly code?:string){super(message);}
}
async function write<T>(path:string,body:unknown,canSubmit?:()=>boolean):Promise<T>{
  const session=await read<{csrf_token:string}>('/api/session');
  if(canSubmit && !canSubmit())throw new JobFailure('Review the current pack before downloading.','stale_plan');
  const response=await localApi(path,{method:'POST',cache:'no-store',redirect:'error',
    headers:{'Content-Type':'application/json','X-CSRF-Token':session.csrf_token},body:JSON.stringify(body)});
  if(!response.ok){
    const failure=await response.json().catch(()=>null);
    throw new JobFailure(typeof failure?.detail==='string'?failure.detail:`Request failed (${response.status}).`,
      failure?.code);
  }
  return response.json();
}

type LibraryPreview = {name:string; transfer_bytes:number; packs:{
  id:string; plan_id:string; installed:boolean; bytes:number; storage_bytes:number; name:string; files:number; territory:string[];
}[]};

function ImportLibrary({packs,disabled,onReview,refresh,setBusy,valid,free}:{
  refresh:()=>void; setBusy:(busy:boolean)=>void; valid:()=>boolean; free?:number; packs:Pack[]; disabled:boolean; onReview:(id:string)=>void;
}) {
  const [file,setFile]=useState<File>();
  const [us,setUs]=useState(false);
  const [pending,setPending]=useState(false);
  const [preview,setPreview]=useState<LibraryPreview>();
  const [error,setError]=useState('');
  const confirm=useConfirmation();
  const stop=useRef(false);
  const [message,setMessage]=useState('');
  const [working,setWorking]=useState(false);
  useEffect(()=>()=>{stop.current=true;},[]);
  const remaining=preview?.packs.filter(p=>!p.installed)??[];
  const allowance=remaining.reduce((sum,p)=>sum+p.storage_bytes,0);
  const bytes=remaining.reduce((sum,p)=>sum+p.bytes,0);
  async function run(){
    if(!preview||disabled||working||!remaining.length)return;
    const notices=remaining.map(item=>{
      const source=packs.find(p=>p.id===item.id)!;
      return item.name+' · '+[...new Set(source.assets.map(a=>sourceName(a)+' · '+a.license))].join(', ')+' · '+item.territory.join(', ');
    });
    stop.current=false;
    setWorking(true);setBusy(true);setError('');
    let completed=0,failed=0;
    let last='';
    try{
      if(!await confirm('Download all selected packs',
        [size(bytes)+' estimated transfer, '+size(allowance)+' storage allowance. Keep this tab open.',...notices].join('\n')))return;
      for(const item of remaining){
        if(stop.current||!valid())break;
        const fresh=await snapshot(AbortSignal.timeout(15000));
        const pack=fresh.packs.find(p=>p.id===item.id);
        if(!pack||pack.plan_id!==item.plan_id)throw Error('Catalog changed. Preview your library again.');
        if(storageState(pack,fresh.available)!=='ready')throw Error('Check available drive space and retry.');
        const warning=transferWarning(pack,navigator.onLine);
        if(warning)throw Error(warning);
        let job=await write<Job>(hasLauncherSession()?'/api/jobs/signed-download':'/api/jobs/download',
          {pack:item.id,plan_id:item.plan_id,confirm:true,max_bytes:pack.max_bytes},()=>valid()&&!stop.current);
        while(!terminal(job)){
          setMessage(`Pack ${completed+failed+1} of ${remaining.length} · ${item.name} · ${job.done} of ${job.total} files`);
          await new Promise(resolve=>window.setTimeout(resolve,800));
          job=await read<Job>('/api/jobs/'+encodeURIComponent(job.id));
        }
        if(job.state==='completed'){completed++;last=job.id;}
        else failed++;
      }
    }catch(reason){setError((reason as Error).message);}
    finally{
      if(last&&valid()){
        setMessage('Updating Library…');
        const index=await refreshDownloadedContent(last,true);
        if(index.state==='failed')setError('Files saved. Refresh the Library index before searching.');
      }
      setMessage(`${completed} downloaded · ${preview.packs.length-remaining.length} already installed · ${failed} failed · ${remaining.length-completed-failed} pending. Preview again to resume.`);
      setPreview(undefined);setWorking(false);setBusy(false);refresh();
    }
  }
  async function inspect() {
    if(!file || pending || disabled)return;
    setPending(true);
    setPreview(undefined);
    setError('');
    try {
      if(file.size>65536)throw Error('Choose a library file up to 64 KiB.');
      const selection=new TextDecoder('utf-8',{fatal:true}).decode(await file.arrayBuffer());
      setMessage('Checking the signed catalog…');
      try{
        await write('/api/discover/refresh',{});
        setMessage('');
      }catch{setMessage('Update unavailable. Checking the saved catalog.');}
      refresh();
      setPreview(await write<LibraryPreview>('/api/discover/preview',{selection,us_use:us}));
    } catch(reason) {
      setError((reason as Error).message);
    } finally {
      setPending(false);
    }
  }
  const stale=preview?.packs.some(item=>!packs.some(p=>p.id===item.id && p.plan_id===item.plan_id));
  return <details className="discover-panel">
    <summary>Import library</summary>
    <p>Choose a .offlinekit.json file from the Builder. Preview checks for catalog updates online. Your selection stays on this device. Keep Download open until the queue finishes.</p>
    <label>Library file <input type="file" accept=".json" disabled={pending||disabled} onChange={e=>{
      setFile(e.target.files?.[0]);setUs(false);setPreview(undefined);setError('');
    }}/></label>
    <p><label><input type="checkbox" checked={us} disabled={pending||!file||disabled} onChange={e=>{
      setUs(e.target.checked);setPreview(undefined);setError('');
    }}/> I’ll use any U.S.-only files in the United States.</label></p>
    <Button disabled={!file||pending||disabled} onClick={()=>void inspect()}>Preview library</Button>
    {error&&<p role="alert">{error}</p>}
    <p role="status">{message}</p>
    {working&&<Button onClick={()=>{stop.current=true;setMessage('Stopping after this pack…');}}>Stop after this pack</Button>}
    {stale?<p role="alert">The available packs changed. Refresh the catalog and preview again.</p>:preview&&<>
      <h3>{preview.name} · {size(preview.transfer_bytes)}</h3>
      <ul>{preview.packs.map(item=><li key={item.id}>
        <Button disabled={disabled} onClick={()=>onReview(item.id)}>Review {item.name}</Button>
        {' · '}{item.files} {item.files===1?'file':'files'} · {item.territory.join(', ')}
        {item.installed?' · Downloaded':''}
      </li>)}</ul>
      <p>{remaining.length} remaining · {size(bytes)} transfer · {size(allowance)} storage allowance · {free==null?'Check storage':size(free,'down')+' free'}</p>
      {free!=null&&free<allowance&&<p role="alert">Free more storage before downloading all packs.</p>}
      <Button variant="primary" disabled={disabled||working||!remaining.length||free==null||free<allowance}
        onClick={()=>void run()}>Download all selected packs</Button>
    </>}
  </details>;
}

async function snapshot(signal:AbortSignal){
  const [data,health]=await Promise.all([
    read<{packs:Pack[]}>('/api/packs',signal),
    read<Health>('/api/health',signal).catch(()=>null)
  ]);
  return {packs:data.packs,available:availableBytes(health)};
}

type CatalogRefresh = {state:'running'|'completed'|'failed'; job?:Job; categories?:string[]; error?:string; pending?:Promise<CatalogRefresh>};
// One refresh per completed transfer, including when Downloads unmounts during indexing.
const catalogRefreshes=new Map<string,CatalogRefresh>();
function refreshDownloadedContent(downloadId:string,retry=false):Promise<CatalogRefresh>{
  let refresh=catalogRefreshes.get(downloadId);
  if(refresh?.pending)return refresh.pending;
  if(refresh&&!retry)return Promise.resolve(refresh);
  refresh=refresh||{state:'running'};
  refresh.state='running';refresh.error=undefined;
  catalogRefreshes.set(downloadId,refresh);
  const record=refresh;
  record.pending=(async()=>{
    try{
      if(!record.job||['failed','cancelled'].includes(record.job.state))record.job=await write<Job>('/api/jobs/index',{confirm:true});
      for(let attempt=0;!terminal(record.job)&&attempt<600;attempt++){
        await new Promise(resolve=>window.setTimeout(resolve,1000));
        try{record.job=await read<Job>(`/api/jobs/${encodeURIComponent(record.job.id)}`);}catch(reason){record.job=undefined;throw reason;}
      }
      if(record.job.state!=='completed')throw new Error(record.job.error||`Library refresh ${terminal(record.job)?record.job.state:'is still running. Retry to check its progress'}.`);
      const data=await read<{categories:{name:string;count:number;visible:boolean}[]}>('/api/categories');
      record.categories=data.categories.filter(category=>category.visible&&category.count>0).map(category=>category.name);
      record.state='completed';
    }catch(reason){record.state='failed';record.error=String((reason as Error).message);}
    finally{record.pending=undefined;}
    return record;
  })();
  return record.pending;
}

export function Downloads({initialPack,onBrowse,onStorage,storageOpen,workspace}:{
  initialPack?:string;onBrowse?:(category:string)=>void;onStorage:()=>void;storageOpen:boolean;workspace:WorkspaceView;
}){
  const [showMaps,setShowMaps]=useState(false);
  const [viewRegion,setViewRegion]=useState<string>();
  const confirmAction=useConfirmation();
  const online=useNetworkStatus();
  const [packs,setPacks]=useState<Pack[]>([]);
  const [missingPack,setMissingPack]=useState(false);
  const [selected,setSelected]=useState(initialPack||'');
  const [reviewing,setReviewing]=useState(Boolean(initialPack));
  const [available,setAvailable]=useState<number>();
  const [loaded,setLoaded]=useState(false),[attempt,setAttempt]=useState(0);
  const [error,setError]=useState(''),[jobError,setJobError]=useState(''),[busy,setBusy]=useState(false),[cancelRequested,setCancelRequested]=useState(false);
  const [transfer,setTransfer]=useState<Transfer|null>(currentTransfer);
  const [catalogRefresh,setCatalogRefresh]=useState<CatalogRefresh|undefined>(()=>currentTransfer?catalogRefreshes.get(currentTransfer.job.id):undefined);
  const [announcement,setAnnouncement]=useState('');
  const [failedPlan,setFailedPlan]=useState<{id:string;status:StorageStatus}>();
  const returnScroll=useRef({x:0,y:0});
  const mountedOnce=useRef(false);
  const mounted=useRef(true),submitting=useRef(false),checkRequested=useRef(false);
  const current=useRef({selected,storageOpen,workspace,attempt});
  current.current={selected,storageOpen,workspace,attempt};
  const visiblePacks=packs.filter(value=>value.assets.length>0||!value.has_local_content);
  const pack=visiblePacks.find(value=>value.id===selected);
  const checking=!loaded || storageOpen;
  const validSession=!workspace.invalidated && workspace.isCurrent();
  const free=validSession && !checking && !error?available:undefined;
  const storageStatus:StorageStatus=!pack?'setup':checking?'unknown':
    !validSession || error?'stale':failedPlan?.id===pack.id?failedPlan.status:storageState(pack,free);
  const running=!!transfer&&!terminal(transfer.job);
  const downloads=packs.flatMap(value=>value.assets.filter(asset=>asset.status==='VERIFIED').map(asset=>({pack:value.id,asset})));

  function reviewPack(id:string){
    returnScroll.current={x:window.scrollX,y:window.scrollY};
    setAnnouncement('');
    setMissingPack(false);
    setSelected(id);
    setReviewing(true);
    const heading=document.getElementById('download-plan-title');
    if(heading?.getClientRects().length)heading.focus();
    else window.requestAnimationFrame(()=>heading?.focus());
  }
  function backToPacks(){
    setReviewing(false);
    window.requestAnimationFrame(()=>{
      const target=document.getElementById('download-pack-'+selected);
      target?.focus({preventScroll:true});
      window.scrollTo(returnScroll.current.x,returnScroll.current.y);
      if(target && (target.getBoundingClientRect().top<0 || target.getBoundingClientRect().bottom>innerHeight))
        target.scrollIntoView({block:'nearest'});
    });
  }
  function checkAgain(){
    if(checking || busy)return;
    checkRequested.current=true;
    if(!running)setJobError('');
    setLoaded(false);
    setAttempt(value=>value+1);
  }
  useEffect(()=>{mounted.current=true;return()=>{mounted.current=false;};},[]);
  useEffect(()=>{if(initialPack){setSelected(initialPack);setReviewing(true);}},[initialPack]);
  useEffect(()=>{
    if(storageOpen){setLoaded(false);return;}
    const controller=new AbortController();
    setError('');setLoaded(false);setAvailable(undefined);setAnnouncement('');
    snapshot(controller.signal).then(data=>{
      if(controller.signal.aborted)return;
      const visible=data.packs.filter(value=>value.assets.length>0||!value.has_local_content);
      const requested=current.current.selected;
      const chosen=visible.find(value=>value.id===requested);
      setPacks(data.packs);
      setAvailable(data.available);
      setFailedPlan(undefined);
      if(!chosen){
        if(requested){
          setSelected('');setReviewing(false);
          setMissingPack(true);
          requestAnimationFrame(()=>document.getElementById('download-pack')?.focus());
        } else setSelected(visible.find(p=>p.assets.length)?.id||visible[0]?.id||'');
      }
      if(checkRequested.current && chosen)setAnnouncement('Plan and storage checked.');
      if(initialPack && chosen && !mountedOnce.current)
        requestAnimationFrame(()=>document.getElementById('download-plan-title')?.focus());
    }).catch(reason=>{
      if(!controller.signal.aborted)setError(String(reason.message));
    }).finally(()=>{
      if(controller.signal.aborted)return;
      setLoaded(true);
      mountedOnce.current=true;
      if(checkRequested.current){
        checkRequested.current=false;
        requestAnimationFrame(()=>{
          if(document.activeElement===document.body)
            (document.getElementById('download-check')||document.getElementById('download-plan-title'))?.focus();
        });
      }
    });
    return()=>controller.abort();
  },[attempt,storageOpen,initialPack]);
  useEffect(()=>{
    if(!transfer||terminal(transfer.job))return;
    const controller=new AbortController();let timer:number|undefined;
    const poll=async()=>{try{const job=await read<Job>(`/api/jobs/${encodeURIComponent(transfer.job.id)}`,controller.signal);if(controller.signal.aborted)return;const next={job,pack:transfer.pack};currentTransfer=next;setTransfer(next);setJobError('');if(terminal(job)){setCancelRequested(false);return;}}catch(reason){if(controller.signal.aborted)return;setJobError(String((reason as Error).message));}timer=window.setTimeout(poll,1000);};
    void poll();return()=>{controller.abort();window.clearTimeout(timer);};
  },[transfer?.job.id,transfer?.job.state]);
  useEffect(()=>{if(transfer&&terminal(transfer.job))setAttempt(value=>value+1);},[transfer?.job.id,transfer?.job.state]);
  useEffect(()=>{
    let active=true;
    if(transfer?.job.state!=='completed'||transfer.pack.id==='translation'){setCatalogRefresh(undefined);return;}
    const promise=refreshDownloadedContent(transfer.job.id);
    setCatalogRefresh({...catalogRefreshes.get(transfer.job.id)!});
    void promise.then(result=>{if(active)setCatalogRefresh({...result});});
    return()=>{active=false;};
  },[transfer?.job.id,transfer?.job.state]);
  async function retryCatalogRefresh(){
    if(!transfer)return;
    const downloadId=transfer.job.id;
    const promise=refreshDownloadedContent(downloadId,true);
    setCatalogRefresh({...catalogRefreshes.get(downloadId)!});
    const result=await promise;
    if(mounted.current&&currentTransfer?.job.id===downloadId)setCatalogRefresh({...result});
  }
  const destinationCategory=transfer?packCategory(transfer.pack.id):undefined;
  const retryPack=transfer?visiblePacks.find(value=>value.id===transfer.pack.id):undefined;
  async function start(value:Pack){
    if(submitting.current || busy || running || storageStatus!=='ready' || transferWarning(value,online))return;
    submitting.current=true;
    const kiwix=value.assets.some(asset=>asset.connector==='kiwix_zim'||asset.destination.endsWith('.zim'));
    const sources=[...new Set(value.assets.map(sourceName))].join(', ');
    const notices=[...new Set(value.assets.map(a=>a.notice).filter(Boolean))].join(' ');
    const canSubmit=()=>mounted.current && current.current.selected===value.id &&
      current.current.attempt===attempt && !current.current.storageOpen && !current.current.workspace.invalidated &&
      current.current.workspace.isCurrent() && navigator.onLine;
    try{
      const approved=await confirmAction('Download pack',
        `Download ${title(value.id)} from ${sources} to your SSD? Estimated transfer ${size(value.estimated_bytes)}. Maximum transfer ${size(value.max_bytes)}. `+
        (kiwix?'This includes the selected Kiwix edition. ':'')+
        'Existing files may be reused. Local checksums are recorded. Publisher checksums are compared only when supplied. '+notices);
      if(!approved || !canSubmit())return;
      setBusy(true);setJobError('');setCancelRequested(false);
      const fresh=await snapshot(AbortSignal.timeout(15000));
      if(!canSubmit())return;
      const nextPack=fresh.packs.find(p=>p.id===value.id);
      if(!nextPack || planTerms(nextPack)!==planTerms(value)){
        setFailedPlan({id:value.id,status:'stale'});
        return;
      }
      setAvailable(fresh.available);
      if(storageState(nextPack,fresh.available)!=='ready'||transferWarning(nextPack,navigator.onLine))return;
      const job=await write<Job>(hasLauncherSession()?'/api/jobs/signed-download':'/api/jobs/download',{pack:value.id,plan_id:value.plan_id,confirm:true,
        max_bytes:value.max_bytes,enable_kiwix:kiwix},canSubmit);
      const next={job,pack:value};
      currentTransfer=next;
      if(mounted.current)setTransfer(next);
    }catch(reason){
      if(!mounted.current)return;
      if(reason instanceof JobFailure && reason.code==='stale_plan')setFailedPlan({id:value.id,status:'stale'});
      else if(reason instanceof JobFailure && ['storage_unavailable','insufficient_storage'].includes(reason.code||'')){
        setAvailable(undefined);
        setFailedPlan({id:value.id,status:reason.code==='insufficient_storage'?'shortfall':'unknown'});
      }else{
        if(!(reason instanceof JobFailure))setFailedPlan({id:value.id,status:'stale'});
        setJobError((reason as Error).message);
      }
    }finally{
      submitting.current=false;
      if(mounted.current)setBusy(false);
    }
  }
  async function cancel(){
    if(!transfer||busy||cancelRequested)return;
    setBusy(true);
    try{
      const job=await write<Job>(`/api/jobs/${encodeURIComponent(transfer.job.id)}/cancel`,{});
      if(currentTransfer?.job.id!==transfer.job.id || terminal(currentTransfer.job))return;
      currentTransfer={job,pack:transfer.pack};
      if(mounted.current){setTransfer(currentTransfer);setCancelRequested(true);}
    }catch(reason){
      if(mounted.current)setJobError((reason as Error).message);
    }finally{
      if(mounted.current)setBusy(false);
    }
  }
  return <div className={`downloads-view ${reviewing?'is-reviewing':''}`}>
    <div hidden={reviewing}><ImportLibrary free={free} refresh={()=>setAttempt(n=>n+1)} setBusy={setBusy}
      valid={()=>mounted.current&&current.current.workspace.isCurrent()&&!current.current.workspace.invalidated} packs={visiblePacks} disabled={busy||running||checking||!validSession} onReview={reviewPack}/></div>
    {!reviewing&&<Discover packIds={visiblePacks.filter(p=>p.id.startsWith('verified-')).map(p=>p.id)}
      onReview={reviewPack} disabled={busy||running||checking||!validSession} onRefresh={checkAgain}/>}
    <DownloadChooser packs={visiblePacks} pack={pack} reviewing={reviewing} onSelect={reviewPack}
      onBack={backToPacks} onStorage={onStorage} onStart={()=>{if(pack)void start(pack);}}
      onBrowse={onBrowse} onCheck={checkAgain} busy={busy} running={running} checking={checking}
      activePack={running?transfer?.pack.id:undefined} warning={pack?transferWarning(pack,online):''}
      transferNotice={transfer&&<div className="download-result" data-state={transfer.job.state}>
        <div role="status" aria-live="polite" aria-atomic="true">
          <strong>{title(transfer.pack.id)} · {transfer.job.state==='completed'?'Download complete':
            transfer.job.state==='failed'?'Download failed':transfer.job.state==='cancelled'?'Download cancelled':
            cancelRequested?'Cancellation requested…':'Downloading…'}</strong>
          <p>{transfer.job.done} / {transfer.job.total} files processed.</p>
          {transfer.job.state==='completed'&&<p>Files are saved on your drive. Existing files may have been reused.</p>}
          {transfer.job.error&&<p>{transfer.job.error}</p>}
          {transfer.job.state==='completed'&&catalogRefresh?.state==='running'&&<p>Updating your library…</p>}
          {transfer.job.state==='completed'&&catalogRefresh?.state==='failed'&&<p>Your files are saved, but the library refresh failed. Retry it in Transfer status below.</p>}
        </div>
        {transfer.job.state==='completed'&&onBrowse&&destinationCategory&&catalogRefresh?.state==='completed'&&
          catalogRefresh.categories?.includes(destinationCategory)&&<Button onClick={()=>onBrowse(destinationCategory)}>Open {destinationCategory}</Button>}
      </div>}
      storageStatus={storageStatus} available={storageStatus==='stale'?undefined:free} announcement={announcement}/>
    {missingPack&&<p className="catalog-notice" role="alert">This pack is no longer available. Choose another pack to review.</p>}
    {error&&<div className="catalog-notice" role="alert"><p>{error}</p><Button onClick={checkAgain}>Retry download information</Button></div>}
    {!loaded&&!packs.length&&!error?<p className="download-loading" role="status">Loading registered packs…</p>:!packs.length&&!error?<section className="download-empty"><Icon name="downloads"/><h2>{hasLauncherSession()?'No verified packs available':'No registered packs yet'}</h2><p>{hasLauncherSession()?'Open Discover offline libraries to browse profiles or check for a signed catalog.':'Add sources to the local content registry before downloading. Nothing is transferred automatically.'}</p></section>:!visiblePacks.length&&!error?<section className="download-empty"><Icon name="check"/><h2>Content is already on your SSD</h2><p>Setup placeholders are hidden when files are found in their designated folders. Browse the Library to open them.</p></section>:null}
    {(transfer||jobError)&&<section className="download-job" aria-labelledby="download-job-title"><h2 id="download-job-title">{transfer?`${title(transfer.pack.id)} transfer`:'Transfer status'}</h2>{jobError&&<p className="catalog-notice" role="alert">{jobError}</p>}{transfer&&<><p role="status" aria-live="polite">{cancelRequested&&!terminal(transfer.job)?'Cancellation requested…':title(transfer.job.state)} · {transfer.job.done} / {transfer.job.total} files processed</p><progress aria-label="Download progress" value={transfer.job.progress} max={100}/>{transfer.job.error&&<p role="alert">{transfer.job.error}</p>}{transfer.job.state==='completed'&&<p>Transfer finished. Check the recorded verification for each file below; a local hash alone does not verify the publisher.</p>}{transfer.job.state==='completed'&&<div aria-live="polite">
      {transfer.pack.id==='translation'&&onBrowse&&<Button variant="primary" onClick={()=>onBrowse('Translate')}>Translate offline</Button>}
      {catalogRefresh?.state==='running'&&<p role="status">Updating your library…</p>}
      {catalogRefresh?.state==='failed'&&<><p role="alert">Files downloaded, but the library could not be refreshed: {catalogRefresh.error}</p><Button onClick={()=>void retryCatalogRefresh()}>Retry library refresh</Button></>}
      {catalogRefresh?.state==='completed'&&<><p>Library updated.</p>{destinationCategory&&catalogRefresh.categories?.includes(destinationCategory)&&onBrowse&&<Button variant="primary" onClick={()=>onBrowse(destinationCategory)}>View in {destinationCategory}</Button>}</>}
    </div>}{running?<Button disabled={busy||cancelRequested} onClick={()=>void cancel()}>{cancelRequested?'Canceling…':'Cancel download'}</Button>:['failed','cancelled'].includes(transfer.job.state)&&<><Button disabled={busy||!retryPack||checking} onClick={()=>{if(retryPack)reviewPack(retryPack.id);}}>Review and retry download</Button>{!retryPack&&<p>This pack is no longer in the current registry. Reload the download information before retrying.</p>}</>}</>}</section>}
    {!hasLauncherSession()&&<>
    {!showMaps&&<MapDownloadJobs onManageMaps={()=>onBrowse?.('Maps')}/>}
    <section className="regional-packs" aria-label="Regional map packs">
      <Button aria-expanded={showMaps} aria-controls="regional-catalog" onClick={()=>setShowMaps(!showMaps)}>
        <Icon name="map"/> {showMaps?'Hide regional maps':'Browse regional maps'}
      </Button>
      <div id="regional-catalog" hidden={!showMaps}>
        {showMaps&&(viewRegion?<><Button onClick={()=>setViewRegion(undefined)}>Back to map packs</Button>
          <React.Suspense fallback={<p role="status">Opening map…</p>}><RegionalViewer initialRegion={viewRegion}/></React.Suspense></>
          :<MapSourceBrowser onView={setViewRegion}/>)}
      </div>
    </section>
    </>}
    <InstalledPacks compact refreshKey={attempt} onComplete={()=>setAttempt(value=>value+1)}/>
    {downloads.length>0&&<section className="download-completed" aria-labelledby="download-completed-title"><h2 id="download-completed-title">Downloaded files</h2><div>{downloads.map(({asset,pack:packId})=><article key={`${packId}-${asset.id}`}><Icon name="check"/><div><h3>{asset.destination.split('/').pop()}</h3><p>{size(asset.downloaded_bytes)} · Downloaded {date(asset.downloaded_at)}</p><p><code>{asset.destination}</code></p><p>{asset.publisher_sha256_verified?'Publisher checksum matched':asset.local_sha256?'Local hash recorded · Publisher not verified':'No local checksum recorded · Publisher not verified'}</p></div></article>)}</div></section>}
  </div>;
}
