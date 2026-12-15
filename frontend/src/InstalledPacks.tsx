import './installed-packs.css';
import {localApi, hasLauncherSession} from './localApi';
import {Button, SearchInput} from '../../packages/ui/src/primitives';
import React,{useEffect,useId,useRef,useState} from 'react';

type Representation={file_id:number|null;member:string|null;format:string;status:string;preview:string;receipt_id:string};
type Document={id:string;status:string;packs:string[];document:{title:string;edition:string;source_page:string|null;credits:{name:string;role:string}[];notice:string|null;rights:{license:string|null;attribution:string|null;copyright:string|null;modifications:string|null}};representations:Representation[]};
type Data={packs:{id:string;title:string;edition:string;document_count:number;complete:boolean}[];documents:Document[];index_current:boolean;index_state:string;total:number;next_offset:number|null};
const labels:Record<string,string>={index_pending:'Waiting for Library indexing',searchable:'Searchable',partial:'Partly searchable',indexed:'Searchable',not_downloaded:'Not downloaded',missing:'Local file missing',content_changed:'Local file changed — verification needed',unsupported:'Available for an external reader',metadata_only:'Metadata only',no_text:'No searchable text',member_missing:'Archive member missing'};
const status=(value:string)=>labels[value]||`Text extraction unavailable (${value.replaceAll('_',' ')})`;
export function InstalledPacks({compact=false,onOpen,onComplete,refreshKey=0}:{compact?:boolean;refreshKey?:number;onOpen?:(id:number)=>void;onComplete?:()=>void}){
  const [data,setData]=useState<Data|null>(null),[error,setError]=useState(''),[pack,setPack]=useState(''),[query,setQuery]=useState(''),[offset,setOffset]=useState(0),[revision,setRevision]=useState(0),[busy,setBusy]=useState(false);
  const packInput=useId();
  const completion=useRef(onComplete);completion.current=onComplete;
  const previous=useRef<string|undefined>(undefined);
  useEffect(()=>{
    const controller=new AbortController();let timer:number|undefined;
    const load=async()=>{try{
      const params=new URLSearchParams({q:query,offset:String(offset)});if(pack)params.set('pack',pack);
      const response=await localApi(`/api/library/packs?${params}`,{cache:'no-store',signal:controller.signal});
      if(response.status===404)return; // Allows an older local server during an upgrade.
      if(!response.ok)throw new Error('Installed pack information is unavailable. Reconnect the drive and retry.');
      const next:Data=await response.json();if(controller.signal.aborted)return;
      if(previous.current==='running'&&next.index_state==='completed')completion.current?.();
      previous.current=next.index_state;setData(next);setError('');
      if(next.index_state==='running')timer=window.setTimeout(load,1500);
    }catch(reason){if(!controller.signal.aborted)setError((reason as Error).message);}};
    void load();return()=>{controller.abort();window.clearTimeout(timer);};
  },[pack,query,offset,revision,refreshKey]);
  async function refresh(){setBusy(true);setError('');try{
    const session=await (await localApi('/api/session',{cache:'no-store'})).json();
    const response=await localApi('/api/jobs/index',{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':session.csrf_token},body:JSON.stringify({confirm:true})});
    if(!response.ok)throw new Error('Library indexing could not start. Retry after the current local operation finishes.');
    previous.current='running';setData(value=>value?{...value,index_state:'running'}:value);
    window.setTimeout(()=>setRevision(value=>value+1),1000);
  }catch(reason){setError((reason as Error).message);}finally{setBusy(false);}}
  async function downloadReceipt(id:string) {
    try {
      const response=await localApi(`/api/content/receipts/${encodeURIComponent(id)}`,{cache:'no-store'});
      if(!response.ok)throw new Error('The local installation receipt could not be opened.');
      const url=URL.createObjectURL(await response.blob());
      const download=document.createElement('a');
      download.href=url;
      download.download='installation-receipt.json';
      download.click();
      window.setTimeout(()=>URL.revokeObjectURL(url),30000);
    } catch(reason) {
      setError(reason instanceof Error ? reason.message : 'The local installation receipt could not be opened.');
    }
  }
  if(error)return <section className="panel" aria-label="Installed packs"><p role="alert">{error}</p><Button onClick={()=>setRevision(v=>v+1)}>Retry pack information</Button></section>;
  if(!data?.packs.length)return null;
  const pending=!data.index_current||data.index_state==='failed';
  return <section className="panel installed-packs" aria-label="Installed packs">
    {(pending||data.index_state==='running')&&<div className="installed-packs-status" role="status"><p>{data.index_state==='running'?'Updating installed packs in Library…':data.index_state==='failed'?'Library indexing needs a retry. Downloaded files are retained.':'Downloaded packs are waiting for Library indexing.'}</p><Button disabled={busy||data.index_state==='running'} onClick={()=>void refresh()}>Retry Library indexing</Button><p>Uses local files; no download is needed.</p></div>}
    {!compact&&<details className="installed-packs-disclosure"><summary className="installed-packs-heading"><span>Installed packs</span><span className="installed-packs-count">{data.packs.length}</span></summary>
      <div className="installed-packs-body"><div className="installed-packs-filters">
      <div className="installed-packs-field">
      <label htmlFor={packInput}>Pack</label> <select id={packInput} value={pack} onChange={e=>{setPack(e.target.value);setOffset(0);}}><option value="">All installed packs</option>{data.packs.map(p=><option key={p.id} value={p.id}>{p.title} · {p.document_count} documents{p.complete?'':' · incomplete'}</option>)}</select></div>
      <label className="installed-packs-field">Search installed documents <SearchInput placeholder="Search documents…" value={query} onChange={e=>{setQuery(e.target.value);setOffset(0);}}/></label></div>
      <p className="installed-packs-results" role="status">{data.total} {data.total===1?'document':'documents'}{data.index_current?'':' · text search will be available after indexing'}</p>
      {data.total===0&&<p className="installed-packs-empty">No documents match these filters. Try another pack or search term.</p>}
      <div className="installed-packs-list">{data.documents.map(item=><article key={item.id} className="installed-pack-card"><header className="installed-pack-header"><h3>{item.document.title}</h3><span className="installed-pack-status">{status(item.status)}</span></header><p className="installed-pack-edition">Edition {item.document.edition}</p>
        <div className="installed-pack-provenance">
        {item.document.credits.map((credit,i)=><p key={i}>{credit.name} — {credit.role}</p>)}
        <p>{item.document.rights.license||'License not recorded'}</p>
        {[item.document.rights.attribution,item.document.rights.copyright,item.document.rights.modifications,item.document.notice].filter(Boolean).map((text,i)=><p key={i}>{text}</p>)}
        {item.document.source_page&&<a href={item.document.source_page} target="_blank" rel="noopener noreferrer">Original source (online)</a>}
        </div>
        {item.representations.map((rep,i)=><div key={i} className="installed-pack-representation"><p className="installed-pack-format">{rep.format.toUpperCase()}{rep.member?` · ${rep.member}`:''} · {status(rep.status)}</p>
          {rep.preview&&<details><summary>Read extracted text</summary><pre>{rep.preview}</pre><small>Preview limited to 12,000 characters.</small></details>}
          <div className="installed-pack-actions">{rep.file_id!==null&&!rep.member&&onOpen&&<Button onClick={()=>onOpen(rep.file_id!)}>Open Library item</Button>}
          {hasLauncherSession()
            ? <Button variant="quiet" onClick={()=>void downloadReceipt(rep.receipt_id)}>Download installation receipt</Button>
            : <a href={`/api/content/receipts/${encodeURIComponent(rep.receipt_id)}`} target="_blank" rel="noopener noreferrer">Installation receipt</a>}
        </div></div>)}
      </article>)}</div>
      <div className="installed-packs-pagination">
      {offset>0&&<Button onClick={()=>setOffset(Math.max(0,offset-50))}>Previous documents</Button>}
      {data.next_offset!==null&&<Button onClick={()=>setOffset(data.next_offset!)}>More documents</Button>}
      </div></div>
    </details>}
  </section>;
}
