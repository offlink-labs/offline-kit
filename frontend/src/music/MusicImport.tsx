import React, {useEffect, useRef, useState} from 'react';
import {Button} from '../../../packages/ui/src/primitives';
import formats from '../../../packages/contracts/category-formats.json';
import {api} from './api';

type Result = {name:string; error?:string; file?:File};
const extensions = formats.categories.Music.extensions;
function upload(file:File, token:string, signal:AbortSignal, progress:(percent:number)=>void) {
  return new Promise<void>((resolve,reject)=>{
    const xhr = new XMLHttpRequest();
    const abort = ()=>xhr.abort();
    signal.throwIfAborted();
    xhr.open('PUT','/api/library/files');
    xhr.setRequestHeader('X-CSRF-Token',token);
    xhr.setRequestHeader('X-Library-Category','Music');
    xhr.setRequestHeader('X-File-Name',encodeURIComponent(file.name));
    const folder = file.webkitRelativePath.split('/').slice(0,-1).join('/');
    if(folder)xhr.setRequestHeader('X-Music-Folder',encodeURIComponent(folder));
    xhr.upload.onprogress = e=>{if(e.lengthComputable)progress(Math.floor(e.loaded/e.total*100));};
    xhr.onload = ()=>{
      if(xhr.status>=200&&xhr.status<300){resolve();return;}
      let detail = 'The file could not be copied.';
      try{detail=JSON.parse(xhr.responseText).detail||detail;}catch{/* no response body */}
      reject(new Error(detail));
    };
    xhr.onabort = ()=>reject(new Error('Copy canceled.'));
    xhr.onerror = ()=>reject(new Error('Connection lost while copying.'));
    xhr.onloadend = ()=>signal.removeEventListener('abort',abort);
    signal.addEventListener('abort',abort,{once:true});
    xhr.send(file);
  });
}
export function MusicImport({onImported}:{onImported:()=>void|Promise<void>}) {
  const files=useRef<HTMLInputElement>(null);
  const controller=useRef<AbortController|null>(null);
  const [busy,setBusy]=useState(false), [status,setStatus]=useState('');
  const [results,setResults]=useState<Result[]>([]);
  useEffect(()=>()=>controller.current?.abort(),[]);
  async function copy(selected:File[]){
    if(!selected.length||controller.current)return;
    const job=new AbortController();controller.current=job;
    setBusy(true);setResults([]);setStatus('');
    const outcomes:Result[]=[];
    try{
      const session=await api<{csrf_token:string}>('/api/session');
      for(const [index,file] of selected.entries()){
        if(job.signal.aborted)break;
        const name=file.webkitRelativePath||file.name;
        const label=`Copying ${index+1} of ${selected.length}: ${name}`;
        setStatus(label);
        try{
          if(!extensions.some(ext=>file.name.toLowerCase().endsWith(ext)))throw new Error('Unsupported file type.');
          await upload(file,session.csrf_token,job.signal,percent=>setStatus(`${label} (${percent}%)`));
          outcomes.push({name});
        }catch(error){outcomes.push({name,error:(error as Error).message,file});}
      }
      const added=outcomes.filter(item=>!item.error).length;
      setResults(outcomes);
      setStatus(`${job.signal.aborted?'Import canceled. ':''}${added} of ${selected.length} files added.`);
      if(added)await onImported();
    }catch(error){setStatus((error as Error).message);}
    finally{controller.current=null;setBusy(false);}
  }
  function choose(input:HTMLInputElement){const selected=Array.from(input.files||[]);input.value='';void copy(selected);}
  return <div className="music-import">
    <div className="ui-actions">
      <Button variant="signature" disabled={busy} onClick={()=>files.current?.click()}>Add music</Button>
      {busy&&<Button onClick={()=>controller.current?.abort()}>Cancel import</Button>}
    </div>
    <input ref={files} type="file" hidden multiple aria-label="Select music files" accept={extensions.join(',')} onChange={e=>choose(e.currentTarget)}/>
    {status&&<p role="status">{status}</p>}
    {!!results.length&&<details><summary>Import results</summary><ul>{results.map((r,i)=><li key={i}>{r.name} · {r.error||'Added'} {r.file&&<Button disabled={busy} onClick={()=>void copy([r.file!])}>Retry</Button>}</li>)}</ul></details>}
  </div>;
}
