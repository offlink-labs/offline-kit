import {useConfirmation} from '../../packages/ui/src/confirm';
import React, {useEffect, useRef, useState} from 'react';
import {Button, SearchForm, SearchInput} from '../../packages/ui/src/primitives';
import './map-source-browser.css';

type Location = {id:string; name:string; kind:string; aliases?:string[]};
type Artifact = {
  id:string; location_id:string; provider_id:string; name:string; edition:string;
  source_url:string; source_page:string; source_snapshot_date:string|null;
  license:string; attribution:string; format:string; bytes:number|null; max_bytes:number;
  sha256:string; coverage?:{type:string;coordinates:number[][][]}; capabilities?:string[];
  enabled:boolean; verification?:{status:string;evidence?:string|null};
};
type DownloadJob = {job_id:string;artifact_id:string;state:string;bytes_done:number;bytes_total:number;error?:string|null};
type InstallJob = {job_id:string;package_id:string;state:string;bytes_done:number;bytes_total:number;error?:string|null};

async function read<T>(path:string, signal?:AbortSignal):Promise<T>{
  const response=await fetch(path,{cache:'no-store',signal});
  if(!response.ok){let detail=`Request failed (${response.status}).`;try{detail=(await response.json()).detail||detail;}catch{/* Keep the HTTP status. */}throw new Error(detail);}
  return response.json();
}
async function write<T>(path:string, body:unknown):Promise<T>{
  const session=await read<{csrf_token:string}>('/api/session');
  const response=await fetch(path,{method:'POST',cache:'no-store',headers:{'Content-Type':'application/json','X-CSRF-Token':session.csrf_token},body:JSON.stringify(body)});
  if(!response.ok){let detail=`Request failed (${response.status}).`;try{detail=(await response.json()).detail||detail;}catch{/* Keep the HTTP status. */}throw new Error(detail);}
  return response.json();
}
const terminal=(state:string)=>['downloaded','failed','cancelled'].includes(state);
const installTerminal=(state:string)=>['installed','failed','cancelled'].includes(state);
const size=(bytes:number|null|undefined)=>bytes==null?'Size not verified':bytes>=1_000_000_000?`${(bytes/1_000_000_000).toFixed(2)} GB`:bytes>=1_000_000?`${(bytes/1_000_000).toFixed(1)} MB`:`${Math.ceil(bytes/1000)} KB`;

/** Search reviewed local map metadata, then explicitly download the provider's original bytes. */
export function MapSourceBrowser({onView,onDownloaded,initialQuery='',compact=false}:{compact?:boolean;initialQuery?:string;onView?:(regionId:string)=>void;onDownloaded?:()=>void}){
  const confirmAction = useConfirmation();

  const [query,setQuery]=useState(initialQuery),[locations,setLocations]=useState<Location[]>([]);
  const [selected,setSelected]=useState<Location|null>(null),[artifacts,setArtifacts]=useState<Artifact[]>([]);
  const [loading,setLoading]=useState(false),[error,setError]=useState(''),[searched,setSearched]=useState(false);
  const [job,setJob]=useState<DownloadJob|null>(null),[busy,setBusy]=useState(false),[cancelRequested,setCancelRequested]=useState(false);
  const [workflowArtifact,setWorkflowArtifact]=useState<Artifact|null>(null);
  const [installJob,setInstallJob]=useState<InstallJob|null>(null),[installBusy,setInstallBusy]=useState(false),[installCancelRequested,setInstallCancelRequested]=useState(false);
  const mounted=useRef(true);
  useEffect(()=>{mounted.current=true;return()=>{mounted.current=false;};},[]);

  // Recover the latest local transfer after navigating to Downloads and back.
  useEffect(()=>{
    const controller=new AbortController();
    async function restore(){
      try{
        const [data,installs]=await Promise.all([
          read<{jobs:DownloadJob[]}>('/api/maps/downloads/jobs',controller.signal),
          read<{jobs:InstallJob[]}>('/api/maps/regions/jobs',controller.signal),
        ]);
        const candidate=[...(data.jobs||[])].reverse().find(item=>['queued','downloading','downloaded'].includes(item.state));
        if(!candidate||controller.signal.aborted)return;
        const artifact=await read<Artifact>(`/api/maps/sources/artifacts/${encodeURIComponent(candidate.artifact_id)}`,controller.signal);
        if(controller.signal.aborted)return;
        setWorkflowArtifact(artifact);setJob(candidate);
        const install=(installs.jobs||[]).find(item=>item.package_id===candidate.artifact_id);
        if(install)setInstallJob(install);
      }catch(reason){if(!controller.signal.aborted)setError(String((reason as Error).message));}
    }
    void restore();
    return()=>controller.abort();
  },[]);

  useEffect(()=>{if(initialQuery)void search();},[initialQuery]);

  async function search(event?:React.FormEvent){
    event?.preventDefault();setLoading(true);setError('');setSearched(true);setSelected(null);setArtifacts([]);
    try{const data=await read<{locations:Location[]}>(`/api/maps/sources/locations?q=${encodeURIComponent(query.trim())}`);if(mounted.current)setLocations(data.locations||[]);}
    catch(reason){if(mounted.current)setError(String((reason as Error).message));}
    finally{if(mounted.current)setLoading(false);}
  }
  async function choose(location:Location){
    setSelected(location);setArtifacts([]);setError('');setLoading(true);
    try{const data=await read<{artifacts:Artifact[]}>(`/api/maps/sources/locations/${encodeURIComponent(location.id)}/artifacts`);if(mounted.current)setArtifacts(data.artifacts||[]);}
    catch(reason){if(mounted.current)setError(String((reason as Error).message));}
    finally{if(mounted.current)setLoading(false);}
  }
  async function start(artifact:Artifact){
    if(!artifact.enabled||busy||job&&!terminal(job.state))return;
    const confirmed=(await confirmAction("Download map", `Download ${artifact.name} (${size(artifact.bytes)}) from ${new URL(artifact.source_url).hostname}?\n\nEdition: ${artifact.edition}\nLicense: ${artifact.license}\n\nThe original file will be saved to knowledge/maps on this SSD. It will not be installed automatically.`));
    if(!confirmed)return;
    setBusy(true);setError('');setCancelRequested(false);
    try{const next=await write<DownloadJob>('/api/maps/downloads',{artifact_id:artifact.id,consent:true});if(mounted.current){setWorkflowArtifact(artifact);setInstallJob(null);setJob(next);}}
    catch(reason){if(mounted.current)setError(String((reason as Error).message));}
    finally{if(mounted.current)setBusy(false);}
  }
  async function cancel(){
    if(!job||busy||cancelRequested)return;
    setBusy(true);setCancelRequested(true);
    try{const next=await write<DownloadJob>(`/api/maps/downloads/jobs/${encodeURIComponent(job.job_id)}/cancel`,{});if(mounted.current)setJob(next);}
    catch(reason){if(mounted.current){setError(String((reason as Error).message));setCancelRequested(false);}}
    finally{if(mounted.current)setBusy(false);}
  }
  async function install(){
    if(!workflowArtifact||job?.state!=='downloaded'||installBusy||installJob&&!installTerminal(installJob.state))return;
    const confirmed=(await confirmAction("Install map", `Install ${workflowArtifact.name} (${size(workflowArtifact.bytes)})?\n\nThe verified original will remain in knowledge/maps. Installation copies it into the managed map library and registers it for viewing. No conversion is performed.`));
    if(!confirmed)return;
    setInstallBusy(true);setError('');setInstallCancelRequested(false);
    try{
      const next=await write<InstallJob>(`/api/maps/downloads/${encodeURIComponent(workflowArtifact.id)}/${encodeURIComponent(workflowArtifact.edition)}/install`,{consent:true,sha256:workflowArtifact.sha256});
      if(mounted.current)setInstallJob(next);
    }catch(reason){if(mounted.current)setError(String((reason as Error).message));}
    finally{if(mounted.current)setInstallBusy(false);}
  }
  async function cancelInstall(){
    if(!installJob||installBusy||installCancelRequested)return;
    setInstallBusy(true);setInstallCancelRequested(true);
    try{const next=await write<InstallJob>(`/api/maps/regions/jobs/${encodeURIComponent(installJob.job_id)}/cancel`,{});if(mounted.current)setInstallJob(next);}
    catch(reason){if(mounted.current){setError(String((reason as Error).message));setInstallCancelRequested(false);}}
    finally{if(mounted.current)setInstallBusy(false);}
  }
  useEffect(()=>{
    if(!job||terminal(job.state))return;
    const controller=new AbortController();let timer:number|undefined;
    const poll=async()=>{
      try{const next=await read<DownloadJob>(`/api/maps/downloads/jobs/${encodeURIComponent(job.job_id)}`,controller.signal);if(controller.signal.aborted)return;setJob(next);setError('');if(terminal(next.state)){setCancelRequested(false);return;}}
      catch(reason){if(controller.signal.aborted)return;setError(String((reason as Error).message));}
      timer=window.setTimeout(poll,1000);
    };
    timer=window.setTimeout(poll,500);
    return()=>{controller.abort();window.clearTimeout(timer);};
  },[job?.job_id,job?.state]);
  useEffect(()=>{
    if(!installJob||installTerminal(installJob.state))return;
    const controller=new AbortController();let timer:number|undefined;
    const poll=async()=>{
      try{const next=await read<InstallJob>(`/api/maps/regions/jobs/${encodeURIComponent(installJob.job_id)}`,controller.signal);if(controller.signal.aborted)return;setInstallJob(next);setError('');if(installTerminal(next.state)){setInstallCancelRequested(false);return;}}
      catch(reason){if(controller.signal.aborted)return;setError(String((reason as Error).message));}
      timer=window.setTimeout(poll,1000);
    };
    timer=window.setTimeout(poll,500);
    return()=>{controller.abort();window.clearTimeout(timer);};
  },[installJob?.job_id,installJob?.state]);
  useEffect(()=>{if(job&&terminal(job.state))setCancelRequested(false);},[job?.state]);
  const notifiedDownload=useRef<string|null>(null);
  useEffect(()=>{
    if(job?.state==='downloaded'&&notifiedDownload.current!==job.job_id){notifiedDownload.current=job.job_id;onDownloaded?.();}
  },[job?.job_id,job?.state,onDownloaded]);
  useEffect(()=>{if(installJob&&installTerminal(installJob.state))setInstallCancelRequested(false);},[installJob?.state]);

  return <section className="map-source-browser" aria-labelledby="map-source-title">
    <h3 id="map-source-title">{compact?'Available downloads':'Find a map to download'}</h3>
    <p>Search locations and map-source listings. Downloads are enabled after the exact package is reviewed; available downloads come from the listed provider and are saved to this SSD.</p>
    {!compact&&<SearchForm className="map-region-filter" onSubmit={search}>
      <label htmlFor="map-source-query">Location</label>
      <SearchInput id="map-source-query" type="search" value={query} maxLength={160} autoComplete="off" onChange={event=>setQuery(event.target.value)} placeholder="City, region, or country"/>
      <Button type="submit" variant="primary" busy={loading}>Search maps</Button>
    </SearchForm>}
    {error&&<p role="alert">{error}</p>}
    {searched&&!loading&&locations.length===0&&!error&&<p className="map-empty" role="status">No download available for this location in the current source catalog.</p>}
    {locations.length>0&&<div aria-label="Map locations">{locations.map(location=><article className="map-data-card" key={location.id}>
      <h4>{location.name}</h4><p>{location.kind}</p>
      <Button variant="quiet" aria-expanded={selected?.id===location.id} onClick={()=>void choose(location)}>{selected?.id===location.id?'Refresh map options':'View map options'}</Button>
      {selected?.id===location.id&&<div aria-live="polite">{loading?<p role="status">Loading reviewed map options…</p>:artifacts.length===0?<p>No reviewed downloads are available for this location.</p>:artifacts.map(artifact=><article className="map-data-card" key={artifact.id}>
        <h5>{artifact.name}</h5>
        <p>{artifact.format.replace(/-/g,' ').toUpperCase()} · {size(artifact.bytes)} · {artifact.edition}</p>
        <details><summary>Source, coverage and license</summary>
          <p>Provider: {artifact.provider_id} · Snapshot: {artifact.source_snapshot_date||'not recorded'}</p>
          <p>License: {artifact.license}. {artifact.attribution}</p>
          <p>Verification: {artifact.verification?.status||'not reviewed'}{artifact.sha256?` · SHA-256 ${artifact.sha256}`:''}</p>
          {artifact.verification?.evidence&&<p>{artifact.verification.evidence}</p>}
          <p><a href={artifact.source_page} target="_blank" rel="noopener noreferrer">Provider details</a></p>
          <p><a href={artifact.source_url} target="_blank" rel="noopener noreferrer">Original download source</a></p>
        </details>
        <Button variant="primary" disabled={!artifact.enabled||!!job&&!terminal(job.state)} busy={busy} onClick={()=>void start(artifact)}>{artifact.enabled?'Download map':'Not available for download'}</Button>
      </article>)}</div>}
    </article>)}</div>}
    {job&&<section className="map-data-card" aria-labelledby="map-source-job-title">
      <h4 id="map-source-job-title">Map download</h4>
      <p role="status" aria-live="polite">{cancelRequested&&!terminal(job.state)?'Cancellation requested…':job.state==='queued'?'Waiting for another map operation to finish':job.state==='downloading'?`Downloading ${size(job.bytes_done)} of ${size(job.bytes_total)}`:job.state}</p>
      {job.bytes_total>0&&<progress aria-label="Map download progress" max={job.bytes_total} value={job.bytes_done}/>}
      {job.error&&<p role="alert">{job.error}</p>}
      {job.state==='downloaded'&&<p>Download verified and saved to knowledge/maps. Install it when you’re ready.</p>}
      {job.state==='downloaded'&&installJob?.state!=='installed'&&<Button variant="primary" disabled={!workflowArtifact||installBusy||!!installJob&&!installTerminal(installJob.state)} busy={installBusy} onClick={()=>void install()}>{installJob?.state==='failed'||installJob?.state==='cancelled'?'Review and retry installation':'Install map'}</Button>}
      {job.state==='failed'&&<Button disabled={busy} onClick={()=>setJob(null)}>Dismiss error</Button>}
      {!terminal(job.state)&&<Button disabled={busy||cancelRequested} onClick={()=>void cancel()}>{cancelRequested?'Canceling…':'Cancel download'}</Button>}
      {installJob&&<div aria-live="polite"><p role="status">{installCancelRequested&&!installTerminal(installJob.state)?'Cancellation requested…':installJob.state==='queued'?'Waiting for another map operation to finish':installJob.state==='installed'?'Installed':installJob.state==='copying'?`Installing ${size(installJob.bytes_done)} of ${size(installJob.bytes_total)}`:installJob.state}</p>
        {installJob.bytes_total>0&&installJob.state!=='installed'&&<progress aria-label="Map installation progress" max={installJob.bytes_total} value={installJob.bytes_done}/>}
        {installJob.error&&<p role="alert">{installJob.error}</p>}
        {installJob.state==='installed'&&<><p>Installed and ready to view. The downloaded original remains available for recovery or reinstall.</p><Button variant="primary" disabled={!onView} onClick={()=>onView?.(workflowArtifact?.id||installJob.package_id)}>View map</Button></>}
        {!installTerminal(installJob.state)&&<Button disabled={installBusy||installCancelRequested} onClick={()=>void cancelInstall()}>{installCancelRequested?'Canceling…':'Cancel installation'}</Button>}
      </div>}
    </section>}
  </section>;
}

type ListedMapJob = DownloadJob & {name?:string;source_name?:string};
type ListedInstallJob = InstallJob & {message?:string};

/** Read-only map transfer status surface for the shared Downloads destination. */
export function MapDownloadJobs({onManageMaps}:{onManageMaps?:()=>void}){
  const [jobs,setJobs]=useState<ListedMapJob[]>([]),[error,setError]=useState(''),[busyId,setBusyId]=useState<string|null>(null);
  const [installJobs,setInstallJobs]=useState<ListedInstallJob[]>([]);
  const [canceling,setCanceling]=useState<string|null>(null);
  const mounted=useRef(true);
  useEffect(()=>{mounted.current=true;return()=>{mounted.current=false;};},[]);
  const active=jobs.some(job=>job.state==='queued'||job.state==='downloading')||installJobs.some(job=>['queued','downloading','copying','verifying','activating'].includes(job.state));

  useEffect(()=>{
    let controller:AbortController|undefined;
    let timer:number|undefined;
    let mountedEffect=true;
    const refresh=async()=>{
      controller=new AbortController();
      try{
        const [data,installData]=await Promise.all([
          read<{jobs:ListedMapJob[]}>('/api/maps/downloads/jobs',controller.signal),
          read<{jobs:ListedInstallJob[]}>('/api/maps/regions/jobs',controller.signal),
        ]);
        if(!mountedEffect||controller.signal.aborted)return;
        setJobs(data.jobs||[]);setInstallJobs(installData.jobs||[]);setError('');
      }catch(reason){
        if(!mountedEffect||controller.signal.aborted)return;
        setError(String((reason as Error).message));
      }
      if(mountedEffect)timer=window.setTimeout(refresh,active?1000:5000);
    };
    void refresh();
    return()=>{mountedEffect=false;controller?.abort();window.clearTimeout(timer);};
  },[active]);

  async function cancel(job:ListedMapJob){
    if(busyId)return;
    setBusyId(job.job_id);setCanceling(job.job_id);setError('');
    try{
      const next=await write<ListedMapJob>(`/api/maps/downloads/jobs/${encodeURIComponent(job.job_id)}/cancel`,{});
      if(mounted.current)setJobs(current=>current.map(item=>item.job_id===job.job_id?next:item));
    }catch(reason){if(mounted.current)setError(String((reason as Error).message));}
    finally{if(mounted.current){setBusyId(null);setCanceling(null);}}
  }
  async function cancelInstall(job:ListedInstallJob){
    if(busyId)return;
    setBusyId(job.job_id);setCanceling(job.job_id);setError('');
    try{
      const next=await write<ListedInstallJob>(`/api/maps/regions/jobs/${encodeURIComponent(job.job_id)}/cancel`,{});
      if(mounted.current)setInstallJobs(current=>current.map(item=>item.job_id===job.job_id?next:item));
    }catch(reason){if(mounted.current)setError(String((reason as Error).message));}
    finally{if(mounted.current){setBusyId(null);setCanceling(null);}}
  }

  return <section className="map-download-jobs" aria-labelledby="map-download-jobs-title">
    <h2 id="map-download-jobs-title">Map downloads</h2>
    <p>Map downloads are saved to this SSD. Install and View are managed in Maps.</p>
    {error&&<p role="alert">{error}</p>}
    {!jobs.length&&!installJobs.length&&!error&&<p role="status">No map downloads or installations yet.</p>}
    {installJobs.map(job=>{
      const isActive=['queued','downloading','copying','verifying','activating'].includes(job.state);
      const label=job.package_id.split('-').map(part=>part.charAt(0).toUpperCase()+part.slice(1)).join(' ');
      return <article className="map-data-card" key={`install-${job.job_id}`}>
        <h3>{label} · Install</h3>
        <p role="status" aria-live={isActive?'polite':undefined}>{canceling===job.job_id&&isActive?'Cancellation requested…':job.state==='queued'?'Waiting for another map operation to finish':job.state==='copying'?`Installing ${size(job.bytes_done)} of ${size(job.bytes_total)}`:job.state}</p>
        {job.bytes_total>0&&<progress aria-label={`Installing ${label}`} max={job.bytes_total} value={job.bytes_done}/>}
        {job.message&&<p>{job.message}</p>}
        {isActive&&<Button disabled={busyId===job.job_id||canceling===job.job_id} onClick={()=>void cancelInstall(job)}>Cancel installation</Button>}
      </article>;
    })}
    {jobs.map(job=>{
      const isActive=job.state==='queued'||job.state==='downloading';
      const label=job.name||job.artifact_id.split('-').map(part=>part.charAt(0).toUpperCase()+part.slice(1)).join(' ');
      return <article className="map-data-card" key={job.job_id}>
        <h3>{label}</h3>
        {job.source_name&&<p>Source: {job.source_name}</p>}
        <p role="status" aria-live={isActive?'polite':undefined}>{canceling===job.job_id&&isActive?'Cancellation requested…':job.state==='queued'?'Waiting for another map operation to finish':job.state==='downloading'?`Downloading ${size(job.bytes_done)} of ${size(job.bytes_total)}`:job.state}</p>
        {job.bytes_total>0&&<progress aria-label={`Downloading ${label}`} max={job.bytes_total} value={job.bytes_done}/>}
        {job.error&&<p role="alert">{job.error}</p>}
        {isActive&&<Button disabled={busyId===job.job_id||canceling===job.job_id} onClick={()=>void cancel(job)}>{canceling===job.job_id?'Canceling…':'Cancel download'}</Button>}
        {job.state==='downloaded'&&onManageMaps&&<Button variant="quiet" onClick={onManageMaps}>Install or view in Maps</Button>}
      </article>;
    })}
  </section>;
}
