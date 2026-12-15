import {catalogLabel, driveLabel, readLocal, ReadinessError, recoveryMessage, type Health} from './readiness';
import {formatBytes, type WorkspaceView} from './useWorkspace';
import {localApi} from './localApi';
import {useItemLayout, type ItemLayout} from './useItemLayout';
import {useNetworkStatus} from './useNetworkStatus';
import React, {useEffect, useRef, useState} from 'react';
import {bytes, sourceLabel} from './catalogMetadata';
import {Badge} from '../../packages/ui/src/components';
import {Button,Surface, SearchField} from '../../packages/ui/src/primitives';
import {ScrollableTable} from './ScrollableTable';

export type View = 'home'|'chat'|'search'|'library'|'downloads'|'settings';
export type {Health} from './readiness';
export type HomeItem = {id:number; name:string; kind:string; categories?:string[]; size?:number|null; source_id?:string|null; readiness:string; ready_action:string; viewed_at?:string};
type HomeData = {ready:HomeItem[]; recent:HomeItem[]; settings:{auto_save:boolean; retention_days:number; display_name:string|null}|null; memory_error:string|null};
export type IconName = View|'read'|'map'|'code'|'music'|'watch'|'play'|'check'|'drive'|'close'|'menu'|'arrow'|'cards'|'table'|'network'|'networkOff'|'processor'|'translate';

const paths:Record<IconName,React.ReactNode> = {
  translate:<path d="M2 5h13M8 2v3m4 0c-1 5-4 9-9 12m2-9c1 3 3 6 7 8m1 5 4.5-11L22 21m-7.5-4h6"/>,
  home:<><path d="m3 10 9-7 9 7v11h-6v-7H9v7H3Z"/></>,
  chat:<path d="M21 11a9 8 0 0 1-9 8H8l-5 3 1-6a8 8 0 0 1-1-5 9 8 0 0 1 18 0Z"/>,
  search:<><circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/></>,
  library:<><path d="M4 3h4v18H4zM10 3h4v18h-4zM16 4l4-1 4 17-4 1z"/></>,
  downloads:<><path d="M12 2v13m-5-5 5 5 5-5M3 15v6h18v-6"/></>,
  settings:<><path d="m9 3 1-2h4l1 2 3 2 3 1v4l-2 2 2 2v4l-3 1-3 2-1 2h-4l-1-2-3-2-3-1v-4l2-2-2-2V6l3-1Z"/><circle cx="12" cy="12" r="3"/></>,
  read:<><path d="M12 5v16M12 5C9 2 4 2 2 3v17c4-1 7-1 10 1 3-2 6-2 10-1V3c-2-1-7-1-10 2Z"/></>,
  map:<><path d="m2 6 6-3 8 3 6-3v16l-6 3-8-3-6 3ZM8 3v16m8-13v16"/></>,
  code:<><path d="m7 5-6 7 6 7m10-14 6 7-6 7M14 3l-4 18"/></>,
  music:<><path d="M9 18V5l12-3v13M9 8l12-3"/><ellipse cx="6" cy="18" rx="3" ry="3"/><ellipse cx="18" cy="15" rx="3" ry="3"/></>,
  watch:<><rect x="2" y="4" width="20" height="16" rx="2"/><path d="m10 8 6 4-6 4Z"/></>,
  play:<><path d="M7 6h10c4 0 6 12 4 14s-6-4-6-4H9s-4 6-6 4S3 6 7 6Z"/><path d="M7 9v6m-3-3h6m6-2h.01m3 3h.01"/></>,
  check:<><circle cx="12" cy="12" r="9"/><path d="m7 12 3 3 7-7"/></>,
  network:<><path d="M2 8a16 16 0 0 1 20 0M5 12a11 11 0 0 1 14 0m-11 4a6 6 0 0 1 8 0"/><circle cx="12" cy="20" r="1"/></>,
  networkOff:<><path d="m3 3 18 18M2 8l2-1m5-2a16 16 0 0 1 13 3M5 12q2-2 5-2m5 0 4 2m-11 4a6 6 0 0 1 8 0"/><circle cx="12" cy="20" r="1"/></>,
  processor:<><rect x="5" y="5" width="14" height="14" rx="3"/><rect x="9" y="9" width="6" height="6" rx="1"/><path d="M9 2v3m6-3v3M9 19v3m6-3v3M2 9h3m-3 6h3m14-6h3m-3 6h3"/></>,
  drive:<><path d="m5 4-3 12v5h20v-5L19 4ZM2 16h20m-5 2h2"/></>,
  close:<path d="m5 5 14 14M19 5 5 19"/>,
  cards:<path d="M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z"/>,
  table:<><rect x="3" y="4" width="18" height="16" rx="2"/><path d="M3 9h18M3 14h18M10 9v11"/></>,
  menu:<path d="M3 5h18M3 12h18M3 19h18"/>,
  arrow:<path d="M4 12h16m-6-6 6 6-6 6"/>,
};
export function Icon({name}:{name:IconName}) {
  return <svg className="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{paths[name]}</svg>;
}
export function ReadinessStatus({health,online}:{health:Health|null;online:boolean}) {
  return <div className="drive-services">
        <span><Icon name="drive"/>{driveLabel(health)} · {catalogLabel(health)}</span>
        <span role="status" title="Connection status reported by your browser"><Icon name={online?'network':'networkOff'}/>{online?'Internet · Browser online':'Internet · Offline'}</span>
        <span><Icon name="processor"/>{health?.model ? `${health.model_available ? 'Model available' : 'Model unavailable'} · ${health.model}` : health?.model_service_available === false ? 'Model service unavailable' : 'Model status unavailable'}</span>
      </div>;
}

const itemIcon = (item:HomeItem):IconName => item.categories?.includes('Music')?'music':item.categories?.includes('Movies')?'watch':item.kind==='maps'?'map':['projects','repositories'].includes(item.kind)?'code':'read';
const kindLabel = (item:HomeItem) => item.categories?.includes('Music')?'Music':item.categories?.includes('Movies')?'Movie':({knowledge:'Document',projects:'Personal project',repositories:'Repository',maps:'Map',datasets:'Dataset'}[item.kind]||item.kind);

export function FormatBadge({name}: {name: string}) {
  const format = name.match(/^.+\.([^.]+)$/)?.[1].toUpperCase();
  if (!format) return <span aria-label="Unknown format">—</span>;
  return <Badge icon={<Icon name="read"/>} label={format}/>;
}

export function ViewToggle({label,value,onChange}:{label:string;value:ItemLayout;onChange:(view:ItemLayout)=>void}) {
  return <div className="ready-toggle" role="group" aria-label={label}>
              {(['cards','table'] as const).map(view=>{
                const label=view==='cards'?'Card view':'Table view';
                return <Button key={view} variant="unstyled" type="button" title={label} aria-label={label}
                  aria-pressed={value===view} onClick={()=>onChange(view)}><Icon name={view}/></Button>;
              })}
            </div>;
}

export function Home({onRefreshHealth,workspace,onStorage,health,onSearch,onBrowse,onOpen,onChat}:{onRefreshHealth:()=>Promise<Health|null>;workspace:WorkspaceView;onStorage:()=>void;health:Health|null;onSearch:(query:string)=>void;onBrowse:(kind:string,note:string)=>void;onOpen:(id:number)=>void;onChat:()=>void}) {
  const capacity=workspace.observation?.capacity;
  const [free,unit]=capacity?formatBytes(capacity.free_bytes).split(' '):[];
  const online=useNetworkStatus();
  const [readyView,setReadyView] = useItemLayout('home');
  const [query,setQuery] = useState('');
  const [data,setData] = useState<HomeData|null>(null);
  const [error, setError] = useState('');
  const [retrying, setRetrying] = useState(false);
  const [refreshed, setRefreshed] = useState(false);
  const homeRequest = useRef<AbortController | null>(null);
  const loadHome = React.useCallback(async (retry = false) => {
    if (homeRequest.current) return;
    const controller = new AbortController();
    homeRequest.current = controller;
    setRetrying(retry);
    setRefreshed(false);
    const [home, readiness] = await Promise.allSettled([
      readLocal<HomeData>('/api/home', controller),
      retry ? onRefreshHealth() : Promise.resolve(null),
    ]);
    if (homeRequest.current !== controller) return;
    homeRequest.current = null;
    setRetrying(false);
    const homeCode = home.status === 'rejected' && home.reason instanceof ReadinessError
      ? home.reason.code : null;
    const healthCode = readiness.status === 'fulfilled' ? readiness.value?.status : 'unavailable';
    const healthFailed = healthCode && healthCode !== 'ready';
    if (home.status === 'rejected' || healthFailed) {
      setError(recoveryMessage(homeCode ?? (healthFailed ? healthCode : 'unavailable')));
    } else {
      setError('');
      setData(home.value);
      setRefreshed(retry);
    }
  }, [onRefreshHealth]);
  useEffect(() => {
    void loadHome();
    return () => {
      homeRequest.current?.abort();
      homeRequest.current = null;
    };
  }, [loadHome]);
  const activities:{label:string;icon:IconName;action:()=>void}[] = [
    {label:'Chat',icon:'chat',action:onChat},
    {label:'Read',icon:'read',action:()=>onBrowse('knowledge','Read your documents and reference material. Select an item for supported previews or reader setup.')},
    {label:'Explore',icon:'map',action:()=>onBrowse('maps','Open the offline worldwide overview and browse your regional datasets.')},
    {label:'Code',icon:'code',action:()=>onBrowse('projects','Browse personal projects. Choose Reference repositories in the ownership filter for reference code. Opening a file never runs its code.')},
    {label:'Listen',icon:'music',action:()=>onBrowse('music','Browse audio saved on your SSD. Add music or scan your library to listen.')},
    {label:'Watch',icon:'watch',action:()=>onBrowse('movies','Browse video saved on your SSD. Supported files open in VLC; if none appear, add video and refresh the catalog.')},
    {label:'Translate',icon:'translate',action:()=>onBrowse('translation','Translate English and Spanish offline.')},
    {label:'Play',icon:'play',action:()=>onBrowse('games','Choose a Game Boy or Game Boy Color game to play in RetroArch.')},
  ];
  function cards(items:HomeItem[],recent=false) {return <div className="home-cards">{items.map(item=><Button variant="unstyled" className="home-card" key={item.id} onClick={()=>onOpen(item.id)}>
    <span className="cover-placeholder"><Icon name={itemIcon(item)}/></span>
    <span className="card-copy"><strong>{item.name}</strong><span>{kindLabel(item)}</span>
      <span className="card-meta">{recent&&item.viewed_at?`Viewed ${new Date(item.viewed_at).toLocaleDateString()}`:item.ready_action}</span>
      <span className={`readiness-badge ${item.readiness==='Ready offline'?'is-ready':''}`}><Icon name={item.readiness==='Ready offline'?'check':'library'}/>{item.readiness}</span>
    </span></Button>)}</div>;}
  return <div className="home-view">
    <div className="home-overview">
    <Surface tone="tint" className="home-intro"><header className="page-header"><p className="eyebrow">INDEPENDENT BY DESIGN.</p><h1 id="view-title" tabIndex={-1}>Your offline workspace</h1><p>{data?.settings?.display_name?`Welcome, ${data.settings.display_name}. `:''}Books, maps, music and tools, all in one place.</p></header>
    <SearchField id="home-query" label="Search your local catalog" className="home-search" layout="toolbar" icon={<Icon name="search"/>}
      value={query} onChange={setQuery} onSearch={value=>onSearch(value.trim())} maxLength={200} clearable={false}/></Surface>
    <section className="drive-card" aria-label="Local readiness">
      <div className="drive-card-heading"><Icon name="drive"/><strong>Local readiness</strong></div>
      <div className="drive-capacity">
        {capacity ? <>
          <strong>{free} <small>{unit}</small></strong>
          <div className="drive-free-meter" role="meter" aria-label="Available drive space"
            aria-valuetext={workspace.capacity} aria-valuemin={0} aria-valuemax={capacity.total_bytes} aria-valuenow={capacity.free_bytes}>
            <span className="drive-free-fill" style={{width:100*capacity.free_bytes/capacity.total_bytes+'%'}}/>
          </div>
          <span>Free on your drive · {formatBytes(capacity.total_bytes)} total</span>
        </> : <span>{workspace.capacity}</span>}
        {workspace.summary && <span role="status">{workspace.summary}</span>}
      </div>
      <ReadinessStatus health={health} online={online}/>
      <Button id="home-storage" type="button" variant="primary" onClick={onStorage}>View storage</Button>
    </section>
    </div>
    <section className="home-section home-activities" aria-labelledby="activities-title"><h2 id="activities-title">What would you like to do?</h2><div className="activity-grid" role="region" aria-label="Activities" tabIndex={0}>{activities.map(activity=><Button variant="unstyled" className="activity-button" key={activity.label} onClick={activity.action}><Icon name={activity.icon}/><span>{activity.label}</span></Button>)}</div></section>
    {refreshed && <p role="status">Library and readiness refreshed.</p>}
    {error?<div className="home-empty">
      {retrying ? <p role="status">Refreshing your library and readiness…</p> : <p role="alert">{error}</p>}
      <Button disabled={retrying} onClick={()=>void loadHome(true)}>Retry library</Button>
    </div>:!data?<p className="home-loading" role="status">Loading your local library…</p>:<>
      <section className="home-section" aria-labelledby="recent-title"><div className="section-heading"><h2 id="recent-title">Pick up where you left off</h2><span>Recently viewed</span></div>
        {data.memory_error?<p className="home-empty" role="status">{data.memory_error}</p>:data.recent.length?cards(data.recent,true):<div className="home-empty"><Icon name="read"/><div><strong>{data.settings?.auto_save?'Your next visit starts here':'Recent history is paused'}</strong><p>{data.settings?.auto_save?'Open an item from your library to find it here next time.':'Auto-save is off. New activity is not saved to your SSD.'}</p></div></div>}
        {data.settings&&!data.settings.auto_save&&data.recent.length>0&&<p className="section-note">Auto-save is off. Previously saved items remain until they expire or you delete memory.</p>}
      </section>
      <section className="home-section" aria-labelledby="ready-title">
        <div className="section-heading ready-heading">
          <h2 id="ready-title">Ready offline</h2>
          <div className="ready-actions">
            <ViewToggle label="Ready offline layout" value={readyView} onChange={setReadyView}/>
            <Button variant="quiet" onClick={()=>onBrowse('','Browse your indexed files and inspect their local support.')}>View library <Icon name="arrow"/></Button>
          </div>
        </div>
        {data.ready.length ? (readyView==='cards' ? cards(data.ready) : (
          <ScrollableTable regionLabel="Offline item details" tableLabelledBy="ready-title">
              <thead><tr><th scope="col">Name</th><th scope="col">Type</th><th scope="col">Size</th><th scope="col">Format</th><th scope="col">Source</th><th scope="col">Offline support</th></tr></thead>
              <tbody>{data.ready.map(item=><tr key={item.id}>
                <td><Button type="button" onClick={()=>onOpen(item.id)}>{item.name}</Button></td>
                <td>{kindLabel(item)}</td>
                <td>{bytes(item.size ?? null)}</td>
                <td><FormatBadge name={item.name}/></td>
                <td>{sourceLabel(item.source_id || 'local')}</td>
                <td>{item.ready_action}</td>
              </tr>)}</tbody>
          </ScrollableTable>
        )):<div className="home-empty"><Icon name="library"/><div><strong>No ready items to show yet</strong><p>Browse your library to check available previews and local apps.</p></div></div>}
        <p className="section-note">Selected from recently indexed files with an available text preview or local app.</p>
      </section>
    </>}
  </div>;
}
