import {useEffect, useState} from 'react';
import {api} from './api';

export type Page<T> = {items:T[]; next_offset:number|null};
export type Album = {album_id:string; album:string; album_artist:string; artwork_id:string|null; track_count:number};
export type Artist = {artist_id:string; artist:string; artwork_id:string|null; track_count:number};
export type PlaylistSummary = {id:string; name:string; revision:number; count:number};
export type PlaylistEntry = {id:string; track_id:string};
export type Playlist = {id:string; name:string; revision:number; items:PlaylistEntry[]};
export type HistoryEntry = {session_id:string; track_id:string; played_at:string};

export const personalChange = 'music-personal-changed';
export function notifyPersonalChange() {
  window.dispatchEvent(new Event(personalChange));
}

export function usePersonalRevision() {
  const [revision, setRevision] = useState(0);
  useEffect(() => {
    const refresh = () => setRevision(previous => previous + 1);
    window.addEventListener(personalChange, refresh);
    return () => window.removeEventListener(personalChange, refresh);
  }, []);
  return revision;
}

// Refreshing the same URL preserves its last good result when the drive disconnects.
export function useResource<T>(path:string|null, revision=0) {
  const [attempt, setAttempt] = useState(0);
  const [result, setResult] = useState<{path:string|null; data?:T; error?:string; busy:boolean}>({path:null, busy:false});
  useEffect(() => {
    if (!path) return;
    let active = true;
    setResult(old => ({path, data:old.path===path ? old.data : undefined, busy:true}));
    api<T>(path).then(data => {
      if (active) setResult({path, data, busy:false});
    }).catch((error:Error) => {
      if (active) setResult(old => ({...old, error:error.message, busy:false}));
    });
    return () => { active = false; };
  }, [path, revision, attempt]);
  const samePath = path!==null && result.path===path;
  return {
    data:samePath ? result.data : undefined,
    error:samePath ? result.error : undefined,
    busy:path!==null && (!samePath || result.busy),
    retry:() => setAttempt(n => n + 1)
  };
}

export function pageUrl(path:string, offset:number, limit:number) {
  return `${path}${path.includes('?')?'&':'?'}offset=${offset}&limit=${limit}`;
}

export async function allPages<T>(path:string) {
  const items:T[] = [];
  let offset:number|null = 0;
  while (offset !== null) {
    const page:Page<T> = await api(pageUrl(path,offset,48));
    items.push(...page.items);
    if (page.next_offset!==null && (page.next_offset<=offset || page.next_offset>10000)) {
      throw new Error('The collection changed. Refresh it and try again.');
    }
    offset=page.next_offset;
  }
  return items;
}

export function trackCount(count:number) {
  return `${count} ${count===1?'song':'songs'}`;
}

// Keep a small, in-memory page history so returning from a song preserves its list position.
const offsets=new Map<string,number>();
export function useBrowsePage(path:string):[number,(page:number)=>void] {
  const [offset,setOffset]=useState(()=>offsets.get(path)??0);
  function select(page:number){
    offsets.delete(path);
    if(page){
      offsets.set(path,page);
      const oldest=offsets.keys().next().value;
      if(offsets.size>32&&oldest!==undefined)offsets.delete(oldest);
    }
    setOffset(page);
  }
  return [offset,select];
}
