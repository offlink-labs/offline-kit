import {Icon} from './Home';
import {useConfirmation} from '../../packages/ui/src/confirm';
import React, {useEffect, useRef, useState} from 'react';
import {Button, SearchForm, SearchInput} from '../../packages/ui/src/primitives';
import './map-source-browser.css';

type Location = {id:string; name:string; kind:string; aliases?:string[]};
type StoragePreview = {
  installed_bytes:number|null; retained_bytes:number|null; free_bytes:number|null;
  download_required:number|null; install_required:number|null;
};
type Artifact = {
  compatibility_reason?:string|null; recommended?:boolean; storage?:StoragePreview|null;
  id:string; location_id:string; provider_id:string; name:string; edition:string;
  source_url:string; source_page:string; source_snapshot_date:string|null;
  license:string; attribution:string; format:string; bytes:number|null; max_bytes:number;
  sha256:string; coverage?:{type:string;coordinates:number[][][]}; capabilities?:string[];
  area_name?:string; coverage_match?:'direct'|'parent'|'overlap'; provider_name?:string;
  installer_profile?:string; inner_bytes?:number; inner_sha256?:string;
  enabled:boolean; verification?:{status:string;evidence?:string|null};
};
type SavedMap = {id:string;name?:string;edition:string;sha256:string;state:string;bytes:number;installable:boolean};
type Region = {id:string;installed:boolean;installed_edition:string;verification_state:string;sha256:string};
type DownloadJob = {edition?:string;sha256?:string;job_id:string;artifact_id:string;state:string;bytes_done:number;bytes_total:number;error?:string|null};
type InstallJob = {edition?:string;sha256?:string;job_id:string;package_id:string;state:string;bytes_done:number;bytes_total:number;error?:string|null};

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
function savedJob(artifact:Artifact):DownloadJob{
  return {job_id:'local-'+artifact.id+'-'+artifact.edition,artifact_id:artifact.id,
    state:'downloaded',bytes_done:artifact.bytes??0,bytes_total:artifact.bytes??0};
}
const terminal=(state:string)=>['downloaded','failed','cancelled'].includes(state);
const installTerminal=(state:string)=>['installed','failed','cancelled'].includes(state);
const size=(bytes:number|null|undefined)=>bytes==null?'Size not verified':bytes<1000?`${bytes} B`:bytes>=1_000_000_000?`${(bytes/1_000_000_000).toFixed(2)} GB`:bytes>=1_000_000?`${(bytes/1_000_000).toFixed(1)} MB`:`${Math.ceil(bytes/1000)} KB`;

function compatibility(artifact:Artifact):string|null {
  if(artifact.compatibility_reason)return artifact.compatibility_reason;
  if(['osm.pbf','pbf'].includes(artifact.format))return 'Raw map data requires conversion.';
  if(['gpkg','geopackage'].includes(artifact.format))return 'Only registered local GeoPackages can be installed in Your maps.';
  const supported=(artifact.format==='pmtiles'&&artifact.installer_profile==='pmtiles-v3-region')||
    (artifact.format==='pmtiles-shortbread-zip'&&artifact.installer_profile==='pmtiles-v3-shortbread-zip');
  return artifact.enabled&&supported?null:'Unavailable for this edition. Review and installer approval are required.';
}

function spaceIssue(storage:Artifact['storage'],saved:boolean):string|null {
  if(storage===undefined)return null; // Older catalogs rely on the installer preflight.
  const required=saved?storage?.install_required:storage?.download_required;
  if(required==null||storage?.free_bytes==null||storage.installed_bytes==null||storage.retained_bytes==null)
    return 'Storage estimate unavailable. Refresh map options to check the SSD.';
  return storage.free_bytes<required?
    `Insufficient space. Free at least ${size(required-storage.free_bytes)} more on this SSD, then refresh map options.`:null;
}

function storageSummary(artifact:Artifact,saved:boolean){
  const storage=artifact.storage;
  if(!storage)return '';
  return `\nTotal kept after installation: ${size(storage.retained_bytes)}\nFree space needed including reserve: ${size(saved?storage.install_required:storage.download_required)}`;
}

// Read the local catalog again at consent time, even when opened from Your maps.
export async function installationPreview(item:Pick<Artifact,'id'|'edition'|'sha256'|'bytes'|'format'>){
  const candidate=await read<Artifact>(`/api/maps/sources/artifacts/${encodeURIComponent(item.id)}`);
  if(candidate.id!==item.id||candidate.edition!==item.edition||candidate.sha256!==item.sha256||
      candidate.bytes!==item.bytes||candidate.format!==item.format)
    throw new Error('The map edition changed. Refresh map options before installing.');
  const reason=compatibility(candidate)||spaceIssue(candidate.storage??null,true);
  if(reason)throw new Error(reason);
  return installationMessage(candidate);
}

function installationMessage(target:Artifact){
  const installed=target.storage?.installed_bytes??target.inner_bytes??target.bytes;
  return `Install ${target.name} (${size(installed)})?\nEdition: ${target.edition}\nLicense: ${target.license}${storageSummary(target,true)}`;
}

function StorageFacts({artifact,saved}:{artifact:Artifact;saved:boolean}){
  const storage=artifact.storage;
  if(!storage)return artifact.inner_bytes?<p>Installed map file: {size(artifact.inner_bytes)}. The original is kept separately.</p>:null;
  return <>
    <dl className="map-storage">
      <div><dt>Download</dt><dd>{size(artifact.bytes)}{saved?' (saved)':''}</dd></div>
      <div><dt>Installed map</dt><dd>{size(storage.installed_bytes)}</dd></div>
      <div><dt>Total kept</dt><dd>{size(storage.retained_bytes)}</dd></div>
      <div><dt>Free space needed</dt><dd>{size(saved?storage.install_required:storage.download_required)}</dd></div>
      <div><dt>Available on SSD</dt><dd>{size(storage.free_bytes)}</dd></div>
    </dl>
    <p className="map-storage-note">Total kept includes the original and managed copies. Free space covers {saved?'installation':'download through installation'} and the safety reserve.</p>
  </>;
}

/** Search reviewed local map metadata, then explicitly download the provider's original bytes. */
export function MapSourceBrowser({onView,onDownloaded,initialQuery='',compact=false}:{compact?:boolean;initialQuery?:string;onView?:(regionId:string)=>void;onDownloaded?:()=>void}){
  const confirmAction = useConfirmation();

  const [query,setQuery]=useState(initialQuery),[locations,setLocations]=useState<Location[]>([]);
  const [selected,setSelected]=useState<Location|null>(null),[artifacts,setArtifacts]=useState<Artifact[]>([]);
  const [loading,setLoading]=useState(false),[error,setError]=useState(''),[searched,setSearched]=useState(false);
  const [job,setJob]=useState<DownloadJob|null>(null),[busy,setBusy]=useState(false),[cancelRequested,setCancelRequested]=useState(false);
  const [saved,setSaved]=useState<SavedMap[]>([]);
  const [regions,setRegions]=useState<Region[]>([]);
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
        const transfer=data.jobs.find(item=>!terminal(item.state));
        const install=installs.jobs.find(item=>item.edition&&!installTerminal(item.state));
        const id=transfer?.artifact_id??install?.package_id;
        if(!id||controller.signal.aborted)return;
        const artifact=await read<Artifact>(`/api/maps/sources/artifacts/${encodeURIComponent(id)}`,controller.signal);
        if(controller.signal.aborted)return;
        if(transfer&&transfer.edition===artifact.edition&&transfer.sha256===artifact.sha256){
          setWorkflowArtifact(artifact);setJob(transfer);
        }else if(install&&install.package_id===id&&install.edition===artifact.edition&&
          install.sha256===(artifact.inner_sha256??artifact.sha256)){
          setWorkflowArtifact(artifact);setJob(savedJob(artifact));setInstallJob(install);
        }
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
    try{
      const [data,local,installed]=await Promise.all([
        read<{artifacts:Artifact[]}>(`/api/maps/sources/locations/${encodeURIComponent(location.id)}/artifacts`),
        read<{downloads:SavedMap[]}>('/api/maps/downloads/local'),
        read<{packages:Region[]}>('/api/maps/regions'),
      ]);
      if(mounted.current){
        setArtifacts(data.artifacts||[]);setSaved(local.downloads||[]);setRegions(installed.packages||[]);
        // A fresh inventory supersedes completed job state, including missing or changed files.
        if(job?.state==='downloaded'&&(!installJob||installTerminal(installJob.state))&&
            data.artifacts.some(row=>row.id===job.artifact_id)){
          setWorkflowArtifact(null);setJob(null);setInstallJob(null);
        }
      }
    }
    catch(reason){if(mounted.current)setError(String((reason as Error).message));}
    finally{if(mounted.current)setLoading(false);}
  }
  async function start(artifact:Artifact){
    if(compatibility(artifact)||spaceIssue(artifact.storage,false)||busy||job&&!terminal(job.state))return;
    const confirmed=(await confirmAction("Download map", `Download ${artifact.name} (${size(artifact.bytes)}) from ${new URL(artifact.source_url).hostname}?\n\nEdition: ${artifact.edition}\nLicense: ${artifact.license}${storageSummary(artifact,false)}\n\nThe original file will be saved to knowledge/maps on this SSD. It will not be installed automatically.`));
    if(!confirmed)return;
    setBusy(true);setError('');setCancelRequested(false);
    try{const next=await write<DownloadJob>('/api/maps/downloads',{artifact_id:artifact.id,edition:artifact.edition,sha256:artifact.sha256,consent:true});if(mounted.current){setWorkflowArtifact(artifact);setInstallJob(null);setJob(next);}}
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
  async function install(original?:Artifact){
    const target=original??workflowArtifact;
    if(!target||compatibility(target)||spaceIssue(target.storage,true)||(!original&&job?.state!=='downloaded')||installBusy||installJob&&!installTerminal(installJob.state))return;
    setInstallBusy(true);setError('');setInstallCancelRequested(false);
    try{
      const preview=target.storage===undefined?installationMessage(target):await installationPreview(target);
      if(!mounted.current)return;
      const confirmed=await confirmAction("Install map", `${preview}\n\nThe verified original will remain in knowledge/maps. Installation copies it into the managed map library and registers it for viewing. No conversion is performed.`);
      if(!confirmed||!mounted.current)return;
      if(original){
        setWorkflowArtifact(original);
        setJob(savedJob(original));
        setInstallJob(null);
      }
      const next=await write<InstallJob>(`/api/maps/downloads/${encodeURIComponent(target.id)}/${encodeURIComponent(target.edition)}/install`,{consent:true,sha256:target.sha256});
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
    if(job?.state==='downloaded'&&workflowArtifact&&notifiedDownload.current!==job.job_id){
      notifiedDownload.current=job.job_id;
      const {id,name,edition,sha256,bytes}=workflowArtifact;
      if(bytes!=null)setSaved(previous=>[
        ...previous.filter(row=>row.id!==id||row.edition!==edition),
        {id,name,edition,sha256,bytes,state:'downloaded',installable:true},
      ]);
      onDownloaded?.();
    }
  },[job?.job_id,job?.state,workflowArtifact,onDownloaded]);
  useEffect(()=>{if(installJob&&installTerminal(installJob.state))setInstallCancelRequested(false);},[installJob?.state]);

  function action(artifact:Artifact){
    const current=workflowArtifact?.id===artifact.id&&workflowArtifact.edition===artifact.edition&&workflowArtifact.sha256===artifact.sha256;
    const installed=regions.some(row=>row.id===artifact.id&&row.installed&&row.installed_edition===artifact.edition&&
      row.verification_state==='verified'&&row.sha256===(artifact.inner_sha256??artifact.sha256));
    if(current&&installJob?.state==='installed')return <p>Installed. View below.</p>;
    if(installed)return <Button disabled={!onView} onClick={()=>onView?.(artifact.id)}>View map</Button>;
    if(regions.some(row=>row.id===artifact.id&&row.installed))
      return <p>Another edition or an unverified copy is installed. Manage it in Your maps first.</p>;
    const reason=compatibility(artifact);
    if(reason)return <p>{reason}</p>;
    if(current&&job&&(!terminal(job.state)||job.state==='downloaded'))return <p>See map progress below.</p>;
    const blocked=busy||installBusy||!!job&&!terminal(job.state)||!!installJob&&!installTerminal(installJob.state);
    const local=saved.find(row=>row.id===artifact.id&&row.edition===artifact.edition);
    if(local?.state==='missing')return <p>Saved file is missing. Review its download record in Your maps before retrying.</p>;
    if(local&&(local.sha256!==artifact.sha256||local.bytes!==artifact.bytes||local.state!=='downloaded'||!local.installable))
      return <p>Saved file differs from this edition. Review it in Your maps before retrying.</p>;
    const downloaded=local?.state==='downloaded';
    const duplicate=!downloaded&&artifact.sha256&&saved.find(row=>row.id!==artifact.id&&
      row.state==='downloaded'&&row.sha256===artifact.sha256&&row.bytes===artifact.bytes);
    const issue=spaceIssue(artifact.storage,downloaded);
    return <>
      <StorageFacts artifact={artifact} saved={downloaded}/>
      {duplicate&&<p className="map-storage-alert">Same file already saved as {duplicate.name||duplicate.id}. Downloading again keeps a separate copy.</p>}
      {issue&&<p className="map-storage-alert">{issue}</p>}
      <Button variant="primary" disabled={blocked||!!issue} onClick={()=>void (downloaded?install(artifact):start(artifact))}>
        {downloaded?'Install saved map':'Download map'}
      </Button>
    </>;
  }

  const installIssue=workflowArtifact&&(compatibility(workflowArtifact)||spaceIssue(workflowArtifact.storage,true));

  return <section className="map-source-browser" aria-labelledby="map-source-title">
    <h3 id="map-source-title">{compact?'Ready-made maps':'Find a map to download'}</h3>
    <p>These regional files come directly from the listed provider. For other locations, choose Custom area on the world map.</p>
    {!compact&&<SearchForm className="map-region-filter" onSubmit={search}>
      <label htmlFor="map-source-query">Location</label>
      <SearchInput id="map-source-query" type="search" value={query} maxLength={160} autoComplete="off" onChange={event=>setQuery(event.target.value)} placeholder="City, region, or country"/>
      <Button type="submit" variant="primary" busy={loading}>Search maps</Button>
    </SearchForm>}
    {error&&<p role="alert">{error}</p>}
    {searched&&!loading&&locations.length===0&&!error&&<p className="map-empty" role="status">No ready-made map here. Choose Custom area on the world map to save your own rectangle.</p>}
    {locations.length>0&&<div aria-label="Map locations">{locations.map(location=><article className="map-data-card" key={location.id}>
      <h4>{location.name}</h4><p>{location.kind}</p>
      <Button variant="quiet" disabled={loading} aria-expanded={selected?.id===location.id} onClick={()=>void choose(location)}>{selected?.id===location.id?'Refresh map options':'View map options'}</Button>
      {selected?.id===location.id&&<div aria-live="polite">{loading?<p role="status">Loading reviewed map options…</p>:artifacts.length===0?<p>No reviewed downloads are available for this location.</p>:artifacts.map(artifact=><article className="map-data-card" key={artifact.id}>
        <div className="map-option-title"><h5>{artifact.name}</h5>{artifact.recommended&&!compatibility(artifact)&&<span className="map-recommended">Recommended</span>}</div>
        <p>{artifact.provider_name||artifact.provider_id} · {artifact.area_name||location.name}
          {artifact.coverage_match==='parent'?' · Requires the larger regional download':artifact.coverage_match==='overlap'?' · Partial overlap, coverage may be incomplete':''}</p>
        <p>{artifact.capabilities?.map(label=>label==='poi'?'Points of interest':label.replace(/_/g,' ')).join(' · ')||'Features unconfirmed'}</p>
        <p>{artifact.format.replace(/-/g,' ').toUpperCase()} · {artifact.edition}{(!artifact.storage||compatibility(artifact))&&` · ${size(artifact.bytes)}`}</p>
        <details><summary>Source, coverage and license</summary>
          <p>Provider: {artifact.provider_id} · Snapshot: {artifact.source_snapshot_date||'not recorded'}</p>
          <p>License: {artifact.license}. {artifact.attribution}</p>
          <p>Verification: {artifact.verification?.status||'not reviewed'}{artifact.sha256?` · SHA-256 ${artifact.sha256}`:''}</p>
          {artifact.verification?.evidence&&<p>{artifact.verification.evidence}</p>}
          <p><a href={artifact.source_page} target="_blank" rel="noopener noreferrer">Provider details</a></p>
          {!compatibility(artifact)&&<p><a href={artifact.source_url} target="_blank" rel="noopener noreferrer">Original download source</a></p>}
        </details>
        {action(artifact)}
      </article>)}</div>}
    </article>)}</div>}
    {job&&<section className="map-data-card" aria-labelledby="map-source-job-title">
      <h4 id="map-source-job-title">{workflowArtifact?.name} · {workflowArtifact?.edition}</h4>
      <p role="status" aria-live="polite">{cancelRequested&&!terminal(job.state)?'Cancellation requested…':job.state==='queued'?'Waiting for another map operation to finish':job.state==='downloading'?`Downloading ${size(job.bytes_done)} of ${size(job.bytes_total)}`:job.state}</p>
      {job.bytes_total>0&&<progress aria-label="Map download progress" max={job.bytes_total} value={job.bytes_done}/>}
      {job.error&&<p role="alert">{job.error}</p>}
      {job.state==='downloaded'&&<p>Download verified and saved to knowledge/maps. Install it when you’re ready.</p>}
      {job.state==='downloaded'&&installJob?.state!=='installed'&&workflowArtifact&&<>
        <StorageFacts artifact={workflowArtifact} saved/>
        {installIssue&&<p className="map-storage-alert">{installIssue}</p>}
      </>}
      {job.state==='downloaded'&&installJob?.state!=='installed'&&<Button variant="primary" disabled={!workflowArtifact||!!installIssue||installBusy||!!installJob&&!installTerminal(installJob.state)} busy={installBusy} onClick={()=>void install()}>{installJob?.state==='failed'||installJob?.state==='cancelled'?'Review and retry installation':'Install map'}</Button>}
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
  const [loaded,setLoaded]=useState(false);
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
        setJobs(data.jobs||[]);setInstallJobs(installData.jobs||[]);setLoaded(true);setError('');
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
    <header className="download-map-header">
      <div className="download-pack-cover"><Icon name="map"/></div>
      <div>
        <h2 id="map-download-jobs-title">Map downloads</h2>
        {!error&&<p role="status">{!loaded?'Checking map activity…':active?'Manage installation and viewing in Maps.':
          'No active downloads. Open Maps to install or view offline maps.'}</p>}
        {error&&<p role="alert">{error}</p>}
      </div>
      {onManageMaps&&<Button onClick={onManageMaps}>Open Maps <span aria-hidden="true">→</span></Button>}
    </header>
    {jobs.length>0&&<p>Raw map downloads need installation in Maps before offline viewing.</p>}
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
