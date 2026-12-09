import {api, MusicApiError, resolveTracks, type Track} from './api';
import {useEffect, useRef, useState} from 'react';

export type Entry = {id:string;track:Track};
export type Transport = {
  queue:Entry[]; active_id:string|null; volume:number; muted:boolean; shuffle:boolean;
  repeat:'off'|'one'|'all'; order:string[]; previous:string[];
};
type Saved = Omit<Transport,'queue'> & {queue:{id:string;track_id:string}[];position:number};
type Record = {revision:number;history_revision:number;state:Saved|null;saved?:boolean};
export const initial:Transport={queue:[],active_id:null,volume:1,muted:false,shuffle:false,repeat:'off',order:[],previous:[]};
function missing(id:string):Track{
  return {relative_path:'',catalog_id:null,track_id:id,library_id:'',title:'Unavailable track',artist:'',artists:[],album:'',album_id:'',
    album_artist:'',disc_number:null,track_number:null,artwork_id:null,codec:'',added_at:0,duration_ms:null,mime:'',
    playable:false,available:false,reason:'Reconnect and scan to resolve this track.'};
}
export function randomized(ids:string[]){
  const copy=[...ids];
  for(let i=copy.length-1;i>0;i--){
    const j=Math.floor(Math.random()*(i+1));
    [copy[i],copy[j]]=[copy[j],copy[i]];
  }
  return copy;
}

export function useCheckpoints(model:Transport,position:React.RefObject<number>,
    restore:(model:Transport,seconds:number)=>void, report:(message:string)=>void, enabled=true){
  const latest=useRef(model);
  latest.current=model;
  const revision=useRef<number|null>(null),historyRevision=useRef(0),last=useRef('');
  const dirty=useRef(false),saving=useRef(false),blocked=useRef(false);
  const [ready,setReady]=useState(false);
  const callback=useRef(restore);callback.current=restore;
  useEffect(()=>{
    if(!enabled)return;
    let alive=true;
    async function load(){
      try{
        const record=await api<Record>('/api/music/playback');
        const state=record.state;
        const tracks=state?await resolveTracks(state.queue.map(e=>e.track_id)):new Map<string,Track>();
        if(!alive)return;
        revision.current=record.revision;historyRevision.current=record.history_revision;
        if(state&&!dirty.current){
          const queue=state.queue.map(e=>({id:e.id,track:tracks.get(e.track_id)??missing(e.track_id)}));
          callback.current({...state,queue},state.position);
        }
        setReady(true);
      }catch{if(alive)report('Saved playback is unavailable. Reconnect the SSD and reload to restore it.');}
    }
    void load();return ()=>{alive=false;};
  },[enabled]);
  async function flush(){
    if(!enabled||!dirty.current||saving.current||blocked.current||revision.current==null)return;
    const model=latest.current;
    const state:Saved={...model,queue:model.queue.map(e=>({id:e.id,track_id:e.track.track_id})),position:Math.max(0,position.current)};
    const serialized=JSON.stringify(state);
    if(last.current===serialized)return;
    saving.current=true;
    try{
      const saved=await api<Record>('/api/music/playback','PUT',{revision:revision.current,state});
      revision.current=saved.revision;
      if(saved.saved!==false)last.current=serialized;
    }catch(error){
      if(error instanceof MusicApiError&&error.status===409)blocked.current=true;
      report((error as Error).message);
    }finally{saving.current=false;}
  }
  useEffect(()=>{
    if(!ready)return;
    const timer=window.setTimeout(()=>void flush(),150);
    return ()=>clearTimeout(timer);
  },[ready,model]);
  useEffect(()=>{
    if(!enabled)return;
    const timer=window.setInterval(()=>void flush(),5000);
    function hide(){if(document.visibilityState==='hidden')void flush();}
    document.addEventListener('visibilitychange',hide);
    return ()=>{clearInterval(timer);document.removeEventListener('visibilitychange',hide);};
  },[enabled]);
  return {dirty,flush,historyRevision};
}
