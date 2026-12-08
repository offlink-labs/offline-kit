import {localApi} from './localApi';
import {Button, SearchForm, SearchInput} from '../../packages/ui/src/primitives';
import React, {useEffect, useRef, useState} from 'react';
import './reader.css';

type Preferences={theme:'light'|'sepia'|'dark';flow:'paginated'|'scrolled';fontSize:number;lineHeight:number;width:number};
type Bookmark={location:string;label:string};
type ReadingState={version:string;location:string;bookmarks:Bookmark[];preferences:Preferences;chapter?:string|null;fraction?:number|null};
type Item={id:number|string;name:string;path:string|null;authors?: string[];handoffs:{app:string;available:boolean}[]};
const defaults:Preferences={theme:'light',flow:'paginated',fontSize:20,lineHeight:1.6,width:720};
async function json<T>(url:string, init?:RequestInit):Promise<T>{
  const response=await localApi(url,{cache:'no-store',...init});
  if(!response.ok){let detail='The local reader request failed. Reconnect the SSD and retry.';try{detail=(await response.json()).detail||detail;}catch{}throw new Error(detail);}
  return response.json();
}
type ReaderProps={item:Item;onClose:()=>void;onFallback:()=>Promise<void>;onLocate:()=>Promise<void>;
  returnLabel?:string;locateAvailable?:boolean;externalActions?:boolean};

export default function Reader({item,onClose,onFallback,onLocate,returnLabel='Back to library',locateAvailable=true,externalActions=true}:ReaderProps){
  const readerOrigin=useRef<string|null>(null);
  const [readerURL,setReaderURL]=useState('');
  const dialog=useRef<HTMLDialogElement>(null), frame=useRef<HTMLIFrameElement>(null);
  const panelTrigger=useRef<HTMLButtonElement|null>(null);
  const current=useRef<ReadingState|null>(null), dirty=useRef(false), timer=useRef<number|undefined>(undefined);
  const saveQueue=useRef(Promise.resolve()), searchVersion=useRef(0), active=useRef(true);
  const [ready,setReady]=useState(false),[error,setError]=useState(''),[notice,setNotice]=useState('');
  const [saving,setSaving]=useState(false),[saveError,setSaveError]=useState(false);
  const closing=useRef(false);
  const [panel,setPanel]=useState<'contents'|'search'|'appearance'|'bookmarks'|null>(null);
  const [toc,setToc]=useState<{label:string;href:string;depth:number}[]>([]);
  const [preferences,setPreferences]=useState<Preferences>(defaults),[bookmarks,setBookmarks]=useState<Bookmark[]>([]);
  const [chapter,setChapter]=useState(''),[fraction,setFraction]=useState(0),[query,setQuery]=useState('');
  const [results,setResults]=useState<{location:string;text:string}[]>([]),[searching,setSearching]=useState(false),[searched,setSearched]=useState(false);
  const send=(type:string,data:object={})=>{
    if(readerOrigin.current)frame.current?.contentWindow?.postMessage({channel:'offlink-reader',type,...data},readerOrigin.current);
  };
  async function save(){
    window.clearTimeout(timer.current);
    if(!dirty.current||!current.current)return;
    const snapshot=JSON.stringify(current.current);dirty.current=false;
    const task=saveQueue.current.catch(()=>{}).then(async()=>{
      const session=await json<{csrf_token:string}>('/api/session');
      await json(`/api/items/${item.id}/reading-state`,{method:'PUT',headers:{'Content-Type':'application/json','X-CSRF-Token':session.csrf_token},body:snapshot});
    });
    saveQueue.current=task;
    try{await task;if(active.current)setSaveError(false);}catch(reason){dirty.current=true;if(active.current)setSaveError(true);throw reason;}
  }
  function changed(){dirty.current=true;window.clearTimeout(timer.current);timer.current=window.setTimeout(()=>void save().catch(()=>{}),600);}
  function leave(){dialog.current?.close();onClose();}
  async function close(){
    if(closing.current)return;
    closing.current=true;setSaving(true);
    try {
      await save();await saveQueue.current;
      while(dirty.current)await save();
      leave();
    }catch{}finally{closing.current=false;setSaving(false);}
  }
  useEffect(()=>{
    active.current=true;const controller=new AbortController();let booted=false, sent=false, file:File|undefined;
    const focus=document.activeElement as HTMLElement|null;
    const modal=dialog.current;
    modal?.showModal();
    const oldOverflow=document.body.style.overflow;document.body.style.overflow='hidden';
    const timeout=window.setTimeout(()=>setError('Opening this book took too long. Close and reopen it.'),30000);
    function open(){if(booted&&file&&current.current&&!sent){sent=true;send('open',{file,...current.current});}}
    const receive=(event:MessageEvent)=>{
      if(event.source!==frame.current?.contentWindow||event.origin!==readerOrigin.current||event.data?.channel!=='offlink-reader')return;
      const data=event.data;
      if(data.type==='boot'){booted=true;open();}
      if(data.type==='ready'){window.clearTimeout(timeout);setReady(true);setToc(data.toc);}
      if(data.type==='location'&&current.current&&typeof data.location==='string'&&data.location.length<=4096){
        const label=typeof data.chapter==='string'?data.chapter.slice(0,300):'';
        const progress=typeof data.fraction==='number'&&Number.isFinite(data.fraction)?Math.max(0,Math.min(1,data.fraction)):null;
        Object.assign(current.current,{location:data.location,chapter:label||null,fraction:progress});
        setChapter(label);setFraction(progress??0);changed();
      }
      if(data.type==='results'&&data.version===searchVersion.current){setResults(data.results);setSearching(false);setSearched(true);}
      if(data.type==='error'){window.clearTimeout(timeout);setError(data.message);setSearching(false);}
      if(data.type==='notice')setNotice(data.message);
      if(data.type==='focus-controls')dialog.current?.querySelector<HTMLButtonElement>('button')?.focus();
    };
    window.addEventListener('message',receive);
    void(async()=>{
      try{
        const session=await json<{reader_origin:string|null}>('/api/session',{signal:controller.signal});
        if(!session.reader_origin||!/^http:\/\/127\.0\.0\.1:[1-9][0-9]{0,4}$/.test(session.reader_origin))
          throw new Error('The isolated reader is unavailable. Reopen Offline Kit and try again.');
        const origin=new URL(session.reader_origin);
        if(origin.port===location.port||origin.origin===location.origin)
          throw new Error('The isolated reader is unavailable. Reopen Offline Kit and try again.');
        const renderer=new URL('/reader',origin);
        if(controller.signal.aborted)return;
        readerOrigin.current=renderer.origin;
        setReaderURL(renderer.href);
        const state=await json<ReadingState>(`/api/items/${item.id}/reading-state`,{signal:controller.signal});
        const response=await localApi(`/api/items/${item.id}/book?version=${state.version}`,{cache:'no-store',signal:controller.signal});
        if(!response.ok){let message='This book is unavailable. Refresh the catalog and try again.';try{message=(await response.json()).detail||message;}catch{}throw new Error(message);}
        file=new File([await response.blob()],item.path?.split('/').pop()||item.name);
        if(controller.signal.aborted)return;
        current.current=state;setPreferences(state.preferences);setBookmarks(state.bookmarks);
        setChapter(state.chapter??'');setFraction(state.fraction??0);open();
      }catch(reason){if(!controller.signal.aborted){window.clearTimeout(timeout);setError(reason instanceof Error?reason.message:'Book unavailable.');}}
    })();
    return()=>{active.current=false;controller.abort();readerOrigin.current=null;window.clearTimeout(timer.current);window.clearTimeout(timeout);window.removeEventListener('message',receive);document.body.style.overflow=oldOverflow;if(modal?.open){modal.close();focus?.focus();}};
  },[item.id]);
  function updatePreferences(value:Partial<Preferences>){const next={...preferences,...value};setPreferences(next);if(current.current){current.current.preferences=next;changed();}send('preferences',{preferences:next});}
  function navigate(location:string){
    send('goto',{location});
    if(panel!=='contents'||window.matchMedia('(max-width: 760px)').matches)setPanel(null);
    frame.current?.focus();
  }
  function toggleBookmark(){
    const state=current.current;if(!state?.location)return;
    const next=state.bookmarks.some(value=>value.location===state.location)?state.bookmarks.filter(value=>value.location!==state.location):[...state.bookmarks,{location:state.location,label:chapter||`${Math.round(fraction*100)}%`}].slice(0,100);
    state.bookmarks=next;setBookmarks(next);changed();
  }
  async function external(action:()=>Promise<void>){try{await action();setNotice('Opened in the external app.');}catch(reason){setNotice(reason instanceof Error?reason.message:'External app unavailable.');}}
  const alternateActions=externalActions&&<>
    {item.handoffs.some(value=>value.app==='calibre'&&value.available)?<Button onClick={()=>void external(onFallback)}>Open in Calibre</Button>:<a href="https://calibre-ebook.com/download_osx" target="_blank" rel="noopener noreferrer">Set up Calibre (online)</a>}
    {locateAvailable&&<Button onClick={()=>void external(onLocate)}>Show in Finder</Button>}
  </>;
  const bookmarked=bookmarks.some(value=>value.location===current.current?.location);
  const toggle=(value:typeof panel, trigger:HTMLButtonElement)=>{panelTrigger.current=trigger;setPanel(panel===value?null:value);};
  function closePanel(){setPanel(null);panelTrigger.current?.focus();}
  const activeChapter = chapter ? toc.findIndex(entry=>entry.label===chapter) : -1;
  const percent = Math.round(fraction * 100);
  const bookmarkControls = <><h2>Bookmarks</h2><Button disabled={!current.current?.location} aria-pressed={bookmarked} onClick={toggleBookmark}>{bookmarked?'Remove current bookmark':'Bookmark this location'}</Button>{bookmarks.length===100&&<p>100-bookmark limit reached. Remove a bookmark to add another.</p>}{!bookmarks.length&&<p>No bookmarks yet.</p>}{bookmarks.map(mark=><div className="reader-bookmark" key={mark.location}><Button onClick={()=>navigate(mark.location)}>{mark.label}</Button><Button aria-label={`Remove bookmark ${mark.label}`} onClick={()=>{const next=bookmarks.filter(value=>value!==mark);if(current.current){current.current.bookmarks=next;setBookmarks(next);changed();}}}>×</Button></div>)}</>;
  return <dialog ref={dialog} className={`offlink-reader theme-${preferences.theme}`} aria-label={`Reading ${item.name}`} onCancel={event=>{event.preventDefault();if(panel)closePanel();else void close();}}>
    <header className="reader-toolbar">
      <Button className="reader-back" variant="quiet" onClick={()=>void close()} disabled={saving}>← {returnLabel}</Button>
      <div className="reader-title"><h1>{item.name}</h1>{item.authors?.length ? <span>{item.authors.join(', ')}</span> : null}</div>
      <nav aria-label="Reader controls">
        <Button variant="quiet" disabled={!ready||!!error} aria-expanded={panel==='contents'} onClick={event=>toggle('contents',event.currentTarget)}>Contents</Button>
        <Button variant="quiet" disabled={!ready||!!error} aria-expanded={panel==='search'} onClick={event=>toggle('search',event.currentTarget)}>Find</Button>
        <Button variant="quiet" disabled={!ready||!!error} aria-expanded={panel==='appearance'} aria-label="Reading appearance" onClick={event=>toggle('appearance',event.currentTarget)}>Aa</Button>
        <Button variant="quiet" disabled={!ready||!!error} aria-expanded={panel==='bookmarks'} onClick={event=>toggle('bookmarks',event.currentTarget)}>Bookmarks</Button>
        {alternateActions&&<details className="reader-more"><summary aria-label="More reading actions">More</summary><div>{alternateActions}</div></details>}
      </nav>
    </header>
    {(notice||saveError)&&<div className="reader-notice" role={saveError?'alert':'status'}>{saveError?<>
      Reading progress could not be saved. Reconnect the SSD and retry.
      <Button onClick={()=>void save().catch(()=>{})}>Retry saving</Button><Button onClick={leave}>Close without saving</Button>
    </>:notice}</div>}
    {error?<section className="reader-error" role="alert"><h2>This book couldn’t be opened</h2><p>{error}</p>{!externalActions&&<p>If the file is damaged or protected, open a readable copy.</p>}{alternateActions}</section>:!ready&&<p className="reader-loading" role="status">Opening your local book…</p>}
    <div className="reader-body" hidden={!!error}>
      {panel&&<aside className="reader-panel" aria-label={panel==='contents'?'Contents and bookmarks':panel==='search'?'Find in book':panel}><Button variant="quiet" className="reader-panel-close" onClick={closePanel}>Close panel</Button>
        {panel==='contents'&&<><h2>Contents</h2>{toc.length?toc.map((entry,index)=><Button variant="quiet" key={index} aria-current={index===activeChapter?'location':undefined} className="reader-toc-item" style={{paddingInlineStart:12+Math.min(entry.depth,8)*16}} onClick={()=>navigate(entry.href)}>{entry.label}</Button>):<p>This book has no table of contents.</p>}<section className="reader-panel-bookmarks">{bookmarkControls}</section></>}
        {panel==='search'&&<><h2>Search this book</h2><SearchForm onSubmit={event=>{event.preventDefault();setSearching(true);setSearched(false);setResults([]);send('search',{query,version:++searchVersion.current});}}><label>Search text<SearchInput type="text" autoFocus value={query} maxLength={200} onChange={event=>setQuery(event.target.value)}/></label><Button type="submit" disabled={!query.trim()||searching}>Search book</Button></SearchForm><p role="status">{searching?'Searching…':searched?`${results.length} matches${results.length===100?' (first 100)':''}`:''}</p>{results.map((result,index)=><Button variant="unstyled" className="reader-toc-item" key={index} onClick={()=>navigate(result.location)}>{result.text.slice(0,350)||`Match ${index+1}`}</Button>)}</>}
        {panel==='appearance'&&<><h2>Reading appearance</h2><label>Theme<select aria-label="Theme" value={preferences.theme} onChange={e=>updatePreferences({theme:e.target.value as Preferences['theme']})}><option value="light">Light</option><option value="sepia">Sepia</option><option value="dark">Dark</option></select></label><label>Font size: {preferences.fontSize}px<input type="range" min="14" max="32" value={preferences.fontSize} onChange={e=>updatePreferences({fontSize:+e.target.value})}/></label><label>Line spacing<input type="range" min="1.2" max="2.2" step="0.1" value={preferences.lineHeight} onChange={e=>updatePreferences({lineHeight:+e.target.value})}/></label><label>Reading width<input type="range" min="440" max="960" step="40" value={preferences.width} onChange={e=>updatePreferences({width:+e.target.value})}/></label><label>Layout<select aria-label="Layout" value={preferences.flow} onChange={e=>updatePreferences({flow:e.target.value as Preferences['flow']})}><option value="paginated">Pages</option><option value="scrolled">Scroll</option></select></label></>}
        {panel==='bookmarks'&&bookmarkControls}
      </aside>}
      {readerURL&&<iframe ref={frame} title="Book content" src={readerURL} sandbox="allow-scripts allow-same-origin" referrerPolicy="no-referrer" />}
    </div>
    <footer className="reader-progress"><span>{ready&&!error ? `${chapter||'Book'} · ${percent}%` : ''}</span>
      {ready&&!error&&<progress aria-label="Reading progress" value={percent} max={100}/>}
      <div><Button disabled={!ready||!!error} onClick={()=>send('previous')} aria-label="Previous page">‹ Previous</Button><Button disabled={!ready||!!error} onClick={()=>send('next')} aria-label="Next page">Next ›</Button></div>
    </footer>
  </dialog>;
}
