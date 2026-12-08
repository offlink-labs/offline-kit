import {localApi} from './localApi';
import {Button} from '../../packages/ui/src/primitives';
import {useConfirmation} from '../../packages/ui/src/confirm';
import type {AnswerCitation, ChatScope, ConversationContext, ChatAnswer, SupportingExcerpt, RequirementEvidence} from '../../packages/contracts/src/contracts';
import {Dropdown} from '../../packages/ui/src/Dropdown';
import React, {useEffect, useRef, useState} from 'react';
import {Icon} from './Home';
import lookupRules from '../../packages/contracts/library-lookups.json';
import categoryContract from '../../packages/contracts/category-formats.json';
import './chat.css';

const discovery=categoryContract.chat_discovery;
const catalogQueries=Object.entries(lookupRules).map(([kind,rule])=>({kind,pattern:new RegExp('^(?:'+rule+')$', 'i')}));
const discoveryPatterns=[
  ...discovery.inventory,
  ...discovery.place,
  ...Object.values(discovery.activity),
  ...Object.entries(categoryContract.categories).map(([category,rule])=>{
    const aliases=[category,...('chat_aliases' in rule ? rule.chat_aliases : [])];
    return discovery.browse.replace('{aliases}',()=>aliases.map(alias=>alias.replace(/[.*+?^${}()|[\]\\]/g,'\\$&')).join('|'));
  }),
].map(rule=>new RegExp('^(?:'+rule+')$', 'i'));

function lookupKind(question:string) {
  const text=question.trim().replace(/’/g,"'").replace(/\s+/g,' ').replace(/[?.!]+$/,'');
  return catalogQueries.find(({pattern})=>pattern.test(text))?.kind;
}

function isCatalogPrompt(question:string) {
  const text=question.trim().replace(/’/g,"'").replace(/\s+/g,' ').replace(/[?.!]+$/,'');
  return Boolean(lookupKind(text))||discoveryPatterns.some(pattern=>pattern.test(text));
}

type Runtime = {model:string; model_available:boolean; models:string[]; service_available:boolean};
type Memory = {auto_save:boolean; retention_days:number};
type Conversation = {id:string; title:string; model?:string};
type Message = {role:string; text:string; citations?:AnswerCitation[]; model?:string; requirement_records?:RequirementEvidence[]};
type Answer = ChatAnswer;
type SourceOptions = {items:{id:number;name:string;path:string}[];repositories:{repository_id:string;path:string}[]};
const emptyScope=():ChatScope=>({file_ids:[],repository_id:null});

async function request<T>(path:string, signal:AbortSignal, method='GET', body?:unknown):Promise<T> {
  const headers:Record<string,string> = {};
  if(method!=='GET') {
    const session=await request<{csrf_token:string}>('/api/session',signal);
    headers['X-CSRF-Token']=session.csrf_token;
    headers['Content-Type']='application/json';
  }
  const response=await localApi(path,{method,headers,signal,cache:'no-store',body:body===undefined?undefined:JSON.stringify(body)});
  if(!response.ok) {
    let detail=`Local request failed (${response.status}).`;
    try { const data=await response.json(); if(typeof data.detail==='string')detail=data.detail; } catch { /* Preserve the useful status if no JSON body is available. */ }
    throw new Error(detail);
  }
  return response.json() as Promise<T>;
}

function sourceLabel(source:unknown):string {
  if(typeof source==='string')return source;
  if(source&&typeof source==='object') {
    const record=source as Record<string,unknown>;
    if(typeof record.label==='string')return record.label;
    return ['title','name','path','source_url'].map(key=>record[key]).filter(value=>typeof value==='string').join(' · ') || 'Local source reference';
  }
  return 'Local source reference';
}

function SupportingPassage({support}:{support:SupportingExcerpt}) {
  const [status,setStatus]=useState(''), [visible,setVisible]=useState(false);
  const controller=useRef<AbortController|null>(null);
  useEffect(()=>()=>controller.current?.abort(),[]);
  async function inspect() {
    controller.current?.abort();const pending=new AbortController();controller.current=pending;
    setVisible(false);setStatus('Checking local source…');
    try {
      await request(`/api/chat/evidence/${support.file_id}?sha256=${support.sha256}`,pending.signal);
      if(!pending.signal.aborted){setVisible(true);setStatus('Retrieved context; verify that it supports the answer.');}
    } catch(error) {if(!pending.signal.aborted)setStatus(error instanceof Error?error.message:String(error));}
  }
  return <div className="chat-support"><Button variant="quiet" onClick={()=>void inspect()}>Inspect supporting excerpt</Button>
    {status&&<p role="status">{status}</p>}{visible&&<blockquote>{support.excerpt}</blockquote>}</div>;
}

function CitationMetadata({source,onBook}:{source:AnswerCitation;onBook?:(id:number)=>void}) {
  if(typeof source==='object'&&source?.kind==='library_navigation') {
    const params=new URLSearchParams({category:source.category});
    if(source.query)params.set('query',source.query);
    if(source.track_id)params.set('track',source.track_id);
    return <a className="chat-source-link" href={`?${params}`}>{source.label}</a>;
  }
  if(typeof source==='object'&&source?.kind==='local_file'&&source.item_id&&onBook) {
    const id=source.item_id;
    return <a className="chat-source-link" href={`?item=${id}`} onClick={event=>{
      if(event.button===0&&!event.metaKey&&!event.ctrlKey&&!event.shiftKey&&!event.altKey) {
        event.preventDefault();onBook(id);
      }
    }}>{source.label}</a>;
  }
  if(!source||typeof source!=='object'||source.kind!=='installed_passage')return <>{sourceLabel(source)}</>;
  return <><p>{source.label}</p><p>{source.credits.map(c=>`${c.name} (${c.role})`).join(', ')}</p>
    {[source.rights.license,source.rights.attribution,source.notice].filter(v=>typeof v==='string'&&v).map((v,i)=><p key={i}>{String(v)}</p>)}
    <details><summary>Receipt provenance</summary><p>Document: {source.document_id} · Edition: {source.document_edition}</p><p>Location: {source.locator}</p><p>SHA-256: <code>{source.sha256}</code></p><p>Source verification: {source.source_verified_at||'Not recorded'}</p><a href={`/api/content/receipts/${encodeURIComponent(source.receipt_id)}`} target="_blank" rel="noopener noreferrer">Installation receipt</a></details>
  </>;
}

function CitationDetails({source,onBook}:{source:AnswerCitation;onBook?:(id:number)=>void}) {
  return <><CitationMetadata source={source} onBook={onBook}/>
    {typeof source==='object'&&source.support&&<SupportingPassage support={source.support}/>}</>;
}

export function Chat({onSettings,onMusic,onBook}:{onSettings:()=>void;onMusic?:()=>void;onBook?:(id:number)=>void}) {
  const confirmAction = useConfirmation();

  const [runtime,setRuntime]=useState<Runtime|null>(null), [memory,setMemory]=useState<Memory|null>(null);
  const [conversations,setConversations]=useState<Conversation[]>([]), [historyLoaded,setHistoryLoaded]=useState(false);
  const [conversationId,setConversationId]=useState<string|null>(null), [messages,setMessages]=useState<Message[]>([]);
  const [model,setModel]=useState(''), [prompt,setPrompt]=useState(''), [busy,setBusy]=useState(false), [opening,setOpening]=useState(false);
  const [notice,setNotice]=useState(''), [loadError,setLoadError]=useState(''), [attempt,setAttempt]=useState(0);
  const [resetContext,setResetContext]=useState(false);
  const [context,setContext]=useState<ConversationContext|null>(null), [scope,setScope]=useState<ChatScope>(emptyScope);
  const [sources,setSources]=useState<SourceOptions>({items:[],repositories:[]}), [sourceQuery,setSourceQuery]=useState(''), [sourceError,setSourceError]=useState('');
  const [draftScope,setDraftScope]=useState<ChatScope|null>(null);
  const [sourceLoading,setSourceLoading]=useState(false);
  const [sourceLabels,setSourceLabels]=useState<Record<string,string>>({});
  const sourceDialog=useRef<HTMLDialogElement>(null);
  const browsing=draftScope!==null;
  const [pickingSource,setPickingSource]=useState(false);
  const [pickerError,setPickerError]=useState('');
  const [starting,setStarting]=useState(false), [startError,setStartError]=useState('');
  const active=useRef<AbortController|null>(null), mounted=useRef(false), composer=useRef<HTMLTextAreaElement>(null);
  const thread=useRef<HTMLDivElement>(null), chatView=useRef<HTMLDivElement>(null);
  const [historyOpen,setHistoryOpen]=useState(false);
  const historyToggle=useRef<HTMLButtonElement>(null);
  // Visual viewport shrinks for a software keyboard even when the layout viewport does not.
  useEffect(()=>{
    const viewport=window.visualViewport;
    function resize(){
      chatView.current?.style.setProperty('--chat-viewport-height',`${viewport?.height??window.innerHeight}px`);
      if(document.activeElement===composer.current)window.requestAnimationFrame(()=>composer.current?.closest('form')?.scrollIntoView({block:'nearest'}));
    }
    resize();viewport?.addEventListener('resize',resize);window.addEventListener('resize',resize);
    return()=>{viewport?.removeEventListener('resize',resize);window.removeEventListener('resize',resize);};
  },[]);
  function closeHistory(){if(historyToggle.current?.getClientRects().length){setHistoryOpen(false);historyToggle.current.focus();}}
  const ready=Boolean(runtime?.service_available&&model&&runtime.models.includes(model));

  const catalogPrompt=!scope.file_ids.length&&!scope.repository_id&&isCatalogPrompt(prompt);
  const canAnswer=ready||catalogPrompt;
  useEffect(()=>{
    mounted.current=true;
    return()=>{mounted.current=false;active.current?.abort();};
  },[]);
  useEffect(()=>{
    const controller=new AbortController();
    setStarting(false);setStartError('');setLoadError('');setHistoryLoaded(false);setRuntime(null);setMemory(null);
    const failed=(error:unknown)=>{if(!controller.signal.aborted)setLoadError(String(error instanceof Error?error.message:error));};
    request<Runtime>('/api/runtime',controller.signal).then(async data=>{
      if(!data.service_available) {
        setRuntime(data);setModel(data.model);setStarting(true);
        try {data=await request<Runtime>('/api/runtime/start-chat',controller.signal,'POST');}
        catch(error) {if(!controller.signal.aborted)setStartError(error instanceof Error?error.message:String(error));}
        finally {if(!controller.signal.aborted)setStarting(false);}
      }
      if(controller.signal.aborted)return;
      setRuntime(data);setModel(current=>current&&data.models.includes(current)?current:data.model);
    }).catch(failed);
    request<Memory>('/api/settings',controller.signal).then(setMemory).catch(failed);
    request<{items:Conversation[]}>('/api/conversations',controller.signal).then(data=>setConversations(data.items)).catch(failed).finally(()=>{
      if(!controller.signal.aborted)setHistoryLoaded(true);
    });
    return()=>controller.abort();
  },[attempt]);
  useEffect(()=>{if(thread.current&&(messages.length||busy))thread.current.scrollTop=thread.current.scrollHeight;},[messages,busy]);

  useEffect(()=>{
    if(!browsing)return;
    const pending=new AbortController();
    const timer=window.setTimeout(()=>{
      request<SourceOptions>(`/api/chat/sources?q=${encodeURIComponent(sourceQuery)}`,pending.signal)
        .then(value=>{if(!pending.signal.aborted){setSources(value);setSourceError('');}})
        .catch(error=>{if(!pending.signal.aborted)setSourceError(error instanceof Error?error.message:String(error));})
        .finally(()=>{if(!pending.signal.aborted)setSourceLoading(false);});
    },200);
    return()=>{window.clearTimeout(timer);pending.abort();};
  },[browsing,sourceQuery]);

  async function chooseSource() {
    if(pickingSource)return;
    setPickingSource(true);
    setPickerError('');
    const controller=begin();
    try {
      const result=await request<{scope:ChatScope;labels:Record<string,string>}|null>(
        '/api/chat/choose-source',controller.signal,'POST',{});
      if(!result||controller.signal.aborted)return;
      const fileIds=[...new Set([...scope.file_ids,...result.scope.file_ids])];
      if(!result.scope.repository_id&&fileIds.length>4){
        setPickerError('Choose up to four files. Remove a selected source before adding more.');
        return;
      }
      setSourceLabels(labels=>({...labels,...result.labels}));
      changeScope(result.scope.repository_id?result.scope:{file_ids:fileIds});
    } catch(error) {
      if(!controller.signal.aborted)setPickerError(error instanceof Error?error.message:String(error));
    } finally {
      setPickingSource(false);
    }
  }

  function browseSources() {
    setSourceQuery('');
    setSourceError('');
    setSourceLoading(true);
    setDraftScope(scope);
    sourceDialog.current?.showModal();
  }

  function changeSourceQuery(value:string) {
    setSourceQuery(value);
    setSourceError('');
    setSourceLoading(true);
  }

  function changeScope(next:ChatScope) {
    setScope(next);
    if(!next.file_ids.length&&!next.repository_id) {
      setContext(null);
      setResetContext(true);
    }
  }

  function sourceLabel(id:number|string) {
    return sourceLabels[id]||context?.source_labels?.[String(id)]
      ||sources.items.find(item=>item.id===id)?.path
      ||sources.repositories?.find(repo=>repo.repository_id===id)?.path
      ||'Unavailable selected source';
  }

  const selectedSources=scope.repository_id?[scope.repository_id]:scope.file_ids;
  const matchingRepositories=sources.repositories?.filter(repo=>repo.path.toLowerCase().includes(sourceQuery.toLowerCase()))||[];

  function begin():AbortController {
    active.current?.abort();
    const controller=new AbortController();active.current=controller;
    setNotice('');return controller;
  }
  function newChat() {
    setHistoryOpen(false);active.current?.abort();setOpening(false);setConversationId(null);setMessages([]);setContext(null);setResetContext(false);setScope(emptyScope());setPrompt('');setNotice('');composer.current?.focus();
  }
  async function openConversation(item:Conversation) {
    const controller=begin();setOpening(true);
    try {
      const data=await request<Conversation&{messages:Message[];context?:ConversationContext}>(`/api/conversations/${encodeURIComponent(item.id)}`,controller.signal);
      if(!controller.signal.aborted){setConversationId(item.id);setMessages(data.messages);setContext(data.context||null);setResetContext(false);setScope(data.context?.scope||emptyScope());setPrompt('');}
    } catch(error) {if(!controller.signal.aborted)setNotice(String(error instanceof Error?error.message:error));}
    finally {if(!controller.signal.aborted){setOpening(false);setHistoryOpen(false);window.requestAnimationFrame(()=>composer.current?.focus());}}
  }
  async function deleteConversation(item:Conversation) {
    if(!(await confirmAction("Delete conversation", `Delete “${item.title}”? This removes its saved messages, conversation-owned files, and saved links. Referenced SSD source materials remain.`, true)))return;
    const controller=begin();setBusy(true);
    try {
      await request(`/api/conversations/${encodeURIComponent(item.id)}`,controller.signal,'DELETE');
      if(!controller.signal.aborted){setConversations(items=>items.filter(value=>value.id!==item.id));if(conversationId===item.id){setConversationId(null);setMessages([]);setContext(null);setScope(emptyScope());setPrompt('');}setNotice('Conversation deleted. Referenced SSD source materials remain.');}
    } catch(error) {if(!controller.signal.aborted)setNotice(String(error instanceof Error?error.message:error));}
    finally {if(!controller.signal.aborted)setBusy(false);}
  }
  async function send(event:React.FormEvent) {
    event.preventDefault();if(!prompt.trim()||busy||opening||!canAnswer||!memory)return;
    const question=prompt.trim(), controller=begin();setBusy(true);
    try {
      const result=await request<Answer>('/api/chat',controller.signal,'POST',{prompt:question,conversation_id:conversationId,model,scope,requirement_mode:false,reset_context:resetContext,...(!conversationId&&context?{session_context:context}:{})});
      if(controller.signal.aborted||!mounted.current)return;
      setMessages(previous=>[...previous,{role:'user',text:question},{role:'assistant',text:result.answer,citations:result.citations,requirement_records:result.requirement_records,model:catalogPrompt?'Local catalog':model}]);
      setConversationId(result.conversation_id);setContext(result.context||null);setResetContext(false);setScope(result.context?.scope||scope);setPrompt('');
      if(result.saved) {
        try {const history=await request<{items:Conversation[]}>('/api/conversations',controller.signal);if(!controller.signal.aborted)setConversations(history.items);}
        catch(error) {if(!controller.signal.aborted)setNotice('Your answer was saved, but the conversation list could not refresh. Use Refresh local status to retry.');}
      }
    } catch(error) {if(!controller.signal.aborted)setNotice(`${error instanceof Error?error.message:String(error)} Your question is still in the composer; you can retry.`);}
    finally {if(!controller.signal.aborted){setBusy(false);composer.current?.focus();}}
  }

  return <div className="chat-view" ref={chatView}>
    <header className="page-header chat-heading"><h1 id="view-title" tabIndex={-1}>Chat</h1>
      <Button variant="signature" disabled={busy} onClick={newChat}>New chat</Button>
    </header>
    {loadError&&<div className="catalog-notice" role="alert"><p>Some local information could not load: {loadError}</p><Button disabled={busy} onClick={()=>setAttempt(value=>value+1)}>Retry local information</Button></div>}
    {runtime&&!ready&&<div className="catalog-notice"><p role="status">{starting?'Starting local model…':startError||(runtime.service_available?'Choose an installed model or review local model setup in Settings.':'Local service unavailable.')}</p>{startError&&<Button onClick={()=>setAttempt(value=>value+1)}>Retry local startup</Button>}<Button onClick={onSettings}>Model settings</Button></div>}
    <div className="chat-columns">
      <section className="chat-room" aria-label="Local conversation">
        <div ref={thread} className="chat-thread" role="log" aria-label="Messages" aria-live="polite" aria-busy={busy||opening}>
          {opening?<p className="chat-loading" role="status">Opening conversation…</p>:messages.length?<div className="chat-message-list">{messages.map((message,index)=><article className={`chat-message ${message.role==='user'?'from-user':'from-assistant'}`} key={index}>
            <h2>{message.role==='user'?'You':'Local assistant'}{message.role!=='user'&&message.model&&<span>{message.model}</span>}</h2><p>{message.text}</p>
            {message.model==='Local catalog'&&message.role==='assistant'&&onMusic&&
              ['artists','albums'].includes(lookupKind(messages[index-1]?.text||'')||'')&&
              <Button className="chat-open-music" onClick={onMusic}>Open Music</Button>}
            {!!message.requirement_records?.length&&<details className="chat-requirement-records"><summary>Evidence by question part</summary><ol>{message.requirement_records.map(record=><li key={record.id}><strong>{record.label}</strong><p>{record.status==='evidence_found'?`Supporting excerpts selected: ${record.evidence.map(e=>`Source ${e.source_index}`).join(', ')}. Selection is not proof of a complete answer.`:record.status==='not_established'?'No supporting passage identified in the retrieved evidence.':record.reason}</p>{!!record.source_checks?.length&&<p>{record.source_checks.map(check=>`Source ${check.source_index}: ${check.status.replace('_',' ')}`).join('; ')}</p>}{record.conflict_status==='not_reconciled'&&<p>Source differences have not been reconciled.</p>}</li>)}</ol></details>}
            {Boolean(message.citations?.length)&&<details className="chat-citations"><summary>{message.citations!.length} local source{message.citations!.length===1?'':'s'}</summary><ol>{message.citations!.map((source,i)=><li key={i}>{<CitationDetails source={source} onBook={onBook}/>}</li>)}</ol></details>}
          </article>)}</div>:<div className="chat-welcome"><h2>What would you like to explore?</h2><p>Ask a question about your local sources. Messages stay on this device and drive.</p><div className="chat-suggestions">
            <Button disabled={busy} onClick={()=>{setPrompt('Help me think through an idea using my local sources: ');composer.current?.focus();}}>Think through an idea <span aria-hidden="true">↗</span></Button>
            <Button disabled={busy} onClick={()=>{setPrompt('Explain this concept using my local sources: ');composer.current?.focus();}}>Explain a concept <span aria-hidden="true">↗</span></Button>
          </div></div>}
          {busy&&<p className="chat-thinking" role="status">Working locally… Keep this tab open until it finishes.</p>}
        </div>
        {notice&&<p className="catalog-notice chat-notice" role="status">{notice}</p>}
        <form className="chat-composer" onSubmit={send}><label className="sr-only" htmlFor="chat-prompt">Ask a local question</label><textarea ref={composer} id="chat-prompt" value={prompt} onChange={event=>setPrompt(event.target.value)} placeholder="Ask about your local library…" rows={2} maxLength={2000} required disabled={busy||opening}/><div className="chat-send-row"><small>{catalogPrompt?'Local catalog':model}</small><Button variant="signature" type="submit" busy={busy} busyLabel="Thinking…" disabled={pickingSource||opening||!prompt.trim()||!canAnswer||!memory}>Send</Button></div></form>
        <div className="chat-memory"><p><Icon name="check"/>{memory?(memory.auto_save?`Auto-save on · Saved locally for ${memory.retention_days} days`:'Auto-save off · Session only; leaving Chat clears this view'):'Memory settings unavailable; sending is paused'}</p><div><Button variant="quiet" disabled={busy} onClick={()=>setAttempt(value=>value+1)}>Refresh local status</Button> <Button variant="quiet" disabled={busy} onClick={onSettings}>Memory settings</Button></div></div>
      </section>
      <div className="chat-sidebar">
      <aside className="chat-history" aria-label="Saved conversations">
        <div className="chat-model"><label className="sr-only" htmlFor="chat-model">Local model</label><svg width="17" height="17" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.65" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M12 5a3 3 0 0 0-5.7-1.3A4 4 0 0 0 3.5 10a4.5 4.5 0 0 0 .8 7.5A4 4 0 0 0 12 19V5Zm0 0a3 3 0 0 1 5.7-1.3 4 4 0 0 1 2.8 6.3 4.5 4.5 0 0 1-.8 7.5A4 4 0 0 1 12 19"/><path d="M7 8c0 2 1 3 3 3m-5 5c2 0 3-1 3-3m9-5c0 2-1 3-3 3m5 5c-2 0-3-1-3-3"/></svg><Dropdown id="chat-model" value={model} disabled={busy||!runtime?.models.length} onChange={event=>setModel(event.target.value)}>
        {!model&&<option value="">No model configured</option>}{model&&!runtime?.models.includes(model)&&<option value={model}>{model} · unavailable</option>}
        {runtime?.models.map(name=><option key={name} value={name}>{name}</option>)}
      </Dropdown></div>
        {!ready&&<span role="status">{runtime?(runtime.service_available?'Local model needed':starting?'Starting Ollama…':'Local service unavailable'):loadError?'Local status unavailable':'Checking local model…'}</span>}
        <Button ref={historyToggle} className="chat-history-toggle" aria-expanded={historyOpen} aria-controls="chat-history-content" onClick={()=>setHistoryOpen(value=>!value)}>Saved conversations{historyOpen?' · Close':''}</Button>
        <div id="chat-history-content" className={`chat-history-content ${historyOpen?'is-open':''}`} onKeyDown={event=>{if(event.key==='Escape'){event.stopPropagation();closeHistory();}}}>
        <h2>Conversations</h2>
        <p className="sr-only" role="status">{conversationId?`Selected conversation: ${conversations.find(item=>item.id===conversationId)?.title||'Conversation'}`:'New conversation'}</p>
        {!historyLoaded?<p className="chat-history-note" role="status">Loading saved conversations…</p>:!conversations.length?null:<ul>{conversations.map(item=><li key={item.id}>
          <Button variant="unstyled" className="chat-conversation" aria-current={conversationId===item.id?'true':undefined} disabled={busy} onClick={()=>void openConversation(item)}><Icon name="chat"/><span>{item.title}</span></Button>
          <Button variant="unstyled" className="chat-delete" disabled={busy||opening} aria-label={`Delete ${item.title}`} title={`Delete ${item.title}`} onClick={()=>void deleteConversation(item)}><svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" aria-hidden="true"><path d="M4 6h16M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7"/></svg></Button>
        </li>)}</ul>}
        </div>
      </aside>
        <details className="chat-source-picker"><summary><strong>Sources</strong><small>{scope.repository_id?'One repository':scope.file_ids.length?`${scope.file_ids.length} selected ${scope.file_ids.length===1?'file':'files'}`:'All eligible local sources'}</small></summary>
          <div className="chat-source-fields">
            <div className="chat-source-browse-actions">
              <Button disabled={busy||opening||pickingSource} onClick={()=>void chooseSource()}>Browse</Button>
              <Button disabled={busy||opening||pickingSource} onClick={browseSources}>Browse index</Button>
            </div>
            {pickingSource&&<p role="status">Waiting for the system file picker…</p>}
            {pickerError&&<p role="alert">{pickerError}</p>}
            {selectedSources.length>0&&<ul aria-label="Selected sources">{selectedSources.map(id=><li key={id}>
              <span><Icon name={typeof id==='string'?'code':'library'}/>{sourceLabel(id)}</span>
              <Button variant="quiet" disabled={busy||opening} aria-label={`Remove ${sourceLabel(id)}`} onClick={()=>changeScope(typeof id==='string'?emptyScope():{file_ids:scope.file_ids.filter(value=>value!==id)})}>Remove</Button>
            </li>)}</ul>}
          </div>
        </details>
        <dialog ref={sourceDialog} className="chat-source-dialog" aria-labelledby="chat-source-title" onClose={()=>setDraftScope(null)}>
          <h2 id="chat-source-title">Browse sources</h2>
          <p>Choose up to four indexed files or one indexed repository folder.</p>
          <label htmlFor="chat-source-search">Search indexed sources</label>
          <input id="chat-source-search" type="search" value={sourceQuery} maxLength={200} onChange={event=>changeSourceQuery(event.target.value)}/>
          <div className="chat-source-results" aria-busy={sourceLoading}>
            {sourceLoading?<p role="status">Loading sources…</p>:sourceError?<p role="alert">{sourceError}</p>:draftScope&&<>
              {!sources.items.length&&!matchingRepositories.length&&<p>No matching sources.</p>}
              {!!sources.items.length&&<fieldset><legend>Files</legend>{sources.items.map(item=>{
                const selected=draftScope.file_ids.includes(item.id);
                return <label key={item.id}><input type="checkbox" checked={selected} disabled={!selected&&draftScope.file_ids.length>=4} onChange={()=>{
                  setSourceLabels(labels=>({...labels,[item.id]:item.path}));
                  setDraftScope({file_ids:selected?draftScope.file_ids.filter(id=>id!==item.id):[...draftScope.file_ids,item.id]});
                }}/><span>{item.path}</span></label>;
              })}</fieldset>}
              {!!matchingRepositories.length&&<fieldset><legend>Repository folders</legend>{matchingRepositories.map(repo=>{
                const selected=draftScope.repository_id===repo.repository_id;
                return <label key={repo.repository_id}><input type="checkbox" checked={selected} onChange={()=>{
                  setSourceLabels(labels=>({...labels,[repo.repository_id]:repo.path}));
                  setDraftScope({file_ids:[],repository_id:selected?null:repo.repository_id});
                }}/><span>{repo.path}</span></label>;
              })}</fieldset>}
            </>}
          </div>
          <div className="chat-source-actions">
            {!!(draftScope?.file_ids.length||draftScope?.repository_id)&&<Button variant="quiet" className="chat-source-pill" onClick={()=>setDraftScope(emptyScope())}>Clear selection</Button>}
            <Button className="chat-source-pill" onClick={()=>sourceDialog.current?.close()}>Cancel</Button>
            <Button variant="primary" onClick={()=>{
              if(draftScope&&draftScope!==scope)changeScope(draftScope);
              sourceDialog.current?.close();
            }}>Apply selection</Button>
          </div>
        </dialog>
      </div>
    </div>
  </div>;
}
