import {localApi} from './localApi';
import {SearchPassagePreview} from './SearchPassage';
import {Books} from './Books';
import {SearchPassageReader} from './SearchPassageReader';
import type {SearchPassage} from '../../packages/contracts/src/contracts';
import {useConfirmation} from '../../packages/ui/src/confirm';
import type {OnboardingEvidence} from './Onboarding';
import {ContentDiscovery} from './ContentDiscovery';
import {InstalledPacks} from './InstalledPacks';
import {KnowledgeIndex, KnowledgeMatches} from './KnowledgeIndex';
import {Translate} from './Translate';
import {Music} from './music/Music';
import {BrowseControls} from './music/BrowseControls';
import {SearchTrackRow,SearchTrackActions} from './music/SearchTrack';
import type {Track} from './music/api';
import {Repositories} from './Repositories';
import {useItemLayout} from './useItemLayout';
import {useNetworkStatus} from './useNetworkStatus';
import {bytes, sourceLabel} from './catalogMetadata';
import {groupMapItems, mapFormat, type MapCatalogItem} from './mapCatalog';
import mapRegions from '../../config/map-regions.json';
import {Dropdown} from '../../packages/ui/src/Dropdown';
import {ScrollableTable} from './ScrollableTable';
import './search.css';
import {lazy, Suspense} from 'react';
const Reader = lazy(()=>import('./Reader'));
const Maps = lazy(()=>import('./Maps'));
import React, {useEffect, useLayoutEffect, useRef, useState} from 'react';
import {FormatBadge, Icon, ViewToggle, type IconName} from './Home';
import {GoogleCopy} from './GoogleCopy';
import {IndexControl} from './Workspace';
import {AppsManager} from './AppsManager';
import {Badge as ProductBadge,ProvenanceDetails,StatePanel} from '../../packages/ui/src/components';
import {Button,FilterChip, SearchField} from '../../packages/ui/src/primitives';
import {categories,categoryFormats} from '../../packages/ui/src/presentation';

const importFormats:Record<string,string[]> = Object.fromEntries(Object.entries(categoryFormats.categories).map(([name,rule])=>[name,rule.extensions]));
const readinessOptions = ['Ready offline','App needed','Limited support','Unavailable','Download needed'];
const origins = ['Personal','Downloaded','Bundled','Unknown'];
const originLabel = (value?:string) => origins.find(label=>label.toLowerCase()===value) ?? 'Unknown';
type CatalogItem = SearchPassage & {
  origin?:string;
  track?:Track;
  id:number|string; name:string; path:string|null; kind:string; entry_type:'file'|'app'|'installer';
  categories:string[]; readiness:string; ready_action:string; app_state?:string|null;
  website_url?:string|null; download_url?:string|null; download_app_url?:string|null; license_url?:string|null;
  source_id:string|null; source_url:string|null; source_version:string|null; license:string|null;
  source_verified_at:number|null; last_verified:number|null; size:number|null; duration_seconds?:number|null; parse_status:string; download_pack?:string|null;
  reader_available?:boolean; excerpt?:string; preview_available:boolean; locate_available:boolean; delete_available?:boolean;
  handoffs:{app:string;label:string;available:boolean}[];
};
type LibraryLookup = {answer:string;citations:(string|{label:string;item_id?:number})[]};
type CatalogPage = {onboarding_evidence?:OnboardingEvidence;lookup?:LibraryLookup;items:CatalogItem[];registered_items:CatalogItem[];next_offset:number|null;sources:string[];warnings:string[]};
type LocalJob = {id:string;state:string;error?:string};
type Intent = {musicTrack?:string;query?:string;category?:string;kind?:string;item?:number;preview?:boolean;note?:string};
export type CatalogIntent = Intent;
function playbackTime(duration?:number|null) {
  if (duration == null || !Number.isFinite(duration)) return '—';
  const seconds = Math.round(duration);
  const hours = Math.floor(seconds / 3600);
  const minutes = Math.floor(seconds / 60) % 60;
  const tail = String(seconds % 60).padStart(2, '0');
  return hours ? `${hours}:${String(minutes).padStart(2, '0')}:${tail}` : `${minutes}:${tail}`;
}
const iconFor = (item:CatalogItem):IconName => ({Repos:'code',Maps:'map',Apps:'downloads',Kiwix:'library',Read:'read',Music:'music',Movies:'watch',Games:'play'}[item.categories[0]]||'read') as IconName;
const typeLabel = (item:CatalogItem) => item.kind==='projects'?'Personal project':item.kind==='repositories'?'Reference repository':item.categories[0];
const date = (value:number|null) => value==null?'Not recorded':new Date(value*1000).toLocaleDateString();
const apiPath = (item:CatalogItem) => typeof item.id==='number'?`/api/items/${item.id}`:`/api/registered/${encodeURIComponent(item.id)}`;
async function read<T>(url:string,signal?:AbortSignal):Promise<T> {
  const response=await localApi(url,{cache:'no-store',signal});
  if(!response.ok)throw new Error(response.status===503?'The drive or catalog is unavailable. Reconnect the SSD or refresh the catalog, then retry.':response.status===404?'This item is no longer available. Refresh the results.':'The local request could not be completed. Please retry.');
  return response.json();
}
async function write<T>(url:string,body?:unknown):Promise<T> {
  const session=await read<{csrf_token:string}>('/api/session');
  const response=await localApi(url,{method:'POST',cache:'no-store',headers:{'Content-Type':'application/json','X-CSRF-Token':session.csrf_token},body:JSON.stringify(body||{})});
  if(!response.ok)throw new Error(response.status===503?'The drive, file, or local app is unavailable.':response.status===404?'The file is unavailable or unsafe to open.':'The action could not be completed. Refresh the item and retry.');
  return response.json();
}
async function openHandoff<T>(item:CatalogItem, app:string):Promise<T> {
  const session=await read<{csrf_token:string}>('/api/session');
  const response=await localApi(`${apiPath(item)}/open`,{method:'POST',cache:'no-store',headers:{'Content-Type':'application/json','X-CSRF-Token':session.csrf_token},body:JSON.stringify({app})});
  if(!response.ok){
    let detail='';
    try{detail=(await response.json()).detail||'';}catch{/* response has no JSON detail */}
    const name=({retroarch:'RetroArch',vlc:'VLC',calibre:'Calibre',preview:'Preview'} as Record<string,string>)[app]||'the selected app';
    const guidance:Record<string,string>={
      'Requested app is not installed':`${name} isn't available. Install it or check its app path in Library → Apps.`,
      'Application signature or publisher could not be verified':`macOS could not verify the signature of ${name}.`,
      'This game is already running':'This game is already open in RetroArch.',
      'SameBoy core failed verification':'The SameBoy core failed its integrity check. Restore the verified core before playing.',
      'App handoff failed':`OFFLINE-KIT couldn't open this file in ${name}. Check that the app opens normally and its path is correct in Library → Apps, then retry.`,
      'Catalog file unavailable or unsafe':'This file is no longer available. Refresh the catalog and try again.',
      'Catalog file is not a regular SSD file':'This item is not a regular file on the SSD and cannot be opened.',
      'Catalog file changed before handoff':'This file changed before it opened. Refresh the catalog and try again.',
      'App is not allowed for this item':`This file type cannot be opened in ${name}.`,
    };
    throw new Error(guidance[detail]||(response.status===503?`The SSD or ${name} is unavailable. Reconnect the SSD or check Library → Apps.`:`Could not open this item in ${name}. Refresh it and try again.`));
  }
  return response.json();
}
function OpenWith({item, disabled, onSelect, onGoogle, onOfflineKit}: {onGoogle?:()=>void; onOfflineKit?:(trigger: HTMLSelectElement)=>void; item:CatalogItem; disabled:boolean; onSelect:(app:string)=>void}) {
  return <Dropdown className="catalog-open" aria-label={`Open ${item.name} with`} value="" disabled={disabled}
    onChange={event=>event.target.value==='offline-kit' ? onOfflineKit?.(event.currentTarget) : event.target.value==='google' ? onGoogle?.() : onSelect(event.target.value)}>
    <option value="" disabled hidden>Open</option>
    {onOfflineKit&&<option value="offline-kit">Offline Kit</option>}
    {item.handoffs.filter(handoff=>handoff.available).map(handoff=>
      <option key={handoff.app} value={handoff.app}>{handoff.label.replace(/^Open in /,'')}</option>
    )}
    {onGoogle&&<option value="google">Google</option>}
  </Dropdown>;
}

function Badge({item,stale=false,withIcon=true}:{item:CatalogItem;stale?:boolean;withIcon?:boolean}) {
  return <ProductBadge icon={withIcon?<Icon name={!stale&&item.readiness==='Ready offline'?'check':'drive'}/>:undefined} label={stale?'Readiness needs recheck':item.app_state==='Installed app'?'App installed':item.app_state||item.readiness} tone={!stale&&item.readiness==='Ready offline'?'ready':'warning'}/>;
}

export function Catalog({view,packagedRuntime=false,intent={},onDownload,onMusic,onBook,recentSearches=[],onRemember,onForget,onOnboardingEvidence}:{packagedRuntime?:boolean;onOnboardingEvidence?:(evidence:OnboardingEvidence)=>void;onBook?:(id:number)=>void;onMusic?:(track:string)=>void;recentSearches?:string[];onRemember?:(term:string)=>void;onForget?:(term:string)=>void;view:'search'|'library';intent?:Intent;onDownload:(pack:string,title:string)=>void}) {
  const confirmAction = useConfirmation();

  const [reading,setReading]=useState<CatalogItem|null>(null);
  const [passageItem,setPassageItem]=useState<{item:CatalogItem;query:string}|null>(null);
  const [resume,setResume]=useState(false);
  const readingScroll=useRef(0);
  const readingTrigger=useRef<HTMLElement|null>(null);
  const readingReturn=useRef<{itemId:CatalogItem['id'];fallback?:HTMLElement|null}|null>(null);
  function startReading(item:CatalogItem, trigger:HTMLElement){
    readingScroll.current=window.scrollY;
    readingTrigger.current=trigger;
    setReading(item);
  }
  function finishReading(){
    if(!reading)return;
    readingReturn.current={itemId:reading.id,
      fallback:readingTrigger.current?.closest('.catalog-actions')?.querySelector<HTMLElement>('.catalog-open')};
    setReading(null);
    if(selected?.id===reading.id)setResume(true);
  }
  useLayoutEffect(()=>{
    const targetDetails=readingReturn.current;
    if(reading||!targetDetails)return;
    readingReturn.current=null;
    const trigger=readingTrigger.current;
    const {itemId,fallback}=targetDetails;
    const target=trigger?.isConnected ? trigger : fallback?.isConnected ? fallback : document.getElementById(`catalog-item-${itemId}`);
    target?.focus({preventScroll:true});
    window.scrollTo(0,readingScroll.current);
  },[reading]);
  const online=useNetworkStatus();
  const [resultLayout,setResultLayout]=useItemLayout(view);
  const [sourceFilesOpen,setSourceFilesOpen]=useState(false);
  const [showMapFiles,setShowMapFiles]=useState(false);
  const [showMusicFiles,setShowMusicFiles]=useState(false);
  const [showMoreCategoryFiles,setShowMoreCategoryFiles]=useState(false);
  const [viewedRegion,setViewedRegion]=useState<string|undefined>();
  const [query,setQuery]=useState(intent.query||'');
  const [submitted,setSubmitted]=useState(intent.query||'');
  const [category,setCategory]=useState(intent.category||'');
  const [showBookFiles,setShowBookFiles]=useState(false);
  const bookCategory=view==='library'&&(category==='Read'||category==='Books');
  const showBooks=bookCategory&&!showBookFiles;
  const [kind,setKind]=useState(intent.kind||'');
  const [readiness,setReadiness]=useState('');
  const [source,setSource]=useState('');
  const [origin,setOrigin]=useState('');
  const [sort,setSort]=useState('relevance');
  const [lookup,setLookup]=useState<LibraryLookup|null>(null);
  const [items,setItems]=useState<CatalogItem[]>([]);
  const [sources,setSources]=useState<string[]>([]);
  const [nextOffset,setNextOffset]=useState<number|null>(null);
  const [warnings,setWarnings]=useState<string[]>([]);
  const [state,setState]=useState<'loading'|'ready'|'error'>('loading');
  const [error,setError]=useState('');
  const [retry,setRetry]=useState(0);
  const [appSetup,setAppSetup]=useState(false);
  const [editingApp,setEditingApp]=useState<string|null>(null);
  const [categoryAvailability,setCategoryAvailability]=useState<Record<string,boolean>>({});
  const [categoryError,setCategoryError]=useState('');
  const [categoryNotice,setCategoryNotice]=useState('');
  const visibleCategories=categories.filter(name=>{
    if(view==='library'&&name==='Books')return true;
    const rule=categoryFormats.categories[name];
    return !('hide_when_empty' in rule && rule.hide_when_empty) || categoryAvailability[name]===true;
  });
  useEffect(()=>{
    const controller=new AbortController();
    void read<{categories:{name:string;count:number;visible:boolean}[]}>('/api/categories',controller.signal).then(data=>{
      if(controller.signal.aborted)return;
      setCategoryAvailability(Object.fromEntries(data.categories.map(value=>[value.name,value.visible])));
      setCategoryError('');

    }).catch(reason=>{
      if(!controller.signal.aborted)setCategoryError(reason instanceof Error?reason.message:'Category availability could not be refreshed.');
    });
    return()=>controller.abort();
  },[retry]);
  useEffect(()=>{
    if(!bookCategory&&categoryAvailability[category]===false){
      setCategoryNotice(`${category} has no indexed content. Showing all categories.`);
      setCategory('');setShowMoreCategoryFiles(false);
    }
  },[categoryAvailability,category,bookCategory]);
  const [selected,setSelected]=useState<CatalogItem|null>(null);
  const [detailLoading,setDetailLoading]=useState(false);
  const [detailStale,setDetailStale]=useState(false);
  const [detailError,setDetailError]=useState('');
  const [preview,setPreview]=useState<{text:string;truncated:boolean;onboarding_evidence?:OnboardingEvidence}|null>(null);
  const [resultEvidence,setResultEvidence]=useState<OnboardingEvidence>({});
  const previewElement=useRef<HTMLElement|null>(null);
  const [actionMessage,setActionMessage]=useState('');
  const [actionError,setActionError]=useState(false);
  const [busy,setBusy]=useState(false);
  const [zimBusy,setZimBusy]=useState(false);
  const [zimNotice,setZimNotice]=useState('');
  const [zimError,setZimError]=useState(false);
  const request=useRef<AbortController|null>(null);
  const detailRequest=useRef<AbortController|null>(null);
  const actionVersion=useRef(0);
  const selectedId=useRef<number|string|null>(null);
  const detailHeading=useRef<HTMLHeadingElement>(null);
  const initialItem=useRef(intent.item);
  const focusDetail=useRef(false);
  const previousScope=useRef('');

  async function load(offset=0,signal?:AbortSignal) {
    setState('loading');setError('');setResultEvidence({});
    if(offset===0){setDetailStale(true);setLookup(null);}
    try {
      const params=new URLSearchParams({q:submitted,category,readiness,source,kind,scope:view==='library'&&category&&!showMoreCategoryFiles?'folder':'all',offset:String(offset),unified:String(view==='search'),sort});
      if(view==='library'&&origin)params.set('origin',origin);
      const data=await read<CatalogPage>(`/api/catalog?${params}`,signal);
      if(signal?.aborted)return;
      setLookup(data.lookup??null);setResultEvidence(data.onboarding_evidence||{});
      setItems(previous=>offset?[...previous,...data.items,...data.registered_items]:[...data.items,...data.registered_items]);
      setNextOffset(data.next_offset);setSources(data.sources);setWarnings(data.warnings);setState('ready');
    } catch(error){if(!signal?.aborted){setError(error instanceof Error?error.message:'Catalog unavailable.');setState('error');}}
  }
  useEffect(()=>{
    request.current?.abort();const controller=new AbortController();request.current=controller;
    const scope=JSON.stringify([submitted,category,kind,readiness,source,origin,showMoreCategoryFiles,sort]);
    if(scope!==previousScope.current){
      previousScope.current=scope;detailRequest.current?.abort();selectedId.current=null;actionVersion.current++;setBusy(false);
      setSelected(null);setPreview(null);setDetailError('');setDetailLoading(false);setActionMessage('');setItems([]);setNextOffset(null);
    }
    if(!showBooks&&(view!=='library'||!['Translate','Knowledge Index'].includes(category)))void load(0,controller.signal);
    if(initialItem.current!=null){const id=initialItem.current;initialItem.current=undefined;void choose({id} as CatalogItem,intent.preview?'open':undefined);}
    return()=>{controller.abort();};
  },[submitted,category,kind,readiness,source,origin,showMoreCategoryFiles,sort,retry,showBooks]);
  useEffect(()=>{
    setResume(false);if(!selected?.reader_available)return;
    const abort=new AbortController();
    void read<{location:string}>(`${apiPath(selected)}/reading-state`,abort.signal).then(value=>setResume(!!value.location)).catch(()=>{});
    return()=>abort.abort();
  },[selected?.id]);
  useEffect(()=>()=>{detailRequest.current?.abort();actionVersion.current++;},[]);
  useEffect(()=>{if(selected&&focusDetail.current){detailHeading.current?.focus();focusDetail.current=false;}},[selected]);

  // These effects run after React commits the actual response-backed views. Button
  // clicks and requests alone never count as reading or finding an example.
  useEffect(()=>{
    if(view==='search'&&state==='ready'&&items.length>0&&resultEvidence.search){
      onOnboardingEvidence?.({search:resultEvidence.search});
    }
  },[view,state,items,resultEvidence,onOnboardingEvidence]);
  useEffect(()=>{
    if(!selected||detailLoading||detailStale||!preview?.text||!previewElement.current?.getClientRects().length)return;
    const evidence=preview.onboarding_evidence;
    if(evidence?.read)onOnboardingEvidence?.({read:evidence.read});
    if(evidence?.source&&selected.source_url&&selected.license&&selected.source_version&&selected.path){
      onOnboardingEvidence?.({source:evidence.source});
    }
  },[selected,detailLoading,detailStale,preview,onOnboardingEvidence]);

  async function choose(candidate:CatalogItem,action?:'open'|'locate',app?:string,preserveSource=false) {
    if(!preserveSource)setSourceFilesOpen(false);
    detailRequest.current?.abort();const controller=new AbortController();detailRequest.current=controller;
    selectedId.current=candidate.id;actionVersion.current++;setBusy(false);setDetailLoading(true);setDetailError('');
    setSelected(null);setPreview(null);setActionMessage('');setActionError(false);focusDetail.current=true;
    try {
      const detailPath=apiPath(candidate)+(view==='library'?'?include_origin=true':'');
      const item=await read<CatalogItem>(detailPath,controller.signal);
      if(controller.signal.aborted)return;
      setSelected(item);setDetailLoading(false);setDetailStale(false);
      if(typeof item.id==='number'&&item.locate_available){
        void write(`${apiPath(item)}/recent`).catch(()=>{if(selectedId.current===item.id){setActionMessage('Details are available, but recent history could not be saved.');setActionError(true);}});
      }
      if(action)void perform(item,action,app);
    } catch(error){if(!controller.signal.aborted){setDetailLoading(false);setDetailError(error instanceof Error?error.message:'Item unavailable.');}}
  }
  async function perform(item:CatalogItem,action:'open'|'locate',app?:string) {
    if(action==='locate'&&!(await confirmAction("Reveal in Finder", `Reveal “${item.name}” in Finder? This opens Finder without running the file.`)))return;
    const usePreview=action==='open'&&!app&&item.preview_available;
    if(action==='open'&&!usePreview&&!item.handoffs.some(handoff=>handoff.app===app&&handoff.available)){
      setActionMessage('This opening option is unavailable. Refresh item details and choose again.');
      setActionError(true);
      return;
    }
    const version=++actionVersion.current;setBusy(true);setActionMessage('');setActionError(false);
    try {
      if(action==='locate'){
        await write(`${apiPath(item)}/locate`,{confirm:true});
        if(version===actionVersion.current)setActionMessage('Revealed in Finder.');
      } else if(usePreview){
        const value=await read<{text:string;truncated:boolean;onboarding_evidence?:OnboardingEvidence}>(`${apiPath(item)}/preview`);
        if(version===actionVersion.current)setPreview(value);
      } else {
        await openHandoff(item,app!);
        if(version===actionVersion.current)setActionMessage('Sent to the installed local app.');
      }
    } catch(error){if(version===actionVersion.current){setActionMessage(error instanceof Error?error.message:'Action failed.');setActionError(true);}}
    finally{if(version===actionVersion.current)setBusy(false);}
  }
  async function deleteFromSsd(item:CatalogItem){
    if(typeof item.id!=='number'||!item.path||!item.delete_available)return;
    if(!(await confirmAction("Delete file", `Delete “${item.name}” from the SSD?\n\n${item.path}\n\nThis permanently removes the file. Product code, projects, and registered library pack files are protected.`, true)))return;
    const version=++actionVersion.current;setBusy(true);setActionMessage('');setActionError(false);
    try{
      const session=await read<{csrf_token:string}>('/api/session');
      const response=await localApi(`${apiPath(item)}`,{method:'DELETE',cache:'no-store',headers:{'Content-Type':'application/json','X-CSRF-Token':session.csrf_token},body:JSON.stringify({confirm:true})});
      if(!response.ok){let message=`Delete failed (${response.status}).`;try{message=(await response.json()).detail||message;}catch{/* response has no JSON detail */}throw new Error(message);}
      setActionMessage('File deleted from the SSD. Updating the library…');
      const job=await write<LocalJob>('/api/jobs/index',{confirm:true});
      let current=job;
      for(let attempt=0;attempt<600&&!['completed','failed','cancelled'].includes(current.state.toLowerCase());attempt++){
        await new Promise(resolve=>window.setTimeout(resolve,1000));
        current=await read<LocalJob>(`/api/jobs/${encodeURIComponent(job.id)}`);
      }
      if(current.state.toLowerCase()!=='completed')throw new Error(current.error||`Reindex ${current.state}.`);
      if(version===actionVersion.current){setSelected(null);selectedId.current=null;setRetry(value=>value+1);}
    }catch(reason){if(version===actionVersion.current){setActionMessage(reason instanceof Error?reason.message:'Delete or library refresh failed.');setActionError(true);}}
    finally{if(version===actionVersion.current)setBusy(false);}
  }
  function resetFilters(){setViewedRegion(undefined);setCategory('');setKind('');setReadiness('');setSource('');setOrigin('');setShowMoreCategoryFiles(false);}
  async function importFiles(selection?:FileList|null){
    const files=Array.from(selection||[]);
    if(!files.length)return;
    const allowed=importFormats[category]||Object.values(importFormats).flat();
    const supported=(file:File)=>allowed.some(extension=>file.name.toLowerCase().endsWith(extension));
    const invalid=files.filter(file=>!supported(file));
    const zimFiles=files.filter(supported);
    setZimBusy(true);setZimError(false);
    const copied:string[]=[],alreadyPresent:string[]=[],failed:string[]=[];
    try{
      const session=await read<{csrf_token:string}>('/api/session');
      for(let index=0;index<zimFiles.length;index++){
        const file=zimFiles[index];
        setZimNotice(`Copying ${index+1} of ${zimFiles.length}: ${file.name}…`);
        try{
          const response=await localApi('/api/library/files',{method:'PUT',cache:'no-store',headers:{'Content-Type':'application/octet-stream','X-CSRF-Token':session.csrf_token,'X-File-Name':encodeURIComponent(file.name),'X-Library-Category':category||'All'},body:file});
          if(!response.ok){let message=`Copy failed (${response.status}).`;try{message=(await response.json()).detail||message;}catch{/* response has no JSON detail */}throw Object.assign(new Error(message),{status:response.status});}
          const result=await response.json() as {path:string;bytes:number;sha256:string};
          copied.push(`${result.path} (${bytes(result.bytes)}, SHA-256 ${result.sha256.slice(0,12)})`);
        }catch(reason){
          if((reason as {status?:number}).status===409)alreadyPresent.push(file.name);
          else failed.push(`${file.name}: ${reason instanceof Error?reason.message:'copy failed'}`);
        }
      }
      if(copied.length){
        setZimNotice(`Copied ${copied.length} file${copied.length===1?'':'s'}. Reindexing library…`);
        try{
          const job=await write<LocalJob>('/api/jobs/index',{confirm:true});
          let current=job;
          for(let attempt=0;attempt<600&&!['completed','failed','cancelled'].includes(current.state.toLowerCase());attempt++){
            await new Promise(resolve=>window.setTimeout(resolve,1000));
            current=await read<LocalJob>(`/api/jobs/${encodeURIComponent(job.id)}`);
          }
          if(current.state.toLowerCase()!=='completed')throw new Error(current.error||`Reindex ${current.state}.`);
          setZimNotice(`Added ${copied.length} file${copied.length===1?'':'s'}; library updated.${alreadyPresent.length?` Not added (filename already exists): ${alreadyPresent.join(', ')}.`:''}${failed.length?` Could not add: ${failed.join('; ')}.`:''}`);
          setRetry(value=>value+1);
        }catch(reason){
          setZimNotice(`Added ${copied.length} file${copied.length===1?'':'s'}, but the library could not be refreshed: ${reason instanceof Error?reason.message:'retry from Catalog maintenance.'}${alreadyPresent.length?` Not added (filename already exists): ${alreadyPresent.join(', ')}.`:''}${failed.length?` Could not add: ${failed.join('; ')}.`:''}`);
          setZimError(true);setRetry(value=>value+1);
        }
      }else{
        setZimNotice(`${alreadyPresent.length?'No new files added.':'No files added.'}${alreadyPresent.length?` Not added (filename already exists): ${alreadyPresent.join(', ')}.`:''}${invalid.length?` Choose files supported by this category (${invalid.map(file=>file.name).join(', ')}).`:''}${failed.length?` Could not add: ${failed.join('; ')}.`:''}`);
        setZimError(true);
      }
      if(invalid.length&&copied.length){setZimNotice(value=>`${value} · Skipped unsupported files: ${invalid.map(file=>file.name).join(', ')}.`);}
    }catch(reason){
      setZimNotice(reason instanceof Error?reason.message:'Copy failed.');setZimError(true);
    }finally{setZimBusy(false);}
  }
  function changeCategory(value:string){setShowBookFiles(false);setCategoryNotice('');setShowMapFiles(false);setShowMusicFiles(false);setViewedRegion(undefined);setEditingApp(null);setCategory(value);setKind('');setShowMoreCategoryFiles(false);}
  function loadMore(){request.current?.abort();const controller=new AbortController();request.current=controller;void load(nextOffset||0,controller.signal);}
  const displayItems:MapCatalogItem<CatalogItem>[] = groupMapItems(items, mapRegions.regions);
  const searchTracks=items.flatMap(item=>item.track?[item.track]:[]);
  const ResultControls=view==='search'&&!packagedRuntime?BrowseControls:React.Fragment;
  const selectedGroup = displayItems.find(item=>item.mapFiles?.some(file=>file.id===selected?.id));
  const selectedRegion = mapRegions.regions.find(region=>selected?.path===region.raw_path||selected?.path===region.derived_path);
  const isSelected = (item:MapCatalogItem<CatalogItem>) => item.id===selected?.id || !!item.mapFiles?.some(file=>file.id===selected?.id);
  const formats = (item:MapCatalogItem<CatalogItem>) => `${item.mapFiles?.length||0} source file${item.mapFiles?.length===1?'':'s'} · ${bytes(item.size)}`;
  const FileDetails = selectedRegion ? 'details' : 'div';
  function closeDetails() {
    const id=selectedGroup?.id ?? selectedId.current;
    detailRequest.current?.abort();
    actionVersion.current++;
    selectedId.current=null;
    setBusy(false);setDetailLoading(false);setDetailError('');setSelected(null);
    if(id!=null)document.getElementById(`catalog-item-${id}`)?.focus();
  }
  const showDuration = view === 'library' && (category === 'Music' || category === 'Movies');
  const showAppActions = view === 'library' && category === 'Apps';
  const showActionsColumn = view==='search' || (showAppActions && displayItems.length>0);
  const detail=<section className="catalog-detail" aria-label="Item details" aria-busy={detailLoading}>
    {view==='library'&&<Button className="catalog-back" onClick={closeDetails}>← Back to library</Button>}
    {detailLoading?<p role="status">Loading item details…</p>:detailError?<div role="alert"><p>{detailError}</p><Button onClick={()=>selectedId.current!=null&&void choose({id:selectedId.current} as CatalogItem)}>Retry details</Button></div>:selected?<>
      <div className="detail-heading"><h2 ref={detailHeading} tabIndex={-1}>{selectedGroup?.name || selected.name}</h2><Button variant="unstyled" className="close-detail" aria-label="Close item details" onClick={closeDetails}>×</Button></div>
      {selectedRegion&&<Button className="view-map-button" onClick={()=>{
        setViewedRegion(selectedRegion.id);
        if(view==='search')closeDetails();
        window.setTimeout(()=>document.getElementById('offline-map-viewer')?.scrollIntoView({behavior:'smooth',block:'start'}),100);
      }}>View map</Button>}
      <FileDetails className={selectedRegion?'map-source-files':undefined} {...(selectedRegion?{
        open:sourceFilesOpen,onToggle:(event:React.SyntheticEvent<HTMLElement>)=>{if(event.currentTarget instanceof HTMLDetailsElement)setSourceFilesOpen(event.currentTarget.open);}
      }:{})}>
      {selectedRegion&&<><summary>Source files · {selectedGroup?.mapFiles?.length||1} file{(selectedGroup?.mapFiles?.length||1)===1?'':'s'} · {bytes(selectedGroup?.size??selected.size)}</summary>
        <p className="section-note">These labels distinguish file representations of the same map data, not different levels of geographic detail. View map uses the High resolution file.</p>
        <fieldset className="map-format-picker"><legend>Source file details</legend>
          {(selectedGroup?.mapFiles||[selected]).map(file=><Button type="button" key={file.id}
            aria-pressed={selected.id===file.id} disabled={busy} onClick={()=>void choose(file,undefined,undefined,true)}>
            {mapFormat(file.path)} · {bytes(file.size)}
          </Button>)}
          <p className="section-note">Selected source: {selected.name}</p>
        </fieldset>
      </>}
      <div className="catalog-detail-badges">
        <ProductBadge icon={<Icon name={iconFor(selected)}/>} label={`${typeLabel(selected)}${selected.entry_type==='file'&&selected.path?` · ${selectedRegion?mapFormat(selected.path):selected.path.split('.').pop()?.toUpperCase()}`:''}`}/>
        <Badge item={selected} stale={detailStale||state!=='ready'} withIcon/>
      </div>
      {detailStale&&<Button disabled={busy} onClick={()=>void choose(selected)}>Refresh item details</Button>}
      <GoogleCopy key={selected.id} id={selected.id} name={selected.name} kind={selected.kind} available={selected.locate_available}>
      {(openGoogle,googleBusy)=><><div className="catalog-actions">
        {selected.reader_available&&!resume&&<Button variant="primary" className="reader-read-action" disabled={busy||detailStale} onClick={event=>startReading(selected,event.currentTarget)}>Read book</Button>}
        {selected.preview_available&&<Button variant={view==='library'?'secondary':'signature'} className={view==='library'?'library-preview-action':undefined} busy={busy} busyLabel="Working…" onClick={()=>void perform(selected,'open')}>{view==='library'?'Preview':'Open preview'}</Button>}
        {selected.handoffs.some(h=>h.app==='retroarch'&&h.available) ? <Button variant="primary" disabled={busy||detailStale} onClick={()=>void perform(selected,'open','retroarch')}>Play in RetroArch</Button> : (selected.reader_available||openGoogle||selected.handoffs.some(handoff=>handoff.available))&&<OpenWith item={selected} onGoogle={openGoogle} onOfflineKit={selected.reader_available?trigger=>startReading(selected,trigger):undefined} disabled={busy||googleBusy} onSelect={app=>void perform(selected,'open',app)}/>}
        {selected.locate_available&&<Button disabled={busy} onClick={()=>void perform(selected,'locate')}>Locate</Button>}
        {selected.delete_available&&<Button variant="destructive" disabled={busy} onClick={()=>void deleteFromSsd(selected)}>Delete from SSD</Button>}
      </div>
      <p className="support-note">{selectedRegion?(selected.path===selectedRegion.derived_path?'Used by View map. File details and actions below apply to this converted source.':'Original source data retained for conversion and provenance. View map uses the related High resolution file.'):selected.ready_action}</p>
      </>}
      </GoogleCopy>
      {selected.locate_available&&selected.handoffs.some(handoff=>handoff.app==='calibre'&&!handoff.available)&&<details className="support-note"><summary>Set up Calibre</summary><p>Install Calibre in Applications, then refresh this item. Calibre opens your ebook in its separate E-book Viewer.</p><p><a href="https://calibre-ebook.com/download_osx" target="_blank" rel="noopener noreferrer">Get Calibre for Mac (online)</a></p><p>For a custom installation, set the Calibre E-book Viewer path in Library → Apps to calibre.app/Contents/ebook-viewer.app.</p><Button disabled={busy} onClick={()=>void choose(selected)}>Check again</Button></details>}
      {selected.download_pack&&<Button onClick={()=>onDownload(selected.download_pack!,selected.name)}>Review {selected.download_pack} downloads</Button>}
      {selected.readiness==='Download needed'&&selected.entry_type==='installer'&&<p className="support-note">Installer setup is user-directed. Review the OFFLINE-KIT offline setup guide; content packs do not install apps.</p>}
      {actionMessage&&<div className="catalog-notice catalog-action-notice">
        <span role={actionError?'alert':'status'}>{actionMessage}</span>
        <Button type="button" aria-label="Dismiss notice" title="Dismiss notice"
          onClick={()=>{setActionMessage('');detailHeading.current?.focus();}}><Icon name="close"/></Button>
      </div>}
      {busy&&<p role="status">Opening local item…</p>}
      <ProvenanceDetails origin={view==='library'?originLabel(selected.origin):undefined} value={{source:selected.source_url,license:selected.license,edition:selected.source_version,
        application:selected.entry_type!=='file'||selected.categories.includes('Apps'),website:selected.website_url,download:selected.download_url,licenseUrl:selected.license_url,
        reviewed:selected.source_verified_at==null?null:date(selected.source_verified_at),integrity:selected.last_verified==null?null:date(selected.last_verified),path:selected.path}}/>
      <p className="support-note">{showDuration ? `Time: ${playbackTime(selected.duration_seconds)}` : `Size: ${bytes(selected.size)}`}</p>
      {selected.entry_type==='file'&&<p className="section-note">{selected.parse_status==='indexed'?'Indexed text and metadata':'Metadata only — full text is not indexed'}{selected.kind==='repositories'?' · Reference repository':selected.kind==='projects'?' · Personal project':''}</p>}
      {preview&&<section ref={previewElement} className="preview" aria-label="Text preview"><h3>Text preview</h3><pre>{preview.text}</pre>{preview.truncated&&<p>Preview limited to the first 64 KB.</p>}</section>}
      {view==='search'&&intent.preview&&preview&&<Button onClick={()=>{closeDetails();requestAnimationFrame(()=>document.getElementById('onboarding-title')?.focus());}}>Back to walkthrough</Button>}
      </FileDetails>
    </>:<div className="detail-placeholder"><Icon name="read"/><h2>Take a closer look</h2><p>Select an item for its source, local availability, and supported actions.</p></div>}
  </section>;
  const resultStatus=state==='loading'?'Searching your local catalog…':state==='error'?'Catalog request failed.':`${displayItems.length} ${displayItems.length===1?'item':'items'} shown${nextOffset!=null?' · More results available':''}`;
  const status=<>
    {view==='search'&&<p className="catalog-result-status" role="status">{resultStatus}</p>}
    {error&&<StatePanel code="unknown" title="Catalog request failed" detail={error} actionLabel="Retry search" onAction={()=>setRetry(value=>value+1)}/>}
    {warnings.map(warning=><p className="catalog-notice" key={warning} role="status">{warning}</p>)}

  </>;
  function submitSearch(value:string) {
    const text=value.trim();
    setQuery(text);
    if(view==='search')onRemember?.(text);
    if(text===submitted)setRetry(count=>count+1);
    else setSubmitted(text);
  }
  const categoryRule=categoryFormats.categories[category as keyof typeof categoryFormats.categories];
  const categoryDirectories=categoryRule ? ('directories' in categoryRule ? categoryRule.directories as string[] : [categoryRule.directory]) : [];
  const categoryStatus=<>{categoryError&&<p className="catalog-notice" role="alert">{categoryError} <Button type="button" onClick={()=>setRetry(value=>value+1)}>Retry categories</Button></p>}{categoryNotice&&<p className="catalog-notice" role="status">{categoryNotice}</p>}</>;
  const searchForm=<>{categoryStatus}<header className="page-header"><h1 id="view-title" tabIndex={-1}>{view==='search'?'Search your kit':'Your offline library'}</h1><p>{intent.note||(view==='search'?'Find music, files, maps, and references on your drive.':category==='Repos'?'Browse personal projects. Choose Reference repositories in the ownership filter for reference code. Opening a file never runs its code.':'Browse your indexed content and registered apps.')}</p></header>
    <SearchField id="catalog-query" label={view==='search'?'Search your local catalog':'Search this library'}
      className="home-search catalog-search" layout="toolbar" icon={<Icon name="search"/>} value={query} onChange={setQuery}
      onSearch={submitSearch} onClear={()=>setSubmitted('')} maxLength={200}/></>;
  if(view==='library'&&category==='Maps'&&!showMapFiles)return <div className="catalog-view maps-destination">
    {categoryStatus}
    <Suspense fallback={<p role="status">Loading map viewer…</p>}><Maps onFiles={()=>setShowMapFiles(true)} initialQuery={intent.query}/></Suspense>
  </div>;
  if(view==='library'&&category==='Knowledge Index')return <KnowledgeIndex back={()=>changeCategory('')}/>;
  if(showBooks)return <Books onLibrary={()=>changeCategory('')} onFiles={()=>setShowBookFiles(true)}/>;
  if(view==='library'&&category==='Translate')return <Translate onBack={()=>changeCategory('')} onSetup={()=>onDownload('translation','English ↔ Spanish')} packaged={packagedRuntime}/>;
  if(view==='library'&&category==='Music'&&!showMusicFiles)return <Music onFiles={()=>setShowMusicFiles(true)} onBack={()=>changeCategory('')} trackId={intent.musicTrack} initialQuery={intent.query}/>;
  if(view==='library'&&category==='Repos')return <div className="catalog-view library-view repos-view">
    <div className="repos-hero">
      <header className="page-header repos-hero-copy"><h1 id="view-title" tabIndex={-1}>Your repositories</h1><p>Keep code on your SSD, find local repositories, and browse source files offline.</p></header>
      <aside className="repos-hero-side">
        <div className="category-chips repos-category-chips" role="group" aria-label="Library categories"><h2>Browse by category</h2><div className="category-buttons">{['All',...visibleCategories,'Translate','Knowledge Index'].map(value=><FilterChip data-category={value} key={value} selected={category===(value==='All'?'':value)} onClick={()=>changeCategory(value==='All'?'':value)}>{value}</FilterChip>)}</div></div>
      </aside>
    </div>
    {categoryStatus}
    <Repositories initialQuery={intent.query}/>
    <details className="catalog-maintenance"><summary>Catalog maintenance</summary><IndexControl onComplete={()=>setRetry(value=>value+1)}/></details>
  </div>;
  return <div className={`catalog-view ${view}-view ${view==='library'&&(selected||detailLoading||detailError)?'is-detail-open':''}`} >
    {reading&&<Suspense fallback={<p role="status">Loading reader…</p>}><Reader item={reading} returnLabel={view==='search'?'Back to Search':'Back to library'} onClose={finishReading} onFallback={()=>openHandoff<void>(reading,'calibre')} onLocate={()=>write<void>(`${apiPath(reading)}/locate`,{confirm:true})} externalActions={!packagedRuntime} locateAvailable={reading.locate_available}/></Suspense>}
    {view==='search'?<>
      <div className="search-hero">
        <section className="search-intro">{searchForm}</section>
        <aside className="search-activity" aria-label="Search activity">
          {online&&<div className="search-online"><Button variant="pill" disabled={!query.trim()} onClick={()=>window.open(`https://www.google.com/search?q=${encodeURIComponent(query.trim())}`,'_blank','noopener,noreferrer')}>Search the web <span aria-hidden="true">↗</span></Button><small>Opens Google in a new tab</small></div>}
          <h2>Recent searches</h2>
          <ul>{recentSearches.map(term=><li key={term}><Button type="button" onClick={()=>submitSearch(term)}><Icon name="search"/>{term}</Button><Button type="button" aria-label={`Remove ${term} from recent searches`} onClick={()=>onForget?.(term)}><svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6"><path d="M4 6h16M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7"/></svg></Button></li>)}</ul>
          {!recentSearches.length&&<p>Your searches will appear here.</p>}
        </aside>
      </div>
      <h2 className="results-title">Search results</h2>
    </>:searchForm}
    {view==='search'&&submitted.trim()&&!lookup&&<KnowledgeMatches query={submitted}/>}
    {view==='search'&&!packagedRuntime&&!lookup&&<ContentDiscovery query={submitted}/>}
    {view==='library'&&category!=='Apps'&&<InstalledPacks refreshKey={retry} onOpen={id=>void choose({id} as CatalogItem)} onComplete={()=>setRetry(value=>value+1)}/>}
    {view==='library'&&<div className="category-chips" role="group" aria-label="Library categories"><h2>Browse by category</h2><div className="category-buttons">{['All',...visibleCategories,'Translate','Knowledge Index'].map(value=><FilterChip data-category={value} key={value} selected={category===(value==='All'?'':value)} onClick={()=>changeCategory(value==='All'?'':value)}>{value}</FilterChip>)}</div></div>}

    {view==='library'&&category==='Maps'&&showMapFiles&&<Button onClick={()=>{closeDetails();setViewedRegion(undefined);setShowMapFiles(false);}}>Back to Maps</Button>}
    {viewedRegion&&<Suspense fallback={<p role="status">Loading map viewer…</p>}><Maps regionId={viewedRegion} onClose={()=>setViewedRegion(undefined)}/></Suspense>}
    {bookCategory&&showBookFiles&&<Button variant="pill" onClick={()=>setShowBookFiles(false)}>Back to Books</Button>}
    {view==='library'&&category==='Music'&&showMusicFiles&&<Button onClick={()=>setShowMusicFiles(false)}>Music player</Button>}
    {showAppActions&&actionMessage&&<p role={actionError?'alert':'status'}>{actionMessage}</p>}
    <div className="catalog-filters">
      {view==='search'&&<label><span className="sr-only">Content type</span><Dropdown aria-label="Content type" value={category} onChange={event=>changeCategory(event.target.value)}><option value="">All types</option>{visibleCategories.map(value=><option key={value}>{value}</option>)}</Dropdown></label>}
      <label><span className="sr-only">Readiness</span><Dropdown aria-label="Readiness" value={readiness} onChange={event=>setReadiness(event.target.value)}><option value="">Any readiness</option>{readinessOptions.map(value=><option key={value}>{value}</option>)}</Dropdown></label>
      <label><span className="sr-only">Source</span><Dropdown aria-label="Source" value={source} onChange={event=>setSource(event.target.value)}><option value="">All sources</option>{sources.map(value=><option key={value} value={value}>{sourceLabel(value)}</option>)}</Dropdown></label>
      {view==='library'&&<label className="library-origin"><span className="sr-only">Origin</span>
        <Dropdown aria-label="Origin" value={origin} onChange={event=>setOrigin(event.target.value)}>
          <option value="">All origins</option>
          {origins.map(label=><option key={label} value={label.toLowerCase()}>{label}</option>)}
        </Dropdown>
      </label>}
      {view==='search'&&<label><span className="sr-only">Sort results</span><Dropdown aria-label="Sort results" value={sort} onChange={event=>setSort(event.target.value)}><option value="relevance">Relevance</option><option value="title">Title A–Z</option></Dropdown></label>}
      {!showAppActions&&<ViewToggle label={view==='search'?'Search layout':'Library layout'} value={resultLayout} onChange={setResultLayout}/>}
      {view==='library'&&<label className="secondary-button zim-import-button">{zimBusy?'Adding…':'Add files'}<input type="file" aria-label="Add files" accept={(importFormats[category]||[...new Set(Object.values(importFormats).flat())]).join(',')} multiple disabled={zimBusy} onChange={event=>{void importFiles(event.currentTarget.files);event.currentTarget.value='';}}/></label>}
      {(category==='Repos'||kind==='projects'||kind==='repositories')&&<label><span className="sr-only">Repository ownership</span><Dropdown aria-label="Repository ownership" value={kind} onChange={event=>setKind(event.target.value)}><option value="">All repositories</option><option value="projects">Personal projects</option><option value="repositories">Reference repositories</option></Dropdown></label>}
      {view!=='library'&&(category||readiness||source||kind)&&<Button variant="quiet" onClick={resetFilters}>Reset filters</Button>}
    </div>
    {view==='library'&&<div className={category?'category-scope':'category-scope library-results-summary'}>
      {category ? <small className="category-formats" tabIndex={0}>{category==='Apps'?'Showing installed app configuration and staged installer files in /installers/staged/.':showMoreCategoryFiles?`Showing ${category.toLowerCase()} files across all indexed locations.`:`Showing files in ${categoryDirectories.map(directory=>`/${directory}/`).join(', ')}.`} Allowed formats: {categoryFormats.categories[category as keyof typeof categoryFormats.categories]?.extensions.join(', ')}.</small>
        : <small>Showing files in all indexed locations.</small>}
      <div className="category-scope-actions">
        {showAppActions&&<Button variant="quiet" type="button" disabled={state==='loading'} onClick={()=>setRetry(value=>value+1)}>Refresh installed app status</Button>}
        <Button variant="quiet" type="button" onClick={resetFilters}>Reset filters</Button>
        {category ? <Button variant="quiet" type="button" aria-expanded={showMoreCategoryFiles} onClick={()=>setShowMoreCategoryFiles(value=>!value)}>{showMoreCategoryFiles?'Show category folder only':'See more'}</Button>
          : nextOffset!=null&&<Button variant="quiet" type="button" disabled={state==='loading'} onClick={loadMore}>See more</Button>}
      </div>

    </div>}
    {passageItem&&typeof passageItem.item.id==='number'&&<SearchPassageReader id={passageItem.item.id} name={passageItem.item.name} query={passageItem.query} onClose={()=>setPassageItem(null)} onDetails={()=>{const item=passageItem.item;setPassageItem(null);void choose(item);}}/>}
    {view==='search'&&state==='ready'&&!displayItems.length&&nextOffset==null&&<section className="search-recovery" aria-label="Search recovery">
      <h2>No matching results</h2><p>{category||readiness||source||kind?'Filters may be hiding matching files. Clear them to search the whole catalog with the same query.':'Try fewer words, a distinctive phrase, or an exact filename. Only indexed text and catalog metadata are searchable.'}</p>
      {(category||readiness||source||kind)&&<Button onClick={resetFilters}>Clear filters and search again</Button>}
      <Button onClick={()=>{const input=document.getElementById('catalog-query') as HTMLInputElement|null;input?.focus();input?.select();}}>Edit search terms</Button>
    </section>}
    {view==='library'&&displayItems.some(item=>item.mapFiles)&&<p className="section-note">Select a region to view its map. Source files and their details are available in the expandable section. Files shown reflect your filters and loaded results.</p>}
    {view==='library'&&zimNotice&&<p className="catalog-notice" role={zimError?'alert':'status'} aria-live="polite">{zimNotice}</p>}
    {view==='library'&&status}
    {lookup?<section aria-label="Library answer" className="panel">
      <h2>Library answer</h2>
      {lookup.answer.split('\n').map((line,i)=><p key={i}>{line}</p>)}
      {lookup.citations.length>0&&<ul aria-label="Local sources">{lookup.citations.map((ref,i)=><li key={i}>{typeof ref==='string'?ref:ref.item_id&&onBook?<Button variant="quiet" onClick={()=>onBook(ref.item_id!)}>{ref.label}</Button>:ref.label}</li>)}</ul>}
    </section>:<ResultControls><div className={view==='search'?'search-columns' :'library-columns'}>
      <section className={view==='search'?'search-results-panel':showAppActions?'library-results-panel apps-results-panel':'library-results-panel'} aria-label={view==='search'?'Search results':'Library items'} aria-busy={state==='loading'}>
        {view==='search'&&status}
        {(showAppActions||resultLayout==='table'||(state==='ready'&&!displayItems.length)) ? (displayItems.length>0||state==='ready')&&(
          <ScrollableTable regionLabel={view==='search'?'Search result details':'Library item details'} tableLabel={view==='search'?'Search results':'Library items'}>
              <thead><tr><th scope="col">Name</th><th scope="col">Type</th><th scope="col">{showDuration&&displayItems.length>0?'Time':'Size'}</th><th scope="col">Format</th><th scope="col">Source</th><th scope="col">Readiness</th>{showActionsColumn&&<th scope="col">Actions</th>}</tr></thead>
              <tbody>{state==='ready'&&!displayItems.length&&<tr className="catalog-empty-row"><td colSpan={showActionsColumn?7:6}><StatePanel code="no_results" title={nextOffset!=null?'Keep looking':undefined} detail={nextOffset!=null?'No matches in this batch. Continue to check more local files.':'Try another term or clear your filters. Newly added files may need indexing.'}/></td></tr>}{displayItems.map(item=><React.Fragment key={item.id}><tr className="catalog-item-row" onClick={()=>item.track?onMusic?.(item.track.track_id):void choose(item)}>
                <td><Button type="button" id={`catalog-item-${item.id}`} aria-current={isSelected(item)?'true':undefined}>{item.name}</Button>{view==='search'&&item.excerpt&&<SearchPassagePreview name={item.name} passage={item} onOpen={typeof item.id==='number'?()=>setPassageItem({item,query:submitted}):undefined}/>}</td>
                <td>{typeLabel(item)}</td><td>{showDuration?playbackTime(item.duration_seconds):bytes(item.size)}</td>
                <td>{item.mapFiles?formats(item):<FormatBadge name={item.path?.split('/').pop()||item.name}/>}</td>
                <td>{item.mapFiles?'See source files':sourceLabel(item.source_id||'local')}</td><td>{!item.mapFiles&&<Badge item={item} stale={state!=='ready'}/>}</td>{view==='search'&&<td>{item.track&&!packagedRuntime?<SearchTrackActions track={item.track} tracks={searchTracks} onInspect={()=>onMusic?.(item.track!.track_id)} disabled={state!=='ready'}/>:<Button onClick={event=>{event.stopPropagation();void choose(item);}}>Details</Button>}</td>}{showAppActions&&<td>{item.entry_type==='app'&&typeof item.id==='string'&&item.id.startsWith('app:')&&<Button type="button" className="secondary-button configure-app-path" disabled={state!=='ready'||busy} aria-expanded={item.app_state==='App needed'?editingApp===item.id:undefined} aria-label={`${item.app_state==='App needed'?'Install':'View in Finder:'} ${item.name}`} onClick={event=>{event.stopPropagation();if(item.app_state==='App needed'){setAppSetup(true);setEditingApp(editingApp===item.id?null:item.id as string);}else{void perform(item,'locate');}}}>{item.app_state==='App needed'?'Install app':'View in Finder'}</Button>}</td>}
              </tr>{showAppActions&&editingApp===item.id&&typeof item.id==='string'&&<tr className="app-path-row"><td colSpan={7}><AppsManager setup={appSetup} key={`${item.id}-${appSetup}`} appId={item.id.slice(4)} onClose={()=>setEditingApp(null)} onSaved={()=>setRetry(value=>value+1)}/></td></tr>}</React.Fragment>)}</tbody>
          </ScrollableTable>
        ) : <div className={view==='search'?'search-result-list':'library-grid'}>{displayItems.map(item=>view==='library'?<Button variant="unstyled" id={`catalog-item-${item.id}`} className="library-card" key={item.id} aria-current={isSelected(item)?'true':undefined} onClick={()=>void choose(item)}>
          <span className="library-cover"><Icon name={iconFor(item)}/><span>{item.categories[0]}</span></span><strong>{item.name}</strong><ProductBadge icon={<Icon name={iconFor(item)}/>} label={(item.mapFiles?formats(item):typeLabel(item))||'Unknown type'}/>{!item.mapFiles&&<Badge item={item} stale={state!=='ready'}/>}{!item.mapFiles&&item.entry_type==='file'&&item.readiness==='Ready offline'&&<span className="library-card-type">{item.reader_available?'Read in OFFLINK':item.preview_available?'Text preview available':'Local app available'}</span>}
        </Button>:item.track&&!packagedRuntime?<SearchTrackRow key={item.id} track={item.track} tracks={searchTracks} onInspect={()=>onMusic?.(item.track!.track_id)} disabled={state!=='ready'}/>:<article className={`search-result ${isSelected(item)?'is-selected':''}`} key={item.id}>
          <span className="result-cover"><Icon name={iconFor(item)}/></span><div className="result-copy"><h2><Button id={`catalog-item-${item.id}`} onClick={()=>void choose(item)}>{item.name}</Button></h2>{item.excerpt?<SearchPassagePreview name={item.name} passage={item} onOpen={typeof item.id==='number'?()=>setPassageItem({item,query:submitted}):undefined}/>:<p className="result-summary">{`${item.path?.split('.').pop()?.toUpperCase()||typeLabel(item)} · ${item.readiness} · ${sourceLabel(item.source_id||'local')}`}</p>}</div><span className="search-type">{typeLabel(item)}</span>
          <div className="result-actions">{item.mapFiles?null:item.handoffs.some(h=>h.app==='retroarch'&&h.available)?<Button variant="primary" disabled={busy||detailLoading} onClick={()=>void choose(item,'open','retroarch')}>Play in RetroArch</Button>:item.reader_available?<Button variant="primary" className="reader-read-action" onClick={event=>startReading(item,event.currentTarget)}>Read book</Button>:item.handoffs.some(handoff=>handoff.available)?<OpenWith item={item} disabled={busy||detailLoading} onSelect={app=>void choose(item,'open',app)}/>:item.preview_available?<Button variant="primary" className="result-preview-action" onClick={()=>void choose(item,'open')}>Preview</Button>:item.readiness==='App needed'?<Button onClick={()=>void choose(item)}>{item.handoffs.some(handoff=>handoff.app==='calibre')?'Set up Calibre':'Setup guidance'}</Button>:item.locate_available?<Button onClick={()=>void choose(item,'locate')}>Locate</Button>:null}<Button onClick={()=>void choose(item)}>Details</Button></div>
        </article>)}</div>}
        {view==='search'&&nextOffset!=null&&<Button className="load-more" disabled={state==='loading'} onClick={loadMore}>Show more results</Button>}
      </section>
      {view==='library'?(selected||detailLoading||detailError)&&<aside className="catalog-side" aria-label="Selected item">{detail}</aside>:
        (selected||detailLoading||detailError)&&<dialog className="search-details" aria-label="Catalog item" ref={node=>{if(node&&!node.open)node.showModal();}} onCancel={closeDetails}>
          {!selected&&<Button variant="quiet" onClick={closeDetails}>Close details</Button>}
          {detail}
        </dialog>}
    </div>
    </ResultControls>}{view==='library'&&!lookup&&<div className="library-results-footer"><p className="catalog-result-status" role="status">{resultStatus}</p>{nextOffset!=null&&<Button variant="quiet" type="button" className="library-more-link" disabled={state==='loading'} onClick={loadMore}>Show more results</Button>}</div>}<p className="catalog-scope">Search covers indexed text and metadata. Unsupported formats are metadata-only. Music supports in-app playback for compatible formats. Other actions depend on the file type and available apps.</p>

    {view==='library'&&<details className="catalog-maintenance"><summary>Catalog maintenance</summary><IndexControl onComplete={()=>setRetry(value=>value+1)}/></details>}
  </div>;
}
