import {RepositoryExplorer,SourcePreview} from './RepositoryExplorer';
import {EmptyCategory} from './EmptyCategory';
import {useEffect, useRef, useState} from 'react';
import {Icon} from './Home';
import {Button, SearchInput, SearchForm} from '../../packages/ui/src/primitives';
import './chat.css';
import './repositories.css';

type Repo = {name:string; path:string; kind:string; token?:string; repository_id?:string; source_kind?:string; source_url?:string; commit?:string; shallow?:boolean; bytes?:number; acquisition_status?:string; indexing_status?:string; error?:string|null};
type Listing = {items:Repo[]; warnings:string[]};
type Files = {entries?:{name:string; directory:boolean; preview:boolean}[]; text?:string; truncated?:boolean; limited?:boolean};
type Job = {id:string; kind:string; state:string; progress:number; done:number; total:number; error?:string|null};
type Citation = string|{kind?:string;label?:string;path?:string;locator?:string};
type RepoSearch = {items:{path:string;snippet:string;status:string}[]};
type OpenApp = {id:string;name:string;available:boolean};
async function api<T>(url:string, body?:unknown, signal?:AbortSignal):Promise<T> {
  const headers:Record<string,string> = {};
  if(body!==undefined){
    const session=await fetch('/api/session',{cache:'no-store',signal});
    if(!session.ok)throw new Error('Session unavailable. Refresh and retry.');
    headers['X-CSRF-Token']=(await session.json()).csrf_token;
    headers['Content-Type']='application/json';
  }
  const response=await fetch(url,{method:body===undefined?'GET':'POST',headers,body:body===undefined?undefined:JSON.stringify(body),cache:'no-store',signal});
  const value=await response.json();
  if(!response.ok)throw new Error(typeof value.detail==='string'?value.detail:'The request could not be completed. Retry.');
  return value;
}
function RepositorySearchDropdown({repositories,query,onQueryChange}:{repositories:Repo[];query:string;onQueryChange:(value:string)=>void}){
  const [open,setOpen]=useState(false);
  const [activeIndex,setActiveIndex]=useState(0);
  const root=useRef<HTMLDivElement>(null);
  const input=useRef<HTMLInputElement>(null);
  const matches=repositories.filter(repo=>`${repo.name} ${repo.path}`.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase()));
  useEffect(()=>{
    const dismiss=(event:PointerEvent)=>{if(!root.current?.contains(event.target as Node))setOpen(false);};
    document.addEventListener('pointerdown',dismiss);
    return()=>document.removeEventListener('pointerdown',dismiss);
  },[]);
  function choose(repo:Repo){onQueryChange(repo.path);setOpen(false);input.current?.focus();}
  return <div className="repos-filter" ref={root}>
    <label className="sr-only" htmlFor="repo-filter">Search repositories on your SSD</label>
    <div className="repos-filter-control">
      <SearchInput ref={input} id="repo-filter" role="combobox" aria-autocomplete="list" aria-expanded={open} aria-controls={open?'repo-filter-options':undefined} aria-activedescendant={open&&matches[activeIndex]?`repo-filter-option-${activeIndex}`:undefined}
        value={query} onFocus={()=>{setOpen(true);setActiveIndex(0);}} onChange={event=>{onQueryChange(event.target.value);setOpen(true);setActiveIndex(0);}}
        onKeyDown={event=>{
          if(event.key==='ArrowDown'&&matches.length){event.preventDefault();setOpen(true);setActiveIndex(index=>Math.min(matches.length-1,index+1));}
          else if(event.key==='ArrowUp'&&matches.length){event.preventDefault();setOpen(true);setActiveIndex(index=>Math.max(0,index-1));}
          else if(event.key==='Enter'&&open&&matches[activeIndex]){event.preventDefault();choose(matches[activeIndex]);}
          else if(event.key==='Escape'){setOpen(false);}
        }} placeholder="Repository name or folder"/>
      {open&&<ul className="repos-filter-options" id="repo-filter-options" role="listbox" aria-label="Matching repositories">
        {matches.map((repo,index)=><li key={repo.path}><Button id={`repo-filter-option-${index}`} type="button" role="option" aria-selected={activeIndex===index} onMouseEnter={()=>setActiveIndex(index)} onClick={()=>choose(repo)}><strong>{repo.name}</strong><small>{repo.path}</small></Button></li>)}
        {!matches.length&&<li className="repos-filter-empty" role="status">No matching repositories.</li>}
      </ul>}
    </div>
  </div>;
}
export function Repositories({initialQuery=''}:{initialQuery?:string}){
  const [tab,setTab]=useState<'ssd'|'computer'>('ssd');
  const [showAdd,setShowAdd]=useState(false);
  const [showAddMenu,setShowAddMenu]=useState(false);
  const [cloneUrl,setCloneUrl]=useState('');
  const [cloneName,setCloneName]=useState('');
  const [cloneJob,setCloneJob]=useState<Job|null>(null);
  const [cloneError,setCloneError]=useState('');
  const [indexJob,setIndexJob]=useState<Job|null>(null);
  const [indexError,setIndexError]=useState('');
  const [repoQuestion,setRepoQuestion]=useState('');
  const [repoAnswer,setRepoAnswer]=useState<{answer:string;citations:Citation[]}|null>(null);
  const [asking,setAsking]=useState(false);
  const [repoModel,setRepoModel]=useState('');
  useEffect(()=>{
    const controller=new AbortController();
    api<{model:string}>('/api/runtime',undefined,controller.signal)
      .then(runtime=>setRepoModel(runtime.model)).catch(()=>{});
    return()=>controller.abort();
  },[]);
  const [repoQuery,setRepoQuery]=useState('');
  const [repoResults,setRepoResults]=useState<RepoSearch|null>(null);
  const [searching,setSearching]=useState(false);
  const [ssd,setSsd]=useState<Listing>({items:[],warnings:[]});
  const [local,setLocal]=useState<Listing|null>(null);
  const [loading,setLoading]=useState(true);
  const [finding,setFinding]=useState(false);
  const [browsing,setBrowsing]=useState(false);
  const [folder,setFolder]=useState('~');
  const [query,setQuery]=useState(initialQuery);
  const [showFind,setShowFind]=useState(false);
  const [error,setError]=useState('');
  const [notice,setNotice]=useState('');
  const [copy,setCopy]=useState<Repo|null>(null);
  const [name,setName]=useState('');
  const [copying,setCopying]=useState(false);
  const [opening,setOpening]=useState<string|null>(null);
  const [openApps,setOpenApps]=useState<OpenApp[]>([]);
  const [loadingOpenApps,setLoadingOpenApps]=useState(false);
  const [showOpenPicker,setShowOpenPicker]=useState(false);
  const [copyError,setCopyError]=useState('');
  const confirmation=useRef<HTMLHeadingElement>(null);
  const copyFeedback=useRef<HTMLParagraphElement>(null);
  const copyTrigger=useRef<HTMLButtonElement|null>(null);
  useEffect(()=>{
    if(copy){
      confirmation.current?.focus();
      confirmation.current?.scrollIntoView({block:'start'});
    }
  },[copy]);
  useEffect(()=>{
    if(copyError||notice){
      copyFeedback.current?.focus();
      copyFeedback.current?.scrollIntoView({block:'center'});
    }
  },[copyError,notice]);
  const [selected,setSelected]=useState<Repo|null>(null);
  const [showDetails,setShowDetails]=useState(false);
  const [path,setPath]=useState('');
  const [fileQuery,setFileQuery]=useState('');
  const [files,setFiles]=useState<Files|null>(null);
  const [fileError,setFileError]=useState('');
  const [revision,setRevision]=useState(0);
  const selection=useRef<HTMLHeadingElement>(null);
  useEffect(()=>{
    if(!cloneJob||!['queued','running'].includes(cloneJob.state))return;
    const controller=new AbortController();let stopped=false;
    async function poll(){
      while(!stopped){
        try{
          const next=await api<Job>(`/api/jobs/${encodeURIComponent(cloneJob!.id)}`,undefined,controller.signal);
          if(stopped)return;
          setCloneJob(next);
          if(['completed','failed','cancelled'].includes(next.state)){
            if(next.state==='completed'){setNotice('Repository cloned and ready to browse. Index it to enable search and scoped chat.');setRevision(value=>value+1);}
            else if(next.error)setCloneError(next.error);
            return;
          }
        }catch(reason){if(!controller.signal.aborted)setCloneError((reason as Error).message);return;}
        await new Promise(resolve=>window.setTimeout(resolve,900));
      }
    }
    void poll();
    return()=>{stopped=true;controller.abort();};
  },[cloneJob?.id]);
  useEffect(()=>{
    if(!indexJob||!['queued','running'].includes(indexJob.state))return;
    const controller=new AbortController();let stopped=false;
    async function poll(){
      while(!stopped){
        try{
          const next=await api<Job>(`/api/jobs/${encodeURIComponent(indexJob!.id)}`,undefined,controller.signal);
          if(stopped)return;
          setIndexJob(next);
          if(['completed','failed','cancelled'].includes(next.state)){
            if(next.state==='completed'){setNotice('Repository index is ready. Repository search and scoped chat are available.');setRevision(value=>value+1);}
            else if(next.error)setIndexError(next.error);
            return;
          }
        }catch(reason){if(!controller.signal.aborted)setIndexError((reason as Error).message);return;}
        await new Promise(resolve=>window.setTimeout(resolve,900));
      }
    }
    void poll();
    return()=>{stopped=true;controller.abort();};
  },[indexJob?.id]);
  useEffect(()=>{
    const controller=new AbortController();setLoading(true);setError('');
    api<Listing>(initialQuery?'/api/repositories?scope=all':'/api/repositories?scope=folder',undefined,controller.signal).then(data=>{setSsd(data);setSelected(current=>current?data.items.find(item=>item.path===current.path)||current:current);}).catch(reason=>{if(!controller.signal.aborted)setError(reason.message);}).finally(()=>{if(!controller.signal.aborted)setLoading(false);});
    return()=>controller.abort();
  },[revision]);
  useEffect(()=>{
    if(!selected)return;
    const controller=new AbortController();setFiles(null);setFileError('');
    api<Files>(`/api/repositories/files?${new URLSearchParams({repo:selected.path,path})}`,undefined,controller.signal).then(data=>{if(!controller.signal.aborted)setFiles(data);}).catch(reason=>{if(!controller.signal.aborted)setFileError(reason.message);});
    return()=>controller.abort();
  },[selected,path]);
  useEffect(()=>{selection.current?.focus();},[selected?.path]);
  async function find(){
    setFinding(true);setError('');setLocal(null);
    try{setLocal(await api<Listing>('/api/repositories/discover',{path:folder}));}
    catch(reason){setError((reason as Error).message);}
    finally{setFinding(false);}
  }
  async function browseFolder(){
    setBrowsing(true);setError('');
    try{
      const result=await api<{cancelled:boolean;path?:string}>('/api/repositories/browse',{});
      if(!result.cancelled&&result.path)setFolder(result.path);
    }catch(reason){setError((reason as Error).message);}
    finally{setBrowsing(false);}
  }
  async function openRepository(repo:Repo){
    setLoadingOpenApps(true);setShowOpenPicker(false);setError('');setNotice('');
    try{setOpenApps((await api<{items:OpenApp[]}>('/api/repositories/open/apps')).items);setShowOpenPicker(true);}
    catch(reason){setError((reason as Error).message);}
    finally{setLoadingOpenApps(false);}
  }
  async function openRepositoryWith(repo:Repo,application:string){
    setOpening(repo.path);setShowOpenPicker(false);setError('');setNotice('');
    try{
      const result=await api<{cancelled:boolean;application?:string}>('/api/repositories/open',{path:repo.path,application});
      if(!result.cancelled)setNotice(`Opened in ${result.application||'the selected app'}. Review its project trust prompts before running tasks.`);
    }catch(reason){setError((reason as Error).message);}
    finally{setOpening(null);}
  }
  async function importRepo(){
    if(!copy)return;
    setCopying(true);setCopyError('');setNotice('');
    try{
      const result=await api<{path:string}>('/api/repositories/copy',{token:copy.token,name});
      setNotice(`Copied to ${result.path}. You can browse it now. Refresh the catalog to include its files in Search.`);
      setCopy(null);setRevision(value=>value+1);
    }catch(reason){setCopyError((reason as Error).message);}
    finally{setCopying(false);}
  }
  async function cloneRepository(event:React.FormEvent){
    event.preventDefault();setCloneError('');setNotice('');setCloneJob(null);
    try{
      const job=await api<Job>('/api/repositories/clone',{url:cloneUrl,name:cloneName.trim()||undefined,confirm:true});
      setCloneJob(job);
    }catch(reason){setCloneError((reason as Error).message);}
  }
  async function cancelJob(job:Job,setter:(job:Job)=>void,errorSetter:(error:string)=>void){
    try{setter(await api<Job>(`/api/jobs/${encodeURIComponent(job.id)}/cancel`,{}));}
    catch(reason){errorSetter((reason as Error).message);}
  }
  async function indexRepository(repo:Repo){
    if(!repo.repository_id)return;
    setIndexError('');setIndexJob(null);
    try{setIndexJob(await api<Job>(`/api/repositories/${encodeURIComponent(repo.repository_id)}/index`,{}));}
    catch(reason){setIndexError((reason as Error).message);}
  }
  async function askRepository(event:React.FormEvent){
    event.preventDefault();if(!selected?.repository_id||!repoQuestion.trim())return;
    setAsking(true);setRepoAnswer(null);setFileError('');
    try{setRepoAnswer(await api<{answer:string;citations:Citation[]}>('/api/repositories/ask',{repository_id:selected.repository_id,prompt:repoQuestion.trim(),model:repoModel||undefined}));}
    catch(reason){setFileError((reason as Error).message);}
    finally{setAsking(false);}
  }
  async function searchRepository(event:React.FormEvent){
    event.preventDefault();if(!selected?.repository_id||!repoQuery.trim())return;
    setSearching(true);setRepoResults(null);setFileError('');
    try{setRepoResults(await api<RepoSearch>(`/api/repositories/${encodeURIComponent(selected.repository_id)}/search?${new URLSearchParams({q:repoQuery.trim()})}`));}
    catch(reason){setFileError((reason as Error).message);}
    finally{setSearching(false);}
  }
  const visible=ssd.items.filter(repo=>`${repo.name} ${repo.path}`.toLowerCase().includes(query.toLowerCase()));
  return <section className="repos-workspace" aria-label="Repositories">
    <div className="repos-tabs" role="group" aria-label="Repository views">
      <Button variant="unstyled" type="button" aria-pressed={tab==='ssd'} onClick={()=>{setTab('ssd');setShowFind(false);setShowAdd(false);}}>Your SSD</Button>
      <Button variant="unstyled" type="button" aria-pressed={tab==='computer'} onClick={()=>{setTab('computer');setShowFind(true);setShowAdd(false);}}>Your computer</Button>
    </div>
    <div className="repos-toolbar"><div><h2>{tab==='ssd'?'Repositories on your SSD':'Repositories on your computer'}</h2>{tab==='ssd'&&<div className="repos-location-row">
      <small>{initialQuery?'Showing matching repositories across the SSD library.':'Showing repositories in /knowledge/repos/.'}</small>
      <small>Choose an app. Opening the folder does not run project code.</small>
    </div>}</div>
      <div className="repos-add-menu">
        <Button variant="secondary" className="repos-action-button" type="button" aria-expanded={showAddMenu} aria-controls="repos-add-options" onClick={()=>setShowAddMenu(value=>!value)}><span>Add repos</span></Button>
        {showAddMenu&&<div id="repos-add-options" className="repos-add-options" role="group" aria-label="Add repositories">
          <Button type="button" onClick={()=>{setTab('computer');setShowFind(true);setShowAdd(false);setShowAddMenu(false);}}>From your computer</Button>
          <Button type="button" onClick={()=>{setTab('ssd');setShowFind(false);setShowAdd(true);setShowAddMenu(false);}}>From Github</Button>
        </div>}
      </div>
      {tab==='ssd'&&<Button className="repos-refresh repos-action-button" disabled={loading||copying} onClick={()=>setRevision(value=>value+1)}>Refresh</Button>}
    </div>
    {showAdd&&<section className="repos-add" aria-label="Add repository"><h3>Add repository</h3><div className="repos-add-methods"><strong>Clone Git URL</strong><span>Available in alpha</span><span>Import local repository or folder · planned</span><span>Import files · planned</span></div>
      <p>Clones public HTTPS repositories from GitHub, GitLab, Codeberg, or Bitbucket. The clone contains committed files and Git history limited to the latest commit. It does not run code, fetch submodules, or install dependencies.</p>
      <form onSubmit={event=>void cloneRepository(event)}><label htmlFor="repo-clone-url">Public HTTPS repository URL</label><input id="repo-clone-url" type="url" value={cloneUrl} maxLength={2048} onChange={event=>setCloneUrl(event.target.value)} placeholder="https://github.com/owner/repository" required disabled={cloneJob?.state==='queued'||cloneJob?.state==='running'}/><label htmlFor="repo-clone-name">Folder name on SSD <span className="support-note">(optional)</span></label><input id="repo-clone-name" value={cloneName} maxLength={80} onChange={event=>setCloneName(event.target.value)} placeholder="Use repository name" disabled={cloneJob?.state==='queued'||cloneJob?.state==='running'}/><p>Destination: <code>knowledge/repos/</code> · Storage cap: 2 GB</p>
      {cloneError&&<p role="alert" className="catalog-notice">{cloneError}</p>}
      {cloneJob&&<div className="repos-job" role="status"><p>{cloneJob.state==='queued'?'Clone queued':cloneJob.state==='running'?'Cloning repository…':cloneJob.state==='completed'?'Clone complete':cloneJob.state==='cancelled'?'Clone cancelled':'Clone failed'} · {cloneJob.progress}%</p><progress max={100} value={cloneJob.progress}/>{['queued','running'].includes(cloneJob.state)&&<Button type="button" onClick={()=>void cancelJob(cloneJob,setCloneJob,setCloneError)}>Cancel clone</Button>}</div>}
      <div className="repos-input-row"><Button variant="primary" type="submit" disabled={!cloneUrl.trim()||cloneJob?.state==='queued'||cloneJob?.state==='running'}>{cloneJob?.state==='failed'||cloneJob?.state==='cancelled'?'Retry clone':'Clone repository'}</Button><Button type="button" onClick={()=>setShowAdd(false)}>Close</Button></div></form>
    </section>}
    {error&&<p role="alert" className="catalog-notice">{error}</p>}
    {notice&&<p ref={copyFeedback} tabIndex={-1} role="status" className="catalog-notice">{notice}</p>}
    {showFind&&<section className="repos-find" aria-label="Find local repositories">
      <div className="repos-find-heading"><h3>Find local repositories</h3><Button variant="quiet" type="button" className="repos-find-close" aria-label="Close local repository search" onClick={()=>setShowFind(false)}>×</Button></div><p>Choose a folder on the computer running OFFLINE-KIT. Scans stay local and skip dependencies, caches, and system Library folders.</p>
      <SearchForm onSubmit={event=>{event.preventDefault();void find();}}><label htmlFor="repo-scan-folder">Folder to search</label><div className="repos-input-row"><SearchInput type="text" id="repo-scan-folder" value={folder} onChange={event=>setFolder(event.target.value)} placeholder="~/Projects" disabled={finding||copying||browsing}/><Button type="submit" disabled={finding||copying||browsing||!folder.trim()}>{finding?'Finding repositories…':'Find repositories'}</Button><Button type="button" disabled={finding||copying||browsing} onClick={()=>void browseFolder()}>{browsing?'Opening…':'Browse'}</Button></div></SearchForm>
      {local&&<><p role="status">{local.items.length?`${local.items.length} repositories found`:'No repositories found. Try a different folder.'}</p>{local.warnings.map(warning=><p key={warning}>{warning}</p>)}
        <ul className="repos-list">{local.items.map(repo=><li key={repo.path}><div><strong>{repo.name}</strong><code>{repo.path}</code>{repo.kind==='worktree'&&<small>Linked worktree · make a standalone repository before copying</small>}</div><Button disabled={copying||repo.kind==='worktree'} onClick={event=>{copyTrigger.current=event.currentTarget;setCopy(repo);setName(repo.name);setCopyError('');setNotice('');}}>Copy to SSD</Button></li>)}</ul></>}
    </section>}
    {tab==='computer'&&copy&&<section className="repos-confirm" aria-label="Review repository copy">
      <h3 ref={confirmation} tabIndex={-1}>Copy {copy.name} to SSD</h3><p>Copies the whole folder, including Git history, uncommitted files, ignored files, and any local secrets. Nothing is run or uploaded. The original stays in place.</p>
      <p>Up to 2 GB and 100,000 entries. Symbolic links and external Git storage are not supported. Keep the source idle while copying.</p>
      <form onSubmit={event=>{event.preventDefault();void importRepo();}}>
        {copyError&&<p ref={copyFeedback} tabIndex={-1} role="alert" className="catalog-notice">{copyError}</p>}<label htmlFor="repo-copy-name">Folder name on SSD</label><input id="repo-copy-name" value={name} maxLength={120} disabled={copying} onChange={event=>setName(event.target.value)}/><p>Destination: <code>knowledge/repos/{name}</code></p><div className="repos-input-row"><Button variant="primary" type="submit" disabled={copying||!name.trim()}>{copying?'Copying repository…':'Copy repository'}</Button><Button type="button" disabled={copying} onClick={()=>{setCopy(null);setCopyError('');copyTrigger.current?.focus();}}>Cancel</Button></div></form>
    </section>}
    {tab==='ssd'&&<>
    <RepositorySearchDropdown repositories={ssd.items} query={query} onQueryChange={setQuery}/>
    {ssd.warnings.map(warning=><p key={warning} role="status">{warning}</p>)}
    <p role="status">{loading?'Loading repositories…':visible.length?`${visible.length} repositories on SSD`:''}</p>
    {!loading&&!error&&!visible.length&&<EmptyCategory/>}
    <div className="repos-columns"><ul className="repos-list repos-managed-list" aria-label="SSD repositories">{visible.map(repo=><li key={repo.path}>
      <div className="repos-list-entry"><Button variant="unstyled" className="repos-select" aria-current={selected?.path===repo.path?'true':undefined} onClick={()=>{setSelected(repo);setShowDetails(false);setPath('');setFileQuery('');setRepoAnswer(null);setRepoResults(null);setShowOpenPicker(false);}}><Icon name="code"/><span><strong>{repo.name}</strong><code>{repo.path}</code><small>{repo.kind==='worktree'?'Linked worktree':'Git repository'} · Browse files</small>{repo.acquisition_status&&<small>Acquisition: {repo.acquisition_status} · Index: {repo.indexing_status||'not indexed'}</small>}</span></Button>
      {selected?.path===repo.path&&<div className="repos-open-action"><Button variant="secondary" type="button" className="repos-open-trigger repos-action-button" disabled={opening!==null||loadingOpenApps} onClick={()=>void openRepository(repo)}><span>{loadingOpenApps?'Loading apps…':opening===repo.path?'Opening…':'Open'}</span></Button><Button variant="secondary" type="button" className="secondary-button repos-details-toggle repos-action-button" aria-expanded={showDetails} aria-controls="repo-selected-details" onClick={()=>setShowDetails(value=>!value)}>{showDetails?'Hide details':'See details'}</Button><section id="repo-selected-details" className="repos-selected-details" aria-label="Repository details" hidden={!showDetails}><h4>Repository details</h4><p>{selected.source_url||'Local repository'}{selected.commit?` · ${selected.commit.slice(0,12)}`:''}{selected.shallow?' · Shallow history':''}{selected.bytes!=null?` · ${(selected.bytes/1_000_000).toFixed(1)} MB including Git data`:''} · License not verified</p><p>Acquisition: {selected.acquisition_status||'not recorded'} · Index: {selected.indexing_status||'not indexed'}</p><p>Index status: {selected.indexing_status==='indexed'?'ready':selected.indexing_status||'not indexed'}</p></section>
        {showOpenPicker&&<div className="repos-open-picker" role="group" aria-label="Choose an app to open this repository"><strong>Open with</strong><div>{openApps.map(app=><Button key={app.id} type="button" disabled={!app.available||opening!==null} onClick={()=>void openRepositoryWith(repo,app.id)}>{app.name}{!app.available&&<small>Not installed</small>}</Button>)}</div><small>OpenCode can read and change repository files and may run tools or access the network under its own settings. Review its trust prompts before authorizing tasks.</small><small>Configure apps in Library → Apps. Opening a folder does not run project code.</small><Button variant="quiet" type="button" onClick={()=>setShowOpenPicker(false)}>Cancel</Button></div>}
      </div>}</div>
    </li>)}</ul>
    {selected&&<section className="repos-files" aria-label="Repository files"><div className="repos-files-heading"><h3 ref={selection} tabIndex={-1}>{selected.name}</h3><small>Repository root</small></div>
      <div className="repos-file-toolbar"><label className="sr-only" htmlFor="repo-file-filter">Filter repository files</label><SearchInput id="repo-file-filter" className="repos-file-filter" type="search" value={fileQuery} onChange={event=>setFileQuery(event.target.value)} placeholder="Filter files…"/><code className="repos-path">{path||selected.path}</code></div>
      <div className="repos-explorer-layout"><RepositoryExplorer key={`${selected.path}:${revision}`} repo={selected.path} query={fileQuery} selected={path} onPreview={setPath}/>
      <section className="repos-preview" aria-label="File preview" aria-live="polite">{!path?<p>Select a file to preview.</p>:fileError?<p role="alert">{fileError}</p>:!files?<p role="status">Loading preview…</p>:files.text!==undefined?<><SourcePreview key={path} path={path} text={files.text}/>{files.truncated&&<p>Preview limited to 64 KB.</p>}</>:<p>Preview unavailable for this file.</p>}</section></div>

      {selected.repository_id&&<section className="repos-repository-tools" aria-label="Repository search and chat">
        {selected.indexing_status!=='indexed'?<><p>Index status: {selected.indexing_status||'not indexed'}{selected.error?` · ${selected.error}`:''}</p>{indexError&&<p role="alert">{indexError}</p>}<Button disabled={indexJob?.state==='queued'||indexJob?.state==='running'} onClick={()=>void indexRepository(selected)}>{selected.indexing_status==='failed'?'Retry indexing':'Index repository'}</Button>{indexJob&&<div className="repos-job" role="status"><p>{indexJob.state==='running'?'Indexing repository…':indexJob.state==='completed'?'Index complete':indexJob.state==='failed'?'Index failed':indexJob.state}</p><progress max={100} value={indexJob.progress}/>{['queued','running'].includes(indexJob.state)&&<Button type="button" onClick={()=>void cancelJob(indexJob,setIndexJob,setIndexError)}>Cancel indexing</Button>}</div>}</>:<><SearchForm onSubmit={event=>void searchRepository(event)}><label htmlFor="repo-search-query">Search this repository</label><div className="repos-input-row"><SearchInput id="repo-search-query" type="search" value={repoQuery} maxLength={200} onChange={event=>setRepoQuery(event.target.value)} placeholder="Search indexed files" disabled={searching}/><Button type="submit" disabled={searching||!repoQuery.trim()}>{searching?'Searching…':'Search'}</Button></div></SearchForm>{repoResults&&<div className="repos-search-results" aria-live="polite"><p>{repoResults.items.length?`${repoResults.items.length} results`:'No matching files in this repository.'}</p><ul>{repoResults.items.map(result=><li key={result.path}><Button type="button" onClick={()=>setPath(result.path.slice(selected.path.length+1))}><strong>{result.path.slice(selected.path.length+1)}</strong><span>{result.snippet.replaceAll('[','').replaceAll(']','')}</span></Button></li>)}</ul></div>}<div className="repos-chat-section"><label htmlFor="repo-chat-question">Ask about this repository</label><form className="chat-composer repos-chat-composer" onSubmit={event=>void askRepository(event)}><textarea id="repo-chat-question" value={repoQuestion} onChange={event=>setRepoQuestion(event.target.value)} maxLength={2000} rows={2} placeholder="Ask a question about this repository…" required disabled={asking}/><div className="chat-send-row"><small>{repoModel||'Local model'}</small><Button variant="signature" type="submit" busy={asking} busyLabel="Thinking…" disabled={!repoQuestion.trim()}>Send</Button></div></form></div>{fileError&&<p role="alert">{fileError}</p>}{repoAnswer&&<div className="repos-answer"><h4>Answer</h4><p>{repoAnswer.answer}</p>{repoAnswer.citations.length>0&&<><h5>Sources</h5><ul>{repoAnswer.citations.map((citation,index)=><li key={index}>{typeof citation==='string'?citation:(citation.label||citation.path||citation.locator||'Repository file')}</li>)}</ul></>}</div>}</>}
      </section>}
      <p className="support-note">Source previews include Python, JavaScript, TypeScript, Java, C/C++, C#, Go, Rust, Ruby, PHP, Swift, Kotlin, shell scripts, web components, and configuration files. Git internals and known credential filenames are hidden.</p>
    </section>}</div>
    </>}
  </section>;
}
