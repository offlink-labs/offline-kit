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
import {DriveStatus} from './DriveStatus';
import {StorageDetail} from './StorageDetail';
import {useWorkspace} from './useWorkspace';
import {useStorageNavigation} from './useStorageNavigation';
import {Downloads} from './Downloads';
import {Catalog, type CatalogIntent} from './Catalog';
import {Home, Icon, type View} from './Home';
import {readLocal, ReadinessError, type Health} from './readiness';
import {MusicProvider} from './music/Player';
import {useNetworkStatus} from './useNetworkStatus';
import {Onboarding,useOnboarding} from './Onboarding';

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
  const [view,setView] = useState<View>(initialItem||initialCategory?'library':location.hash==='#settings/storage'?'settings':'home');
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
  const storage=useStorageNavigation(view,setView,menuOpen,setMenuOpen);
  const workspace=useWorkspace(storage.detail);
  const {invalidate}=workspace;
  // Discard the navigation payload too. Remounting Catalog must not reopen a
  // previously selected item after the original drive has been disconnected.
  React.useEffect(()=>{
    if (!workspace.invalidated) return;
    setIntent({});
    setRecentSearches([]);
    setDownloadPack(undefined);
  },[workspace.invalidated]);
  const healthRequest = useRef<AbortController | null>(null);
  const refreshHealth = React.useCallback(async (): Promise<Health | null> => {
    healthRequest.current?.abort();
    const controller = new AbortController();
    healthRequest.current = controller;
    let launcherSignIn = false;
    let next: Health;
    try {
      next = await readLocal<Health>('/api/health', controller, response => {
        if(response.status===503) invalidate();
        launcherSignIn = response.status === 401 && response.headers.get('X-Offline-Kit-Launcher') === '1';
      });
    } catch (error) {
      next = {status: error instanceof ReadinessError ? error.code : 'unavailable'};
    }
    if (healthRequest.current !== controller) return null;
    healthRequest.current = null;
    setSignInRequired(launcherSignIn);
    if(next.status==='mount_changed'||next.status==='session_ended')invalidate();
    setHealth(next);
    return next;
  }, [invalidate]);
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
    if(storage.detail && next===view) {
      storage.leave();
      requestAnimationFrame(()=>document.getElementById('view-title')?.focus());
      return;
    }
    storage.leave();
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
      <nav id="main-navigation" className={`side-nav ${menuOpen?'is-open':''}`} aria-label="Main navigation" onKeyDown={event=>{if(event.key==='Escape'){setMenuOpen(false);document.querySelector<HTMLButtonElement>('.menu-toggle')?.focus();}}}>{(['home','chat','search','library','downloads','settings'] as const).map(name=><Button variant="unstyled" key={name} type="button" aria-current={(storage.detail?'settings':view)===name?'page':undefined} onClick={()=>navigate(name)}><Icon name={name}/><span>{name==='downloads'?'Download':name[0].toUpperCase()+name.slice(1)}</span></Button>)}</nav>
      <DriveStatus workspace={workspace} online={online} onStorage={()=>storage.open('drive-trigger')}/>
    </aside>
    <main data-brand="offlink" className="shell" id="main-content" tabIndex={-1}>
    {storage.detail&&<StorageDetail workspace={workspace} onBack={storage.back} onDownload={storage.backToDownload}
      onReviewDownloads={()=>navigate('downloads')}/>}
    <div hidden={storage.detail} style={{display:storage.detail?'none':'contents'}}>
    <Onboarding guide={onboarding} home={view==='home'} onNavigate={navigate}/>
    {view==='home'&&<Home onRefreshHealth={refreshHealth} workspace={workspace} onStorage={()=>storage.open('home-storage')} health={health} onChat={()=>navigate('chat')} onSearch={query=>navigate('search',{query})} onBrowse={(filter,note)=>navigate('library',{category:({knowledge:'Read',maps:'Maps',projects:'Repos',repositories:'Repos',music:'Music',movies:'Movies',games:'Games',translation:'Translate'} as Record<string,string>)[filter]||'',kind:['projects','repositories'].includes(filter)?filter:'',note})} onOpen={item=>navigate('library',{item})}/>}
    {(view==='library'||view==='search')&&workspace.invalidated&&<section className="panel">
      <h1 id="view-title" tabIndex={-1}>{view==='library'?'Library':'Search'}</h1>
      <p role="status">{workspace.message}</p>
      {workspace.retryable&&<Button onClick={workspace.refresh} disabled={!!workspace.busy}>Retry</Button>}
    </section>}
    {(view==='library'||view==='search')&&!workspace.invalidated&&<Catalog packagedRuntime={onboarding.status?.enabled===true} onOnboardingEvidence={onboarding.evidence} recentSearches={recentSearches} onRemember={rememberSearch} onForget={term=>setRecentSearches(previous=>previous.filter(q=>q!==term))} key={`${view}-${catalogVisit}`} view={view} intent={intent} onBook={item=>navigate('library',{item})} onMusic={track=>navigate('library',{category:'Music',musicTrack:track})} onDownload={(pack,name)=>navigate('downloads',{note:`Review the ${pack} pack for ${name}. No download starts until you confirm it.`},pack)}/>}
    {view==='downloads'&&intent.note&&<p className="catalog-notice" role="status">{intent.note}</p>}
    {view==='downloads'&&<Downloads initialPack={downloadPack} storageOpen={storage.detail}
      onStorage={()=>storage.open('download-storage')} workspace={workspace} onBrowse={category=>navigate('library',{category})}/>}
    {view==='chat'&&<Chat onBook={item=>navigate('library',{item})} onSettings={()=>navigate('settings')} onMusic={()=>navigate('library',{category:'Music'})}/>}
    {view==='settings'&&<Settings key={String(workspace.invalidated)} workspace={workspace} onStorage={()=>storage.open('settings-storage')}/>}
    </div>
    <footer>Local catalog · Sources stay on your SSD</footer>
  </main></div></MusicProvider></ConfirmationProvider>;
}
