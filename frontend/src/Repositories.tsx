import {EmptyCategory} from './EmptyCategory';
import {useEffect, useRef, useState} from 'react';
import {Icon} from './Home';
import {Button} from '../../packages/ui/src/primitives';
import './repositories.css';

type Repo = {name:string; path:string; kind:string; token?:string; repository_id?:string; source_kind?:string; source_url?:string; commit?:string; shallow?:boolean; bytes?:number; acquisition_status?:string; indexing_status?:string; error?:string|null};
type Listing = {items:Repo[]; warnings:string[]};
type Files = {entries?:{name:string; directory:boolean; preview:boolean}[]; text?:string; truncated?:boolean; limited?:boolean};
type Job = {id:string; kind:string; state:string; progress:number; done:number; total:number; error?:string|null};
type Citation = string|{kind?:string;label?:string;path?:string;locator?:string};
type RepoSearch = {items:{path:string;snippet:string;status:string}[]};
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
export function Repositories(){
  const [tab,setTab]=useState<'ssd'|'starter'>('ssd');
  const [showAdd,setShowAdd]=useState(false);
  const [cloneUrl,setCloneUrl]=useState('');
  const [cloneName,setCloneName]=useState('');
  const [cloneJob,setCloneJob]=useState<Job|null>(null);
  const [cloneError,setCloneError]=useState('');
  const [indexJob,setIndexJob]=useState<Job|null>(null);
  const [indexError,setIndexError]=useState('');
  const [repoQuestion,setRepoQuestion]=useState('');
  const [repoAnswer,setRepoAnswer]=useState<{answer:string;citations:Citation[]}|null>(null);
  const [asking,setAsking]=useState(false);
  const [repoQuery,setRepoQuery]=useState('');
  const [repoResults,setRepoResults]=useState<RepoSearch|null>(null);
  const [searching,setSearching]=useState(false);
  const [showMore,setShowMore]=useState(false);
  const [ssd,setSsd]=useState<Listing>({items:[],warnings:[]});
  const [local,setLocal]=useState<Listing|null>(null);
  const [loading,setLoading]=useState(true);
  const [finding,setFinding]=useState(false);
  const [folder,setFolder]=useState('~');
  const [query,setQuery]=useState('');
  const [showFind,setShowFind]=useState(false);
  const [error,setError]=useState('');
  const [notice,setNotice]=useState('');
  const [copy,setCopy]=useState<Repo|null>(null);
  const [name,setName]=useState('');
  const [copying,setCopying]=useState(false);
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
  const [path,setPath]=useState('');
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
    api<Listing>(`/api/repositories?scope=${showMore?'all':'folder'}`,undefined,controller.signal).then(data=>{setSsd(data);setSelected(current=>current?data.items.find(item=>item.path===current.path)||current:current);}).catch(reason=>{if(!controller.signal.aborted)setError(reason.message);}).finally(()=>{if(!controller.signal.aborted)setLoading(false);});
    return()=>controller.abort();
  },[revision,showMore]);
  useEffect(()=>{
    if(!selected)return;
    const controller=new AbortController();setFiles(null);setFileError('');
    api<Files>(`/api/repositories/files?${new URLSearchParams({repo:selected.path,path})}`,undefined,controller.signal).then(setFiles).catch(reason=>{if(!controller.signal.aborted)setFileError(reason.message);});
    selection.current?.focus();
    return()=>controller.abort();
  },[selected,path]);
  async function find(){
    setFinding(true);setError('');setLocal(null);
    try{setLocal(await api<Listing>('/api/repositories/discover',{path:folder}));}
    catch(reason){setError((reason as Error).message);}
    finally{setFinding(false);}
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
    try{setRepoAnswer(await api<{answer:string;citations:Citation[]}>('/api/repositories/ask',{repository_id:selected.repository_id,prompt:repoQuestion.trim()}));}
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
      <button type="button" aria-pressed={tab==='ssd'} onClick={()=>setTab('ssd')}>On your SSD</button>
      <button type="button" aria-pressed={tab==='starter'} onClick={()=>setTab('starter')}>Starter pack</button>
    </div>
    {tab==='starter'?<section className="repos-starter" role="tabpanel" aria-label="Starter pack"><h2>Developer starter pack</h2><p>Starter repositories will appear after their source, pinned commit, licensing, storage size, and offline browse path are verified.</p><p className="support-note">No repositories are currently available to install. Nothing downloads until you choose an item and confirm.</p></section>:<>
    <div className="repos-toolbar"><div><h2>Repositories on your SSD</h2></div>
      <Button variant="pill" aria-expanded={showFind} onClick={()=>setShowFind(!showFind)}><Icon name="search"/><span>Find on this computer</span></Button>
      <button className="primary-button" aria-expanded={showAdd} onClick={()=>setShowAdd(value=>!value)}>Add repository</button>
      <button className="secondary-button repos-refresh" disabled={loading||copying} onClick={()=>setRevision(value=>value+1)}>Refresh</button>
    </div>
    {showAdd&&<section className="repos-add" aria-label="Add repository"><h3>Add repository</h3><div className="repos-add-methods"><strong>Clone Git URL</strong><span>Available in alpha</span><span>Import local repository or folder · planned</span><span>Import files · planned</span></div>
      <p>Clones public HTTPS repositories from GitHub, GitLab, Codeberg, or Bitbucket. The clone contains committed files and Git history limited to the latest commit. It does not run code, fetch submodules, or install dependencies.</p>
      <form onSubmit={event=>void cloneRepository(event)}><label htmlFor="repo-clone-url">Public HTTPS repository URL</label><input id="repo-clone-url" type="url" value={cloneUrl} maxLength={2048} onChange={event=>setCloneUrl(event.target.value)} placeholder="https://github.com/owner/repository" required disabled={cloneJob?.state==='queued'||cloneJob?.state==='running'}/><label htmlFor="repo-clone-name">Folder name on SSD <span className="support-note">(optional)</span></label><input id="repo-clone-name" value={cloneName} maxLength={80} onChange={event=>setCloneName(event.target.value)} placeholder="Use repository name" disabled={cloneJob?.state==='queued'||cloneJob?.state==='running'}/><p>Destination: <code>knowledge/repos/</code> · Storage cap: 2 GB</p>
      {cloneError&&<p role="alert" className="catalog-notice">{cloneError}</p>}
      {cloneJob&&<div className="repos-job" role="status"><p>{cloneJob.state==='queued'?'Clone queued':cloneJob.state==='running'?'Cloning repository…':cloneJob.state==='completed'?'Clone complete':cloneJob.state==='cancelled'?'Clone cancelled':'Clone failed'} · {cloneJob.progress}%</p><progress max={100} value={cloneJob.progress}/>{['queued','running'].includes(cloneJob.state)&&<button type="button" className="secondary-button" onClick={()=>void cancelJob(cloneJob,setCloneJob,setCloneError)}>Cancel clone</button>}</div>}
      <div className="repos-input-row"><button className="primary-button" disabled={!cloneUrl.trim()||cloneJob?.state==='queued'||cloneJob?.state==='running'}>{cloneJob?.state==='failed'||cloneJob?.state==='cancelled'?'Retry clone':'Clone repository'}</button><button type="button" className="secondary-button" onClick={()=>setShowAdd(false)}>Close</button></div></form>
    </section>}
    <div className="category-scope">
      <small>{showMore?'Showing repositories in knowledge/repos, repositories, and projects.':'Showing repositories in /knowledge/repos/.'}</small>
      <div className="category-scope-actions">
        <button className="text-button" type="button" onClick={()=>{setQuery('');setShowMore(false);setSelected(null);setPath('');}}>Reset filters</button>
        <button className="text-button" type="button" aria-expanded={showMore} onClick={()=>{setShowMore(value=>!value);setSelected(null);setPath('');}}>{showMore?'Show category folder only':'See more'}</button>
      </div>
    </div>
    {error&&<p role="alert" className="catalog-notice">{error}</p>}
    {notice&&<p ref={copyFeedback} tabIndex={-1} role="status" className="catalog-notice">{notice}</p>}
    {showFind&&<section className="repos-find" aria-label="Find local repositories">
      <h3>Find local repositories</h3><p>Choose a folder on the computer running OFFLINE-KIT. Scans stay local and skip dependencies, caches, and system Library folders.</p>
      <form onSubmit={event=>{event.preventDefault();void find();}}><label htmlFor="repo-scan-folder">Folder to search</label><div className="repos-input-row"><input id="repo-scan-folder" value={folder} onChange={event=>setFolder(event.target.value)} placeholder="~/Projects" disabled={finding||copying}/><button className="secondary-button" disabled={finding||copying||!folder.trim()}>{finding?'Finding repositories…':'Find repositories'}</button></div></form>
      {local&&<><p role="status">{local.items.length?`${local.items.length} repositories found`:'No repositories found. Try a different folder.'}</p>{local.warnings.map(warning=><p key={warning}>{warning}</p>)}
        <ul className="repos-list">{local.items.map(repo=><li key={repo.path}><div><strong>{repo.name}</strong><code>{repo.path}</code>{repo.kind==='worktree'&&<small>Linked worktree · make a standalone repository before copying</small>}</div><button className="secondary-button" disabled={copying||repo.kind==='worktree'} onClick={event=>{copyTrigger.current=event.currentTarget;setCopy(repo);setName(repo.name);setCopyError('');setNotice('');}}>Copy to SSD</button></li>)}</ul></>}
    </section>}
    {copy&&<section className="repos-confirm" aria-label="Review repository copy">
      <h3 ref={confirmation} tabIndex={-1}>Copy {copy.name} to SSD</h3><p>Copies the whole folder, including Git history, uncommitted files, ignored files, and any local secrets. Nothing is run or uploaded. The original stays in place.</p>
      <p>Up to 2 GB and 100,000 entries. Symbolic links and external Git storage are not supported. Keep the source idle while copying.</p>
      <form onSubmit={event=>{event.preventDefault();void importRepo();}}>
        {copyError&&<p ref={copyFeedback} tabIndex={-1} role="alert" className="catalog-notice">{copyError}</p>}<label htmlFor="repo-copy-name">Folder name on SSD</label><input id="repo-copy-name" value={name} maxLength={120} disabled={copying} onChange={event=>setName(event.target.value)}/><p>Destination: <code>knowledge/repos/{name}</code></p><div className="repos-input-row"><button className="primary-button" disabled={copying||!name.trim()}>{copying?'Copying repository…':'Copy repository'}</button><button type="button" className="secondary-button" disabled={copying} onClick={()=>{setCopy(null);setCopyError('');copyTrigger.current?.focus();}}>Cancel</button></div></form>
    </section>}
    <label className="repos-filter">Filter SSD repositories<input type="search" value={query} onChange={event=>setQuery(event.target.value)} placeholder="Repository name or folder"/></label>
    {ssd.warnings.map(warning=><p key={warning} role="status">{warning}</p>)}
    <p role="status">{loading?'Loading repositories…':visible.length?`${visible.length} repositories on SSD`:''}</p>
    {!loading&&!error&&!visible.length&&<EmptyCategory/>}
    <div className="repos-columns"><ul className="repos-list" aria-label="SSD repositories">{visible.map(repo=><li key={repo.path}>
      <button className="repos-select" aria-current={selected?.path===repo.path?'true':undefined} onClick={()=>{setSelected(repo);setPath('');setRepoAnswer(null);setRepoResults(null);}}><Icon name="code"/><span><strong>{repo.name}</strong><code>{repo.path}</code><small>{repo.kind==='worktree'?'Linked worktree':'Git repository'} · Browse files</small>{repo.acquisition_status&&<small>Acquisition: {repo.acquisition_status} · Index: {repo.indexing_status||'not indexed'}</small>}</span></button>
    </li>)}</ul>
    {selected&&<section className="repos-files" aria-label="Repository files"><h3 ref={selection} tabIndex={-1}>{selected.name}</h3><p className="repos-path">{path||'Repository root'}</p>
      {path&&<button className="secondary-button" onClick={()=>setPath(path.split('/').slice(0,-1).join('/'))}>↑ Parent folder</button>}
      {fileError?<p role="alert">{fileError}</p>:!files?<p role="status">Loading files…</p>:files.entries?<><ul>{files.entries.map(entry=><li key={entry.name}><button disabled={!entry.directory&&!entry.preview} onClick={()=>setPath([path,entry.name].filter(Boolean).join('/'))}>{entry.directory?'▸ ':''}{entry.name}</button>{!entry.directory&&!entry.preview&&<small>Preview unavailable</small>}</li>)}</ul>{!files.entries.length&&<p>This folder has no viewable entries.</p>}{files.limited&&<p>Showing the first 2,000 entries.</p>}</>:<><pre>{files.text}</pre>{files.truncated&&<p>Preview limited to 64 KB.</p>}</>}
      {selected.repository_id&&<section className="repos-repository-tools" aria-label="Repository search and chat">
        <h4>Repository details</h4><p>{selected.source_url||'Local repository'}{selected.commit?` · ${selected.commit.slice(0,12)}`:''}{selected.shallow?' · Shallow history':''}{selected.bytes!=null?` · ${(selected.bytes/1_000_000).toFixed(1)} MB including Git data`:''} · License not verified</p>
        {selected.indexing_status!=='indexed'?<><p>Index status: {selected.indexing_status||'not indexed'}{selected.error?` · ${selected.error}`:''}</p>{indexError&&<p role="alert">{indexError}</p>}<button className="secondary-button" disabled={indexJob?.state==='queued'||indexJob?.state==='running'} onClick={()=>void indexRepository(selected)}>{selected.indexing_status==='failed'?'Retry indexing':'Index repository'}</button>{indexJob&&<div className="repos-job" role="status"><p>{indexJob.state==='running'?'Indexing repository…':indexJob.state==='completed'?'Index complete':indexJob.state==='failed'?'Index failed':indexJob.state}</p><progress max={100} value={indexJob.progress}/>{['queued','running'].includes(indexJob.state)&&<button type="button" className="secondary-button" onClick={()=>void cancelJob(indexJob,setIndexJob,setIndexError)}>Cancel indexing</button>}</div>}</>:<><p>Index status: ready</p><form onSubmit={event=>void searchRepository(event)}><label htmlFor="repo-search-query">Search this repository</label><div className="repos-input-row"><input id="repo-search-query" type="search" value={repoQuery} maxLength={200} onChange={event=>setRepoQuery(event.target.value)} placeholder="Search indexed files" disabled={searching}/><button className="secondary-button" disabled={searching||!repoQuery.trim()}>{searching?'Searching…':'Search'}</button></div></form>{repoResults&&<div className="repos-search-results" aria-live="polite"><p>{repoResults.items.length?`${repoResults.items.length} results`:'No matching files in this repository.'}</p><ul>{repoResults.items.map(result=><li key={result.path}><button type="button" onClick={()=>setPath(result.path.slice(selected.path.length+1))}><strong>{result.path.slice(selected.path.length+1)}</strong><span>{result.snippet.replaceAll('[','').replaceAll(']','')}</span></button></li>)}</ul></div>}<form onSubmit={event=>void askRepository(event)}><label htmlFor="repo-chat-question">Ask about this repository</label><textarea id="repo-chat-question" value={repoQuestion} onChange={event=>setRepoQuestion(event.target.value)} maxLength={2000} rows={3} placeholder="Ask a question grounded in this repository" disabled={asking}/><button className="primary-button" disabled={asking||!repoQuestion.trim()}>{asking?'Asking local model…':'Ask locally'}</button><small>Answers use local search and inference. This repository question is not saved in chat history.</small></form>{fileError&&<p role="alert">{fileError}</p>}{repoAnswer&&<div className="repos-answer"><h4>Answer</h4><p>{repoAnswer.answer}</p>{repoAnswer.citations.length>0&&<><h5>Sources</h5><ul>{repoAnswer.citations.map((citation,index)=><li key={index}>{typeof citation==='string'?citation:(citation.label||citation.path||citation.locator||'Repository file')}</li>)}</ul></>}</div>}</>}
      </section>}
      <p className="support-note">Source previews include Python, JavaScript, TypeScript, Java, C/C++, C#, Go, Rust, Ruby, PHP, Swift, Kotlin, shell scripts, web components, and configuration files. Git internals and known credential filenames are hidden.</p>
    </section>}</div>

    </>}
  </section>;
}
