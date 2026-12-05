import React,{createContext, useContext, useEffect, useRef, useState} from 'react';
import {Button} from '../../../packages/ui/src/primitives';
import {Dropdown} from '../../../packages/ui/src/Dropdown';
import {api, type Track} from './api';
import {notifyPersonalChange, type Playlist, type PlaylistSummary, usePersonalRevision, useResource} from './browseData';

export function LoadError({message,retry}:{message?:string; retry:()=>void}) {
  return message ? <div className="music-error"><p role="alert">{message}</p><Button onClick={retry}>Retry</Button></div> : null;
}

export function Paging({offset,next,limit,onChange}:{offset:number; next:number|null; limit:number; onChange:(offset:number)=>void}) {
  if (!offset && next===null) return null;
  return <nav className="music-paging" aria-label="Result pages">
    <Button disabled={!offset} onClick={()=>onChange(Math.max(0,offset-limit))}>Previous page</Button>
    <span>Page {Math.floor(offset/limit)+1}</span>
    <Button disabled={next===null} onClick={()=>next!==null&&onChange(next)}>Next page</Button>
  </nav>;
}

export function Cover({id,small=false}:{id?:string|null;small?:boolean}) {
  const [failed,setFailed]=useState<string|null>(null);
  return <span className={small?'music-mini-art':'music-art'} aria-hidden="true">
    {id && failed!==id
      ? <img alt="" loading="lazy" src={`/api/music/artwork/${encodeURIComponent(id)}`} onError={()=>setFailed(id)}/>
      : '♪'}
  </span>;
}

type Controls = {
  favorites:string[]|undefined;
  vlc:boolean;
  busyId:string|null;
  favorite:(track:Track)=>Promise<void>;
  addToPlaylist:(track:Track)=>void;
};
const Context = createContext<Controls|null>(null);
export function useBrowseControls() {
  const value=useContext(Context);
  if (!value) throw new Error('Music browsing controls are unavailable.');
  return value;
}

function PlaylistPicker({track,onClose,onAdded}:{track:Track;onClose:()=>void;onAdded:(name:string)=>void}) {
  const dialog=useRef<HTMLDialogElement>(null);
  const [selected,setSelected]=useState('');
  const [name,setName]=useState('');
  const [busy,setBusy]=useState(false);
  const [error,setError]=useState('');
  const lists=useResource<{items:PlaylistSummary[]}>('/api/music/playlists',usePersonalRevision());
  useEffect(() => {
    const el=dialog.current;
    el?.showModal();
    return () => { el?.close(); };
  }, []);
  async function add(event:React.FormEvent) {
    event.preventDefault();
    if (busy || (!selected && !name.trim())) return;
    setBusy(true);setError('');
    try {
      const playlist:Playlist = selected
        ? await api(`/api/music/playlists/${encodeURIComponent(selected)}`)
        : {id:crypto.randomUUID(),name:name.trim(),revision:0,items:[]};
      const updated=await api<Playlist>(`/api/music/playlists/${playlist.id}`,'PUT',{
        name:playlist.name,revision:playlist.revision,
        items:[...playlist.items,{id:crypto.randomUUID(),track_id:track.track_id}]
      });
      notifyPersonalChange();
      onAdded(updated.name);
    } catch(reason) {
      setError((reason as Error).message);
      lists.retry();
    } finally { setBusy(false); }
  }
  return <dialog ref={dialog} className="music-dialog" aria-label="Add to playlist" onCancel={event=>{event.preventDefault();if(!busy)onClose();}}>
    <form onSubmit={add}>
      <h2>Add to playlist</h2><p>{track.title}</p>
      <LoadError message={lists.error} retry={lists.retry}/>
      <label>Playlist<Dropdown value={selected} onChange={event=>setSelected(event.target.value)}>
        <option value="">Create a playlist</option>
        {lists.data?.items.map(list=><option key={list.id} value={list.id}>{list.name}</option>)}
      </Dropdown></label>
      {!selected&&<label>Playlist name<input autoFocus required maxLength={120} value={name} onChange={event=>setName(event.target.value)}/></label>}
      {error&&<p role="alert">{error}</p>}
      <div className="ui-actions"><Button variant="primary" type="submit" busy={busy} disabled={!selected&&!name.trim()}>Add song</Button><Button disabled={busy} onClick={onClose}>Cancel</Button></div>
    </form>
  </dialog>;
}

export function BrowseControls({children}:{children:React.ReactNode}) {
  const revision=usePersonalRevision();
  const favorites=useResource<{items:string[]}>('/api/music/favorites',revision);
  const runtime=useResource<{apps:{id:string;available:boolean}[]}>('/api/runtime');
  const [busyId,setBusyId]=useState<string|null>(null);
  const [target,setTarget]=useState<Track|null>(null);
  const pickerTrigger=useRef<HTMLElement|null>(null);
  function addToPlaylist(track:Track){
    pickerTrigger.current=document.activeElement instanceof HTMLElement?document.activeElement:null;
    setTarget(track);
  }
  function closePicker(){
    setTarget(null);
    requestAnimationFrame(()=>{if(pickerTrigger.current?.isConnected)pickerTrigger.current.focus();});
  }
  const [message,setMessage]=useState('');
  const [changes,setChanges]=useState(false);
  async function favorite(track:Track) {
    if (!favorites.data || busyId || favorites.busy) return;
    setBusyId(track.track_id);
    try {
      const favorite=!favorites.data.items.includes(track.track_id);
      await api(`/api/music/favorites/${track.track_id}`,'PUT',{favorite});
      setMessage(favorite?`Added ${track.title} to favorites.`:`Removed ${track.title} from favorites.`);
      notifyPersonalChange();
    } catch(reason) {setMessage((reason as Error).message);}
    finally {setBusyId(null);}
  }
  useEffect(()=>{setChanges(false);},[message]);
  return <Context.Provider value={{favorites:favorites.data?.items,busyId:busyId??(favorites.busy?'loading':null),favorite,
    vlc:runtime.data?.apps.some(app=>app.id==='vlc'&&app.available)??false,addToPlaylist}}>
    {favorites.error&&<LoadError message={favorites.error} retry={favorites.retry}/>}
    {message&&!changes&&<div className="music-notice"><span role="status">{message}</span><Button variant="quiet" aria-label="Dismiss notification" onClick={()=>setChanges(true)}>×</Button></div>}
    {children}
    {target&&<PlaylistPicker track={target} onClose={closePicker} onAdded={name=>{closePicker();setMessage(`Added ${target.title} to ${name}.`);}}/>}
  </Context.Provider>;
}
