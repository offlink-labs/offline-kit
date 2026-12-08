import {Button} from '../../packages/ui/src/primitives';
import {useEffect,useRef,useState,type KeyboardEvent} from 'react';
type Entry={name:string;directory:boolean;preview:boolean};
type Listing={entries?:Entry[];limited?:boolean};
export function RepositoryExplorer({repo,query,selected,onPreview}:{repo:string;query:string;selected:string;onPreview:(path:string)=>void}){
  const [folders,setFolders]=useState<Record<string,Listing>>(Object.create(null));
  const [expanded,setExpanded]=useState<Set<string>>(new Set());
  const [errors,setErrors]=useState<Record<string,string>>({});
  const [status,setStatus]=useState('');
  const [focused,setFocused]=useState('');
  const cache=useRef<Record<string,Listing>>(Object.create(null));
  const root=useRef<HTMLUListElement>(null);
  const needle=query.trim().toLocaleLowerCase();
  useEffect(()=>{
    const controller=new AbortController();
    async function read(path:string){
      if(Object.hasOwn(cache.current,path))return cache.current[path];
      const response=await fetch('/api/repositories/files?'+new URLSearchParams({repo,path}),{signal:controller.signal,cache:'no-store'});
      if(!response.ok)throw new Error('Folder unavailable. Check the SSD and try again.');
      const listing:Listing=await response.json();
      if(controller.signal.aborted)throw new DOMException('Aborted','AbortError');
      cache.current[path]=listing;setFolders(Object.assign(Object.create(null),cache.current));setErrors(current=>{const next={...current};delete next[path];return next;});return listing;
    }
    async function load(){
      setStatus(needle?'Finding nested files…':'');
      const queue=needle?['']:['',...expanded];let count=0;let entries=0;let incomplete=false;
      while(queue.length&&(!needle||(count<200&&entries<10000))){
        const path=queue.shift()!;count++;
        try{
          const listing=await read(path);
          if(controller.signal.aborted)return;
          entries+=listing.entries?.length||0;
          incomplete ||= Boolean(listing.limited);
          if(needle)for(const entry of listing.entries||[])if(entry.directory)queue.push([path,entry.name].filter(Boolean).join('/'));
        }catch(error){if(controller.signal.aborted)return;setErrors(current=>({...current,[path]:(error as Error).message}));incomplete=true;}
      }
      setStatus(queue.length||incomplete?'Partial listing: some folders are unavailable or browsing limits were reached.':'');
    }
    const timer=window.setTimeout(()=>void load(),needle?200:0);
    return()=>{window.clearTimeout(timer);controller.abort();};
  },[repo,needle,expanded]);
  function toggle(path:string,open?:boolean){setExpanded(current=>{const next=new Set(current);if(open??!next.has(path))next.add(path);else next.delete(path);return next;});}
  function rows(folder='',depth=0):{path:string;entry:Entry;depth:number;open:boolean}[]{
    return (folders[folder]?.entries||[]).flatMap(entry=>{
      const path=[folder,entry.name].filter(Boolean).join('/');
      const children=entry.directory?rows(path,depth+1):[];
      const matches=path.toLocaleLowerCase().includes(needle);
      if(needle&&!matches&&!children.length)return [];
      const open=entry.directory&&(Boolean(needle)||expanded.has(path));
      return [{path,entry,depth,open},...(open?children:[])];
    });
  }
  const visible=rows().slice(0,10000);
  function keyboard(event:KeyboardEvent<HTMLButtonElement>,index:number){
    const row=visible[index];let target=index;
    if(event.key==='ArrowDown')target=Math.min(index+1,visible.length-1);
    else if(event.key==='ArrowUp')target=Math.max(index-1,0);
    else if(event.key==='Home')target=0;
    else if(event.key==='End')target=visible.length-1;
    else if(event.key==='ArrowRight'){if(row.entry.directory&&!row.open)toggle(row.path,true);else if(row.open&&visible[index+1]?.depth>row.depth)target=index+1;}
    else if(event.key==='ArrowLeft'){if(row.open&&!needle)toggle(row.path,false);else {const parent=row.path.split('/').slice(0,-1).join('/');const parentIndex=visible.findIndex(item=>item.path===parent);if(parentIndex>=0)target=parentIndex;}}
    else return;
    event.preventDefault();root.current?.querySelectorAll<HTMLButtonElement>('button')[Math.max(0,target)]?.focus();
  }
  return <nav aria-label="Repository file explorer">
    {status&&<p role="status">{status}</p>}
    {Object.entries(errors).map(([path,error])=><p role="alert" key={path}>{path||'Repository'}: {error} <Button type="button" onClick={()=>{setErrors({});setExpanded(new Set(expanded));}}>Retry</Button></p>)}
    <ul ref={root} className="repos-file-tree" role="tree" aria-label="Files and folders">
      {visible.map((row,index)=><li key={row.path} role="none"><Button role="treeitem" aria-level={row.depth+1} aria-selected={selected===row.path} tabIndex={row.path===(visible.some(item=>item.path===focused)?focused:visible[0]?.path)?0:-1} onFocus={()=>setFocused(row.path)} variant="unstyled" type="button" className="repos-tree-entry" style={{paddingLeft:10+row.depth*18}} aria-current={selected===row.path?'true':undefined} aria-expanded={row.entry.directory?row.open:undefined} onKeyDown={event=>keyboard(event,index)} onClick={()=>row.entry.directory?toggle(row.path):onPreview(row.path)}>
        <span aria-hidden="true" className="repos-tree-caret">{row.entry.directory?(row.open?'⌄':'›'):''}</span><span className={'repos-tree-icon'+(row.entry.directory?' is-folder':'')} aria-hidden="true"/><span>{row.entry.name}</span>
      </Button></li>)}
    </ul>
    {!visible.length&&<p>{folders['']?(needle?'No matching files.':'This repository is empty.'):'Loading files…'}</p>}
  </nav>;
}
export function SourcePreview({path,text}:{path:string;text:string}){
  const [raw,setRaw]=useState(false);
  const markdown=/\.(md|markdown)$/i.test(path);
  // React escapes all source tokens; never interpret repository HTML or fetch images.
  function code(value:string){return value.split(/("(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|\b(?:def|class|function|return|import|from|const|let|if|else|for|while|export|async|await|true|false|null|None)\b|\b\d+(?:\.\d+)?\b)/g).map((token,i)=><span key={i} className={/^["']/.test(token)?'repo-token-string':/^\d/.test(token)?'repo-token-number':/^(def|class|function|return|import|from|const|let|if|else|for|while|export|async|await|true|false|null|None)$/.test(token)?'repo-token-keyword':undefined}>{token}</span>);}
  let fenced=false;
  return <><header className="repos-preview-header"><code>{path}</code>{markdown&&<Button type="button" onClick={()=>setRaw(!raw)}>{raw?'Rendered Markdown':'Source'}</Button>}</header>
    {markdown&&!raw?<article className="repos-markdown">{text.split('\n').map((line,i)=>{
      if(line.startsWith('```')){fenced=!fenced;return null;}
      if(fenced)return <pre key={i}>{code(line)}</pre>;
      if(/^### /.test(line))return <h3 key={i}>{line.slice(4)}</h3>;
      if(/^## /.test(line))return <h2 key={i}>{line.slice(3)}</h2>;
      if(/^# /.test(line))return <h1 key={i}>{line.slice(2)}</h1>;
      if(/^[-*] /.test(line))return <p key={i}>• {line.slice(2)}</p>;
      return <p key={i}>{line||'\u00a0'}</p>;
    })}</article>:<pre className="repos-source"><code>{code(text)}</code></pre>}
  </>;
}
