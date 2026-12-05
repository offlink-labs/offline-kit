export type Track = {
  relative_path:string; catalog_id:number|null; track_id:string; library_id:string; title:string; artist:string; album:string; album_id:string;
  artists:string[]; album_artist:string; disc_number:number|null; track_number:number|null; artwork_id:string|null; codec:string; added_at:number;
  duration_ms:number|null; mime:string; playable:boolean; available:boolean; reason:string;
};
export type TrackPage = {items:Track[]; next_offset:number|null};
export type Scan = {id:string|null; state:string; done:number; errors:string[]; warnings?:string[]};
export async function api<T>(path:string, method='GET', body?:object):Promise<T> {
  const headers:Record<string,string>={};
  if(method!=='GET'){
    const session=await api<{csrf_token:string}>('/api/session');
    headers['X-CSRF-Token']=session.csrf_token;
  }
  if(body)headers['Content-Type']='application/json';
  const response=await fetch(path,{method,headers,body:JSON.stringify(body),cache:'no-store'});
  if(!response.ok){let detail='Music is unavailable. Reconnect the drive and relaunch Offline Kit if needed.';try{detail=(await response.json()).detail||detail;}catch{/* retain useful fallback */}throw new MusicApiError(response.status,typeof detail==='string'?detail:'The Music request was invalid.');}
  return response.json();
}
export function time(seconds:number){
  if(!Number.isFinite(seconds))return '—';
  const total=Math.max(0,Math.floor(seconds));
  const minutes=Math.floor(total/60), tail=String(total%60).padStart(2,'0');
  if(minutes<60)return `${minutes}:${tail}`;
  return `${Math.floor(minutes/60)}:${String(minutes%60).padStart(2,'0')}:${tail}`;
}

export class MusicApiError extends Error {
  constructor(public status:number, message:string){super(message);}
}
export async function resolveTracks(ids:string[]):Promise<Map<string,Track>> {
  const result=new Map<string,Track>();
  const unique=[...new Set(ids)];
  for(let offset=0;offset<unique.length;offset+=48){
    const params=new URLSearchParams({ids:unique.slice(offset,offset+48).join(',')});
    const page=await api<{items:Track[]}>(`/api/music/tracks/by-id?${params}`);
    for(const track of page.items)result.set(track.track_id,track);
  }
  return result;
}

export function canPlayTrack(track:Track){
  if(!track.available||!track.playable)return false;
  const audio=document.querySelector('audio');
  return !audio||audio.canPlayType(track.mime)!=='';
}
