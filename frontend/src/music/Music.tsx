import {EmptyCategory} from '../EmptyCategory';
import {useResource,type Page} from './browseData';
import type {Track} from './api';
import React,{useEffect,useLayoutEffect,useRef,useState} from 'react';
import {Button,FilterChip} from '../../../packages/ui/src/primitives';
import {api,type Scan} from './api';
import {Queue,usePlayer} from './Player';
import {MusicImport} from './MusicImport';
import {BrowseControls,LoadError} from './BrowseControls';
import {CatalogBrowser,CollectionDetail,type Collection} from './CatalogViews';
import {Overview} from './PersonalViews';
import {TrackDetail} from './Songs';

const tabs = ['Overview','Songs','Albums','Artists'] as const;
type View = typeof tabs[number];
type Route={view:View;query:string;sort:string;filters:{songs:string[];albums:string[];artists:string[];playlists:string[]};collections:Collection[];playlist:string|null;track:string|null};
const home:Route={view:'Overview',query:'',sort:'title',filters:{songs:[],albums:[],artists:[],playlists:[]},collections:[],playlist:null,track:null};
// Navigation memory is scoped to the current app instance and never written to browser storage.
let remembered=home;
let rememberedY=0;
function Workspace({onBack,trackId,initialQuery}:{onBack:()=>void;onFiles:()=>void;trackId?:string;initialQuery?:string}) {
  const player=usePlayer();
  const [route,setRoute]=useState<Route>(()=>trackId?{...home,view:'Songs',track:trackId}:initialQuery?{...home,view:'Songs',query:initialQuery}:remembered);
  const [scan,setScan]=useState<Scan|null>(null);
  const [revision,setRevision]=useState(0);
  const library=useResource<Page<Track>>('/api/music/tracks?limit=1',revision);
  const emptyLibrary=library.data?.items.length===0&&!library.busy&&!library.error&&scan?.state!=='running';
  const scanFailed=scan?.state==='failed';
  const [error,setError]=useState('');
  const [poll,setPoll]=useState(0);
  const targets=useRef<string[]>([]);
  const restoreTarget=useRef('');
  function rememberTarget(){
    const active=document.activeElement;
    const key=active instanceof HTMLElement?active.dataset.musicTarget:null;
    const region=active?.closest('section[aria-label]')?.getAttribute('aria-label');
    const scope=region&&region!=='Music library'?`section[aria-label="${CSS.escape(region)}"] `:'';
    targets.current.push(key?`${scope}[data-music-target="${CSS.escape(key)}"]`:'#music-tabs');
  }
  useLayoutEffect(()=>{
    if(!trackId)window.scrollTo(0,rememberedY);
    const save=()=>{rememberedY=window.scrollY;};
    window.addEventListener('scroll',save,{passive:true});
    return ()=>window.removeEventListener('scroll',save);
  },[trackId]);
  useEffect(()=>{remembered=route;},[route]);
  useEffect(()=>{
    let active=true;
    let timer:number|undefined;
    async function readScan(){
      try{
        const next=await api<Scan>('/api/music/scan');
        if(!active)return;
        setScan(next);
        if(next.state==='running')timer=window.setTimeout(()=>void readScan(),1000);
        if(next.state==='completed')setRevision(n=>n+1);
        if(next.state==='failed')setError(next.errors.join(' ')||'Scanning failed. Reconnect the drive and retry.');
      }catch(reason){if(active)setError((reason as Error).message);}
    }
    void readScan();
    return ()=>{active=false;window.clearTimeout(timer);};
  },[poll]);
  async function startScan(){
    setError('');
    try{setScan(await api<Scan>('/api/music/scan','POST'));}
    catch(reason){setError((reason as Error).message);}
    finally{setPoll(n=>n+1);}
  }
  useEffect(()=>{void startScan();},[]);
  async function cancelScan(){
    try{setScan(await api<Scan>('/api/music/scan/cancel','POST'));setPoll(n=>n+1);}
    catch(reason){setError((reason as Error).message);}
  }
  function selectTab(view:View){
    targets.current=[];restoreTarget.current='';
    setRoute(old=>({...old,view,query:old.view===view?old.query:'',collections:[],playlist:null,track:null}));
  }
  function selectTrack(track:string){
    rememberTarget();
    setRoute(old=>({...old,track}));
  }
  function selectCollection(item:Collection){
    rememberTarget();
    setRoute(old=>({...old,collections:[...old.collections,item],track:null}));
  }
  const collection=route.collections.at(-1);
  const heading=useRef<HTMLElement>(null);
  useEffect(()=>{
    const container=heading.current;
    if(!container)return;
    const target=restoreTarget.current;
    restoreTarget.current='';
    if(!target&&!route.track&&!collection&&!route.playlist)return;
    const selector=target||'[data-music-detail-heading]';
    function focus() {
      const el=container?.querySelector<HTMLElement>(selector);
      if(el)el.focus();
      return !!el;
    }
    if(focus())return;
    const observer=new MutationObserver(()=>{if(focus())observer.disconnect();});
    observer.observe(container,{childList:true,subtree:true});
    const timer=window.setTimeout(()=>{
      observer.disconnect();
      if(!container.querySelector(selector))container.querySelector<HTMLElement>('#music-tabs')?.focus({preventScroll:true});
    },3000);
    return ()=>{observer.disconnect();window.clearTimeout(timer);};
  },[route.track,collection,route.playlist]);
  function back(){
    restoreTarget.current=targets.current.pop()||'#music-tabs';
    setRoute(old=>old.track?{...old,track:null}:old.collections.length?{...old,collections:old.collections.slice(0,-1)}:{...old,playlist:null});
  }
  return <section className="music-view" aria-label="Music library" ref={heading}>
    <div id="music-tabs" className="music-tabs" tabIndex={-1}><div className="music-tab-list" role="group" aria-label="Music views">
      {tabs.map(tab=><FilterChip key={tab} selected={route.view===tab} onClick={()=>selectTab(tab)}>{tab}</FilterChip>)}
      <Button variant="quiet" className="music-view-queue-icon" title={player.showQueue?'Hide queue':'Show queue'} aria-label={player.showQueue?'Hide queue':'Show queue'} aria-pressed={player.showQueue} onClick={()=>player.setShowQueue(!player.showQueue)}>
        <svg aria-hidden="true" viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M4 6h16M4 12h16M4 18h10"/><path d="M18 16v5m-2.5-2.5h5"/></svg>
      </Button>
    </div><div className="music-toolbar-actions"><Button variant="secondary" className="music-return-library" onClick={onBack}>Return to library</Button><MusicImport onImported={startScan}/></div></div>
    {scan?.state==='running'&&<div className="music-scan"><span role="status">Scanning library…</span><span>{scan.done} files</span><Button onClick={()=>void cancelScan()}>Cancel scan</Button></div>}
    {scan?.state==='cancelled'&&<p role="status">Scan canceled.</p>}
    {!!scan?.warnings?.length&&<ul aria-label="Scan notes">{scan.warnings.map(text=><li key={text}>{text}</li>)}</ul>}
    {!scanFailed&&<LoadError message={error} retry={()=>{setError('');setRevision(n=>n+1);setPoll(n=>n+1);}}/>}
    <LoadError message={library.error} retry={library.retry}/>
    {emptyLibrary?<EmptyCategory/>:<div className={`music-layout ${player.showQueue?'with-queue':''}`}><div>
      {route.track?<TrackDetail key={route.track} id={route.track} onBack={back} revision={revision}/>
        :collection?<CollectionDetail key={collection.id} item={collection} onBack={back} onSelect={selectCollection} onInspect={selectTrack} revision={revision}/>
        :route.view==='Overview'?<Overview revision={revision} onInspect={selectTrack} openSongs={()=>selectTab('Songs')}/>
        :<CatalogBrowser tab={route.view} query={route.query} setQuery={query=>setRoute(old=>({...old,query}))} sort={route.sort} setSort={sort=>setRoute(old=>({...old,sort}))}
          filters={route.filters} setFilters={filters=>setRoute(old=>({...old,filters}))}
          revision={revision} onInspect={selectTrack} onSelect={selectCollection}/>}
    </div>{player.showQueue&&<Queue/>}</div>}
  </section>;
}

export function Music(props:{onBack:()=>void;onFiles:()=>void;trackId?:string;initialQuery?:string}) {
  return <BrowseControls><Workspace {...props}/></BrowseControls>;
}
