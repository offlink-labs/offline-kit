import {useConfirmation} from '../../../packages/ui/src/confirm';
import React,{useState} from 'react';
import {Button} from '../../../packages/ui/src/primitives';
import {api,canPlayTrack,resolveTracks,type Track} from './api';
import {usePlayer} from './Player';
import {LoadError,Paging,useBrowseControls} from './BrowseControls';
import {Songs,songRows,useResolved} from './Songs';
import {notifyPersonalChange,pageUrl,trackCount,useBrowsePage,usePersonalRevision,useResource,type HistoryEntry,type Page,type Playlist,type PlaylistSummary} from './browseData';

type Inspect = {onInspect:(id:string)=>void};
type ShelfName = 'Favorites'|'Recently played';
const PAGE=24;
function dateLabel(value:string){
  const date=new Date(value);
  return Number.isNaN(date.getTime())?'':new Intl.DateTimeFormat(undefined,{dateStyle:'medium',timeStyle:'short'}).format(date);
}

function PersonalShelf({name,full,onExpand,onInspect,revision}:{name:ShelfName;full:boolean;onExpand:()=>void;revision:number}&Inspect) {
  const confirmAction = useConfirmation();

  const {favorites}=useBrowseControls();
  const [offset,setOffset]=useState(0);
  const [message,setMessage]=useState('');
  const [busy,setBusy]=useState(false);
  const limit=full?PAGE:4;
  const history=useResource<Page<HistoryEntry>>(name==='Recently played'?pageUrl('/api/music/history',offset,limit):null,revision);
  const start=name==='Favorites'&&favorites?Math.min(offset,Math.max(0,(Math.ceil(favorites.length/limit)-1)*limit)):offset;
  const entries=name==='Favorites'
    ? (favorites??[]).slice(start,start+limit).map(id=>({key:id,id,note:undefined}))
    : (history.data?.items??[]).map(entry=>({key:entry.session_id,id:entry.track_id,note:dateLabel(entry.played_at)}));
  const page=useResolved(entries.map(entry=>entry.id),revision);
  const next=name==='Favorites'?(favorites&&start+limit<favorites.length?start+limit:null):history.data?.next_offset??null;
  const rows=entries.map(entry=>({key:entry.key,track:page.values?.get(entry.id),note:entry.note}));
  const loading=(name==='Favorites'?!favorites:!history.data&&history.busy)||(!page.values&&page.busy);
  async function clear(){
    if(!(await confirmAction("Clear listening history", 'Clear all listening history? Your playlists and favorites will stay in your library.', true)))return;
    setBusy(true);setMessage('');
    try{await api('/api/music/history','DELETE');setOffset(0);notifyPersonalChange();setMessage('Listening history cleared.');}
    catch(reason){setMessage((reason as Error).message);}
    finally{setBusy(false);}
  }
  if(!full&&!entries.length&&!history.error&&!page.error)return null;
  return <section aria-label={name} className="music-section">
    <header><h2>{name}</h2>
      {(!full&&next!==null||name==='Recently played'&&entries.length>0)&&<div className="music-section-actions">
        {!full&&next!==null&&<Button variant="quiet" onClick={onExpand}>See all {name.toLowerCase()}</Button>}
        {name==='Recently played'&&entries.length>0&&<Button variant="quiet" disabled={busy} onClick={()=>void clear()}>Clear listening history</Button>}
      </div>}
    </header>
    <LoadError message={history.error} retry={history.retry}/><LoadError message={page.error} retry={page.retry}/>
    {message&&<p role="status">{message}</p>}
    {loading&&<p role="status">Loading songs…</p>}
    {!loading&&!page.error&&!history.error&&!entries.length&&<p>{name==='Favorites'?'Songs you favorite will appear here.':'Your listening history is empty.'}</p>}
    {page.values&&<Songs rows={rows} onInspect={onInspect}/>}
    {full&&<Paging offset={start} next={next} limit={limit} onChange={setOffset}/>}
  </section>;
}

export function Overview({revision,onInspect,openSongs}:{revision:number;openSongs:()=>void}&Inspect) {
  const [expanded,setExpanded]=useState<ShelfName|null>(null);
  const personal=usePersonalRevision();
  const recent=useResource<Page<Track>>(expanded?null:pageUrl('/api/music/tracks?sort=added',0,5),revision);
  if(expanded)return <><Button variant="quiet" onClick={()=>setExpanded(null)}>Back to Overview</Button>
    <PersonalShelf key={expanded} name={expanded} full onExpand={()=>{}} revision={personal+revision} onInspect={onInspect}/></>;
  return <>
    <PersonalShelf name="Recently played" full={false} onExpand={()=>setExpanded('Recently played')} revision={personal+revision} onInspect={onInspect}/>
    <section aria-label="Recently added" className="music-section">
      <header><h2>Recently added</h2>{(recent.data?.items.length??0)>0&&<Button variant="quiet" onClick={openSongs}>Browse songs</Button>}</header>
      <LoadError message={recent.error} retry={recent.retry}/>
      {!recent.data&&recent.busy&&<p role="status">Loading music…</p>}
      {recent.data?.items.length===0&&<p>Add music or scan files already in <code>knowledge/music/</code>.</p>}
      {recent.data&&recent.data.items.length>0&&<Songs rows={songRows(recent.data.items)} onInspect={onInspect}/>}
    </section>
    <PersonalShelf name="Favorites" full={false} onExpand={()=>setExpanded('Favorites')} revision={personal+revision} onInspect={onInspect}/>
  </>;
}

function PlaylistDetail({id,onBack,onInspect,revision}:{id:string;onBack:()=>void;revision:number}&Inspect) {
  const confirmAction = useConfirmation();

  const playlist=useResource<Playlist>(`/api/music/playlists/${encodeURIComponent(id)}`,revision);
  const [offset,setOffset]=useBrowsePage(`playlist-${id}`);
  const [name,setName]=useState<string|null>(null);
  const [busy,setBusy]=useState(false);
  const [message,setMessage]=useState('');
  const list=playlist.data;
  const start=Math.min(offset,Math.max(0,(Math.ceil((list?.items.length??0)/PAGE)-1)*PAGE));
  const entries=list?.items.slice(start,start+PAGE)??[];
  const tracks=useResolved(entries.map(entry=>entry.track_id),revision);
  const player=usePlayer();
  async function change(newName:string,items:Playlist['items']){
    if(!list||busy||playlist.busy)return;
    setBusy(true);setMessage('');
    try{
      await api(`/api/music/playlists/${id}`,'PUT',{name:newName,items,revision:list.revision});
      setName(null);notifyPersonalChange();
    }catch(reason){setMessage((reason as Error).message);playlist.retry();}
    finally{setBusy(false);}
  }
  function editEntry(key:string,delta:-1|0|1) {
    if(!list)return;
    const items=list.items.slice();
    const index=items.findIndex(item=>item.id===key);
    if(index<0)return;
    if(delta===0)items.splice(index,1);
    else{
      const other=index+delta;
      if(other<0||other>=items.length)return;
      [items[other],items[index]]=[items[index],items[other]];
    }
    void change(list.name,items);
  }
  async function deletePlaylist(){
    if(!list||!(await confirmAction("Delete playlist", `Delete the playlist “${list.name}”? The songs will stay in your library.`, true)))return;
    setBusy(true);setMessage('');
    try{await api(`/api/music/playlists/${id}?revision=${list.revision}`,'DELETE');notifyPersonalChange();onBack();}
    catch(reason){setMessage((reason as Error).message);playlist.retry();}
    finally{setBusy(false);}
  }
  async function play(){
    if(!list)return;
    setBusy(true);setMessage('');
    try{
      const ids=list.items.map(item=>item.track_id);
      const byId=await resolveTracks(ids);
      const ordered=ids.flatMap(id=>byId.has(id)?[byId.get(id)!]:[]);
      if(ordered.some(canPlayTrack))player.play(ordered);
      else setMessage('No songs in this playlist are available for playback.');
    }catch(reason){setMessage((reason as Error).message);}
    finally{setBusy(false);}
  }
  return <section className="music-section">
    <Button variant="quiet" onClick={onBack}>All playlists</Button>
    <LoadError message={playlist.error} retry={playlist.retry}/>
    {playlist.busy&&!list&&<p role="status">Loading playlist…</p>}
    {list&&<>
      <header><div><h2 tabIndex={-1} data-music-detail-heading>{list.name}</h2><small>{trackCount(list.items.length)}</small></div>
        <div className="ui-actions">
          <Button variant="primary" disabled={busy||!list.items.length} onClick={()=>void play()}>Play playlist</Button>
          <Button disabled={busy} onClick={()=>setName(list.name)}>Rename</Button>
          <Button disabled={busy||playlist.busy} onClick={()=>void deletePlaylist()}>Delete playlist</Button>
        </div>
      </header>
      {name!==null&&<form className="music-edit-form" onSubmit={event=>{event.preventDefault();if(name.trim())void change(name.trim(),list.items);}}>
        <label>Playlist name<input autoFocus required maxLength={120} value={name} onChange={event=>setName(event.target.value)}/></label>
        <Button type="submit" disabled={busy||playlist.busy||!name.trim()}>Save name</Button><Button onClick={()=>setName(null)}>Cancel</Button>
      </form>}
      {!list.items.length&&<p>Choose Add to playlist from a song’s actions to add your first song.</p>}
      <LoadError message={tracks.error} retry={tracks.retry}/>
      {!tracks.values&&tracks.busy&&<p role="status">Loading songs…</p>}
      {tracks.values&&<Songs ordered start={start} rows={entries.map(entry=>({key:entry.id,track:tracks.values?.get(entry.track_id)}))}
        onInspect={onInspect} controls={key=>{
          const n=list.items.findIndex(item=>item.id===key);
          const label=`playlist entry ${n+1}`;
          return <><Button variant="quiet" aria-label={`Move ${label} up`} disabled={busy||playlist.busy||n===0} onClick={()=>editEntry(key,-1)}>↑</Button>
            <Button variant="quiet" aria-label={`Move ${label} down`} disabled={busy||playlist.busy||n===list.items.length-1} onClick={()=>editEntry(key,1)}>↓</Button>
            <Button variant="quiet" disabled={busy||playlist.busy} aria-label={`Remove ${label}`} onClick={()=>editEntry(key,0)}>Remove</Button></>;
        }}/>}
      <Paging offset={start} limit={PAGE} next={start+PAGE<list.items.length?start+PAGE:null} onChange={setOffset}/>
    </>}
    {message&&<p role="status">{message}</p>}
  </section>;
}

export function Playlists({onInspect,selected,onSelect}:{selected:string|null;onSelect:(id:string|null)=>void}&Inspect) {
  const revision=usePersonalRevision();
  const lists=useResource<{items:PlaylistSummary[]}>(selected?null:'/api/music/playlists',revision);
  const [name,setName]=useState('');
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  async function create(event:React.FormEvent) {
    event.preventDefault();if(!name.trim()||busy)return;
    setBusy(true);setError('');
    try{
      const id=crypto.randomUUID();
      await api(`/api/music/playlists/${id}`,'PUT',{name:name.trim(),revision:0,items:[]});
      setName('');onSelect(id);notifyPersonalChange();
    }catch(reason){setError((reason as Error).message);}
    finally{setBusy(false);}
  }
  if(selected)return <PlaylistDetail key={selected} id={selected} onBack={()=>onSelect(null)} revision={revision} onInspect={onInspect}/>;
  return <section className="music-section"><h2>Playlists</h2>
    <form className="music-edit-form" onSubmit={create}><label>Playlist name<input required maxLength={120} value={name} onChange={event=>setName(event.target.value)}/></label>
      <Button type="submit" disabled={busy||!name.trim()}>Create playlist</Button></form>
    <LoadError message={lists.error} retry={lists.retry}/>
    {error&&<p role="alert">{error}</p>}
    {lists.busy&&!lists.data&&<p role="status">Loading playlists…</p>}
    {lists.data?.items.length===0&&<p>You have no playlists yet.</p>}
    <ul className="music-collections">{lists.data?.items.map(list=><li key={list.id}>
      <Button variant="unstyled" className="music-collection" data-music-target={`playlist-${list.id}`} onClick={()=>onSelect(list.id)}><strong>{list.name}</strong><small>{trackCount(list.count)}</small></Button>
    </li>)}</ul>
  </section>;
}
