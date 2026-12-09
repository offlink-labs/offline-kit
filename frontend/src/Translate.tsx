import React, {useEffect, useRef, useState} from 'react';
import {Icon} from './Home';
import {Button} from '../../packages/ui/src/primitives';
import manifest from '../../config/bergamot-assets.json';
import {correctExamResult, examTranslation, paymentTranslation, translationPhrasing} from './translationPhrasing';
import {localApi} from './localApi';

type Pair = keyof typeof manifest.pairs;
const labels:Record<Pair,string> = {'en-es':'English → Spanish','es-en':'Spanish → English'};
type SavedTranslation = {id:string;pair:Pair;source:string;translated:string;created_at:string};
async function translationRequest(path:string, method='GET', body?:unknown) {
  const headers:Record<string,string>={};
  if(method!=='GET'){
    const session=await localApi('/api/session');
    if(!session.ok)throw Error('Could not open the local save session.');
    headers['X-CSRF-Token']=(await session.json()).csrf_token;
    headers['Content-Type']='application/json';
  }
  const response=await localApi(path,{method,headers,cache:'no-store',body:body===undefined?undefined:JSON.stringify(body)});
  if(response.status===404)throw Error('This app server needs an update. Quit and reopen Open Offline Kit, then open Translate again.');
  if(response.status===401||response.status===403)throw Error('The app session has ended. Open Library from Open Offline Kit again.');
  if(!response.ok)throw Error(`Saved translations are unavailable (${response.status}). Check the drive and retry.`);
  return response.json();
}
const CopyIcon=()=> <svg className="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" aria-hidden="true"><rect x="8" y="8" width="12" height="13" rx="2"/><path d="M16 8V3H3v13h5"/></svg>;
const SaveIcon=()=> <svg className="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" aria-hidden="true"><path d="M5 3h14v18l-7-4-7 4Z"/></svg>;
type Engine = {translate(request:{from:string;to:string;text:string;html:boolean}):Promise<{target:{text:string}}>;delete():Promise<void>};

async function openEngine():Promise<Engine> {
  const url = '/api/translation/engine/translator.js';
  const {TranslatorBacking,LatencyOptimisedTranslator} = await import(/* @vite-ignore */ url);
  class LibraryBacking extends TranslatorBacking {
    loadModelRegistery() {
      return Promise.resolve(Object.keys(labels).map(pair=>({from:pair.slice(0,2),to:pair.slice(3),files:{}})));
    }
    async loadTranslationModel({from,to}:{from:string;to:string}) {
      const files = manifest.pairs[`${from}-${to}` as Pair];
      async function unpack(entry:typeof files.model) {
        const result = await localApi('/api/translation/models/'+entry.file);
        if (!result.ok || !result.body) throw Error('Language files are unavailable. Review the Translation pack.');
        return new Response(result.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
      }
      const [model,shortlist,vocab] = await Promise.all([unpack(files.model),unpack(files.shortlist),unpack(files.vocab)]);
      return {model,shortlist,vocabs:[vocab]};
    }
  }
  const translator = new LatencyOptimisedTranslator({pivotLanguage:null},new LibraryBacking());
  await translator.worker;
  return translator;
}

export function Translate({onBack,onSetup,packaged}:{onBack:()=>void;onSetup:()=>void;packaged:boolean}) {
  const [pairs,setPairs]=useState<Record<Pair,boolean>|null>(null);
  const [pair,setPair]=useState<Pair>('en-es');
  const [input,setInput]=useState(''), [output,setOutput]=useState(''), [error,setError]=useState('');
  const [busy,setBusy]=useState(false), [attempt,setAttempt]=useState(0);
  const [saved,setSaved]=useState<SavedTranslation[]>([]);
  const [saveError,setSaveError]=useState('');
  const [notice,setNotice]=useState('');
  const [saving,setSaving]=useState(false);
  async function loadSaved(){
    try{setSaved((await translationRequest('/api/translation/saved')).items);setSaveError('');}
    catch(e){setSaveError((e as Error).message);}
  }
  useEffect(()=>{if(!packaged)void loadSaved();},[packaged]);
  async function save(){
    setSaving(true);setNotice('');
    try{
      await translationRequest('/api/translation/saved','POST',{pair,source:input,translated:output});
      setNotice('Translation saved.');await loadSaved();
    }catch(e){setSaveError((e as Error).message);}
    finally{setSaving(false);}
  }
  async function removeSaved(id:string){
    try{await translationRequest('/api/translation/saved/'+id,'DELETE');await loadSaved();}
    catch(e){setSaveError((e as Error).message);}
  }
  async function copy(){
    try{await navigator.clipboard.writeText(output);setNotice('Translation copied.');}
    catch{setNotice('Select the translation to copy it.');}
  }
  const engine=useRef<Engine|null>(null);
  const active=useRef(false);
  useEffect(()=>{
    active.current=true;
    return ()=>{active.current=false;void engine.current?.delete();engine.current=null;};
  },[]);
  useEffect(()=>{
    if(packaged)return;
    const cancel=new AbortController();
    setError('');
    localApi('/api/translation/status',{signal:cancel.signal,cache:'no-store'}).then(async r=>{
      if(!r.ok)throw Error('Could not check the language files.');
      const {pairs}=await r.json();
      if(!cancel.signal.aborted){setPairs(pairs);if(!pairs['en-es']&&pairs['es-en'])setPair('es-en');}
    }).catch(e=>{if(!cancel.signal.aborted)setError(e.message);});
    return ()=>cancel.abort();
  },[attempt,packaged]);
  async function translate(){
    setBusy(true);setOutput('');setNotice('');setError('');
    try{
      const [from,to]=pair.split('-');
      const phrase=paymentTranslation(input,from)??examTranslation(input,from);
      if(phrase){setOutput(phrase);return;}
      const worker=engine.current??await openEngine();
      if(!active.current){await worker.delete();return;}
      engine.current=worker;
      const result=await worker.translate({from,to,text:translationPhrasing(input,from),html:false});
      setOutput(correctExamResult(input,from,result.target.text));
    }catch{void engine.current?.delete().catch(()=>{});engine.current=null;setError('Translation failed. Review the language files and try again.');}
    finally{setBusy(false);}
  }
  return <section className="workspace translate-workspace">
    <header className="translate-heading"><h1>Translate</h1><Button variant="pill" onClick={onBack}>← Library</Button></header>
    {packaged?<p>Open the SSD web app to set up and use English ↔ Spanish translation.</p>:<>
    {error&&<p role="alert">{error} <Button onClick={()=>setAttempt(v=>v+1)}>Check files again</Button></p>}
    {!pairs&&!error&&<p role="status">Checking language files…</p>}
    {pairs&&<><p>{(Object.keys(labels) as Pair[]).map(key=>labels[key]+(pairs[key]?' · Ready offline':' · Setup needed')).join('　|　')}</p>
    {(!pairs['en-es']||!pairs['es-en'])&&<Button onClick={onSetup}>Set up offline translation</Button>}
    {(pairs['en-es']||pairs['es-en'])&&<div className="translate-columns"><form onSubmit={e=>{e.preventDefault();void translate();}}>
      <label>Translation direction <select value={pair} disabled={busy} onChange={e=>{setPair(e.target.value as Pair);setInput('');setOutput('');}}>
        {(Object.keys(labels) as Pair[]).map(key=><option key={key} value={key} disabled={!pairs[key]}>{labels[key]}</option>)}
      </select></label>
      <label>{pair==='en-es'?'English':'Spanish'} text<textarea rows={5} value={input} maxLength={4000} disabled={busy} onChange={e=>{setInput(e.target.value);setOutput('');}}/></label>
      <Button type="submit" variant="signature" disabled={!input.trim()} busy={busy} busyLabel="Translating…"><Icon name="translate"/>Translate</Button>
      <label>{pair==='en-es'?'Spanish':'English'} translation<textarea rows={5} readOnly value={output}/></label>
      {output&&<div className="translation-actions">
        <Button className="translation-icon-button" type="button" aria-label="Copy translation" title="Copy translation" onClick={()=>void copy()}><CopyIcon/></Button>
        <Button className="translation-icon-button" type="button" aria-label="Save translation" title="Save translation" disabled={saving||busy} onClick={()=>void save()}><SaveIcon/></Button>
      </div>}
      <span role="status">{notice}</span>
    </form><aside className="saved-translations" aria-labelledby="saved-translations-title">
      <h2 id="saved-translations-title">Saved translations</h2>
      <p>Saved on your SSD. Uses your memory retention setting.</p>
      {saveError&&<p role="alert">{saveError} <Button onClick={()=>void loadSaved()}>Retry</Button></p>}
      {!saved.length&&!saveError&&<p>Use the bookmark button to save a translation.</p>}
      {saved.map(item=><article key={item.id}>
        <div>
          <h3>{labels[item.pair]}</h3>
          <p>{item.source}</p><p lang={item.pair==='en-es'?'es':'en'}>{item.translated}</p>
        </div>
        <div className="translation-actions">
          <Button className="translation-icon-button" aria-label="Use translation" title="Use translation"
            onClick={()=>{setPair(item.pair);setInput(item.source);setOutput(item.translated);setNotice('');}}>
            <Icon name="translate"/>
          </Button>
          <Button className="translation-icon-button" aria-label="Remove" title="Remove" onClick={()=>void removeSaved(item.id)}>
            <svg className="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
              <path d="M3 6h18M9 6V3h6v3M6 6l1 15h10l1-15M10 10v7m4-7v7"/>
            </svg>
          </Button>
        </div>
      </article>)}
    </aside></div>}</>}</>}

  </section>;
}
