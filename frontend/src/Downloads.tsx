import {MapDownloadJobs, MapSourceBrowser} from './MapSourceBrowser';
import {localApi} from './localApi';
import {Button} from '../../packages/ui/src/primitives';
import {useConfirmation} from '../../packages/ui/src/confirm';
import {useNetworkStatus} from "./useNetworkStatus";
import React, {useEffect, useRef, useState} from 'react';
import {Icon, type Health, type IconName} from './Home';
import {Dropdown} from '../../packages/ui/src/Dropdown';
import './downloads.css';
import {categoryFormats} from '../../packages/ui/src/presentation';

const RegionalViewer=React.lazy(async()=>({default:(await import('./Maps')).OverviewMaps}));
type Asset = {id:string; edition?:string; license?:string; notice?:string; status:string; estimated_bytes:number; max_bytes:number; destination:string; source_url?:string; source_page?:string; downloaded_bytes?:number|null; downloaded_at?:number|null; checked_at?:number|null; refresh_days?:number; local_sha256?:string|null; publisher_sha256?:string|null; publisher_sha256_verified?:boolean};
type Pack = {id:string; manual_url?:string; plan_id?:string; storage_bytes?:number; description:string; estimated_bytes:number; max_bytes:number; assets:Asset[]; has_local_content?:boolean};
type Job = {id:string; kind:string; state:string; progress:number; done:number; total:number; error?:string|null};
type Transfer = {job:Job; pack:Pack};
// Keep an active transfer visible when moving between tabs; nothing is stored in the browser.
let currentTransfer:Transfer|null=null;
const terminal=(job:Job)=>['completed','failed','cancelled'].includes(job.state);
const size=(value?:number|null)=>value==null?'Not recorded':value>=1_000_000_000?`${(value/1_000_000_000).toFixed(2)} GB`:value>=1_000_000?`${(value/1_000_000).toFixed(1)} MB`:`${Math.round(value/1000)} KB`;
const date=(value?:number|null)=>value?new Date(value*1000).toLocaleDateString(undefined,{year:'numeric',month:'short',day:'numeric'}):'Not recorded';
const title=(id:string)=>id.split('-').map(word=>word.charAt(0).toUpperCase()+word.slice(1)).join(' ');
const packIcon=(pack:Pack):IconName=>pack.assets.some(asset=>asset.destination.startsWith('maps/'))?'map':pack.id.includes('program')?'code':'read';
const sourceName=(asset:Asset)=>{try{return new URL(asset.source_url||'').hostname;}catch{return 'Not recorded';}};
const validSource=(asset:Asset)=>{try{return new URL(asset.source_url||'').protocol==='https:'&&!!asset.license?.trim();}catch{return false;}};
const status=(pack:Pack)=>!pack.assets.length?'Setup needed':pack.assets.every(asset=>asset.status==='VERIFIED')?'Downloaded':pack.assets.some(asset=>['FAILED','ERROR'].includes(asset.status))?'Needs attention':'Download needed';
async function read<T>(path:string,signal?:AbortSignal):Promise<T>{const response=await localApi(path,{cache:'no-store',signal});if(!response.ok)throw new Error(`Local download information is unavailable (${response.status}). Reconnect the drive and retry.`);return response.json();}
async function write<T>(path:string,body:unknown):Promise<T>{const session=await read<{csrf_token:string}>('/api/session');const response=await localApi(path,{method:'POST',cache:'no-store',headers:{'Content-Type':'application/json','X-CSRF-Token':session.csrf_token},body:JSON.stringify(body)});if(!response.ok){let detail=`Request failed (${response.status}).`;try{detail=(await response.json()).detail||detail;}catch{/* Keep status if response is not JSON. */}throw new Error(detail);}return response.json();}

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
const packCategory=(packId:string)=>Object.entries(categoryFormats.categories).find(([,rule])=>('pack_ids' in rule&&(rule.pack_ids as string[]).includes(packId)))?.[0];

export function Downloads({initialPack,onBrowse}:{initialPack?:string;onBrowse?:(category:string)=>void}){
  const [showMaps,setShowMaps]=useState(false);
  const [viewRegion,setViewRegion]=useState<string>();
  const confirmAction = useConfirmation();

  const [packs,setPacks]=useState<Pack[]>([]),[selected,setSelected]=useState(initialPack||'');
  const [reviewing,setReviewing]=useState(Boolean(initialPack));
  const returnTarget=useRef<HTMLElement|null>(null),returnScroll=useRef({x:0,y:0});
  function reviewPack(id:string){
    returnTarget.current=document.activeElement instanceof HTMLElement?document.activeElement:null;
    returnScroll.current={x:window.scrollX,y:window.scrollY};
    setSelected(id);setReviewing(true);
    window.requestAnimationFrame(()=>document.getElementById('download-plan-title')?.focus());
  }
  function backToPacks(){
    setReviewing(false);
    window.requestAnimationFrame(()=>{
      const target=returnTarget.current?.isConnected?returnTarget.current:document.getElementById(`download-pack-${selected}`);
      (target||document.getElementById('view-title'))?.focus({preventScroll:true});
      window.scrollTo(returnScroll.current.x,returnScroll.current.y);
    });
  }
  const [health,setHealth]=useState<Health|null>(null),[loaded,setLoaded]=useState(false),[attempt,setAttempt]=useState(0);
  const [error,setError]=useState(''),[jobError,setJobError]=useState(''),[busy,setBusy]=useState(false),[cancelRequested,setCancelRequested]=useState(false);
  const [transfer,setTransfer]=useState<Transfer|null>(currentTransfer);
  const [catalogRefresh,setCatalogRefresh]=useState<CatalogRefresh|undefined>(()=>currentTransfer?catalogRefreshes.get(currentTransfer.job.id):undefined);
  const online=useNetworkStatus();
  const mounted=useRef(true);
  useEffect(()=>{mounted.current=true;return()=>{mounted.current=false;};},[]);
  useEffect(()=>{if(initialPack){setSelected(initialPack);setReviewing(true);}},[initialPack]);
  useEffect(()=>{
    const controller=new AbortController();setError('');setLoaded(false);setHealth(null);
    Promise.all([read<{packs:Pack[]}>('/api/packs',controller.signal),read<Health>('/api/health',controller.signal)]).then(([data,storage])=>{setPacks(data.packs);setHealth(storage);const visible=data.packs.filter(pack=>pack.assets.length>0||!pack.has_local_content);setSelected(value=>visible.some(pack=>pack.id===value)?value:(visible.find(pack=>pack.assets.length)?.id||visible[0]?.id||''));setLoaded(true);}).catch(reason=>{if(!controller.signal.aborted){setHealth(null);setError(String(reason.message));setLoaded(true);}});
    return()=>controller.abort();
  },[attempt]);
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
  useEffect(()=>{if(loaded&&reviewing)document.getElementById('download-plan-title')?.focus();},[loaded]);
  const pack=packs.find(value=>value.id===selected);
  const visiblePacks=packs.filter(value=>value.assets.length>0||!value.has_local_content);
  const running=!!transfer&&!terminal(transfer.job);
  const downloads=packs.flatMap(value=>value.assets.filter(asset=>asset.status==='VERIFIED').map(asset=>({pack:value.id,asset})));
  const blocked=(value:Pack)=>error?'Local download information is unavailable. Retry before transferring.':!loaded?'Checking local download information…':!value.assets.length?'This pack needs source setup before it can be downloaded.':value.assets.some(asset=>!validSource(asset))?'A registered HTTPS source and license are required for every file.':!online?'Your browser reports no network connection. Reconnect before transferring.':health?.free_bytes==null?'Available SSD storage could not be checked. Retry the local information.':value.max_bytes>2_000_000_000?'This pack exceeds the browser transfer limit of 2 GB.':(value.storage_bytes??value.max_bytes)>health.free_bytes?'Available SSD storage is below this pack’s storage allowance.':'';
  const retryPack=transfer?packs.find(value=>value.id===transfer.pack.id):undefined;
  async function start(value:Pack){
    if(busy||running||blocked(value))return;
    const kiwix=value.assets.some(asset=>asset.destination.endsWith('.zim'));
    if(!(await confirmAction("Download pack", `Download ${title(value.id)}?\n\nDownload files from the listed sources to your SSD. Estimated size: ${size(value.estimated_bytes)}; maximum: ${size(value.max_bytes)}.\n${kiwix?'This includes the selected Kiwix edition.\n':''}Files already on the SSD may be reused. OFFLINE-KIT records a check code for each file and compares it with the publisher’s code when one is available.`)))return;
    setBusy(true);setJobError('');setCancelRequested(false);
    try{const job=await write<Job>('/api/jobs/download',{pack:value.id,plan_id:value.plan_id,confirm:true,max_bytes:value.max_bytes,enable_kiwix:kiwix});const next={job,pack:value};currentTransfer=next;if(mounted.current)setTransfer(next);}catch(reason){if(mounted.current)setJobError(String((reason as Error).message));}finally{if(mounted.current)setBusy(false);}
  }
  async function cancel(){if(!transfer||busy||cancelRequested)return;setBusy(true);try{const job=await write<Job>(`/api/jobs/${encodeURIComponent(transfer.job.id)}/cancel`,{});const next={job,pack:transfer.pack};currentTransfer=next;if(mounted.current){setTransfer(next);setCancelRequested(true);}}catch(reason){if(mounted.current)setJobError(String((reason as Error).message));}finally{if(mounted.current)setBusy(false);}}
  return <div className={`downloads-view ${reviewing?'is-reviewing':''}`}>
    <header className="page-header"><h1 id="view-title" tabIndex={-1}>Download</h1><p>Choose a registered pack. Review the plan before downloading.</p><p className="download-context"><Icon name="downloads"/> Browsing saved metadata · Transfers require internet</p>
      {visiblePacks.length>0&&<div className="pack-picker">
        <label htmlFor="download-pack">Choose a pack</label>
        <Dropdown id="download-pack" value={selected} onChange={event=>reviewPack(event.target.value)}>
          {visiblePacks.map(value=><option key={value.id} value={value.id}>{title(value.id)}</option>)}
        </Dropdown>
      </div>}
    </header>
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
    {error&&<div className="catalog-notice" role="alert"><p>{error}</p><Button onClick={()=>setAttempt(value=>value+1)}>Retry download information</Button></div>}
    <p className="download-flow-step" role="status">{reviewing?'Step 2 of 2 · Review plan':'Step 1 of 2 · Choose a pack'}</p>
    {!loaded&&!error?<p className="download-loading" role="status">Loading registered packs…</p>:!packs.length&&!error?<section className="download-empty"><Icon name="downloads"/><h2>No registered packs yet</h2><p>Add sources to the local content registry before downloading. Nothing is transferred automatically.</p></section>:!visiblePacks.length&&!error?<section className="download-empty"><Icon name="check"/><h2>Content is already on your SSD</h2><p>Setup placeholders are hidden when files are found in their designated folders. Browse the Library to open them.</p></section>:visiblePacks.length>0&&<div className="download-columns">
      <section className="download-pack-list" aria-label="Registered content packs">{visiblePacks.map(value=><article className={`download-pack ${selected===value.id?'is-selected':''}`} key={value.id}>
        <div className="download-pack-cover"><Icon name={packIcon(value)}/></div><div className="download-pack-copy"><h2>{title(value.id)}</h2><span className={`readiness-badge ${status(value)==='Downloaded'?'is-ready':''}`}><Icon name={status(value)==='Downloaded'?'check':'downloads'}/>{status(value)}</span><p>{value.description}</p><div className="download-pack-facts"><span><strong>Source</strong> {value.assets.length?[...new Set(value.assets.map(sourceName))].join(', '):'Not registered'}</span><span><strong>Size</strong> {value.assets.length?`${size(value.estimated_bytes)} · estimate`:'Not recorded'}</span><span><strong>Edition</strong> {[...new Set(value.assets.map(asset=>asset.edition||'Not recorded'))].join(', ')||'Not recorded'}</span><span><strong>Checked</strong> {value.assets.length===1?date(value.assets[0].checked_at):'See plan details'}</span><span className="download-pack-license"><strong>License</strong> {[...new Set(value.assets.map(asset=>asset.license||'Not recorded'))].join('; ')||'Not recorded'}</span></div><Button id={`download-pack-${value.id}`} aria-label={`Preview plan for ${title(value.id)}`} aria-pressed={selected===value.id} onClick={()=>reviewPack(value.id)}>Preview plan <Icon name="arrow"/></Button></div>
      </article>)}</section>
      <aside className="download-plan" aria-labelledby="download-plan-title"><Button className="download-back" onClick={backToPacks}>← Back to packs</Button><h2 id="download-plan-title" tabIndex={-1}>Plan preview</h2>{pack?<><h3>{title(pack.id)}</h3>
        <Button variant="primary" className="download-start" disabled={!!blocked(pack)||busy||running} onClick={()=>void start(pack)}><Icon name="downloads"/>{busy?'Please wait…':status(pack)==='Downloaded'?'Check / download again':'Start download'}</Button><p className="download-network-note">Internet required · Source reachability is checked during transfer</p>
        <dl className="download-plan-summary"><dt>Estimated transfer</dt><dd>{pack.assets.length?size(pack.estimated_bytes):'Not recorded'}</dd><dt>Transfer limit</dt><dd>{pack.assets.length?size(pack.max_bytes):'Not recorded'}</dd><dt>Storage allowance</dt><dd>{pack.assets.length?size(pack.storage_bytes??pack.max_bytes):'Not recorded'}</dd><dt>Available storage</dt><dd>{size(health?.free_bytes)}</dd><dt>Space after transfer</dt><dd>{health?.free_bytes!=null&&pack.assets.length?`${size(Math.max(0,health.free_bytes-(pack.storage_bytes??pack.max_bytes)))} minimum estimate`:'Not available'}</dd><dt>Integrity</dt><dd>Local SHA-256 recorded after transfer. Publisher comparison only when a checksum is supplied.</dd></dl>
        {pack.manual_url && <p><a href={pack.manual_url} target="_blank" rel="noopener noreferrer">{pack.id === 'survival' ? 'Scouting America Wilderness Survival pamphlet (personal download)' : 'Open publisher’s download page'}</a></p>}
        {pack.id==='translation'&&onBrowse&&<Button onClick={()=>onBrowse('Translate')}>Open Translate</Button>}
        {blocked(pack)?<p className="download-warning" role="status">{blocked(pack)}</p>:<p className="download-transfer-note">Review the source and rights below. Starting a download asks for confirmation; browsing this plan makes no external requests.</p>}
        {pack.assets.map(asset=><section className="download-asset" key={asset.id} aria-label={`Source details for ${asset.id}`}><h4>{title(asset.id)}</h4><dl><dt>Source</dt><dd>{asset.source_url||'Not recorded'}</dd><dt>License</dt><dd>{asset.license||'Not recorded'}</dd><dt>Edition</dt><dd>{asset.edition||'Not recorded'}</dd><dt>Destination</dt><dd><code>{asset.destination}</code></dd><dt>Last checked</dt><dd>{date(asset.checked_at)}{asset.refresh_days?` · Review every ${asset.refresh_days} days`:''}</dd><dt>Verification</dt><dd>{asset.status==='VERIFIED'?(asset.publisher_sha256_verified?'Publisher checksum matched':'Local hash recorded; publisher not verified'):'Not downloaded / verified'}{asset.publisher_sha256&&!asset.publisher_sha256_verified?' · Publisher checksum supplied for comparison':''}</dd></dl>{asset.notice&&<p className="download-asset-note">{asset.notice}</p>}</section>)}
        <ol className="download-steps" aria-label="Download steps"><li><span>1</span> Review plan</li><li><span>2</span> Confirm transfer</li><li><span>3</span> Verify files</li></ol>
      </>:<p>Select a registered pack to inspect its plan.</p>}</aside>
    </div>}
    {(transfer||jobError)&&<section className="download-job" aria-labelledby="download-job-title"><h2 id="download-job-title">{transfer?`${title(transfer.pack.id)} transfer`:'Transfer status'}</h2>{jobError&&<p className="catalog-notice" role="alert">{jobError}</p>}{transfer&&<><p role="status" aria-live="polite">{cancelRequested&&!terminal(transfer.job)?'Cancellation requested…':title(transfer.job.state)} · {transfer.job.done} / {transfer.job.total} files processed</p><progress aria-label="Download progress" value={transfer.job.progress} max={100}/>{transfer.job.error&&<p role="alert">{transfer.job.error}</p>}{transfer.job.state==='completed'&&<p>Transfer finished. Check the recorded verification for each file below; a local hash alone does not verify the publisher.</p>}{transfer.job.state==='completed'&&<div aria-live="polite">
      {transfer.pack.id==='translation'&&onBrowse&&<Button variant="primary" onClick={()=>onBrowse('Translate')}>Translate offline</Button>}
      {catalogRefresh?.state==='running'&&<p role="status">Updating your library…</p>}
      {catalogRefresh?.state==='failed'&&<><p role="alert">Files downloaded, but the library could not be refreshed: {catalogRefresh.error}</p><Button onClick={()=>void retryCatalogRefresh()}>Retry library refresh</Button></>}
      {catalogRefresh?.state==='completed'&&<><p>Library updated.</p>{destinationCategory&&catalogRefresh.categories?.includes(destinationCategory)&&onBrowse&&<Button variant="primary" onClick={()=>onBrowse(destinationCategory)}>View in {destinationCategory}</Button>}</>}
    </div>}{running?<Button disabled={busy||cancelRequested} onClick={()=>void cancel()}>{cancelRequested?'Canceling…':'Cancel download'}</Button>:['failed','cancelled'].includes(transfer.job.state)&&<><Button disabled={busy||!retryPack||!!blocked(retryPack)} onClick={()=>{if(retryPack)void start(retryPack);}}>Review and retry download</Button>{!retryPack&&<p>This pack is no longer in the current registry. Reload the download information before retrying.</p>}</>}</>}</section>}
    {downloads.length>0&&<section className="download-completed" aria-labelledby="download-completed-title"><h2 id="download-completed-title">Downloaded files</h2><div>{downloads.map(({asset,pack:packId})=><article key={`${packId}-${asset.id}`}><Icon name="check"/><div><h3>{asset.destination.split('/').pop()}</h3><p>{size(asset.downloaded_bytes)} · Downloaded {date(asset.downloaded_at)}</p><p><code>{asset.destination}</code></p><p>{asset.publisher_sha256_verified?'Publisher checksum matched':'Local hash recorded · Publisher not verified'}</p></div></article>)}</div></section>}
  </div>;
}
