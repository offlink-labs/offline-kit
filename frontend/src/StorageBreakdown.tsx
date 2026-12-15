import React,{useEffect,useLayoutEffect,useRef,useState} from 'react';
import {Button} from '../../packages/ui/src/primitives';
import {localApi} from './localApi';
import {formatBytes,type WorkspaceView} from './useWorkspace';
import {calculate,categories,labels,type Estimate} from './workspaceSize';

const messages={
  busy:'Another calculation is running. Try again shortly.',
  limit:'The calculation reached its safety limit. Some locations were not checked.',
  unavailable:'Storage could not be calculated. Try again.',
  unsupported:'Storage calculation is unavailable in this version.',
};

export function StorageBreakdown({workspace}:{workspace:WorkspaceView}) {
  const [probe,setProbe]=useState(0);
  const [supported,setSupported]=useState<boolean|null>(null);
  const [result,setResult]=useState<Estimate|null>(null);
  const [entries,setEntries]=useState<number|null>(null);
  const [message,setMessage]=useState('');
  const active=useRef<AbortController|null>(null);
  const {isCurrent,invalidate}=workspace;
  useEffect(()=>{
    const controller=new AbortController();
    localApi('/api/session',{signal:controller.signal,cache:'no-store',redirect:'error'})
      .then(async reply=>{
        if (controller.signal.aborted) return;
        if ([401,403,503].includes(reply.status)) return invalidate();
        const supported=reply.ok && (await reply.json()).workspace_size===1;
        if (controller.signal.aborted) return;
        if (!isCurrent()) return invalidate();
        setSupported(supported);
      }).catch(()=>{if(!controller.signal.aborted)setSupported(false);});
    return ()=>controller.abort();
  },[invalidate,isCurrent,probe]);
  useLayoutEffect(()=>()=>{active.current?.abort();active.current=null;},[]);

  function cancel(reason:string) {
    active.current?.abort();
    active.current=null;
    setEntries(null);
    setMessage(reason);
  }
  async function start() {
    if (active.current) return;
    if (!isCurrent()) return invalidate();
    const controller=active.current=new AbortController();
    const current=()=>active.current===controller && isCurrent();
    setEntries(0);
    setMessage('');
    const timer=window.setTimeout(()=>{
      if (active.current===controller) cancel('Calculation timed out. Try again.');
    },35000);
    try {
      const reading=await calculate(controller.signal,current,n=>{if(current())setEntries(n);});
      if (active.current!==controller) return;
      if (!isCurrent() || reading==='invalidated') return invalidate();
      if (typeof reading==='string') {
        if (reading==='unsupported') setSupported(false);
        setMessage(messages[reading]);
      } else setResult(reading);
    } catch {
      if (active.current===controller && !isCurrent()) invalidate();
      else if (current()) setMessage(messages.unavailable);
    } finally {
      window.clearTimeout(timer);
      if (active.current===controller) {
        active.current=null;
        setEntries(null);
      }
    }
  }
  const running=entries!==null;
  const rows=result?Object.values(result.rows).filter(row=>row!==null):[];
  const logical=rows.some(row=>row.allocated_bytes===null);
  const total=rows.reduce((sum,row)=>sum+(logical?row.logical_bytes:row.allocated_bytes!),0);
  return <section className="panel storage-reading storage-breakdown" aria-labelledby="breakdown-heading">
    <header><h2 id="breakdown-heading">Workspace storage</h2>
      {supported===false&&<Button onClick={()=>{
        // Refresh the capability only. A new calculation always needs its own click.
        setSupported(null);
        setMessage('');
        setProbe(value=>value+1);
      }}>Retry storage check</Button>}
      {supported&&<Button onClick={()=>running?cancel('Calculation cancelled.'):void start()}>
        {running?'Cancel':'Calculate'}</Button>}
    </header>
    <div role="status" aria-atomic="true">
      {running?<p>Calculating… {entries.toLocaleString()} entries checked</p>:
        <p>{message || (supported===false?messages.unsupported:result?
          (result.partial?'Partial estimate. Some locations could not be checked.':'Calculation complete.'):
          'Calculate an estimate for workspace folders. File contents stay private.')}</p>}
    </div>
    {result&&<>
      <strong>{running||message||workspace.stale?'Previous estimate · ':''}{formatBytes(total)}
        {logical?' logical size':' allocated'}{result.partial?' in checked locations':''}</strong>
      <p>Measured {new Date(result.observed).toLocaleString()}</p>
      <dl>{categories.map(key=>{
        const row=result.rows[key];
        return <React.Fragment key={key}><dt>{labels[key]}</dt>
          <dd>{row?formatBytes(logical?row.logical_bytes:row.allocated_bytes!):'Unchecked'}</dd></React.Fragment>;
      })}</dl>
      <p>{logical?'Allocated space was unavailable. All rows show logical file sizes. ':
        'Estimates use allocated disk space. '}Shared files count once. The estimate excludes other drive contents.</p>
    </>}
    <details><summary>Which folders are checked?</summary>
      <p>Personal files covers projects. Downloaded content covers installed objects and datasets.
        Maps and AI models count separately. System &amp; cache covers the index, cache and logs.
        Backups, hidden entries and symbolic links are skipped.</p>
    </details>
  </section>;
}
