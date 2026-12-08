import {localApi} from './localApi';
import {useEffect,useRef,useState} from 'react';
import {Button} from '../../packages/ui/src/primitives';
import type {SearchHighlightPart} from '../../packages/contracts/src/contracts';
import {HighlightedText} from './SearchPassage';

type Passage={parts:SearchHighlightPart[];match_status:'phrase'|'term'|'missing';line:number|null;truncated:boolean};
export function SearchPassageReader({id,name,query,onClose,onDetails}:{id:number;name:string;query:string;onClose:()=>void;onDetails:()=>void}) {
  const dialog=useRef<HTMLDialogElement>(null),content=useRef<HTMLPreElement>(null);
  const [value,setValue]=useState<Passage|null>(null),[error,setError]=useState(''),[retry,setRetry]=useState(0);
  useEffect(()=>{
    const focus=document.activeElement as HTMLElement|null;
    dialog.current?.showModal();
    return()=>{focus?.focus();};
  },[]);
  useEffect(()=>{
    const controller=new AbortController();setValue(null);setError('');
    void localApi(`/api/items/${id}/preview?q=${encodeURIComponent(query)}`,{signal:controller.signal,cache:'no-store'}).then(async response=>{
      if(!response.ok)throw new Error(response.status===413?'This file is too large for passage navigation. Use its opening options in Details.':response.status===415?'Passage navigation supports plain text and code files. Use Details to open this format in a reader.':response.status===409?'The file changed while opening. Retry to read its current contents.':'The file is unavailable. Reconnect the drive or refresh its details.');
      return response.json() as Promise<Passage>;
    }).then(data=>{if(!controller.signal.aborted)setValue(data);}).catch(reason=>{if(!controller.signal.aborted)setError(reason.message);});
    return()=>controller.abort();
  },[id,query,retry]);
  useEffect(()=>{if(value){const mark=content.current?.querySelector('mark');mark?.scrollIntoView({block:'center'});}},[value]);
  return <dialog className="search-passage-reader" ref={dialog} aria-label={`Matching passage in ${name}`} onCancel={event=>{event.preventDefault();onClose();}}>
    <header><h2>{name}</h2><Button onClick={onClose}>Back to results</Button></header>
    {!value&&!error&&<p role="status">Finding a match in the current file…</p>}
    {error&&<p role="alert">{error}</p>}
    {error&&<Button onClick={()=>setRetry(value=>value+1)}>Retry passage</Button>}
    {value&&<><p role="status">{value.match_status==='missing'?'The search terms were not found in the current file. It may have changed since indexing. Showing the beginning instead.':`${value.match_status==='term'?'Found a query word; the complete phrase was not found.':'Found the search text.'} Line ${value.line} in the current file.`}</p>
      {value.truncated&&<p>Showing nearby context. Use Details to open the complete file.</p>}
      <pre ref={content} tabIndex={0} aria-label="Current file passage"><HighlightedText parts={value.parts}/></pre></>}
    <Button onClick={onDetails}>Open item details</Button>
  </dialog>;
}
