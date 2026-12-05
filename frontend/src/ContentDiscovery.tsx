import React,{useEffect,useState} from 'react';

type Match={kind:'catalog_metadata'|'receipt_metadata';installed:boolean;indexed_text:boolean;document:{id:string;edition:string;title:string;summary:string|null;credits:{name:string;role:string}[];rights:{license:string|null}};packs:{id:string;title:string;edition:string}[]};
export function ContentDiscovery({query}:{query:string}){
  const [items,setItems]=useState<Match[]>([]),[error,setError]=useState('');
  useEffect(()=>{
    const controller=new AbortController();setItems([]);setError('');
    if(!query.trim())return;
    void fetch(`/api/content/search?q=${encodeURIComponent(query)}&limit=20`,{cache:'no-store',signal:controller.signal}).then(async response=>{
      if(response.status===404)return {items:[]};
      if(!response.ok)throw new Error('Pack metadata search is unavailable.');
      return response.json() as Promise<{items:Match[]}>;
    }).then(data=>{if(!controller.signal.aborted)setItems(data.items);}).catch(reason=>{if(!controller.signal.aborted)setError((reason as Error).message);});
    return()=>controller.abort();
  },[query]);
  if(error)return <p role="status">{error}</p>;
  if(!items.length)return null;
  return <details className="panel"><summary>Pack metadata matches · {items.length}</summary><p>Metadata helps you find content. Summaries are not evidence for AI answers.</p>
    {items.map(item=><article key={`${item.document.id}@${item.document.edition}`}><h3>{item.document.title}</h3><p>Edition {item.document.edition} · {item.installed?(item.indexed_text?'Installed · text indexed at last scan':'Installed · no indexed text'):'Not installed'}</p><p>{item.packs.map(p=>p.title).join(', ')}</p>
      {item.document.summary&&<p>Catalog summary: {item.document.summary}</p>}
      <p>{item.document.credits.map(c=>`${c.name} (${c.role})`).join(', ')} · {item.document.rights.license||'License not recorded'}</p>
    </article>)}
  </details>;
}
