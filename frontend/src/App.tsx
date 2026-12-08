import {Button} from '../../packages/ui/src/primitives';
import {ConfirmationProvider} from '../../packages/ui/src/confirm';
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
import {Home, Icon, type View} from './Home';
import {catalogLabel, driveLabel, readLocal, ReadinessError, type Health} from './readiness';
import {MusicProvider} from './music/Player';
import {useNetworkStatus} from './useNetworkStatus';
import {Onboarding,useOnboarding} from './Onboarding';

import './library.css';

import './library.css';

export function App() {
  const online=useNetworkStatus();
  const onboarding=useOnboarding();
  const [initialItem] = useState(()=>{
    const value=new URLSearchParams(window.location.search).get('item');
    return value&&/^[1-9]\d*$/.test(value)&&Number.isSafeInteger(Number(value))?Number(value):undefined;
  });
  const [initialCategory] = useState(()=>new URLSearchParams(window.location.search).get('category')||'');
  const [initialQuery] = useState(()=>new URLSearchParams(window.location.search).get('query')||'');
  const [view,setView] = useState<View>(initialItem||initialCategory?'library':'home');
  const [menuOpen,setMenuOpen] = useState(false);
  const [health,setHealth] = useState<Health|null>(null);
  const [signInRequired,setSignInRequired] = useState(false);
  const [intent,setIntent] = useState<CatalogIntent>(initialItem?{item:initialItem}:{
    category:initialCategory,query:initialQuery,
    musicTrack:new URLSearchParams(window.location.search).get('track')||undefined,
  });
  const [catalogVisit,setCatalogVisit] = useState(0);
  const [downloadPack,setDownloadPack] = useState<string|undefined>();
  const [recentSearches,setRecentSearches] = useState<string[]>([]);
  const priorView = useRef(view);
  const storageTotal=health?.total_bytes;
  const storageFree=health?.free_bytes;
  const storageUsed=health?.used_bytes??(storageTotal!=null&&storageFree!=null?storageTotal-storageFree:undefined);
  const storagePercent=storageTotal!=null&&storageUsed!=null&&storageTotal>0?Math.max(0,Math.min(100,100*storageUsed/storageTotal)):undefined;
  const healthRequest = useRef<AbortController | null>(null);
  const refreshHealth = React.useCallback(async (): Promise<Health | null> => {
    healthRequest.current?.abort();
    const controller = new AbortController();
    healthRequest.current = controller;
    let launcherSignIn = false;
    let next: Health;
    try {
      next = await readLocal<Health>('/api/health', controller, response => {
        launcherSignIn = response.status === 401 && response.headers.get('X-Offline-Kit-Launcher') === '1';
      });
    } catch (error) {
      next = {status: error instanceof ReadinessError ? error.code : 'unavailable'};
    }
    if (healthRequest.current !== controller) return null;
    healthRequest.current = null;
    setSignInRequired(launcherSignIn);
    setHealth(next);
    return next;
  }, []);
  React.useEffect(() => {
    void refreshHealth();
    const timer = window.setInterval(() => {
      if (!healthRequest.current) void refreshHealth();
    }, 30000);
    return () => {
      window.clearInterval(timer);
      healthRequest.current?.abort();
      healthRequest.current = null;
    };
  }, [view, refreshHealth]);
  React.useEffect(()=>{if(priorView.current===view)return;priorView.current=view;document.getElementById('view-title')?.focus();},[view]);
  function rememberSearch(value:string) {
    const term=value.trim();
    if(term)setRecentSearches(previous=>[term,...previous.filter(q=>q.toLowerCase()!==term.toLowerCase())].slice(0,8));
  }
  function navigate(next:View,nextIntent:CatalogIntent={},nextPack?:string) {
    if(next==='search' && nextIntent.query?.trim())rememberSearch(nextIntent.query);
    setDownloadPack(nextPack);setView(next);setMenuOpen(false);setIntent(nextIntent);setCatalogVisit(value=>value+1);
  }
  if(signInRequired)return <main className="shell">
    <h1>Sign in to Offline Kit</h1>
    <p>Choose Open Library in the Offline Kit app to start a browser session.</p>
  </main>;
  return <ConfirmationProvider><MusicProvider enabled={onboarding.status?.enabled===false} onOpen={track=>navigate('library',{category:'Music',musicTrack:track})}><div className="app-shell">
    <a className="skip-link" href="#main-content">Skip to content</a>
    <aside className="sidebar" data-brand="offlink" aria-label="Workspace navigation">
      <div className="sidebar-top"><span className="brand-lockup"><img className="brand-icon" src={brandIconUrl} alt="" /><span className="brand">Offline Kit</span></span><Button variant="unstyled" className="menu-toggle" aria-expanded={menuOpen} aria-controls="main-navigation" onClick={()=>setMenuOpen(!menuOpen)}><Icon name={menuOpen ? 'close' : 'menu'}/>{menuOpen ? 'Close' : 'Menu'}</Button></div>
      <nav id="main-navigation" className={`side-nav ${menuOpen?'is-open':''}`} aria-label="Main navigation" onKeyDown={event=>{if(event.key==='Escape'){setMenuOpen(false);document.querySelector<HTMLButtonElement>('.menu-toggle')?.focus();}}}>{(['home','chat','search','library','downloads','settings'] as const).map(name=><Button variant="unstyled" key={name} type="button" aria-current={view===name?'page':undefined} onClick={()=>navigate(name)}><Icon name={name}/><span>{name==='downloads'?'Download':name[0].toUpperCase()+name.slice(1)}</span></Button>)}</nav>
      <div className="workspace-tools"><Button variant="unstyled" type="button" className="workspace-trigger" popoverTarget="workspace-status"><Icon name="drive"/>Drive status</Button>
      <div id="workspace-status" popover="auto" className="sidebar-status"><span><Icon name="drive"/><strong>Local workspace</strong></span><div className="sidebar-connectivity" role="status"><span title="Connection status reported by your browser"><Icon name={online?'network':'networkOff'}/>{online?'Online':'Offline'}</span><span><Icon name="drive"/>{driveLabel(health)}</span><span><Icon name="library"/>{catalogLabel(health)}</span></div>{storageUsed!=null&&storageFree!=null&&storagePercent!=null?<><small className="sidebar-storage-label">{`${Math.round(storageUsed/1e9)} GB used · ${Math.round(storageFree/1e9)} GB available`}</small><div className="sidebar-storage-meter" role="meter" aria-label="Drive storage used" aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(storagePercent)} aria-valuetext={`${Math.round(storageUsed/1e9)} GB used, ${Math.round(storageFree/1e9)} GB available`}><span style={{width:`${storagePercent}%`}}/></div></>:<small className="sidebar-storage-label">Storage capacity unavailable</small>}<small>On this Mac and SSD</small></div></div>
    </aside>
    <main data-brand="offlink" className="shell" id="main-content" tabIndex={-1}>
    <Onboarding guide={onboarding} home={view==='home'} onNavigate={navigate}/>
    {view==='home'&&<Home health={health} onRefreshHealth={refreshHealth} onChat={()=>navigate('chat')} onSearch={query=>navigate('search',{query})} onBrowse={(filter,note)=>navigate('library',{category:({knowledge:'Read',maps:'Maps',projects:'Repos',repositories:'Repos',music:'Music',movies:'Movies',games:'Games',translation:'Translate'} as Record<string,string>)[filter]||'',kind:['projects','repositories'].includes(filter)?filter:'',note})} onOpen={item=>navigate('library',{item})}/>}
    {(view==='library'||view==='search')&&<Catalog packagedRuntime={onboarding.status?.enabled===true} onOnboardingEvidence={onboarding.evidence} recentSearches={recentSearches} onRemember={rememberSearch} onForget={term=>setRecentSearches(previous=>previous.filter(q=>q!==term))} key={`${view}-${catalogVisit}`} view={view} intent={intent} onBook={item=>navigate('library',{item})} onMusic={track=>navigate('library',{category:'Music',musicTrack:track})} onDownload={(pack,name)=>navigate('downloads',{note:`Review the ${pack} pack for ${name}. No download starts until you confirm it.`},pack)}/>}
    {view==='downloads'&&intent.note&&<p className="catalog-notice" role="status">{intent.note}</p>}
    {view==='downloads'&&<Downloads initialPack={downloadPack} onBrowse={category=>navigate('library',{category})}/>}
    {view==='chat'&&<Chat onBook={item=>navigate('library',{item})} onSettings={()=>navigate('settings')} onMusic={()=>navigate('library',{category:'Music'})}/>}
    {view==='settings'&&<Settings/>}
    <footer>Local catalog · Sources stay on your SSD</footer>
  </main></div></MusicProvider></ConfirmationProvider>;
}
