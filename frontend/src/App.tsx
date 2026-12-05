import React, { useRef, useState } from 'react';
import './style.css';
import '../../packages/ui/src/scoped-themes.css';
import './brand-screens.css';
import brandIconUrl from './assets/brand/offline-kit-icon.svg';
import '../../packages/ui/src/components.css';
import './workspace-shell.css';
import {Chat} from './Chat';
import {Settings} from './Settings';
import {Downloads} from './Downloads';
import {Catalog, type CatalogIntent} from './Catalog';
import {Home, Icon, type Health, type View} from './Home';
import {MusicProvider} from './music/Player';
import {useNetworkStatus} from './useNetworkStatus';

import './library.css';

import './library.css';

export function App() {
  const online=useNetworkStatus();
  const [view,setView] = useState<View>('home');
  const [menuOpen,setMenuOpen] = useState(false);
  const [health,setHealth] = useState<Health|null>(null);
  const [intent,setIntent] = useState<CatalogIntent>({});
  const [catalogVisit,setCatalogVisit] = useState(0);
  const [downloadPack,setDownloadPack] = useState<string|undefined>();
  const [recentSearches,setRecentSearches] = useState<string[]>([]);
  const priorView = useRef(view);
  const storageTotal=health?.total_bytes;
  const storageFree=health?.free_bytes;
  const storageUsed=health?.used_bytes??(storageTotal!=null&&storageFree!=null?storageTotal-storageFree:undefined);
  const storagePercent=storageTotal!=null&&storageUsed!=null&&storageTotal>0?Math.max(0,Math.min(100,100*storageUsed/storageTotal)):undefined;
  const driveStatus=!health?'Checking…':health.status==='ready'||health.status==='catalog_missing'||health.status==='catalog_unsafe'?'Drive connected':health.status==='mount_changed'?'Drive unavailable':'Drive status unavailable';
  const catalogStatus=!health?'Checking…':health.status==='ready'?'Catalog available':health.status==='catalog_missing'?'Catalog unavailable':health.status==='catalog_unsafe'?'Catalog needs attention':health.status==='mount_changed'?'Catalog unavailable':'Catalog status unavailable';
  React.useEffect(()=>{
    const controller=new AbortController();
    async function refresh(){try{const response=await fetch('/api/health',{cache:'no-store',signal:controller.signal});if(!response.ok)throw new Error();setHealth(await response.json());}catch{if(!controller.signal.aborted)setHealth({status:'unavailable'});}}
    void refresh();const timer=window.setInterval(refresh,30000);
    return()=>{controller.abort();window.clearInterval(timer);};
  },[view]);
  React.useEffect(()=>{if(priorView.current===view)return;priorView.current=view;document.getElementById('view-title')?.focus();},[view]);
  function rememberSearch(value:string) {
    const term=value.trim();
    if(term)setRecentSearches(previous=>[term,...previous.filter(q=>q.toLowerCase()!==term.toLowerCase())].slice(0,8));
  }
  function navigate(next:View,nextIntent:CatalogIntent={},nextPack?:string) {
    if(next==='search' && nextIntent.query?.trim())rememberSearch(nextIntent.query);
    setDownloadPack(nextPack);setView(next);setMenuOpen(false);setIntent(nextIntent);setCatalogVisit(value=>value+1);
  }
  return <MusicProvider onOpen={track=>navigate('library',{category:'Music',musicTrack:track})}><div className="app-shell">
    <a className="skip-link" href="#main-content">Skip to content</a>
    <aside className="sidebar" data-brand="offlink" aria-label="Workspace navigation">
      <div className="sidebar-top"><span className="brand-lockup"><img className="brand-icon" src={brandIconUrl} alt="" /><span className="brand">Offline Kit</span></span><button className="menu-toggle" aria-expanded={menuOpen} aria-controls="main-navigation" onClick={()=>setMenuOpen(!menuOpen)}><Icon name={menuOpen ? 'close' : 'menu'}/>{menuOpen ? 'Close' : 'Menu'}</button></div>
      <nav id="main-navigation" className={`side-nav ${menuOpen?'is-open':''}`} aria-label="Main navigation" onKeyDown={event=>{if(event.key==='Escape'){setMenuOpen(false);document.querySelector<HTMLButtonElement>('.menu-toggle')?.focus();}}}>{(['home','chat','search','library','downloads','settings'] as const).map(name=><button key={name} type="button" aria-current={view===name?'page':undefined} onClick={()=>navigate(name)}><Icon name={name}/><span>{name==='downloads'?'Download':name[0].toUpperCase()+name.slice(1)}</span></button>)}</nav>
      <div className="workspace-tools"><button type="button" className="workspace-trigger" popoverTarget="workspace-status"><Icon name="drive"/>Drive status</button>
      <div id="workspace-status" popover="auto" className="sidebar-status"><span><Icon name="drive"/><strong>Local workspace</strong></span><div className="sidebar-connectivity" role="status"><span title="Connection status reported by your browser"><Icon name={online?'network':'networkOff'}/>{online?'Online':'Offline'}</span><span><Icon name="drive"/>{driveStatus}</span><span><Icon name="library"/>{catalogStatus}</span></div>{storageUsed!=null&&storageFree!=null&&storagePercent!=null?<><small className="sidebar-storage-label">{`${Math.round(storageUsed/1e9)} GB used · ${Math.round(storageFree/1e9)} GB available`}</small><div className="sidebar-storage-meter" role="meter" aria-label="Drive storage used" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(storagePercent)} aria-valuetext={`${Math.round(storageUsed/1e9)} GB used, ${Math.round(storageFree/1e9)} GB available`}><span style={{width:`${storagePercent}%`}}/></div></>:<small className="sidebar-storage-label">Storage capacity unavailable</small>}<small>On this Mac and SSD</small></div></div>
    </aside>
    <main data-brand="offlink" className="shell" id="main-content" tabIndex={-1}>
    {view==='home'&&<Home health={health} onChat={()=>navigate('chat')} onSearch={query=>navigate('search',{query})} onBrowse={(filter,note)=>navigate('library',{category:({knowledge:'Read',maps:'Maps',projects:'Repos',repositories:'Repos',music:'Music',movies:'Movies',games:'Games'} as Record<string,string>)[filter]||'',kind:['projects','repositories'].includes(filter)?filter:'',note})} onOpen={item=>navigate('library',{item})}/>}
    {(view==='library'||view==='search')&&<Catalog health={health} recentSearches={recentSearches} onRemember={rememberSearch} onForget={term=>setRecentSearches(previous=>previous.filter(q=>q!==term))} key={`${view}-${catalogVisit}`} view={view} intent={intent} onMusic={track=>navigate('library',{category:'Music',musicTrack:track})} onDownload={(pack,name)=>navigate('downloads',{note:`Review the ${pack} pack for ${name}. No download starts until you confirm it.`},pack)}/>}
    {view==='downloads'&&intent.note&&<p className="catalog-notice" role="status">{intent.note}</p>}
    {view==='downloads'&&<Downloads initialPack={downloadPack} onBrowse={category=>navigate('library',{category})}/>}
    {view==='chat'&&<Chat onSettings={()=>navigate('settings')}/>}
    {view==='settings'&&<Settings/>}
    <footer>Local catalog · Sources stay on your SSD</footer>
  </main></div></MusicProvider>;
}
