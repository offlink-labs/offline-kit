import React, {useEffect, useState} from 'react';
import {Button, SearchInput} from '../../packages/ui/src/primitives';
import {title} from './downloadPlan';
import {hasLauncherSession, localApi} from './localApi';
import './discover.css';

type Card={id:string;name:string;provider:string;subject:string;finding:string;source_url:string};
type Data={libraries:Card[];version:string|null;expires:number|null;compatible:number;unavailable:number};

type Props={disabled:boolean;onRefresh:()=>void;packIds:string[];onReview:(id:string)=>void};
export function Discover({disabled,onRefresh,packIds,onReview}:Props){
  const [open,setOpen]=useState(false);
  const [data,setData]=useState<Data>();
  const [query,setQuery]=useState('');
  const [count,setCount]=useState(6);
  const [message,setMessage]=useState('');
  const [busy,setBusy]=useState(false);
  async function load(signal?:AbortSignal){
    const response=await localApi('/api/discover',{cache:'no-store',redirect:'error',signal});
    if(!response.ok)throw Error();
    const next:Data=await response.json();
    if(!signal?.aborted)setData(next);
  }
  useEffect(()=>{
    if(!open)return;
    const controller=new AbortController();
    void load(controller.signal).catch(()=>{if(!controller.signal.aborted)setMessage('Discover is unavailable. Reopen the workspace to retry.');});
    return ()=>controller.abort();
  },[open]);
  async function refresh(){
    setBusy(true);
    setMessage('Checking the signed catalog and directory…');
    try{
      const session=await localApi('/api/session',{cache:'no-store',redirect:'error'});
      if(!session.ok)throw Error();
      const result=await localApi('/api/discover/refresh',{method:'POST',redirect:'error',
        headers:{'X-CSRF-Token':(await session.json()).csrf_token,'Content-Type':'application/json'},body:'{}'});
      if(!result.ok)throw Error();
      const updated=await result.json();
      onRefresh();
      await load();
      setMessage(updated.profiles_updated?'Catalog verified. No content downloaded.':'Catalog verified. The previous directory is still available.');
    }catch{setMessage('Update unavailable. Your saved profiles are still available offline.');}
    finally{setBusy(false);}
  }
  const terms=query.toLowerCase().trim().split(/\s+/);
  const rows=(data?.libraries??[]).filter(l=>terms.every(t=>[l.name,l.provider,l.subject,l.finding].join(' ').toLowerCase().includes(t)));
  return <details className="discover-panel" onToggle={e=>setOpen(e.currentTarget.open)}>
    <summary>Discover offline libraries{data?' · '+data.libraries.length:''}</summary>
    <p>Browse saved profiles offline. A listing does not add files to a pack.</p>
    {data&&<p>{data.version&&data.expires?
      `${data.compatible} compatible signed packs · ${data.unavailable} unavailable · Valid until ${new Date(data.expires).toLocaleString()}`:
      hasLauncherSession()?'Update online to check for verified downloads.':'Using bundled packs. No current signed catalog.'}</p>}
    {packIds.map(id=><Button key={id} disabled={disabled||busy} onClick={()=>onReview(id)}>Review {title(id)}</Button>)}
    <Button disabled={disabled||busy} onClick={()=>void refresh()}>Update catalogs online</Button>
    <p role="status">{message}</p>
    <SearchInput aria-label="Find offline libraries" placeholder="Search libraries and topics" value={query}
      onChange={e=>{setQuery(e.target.value);setCount(6);}}/>
    <p>{rows.length} results</p>
    <div className="discover-cards">{rows.slice(0,count).map(l=><article key={l.id}>
      <small>{l.subject} · {l.provider}</small><h3>{l.name}</h3><p>{l.finding}</p>
      <a href={l.source_url} target="_blank" rel="noopener noreferrer">Visit provider online ↗</a>
    </article>)}</div>
    {count<rows.length&&<Button onClick={()=>setCount(count+6)}>Show more libraries</Button>}
  </details>;
}
