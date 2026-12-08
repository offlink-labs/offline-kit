import React,{createContext,useContext,useEffect,useRef,useState} from 'react';
import {Button} from '../../../packages/ui/src/primitives';
import {api,MusicApiError,canPlayTrack as usable,time,type Track} from './api';
import {initial,randomized,useCheckpoints,type Entry,type Transport} from './playbackState';
import './music.css';
import './transport.css';

type Player={play:(tracks:Track[])=>void;add:(track:Track,next?:boolean)=>void;queue:Entry[];current:Entry|undefined;showQueue:boolean;setShowQueue:(show:boolean)=>void;select:(entry:Entry)=>void;remove:(id:string)=>void;move:(id:string,delta:number)=>void};
const Context=createContext<Player|null>(null);
export function usePlayer(){const player=useContext(Context);if(!player)throw new Error('Music provider missing');return player;}
const audioPath=(track:Track)=>`/api/music/tracks/${encodeURIComponent(track.track_id)}/audio`;

function PlayerIcon({name}:{name:'shuffle'|'repeat'|'repeat-one'|'volume'|'muted'|'queue'}){
  const common={viewBox:'0 0 24 24',width:22,height:22,fill:'none',stroke:'currentColor',strokeWidth:1.8,strokeLinecap:'round' as const,strokeLinejoin:'round' as const,'aria-hidden':true as const};
  const paths={
    shuffle:<><path d="m16 3 4 4-4 4"/><path d="M4 7h2.5c4.5 0 6.5 10 11 10H20"/><path d="m16 13 4 4-4 4"/><path d="M4 17h2.5c1.8 0 3.1-1.8 4.4-3.8M13.5 8.8C14.6 7.8 15.8 7 17.5 7H20"/></>,
    repeat:<><path d="m17 2 4 4-4 4"/><path d="M3 11V8a2 2 0 0 1 2-2h16M7 22l-4-4 4-4"/><path d="M21 13v3a2 2 0 0 1-2 2H3"/></>,
    'repeat-one':<><path d="m17 2 4 4-4 4"/><path d="M3 11V8a2 2 0 0 1 2-2h16M7 22l-4-4 4-4"/><path d="M21 13v3a2 2 0 0 1-2 2H3"/><path d="M11 10h2v5"/></>,
    volume:<><path d="M11 5 6 9H3v6h3l5 4z"/><path d="M15 9a5 5 0 0 1 0 6M18 6a9 9 0 0 1 0 12"/></>,
    muted:<><path d="M11 5 6 9H3v6h3l5 4z"/><path d="m16 9 5 6m0-6-5 6"/></>,
    queue:<><path d="M4 6h16M4 12h16M4 18h10"/><path d="M18 16v5m-2.5-2.5h5"/></>
  };
  return <svg {...common}>{paths[name]}</svg>;
}

export function MusicProvider({children,onOpen,enabled=true}:{enabled?:boolean;children:React.ReactNode;onOpen:(track?:string)=>void}){
  const audio=useRef<HTMLAudioElement>(null);
  const [model,setModel]=useState<Transport>(initial);
  const [position,setPosition]=useState(0),[duration,setDuration]=useState(0),[playing,setPlaying]=useState(false);
  const [error,setError]=useState(''),[showQueue,setShowQueue]=useState(false),[expanded,setExpanded]=useState(false);
  const [showVolume,setShowVolume]=useState(false);
  const volumeControl=useRef<HTMLDivElement>(null);
  const [favorites,setFavorites]=useState<string[]>([]);
  const failedEntries=useRef(new Set<string>());
  const seconds=useRef(0),resumeAt=useRef(0),attempt=useRef(0);
  const session=useRef({id:'',track:'',heard:0,last:0,clock:0,finished:false,pending:false,attempts:0,retryAt:0,threshold:30,historyRevision:0});
  const {queue,active_id,volume,muted,shuffle,repeat}=model;
  const current=queue.find(e=>e.id===active_id);
  function positionAt(value:number){seconds.current=value;setPosition(value);}
  const checkpoints=useCheckpoints(model,seconds,(saved,value)=>{
    setModel(saved);resumeAt.current=value;positionAt(value);
    const entry=saved.queue.find(e=>e.id===saved.active_id);
    if(entry&&usable(entry.track)&&audio.current)audio.current.src=audioPath(entry.track);
  },setError,enabled);
  function update(fn:(old:Transport)=>Transport){checkpoints.dirty.current=true;setModel(fn);}
  function seek(value:number){
    const node=audio.current;
    if(!node||!Number.isFinite(node.duration))return;
    node.currentTime=Math.max(0,Math.min(value,node.duration));positionAt(node.currentTime);
    session.current.clock=0;checkpoints.dirty.current=true;
  }
  function beginSession(track:Track){
    const threshold=track.duration_ms&&track.duration_ms>0?Math.min(30,track.duration_ms/2000):30;
    session.current={id:crypto.randomUUID(),track:track.track_id,heard:0,last:0,clock:0,
      finished:false,pending:false,attempts:0,retryAt:0,threshold,historyRevision:checkpoints.historyRevision.current};
  }
  function start(entry:Entry){
    const node=audio.current;if(!node||!usable(entry.track))return;
    const version=++attempt.current;
    update(old=>({...old,active_id:entry.id}));
    resumeAt.current=0;positionAt(0);setDuration(0);setError('');beginSession(entry.track);
    node.src=audioPath(entry.track);node.load();
    void node.play().catch(()=>{if(version===attempt.current)setError('Playback could not start. Reconnect the drive or choose another track.');});
  }
  function play(tracks:Track[]){
    if(tracks.length>1000){setError('The queue supports up to 1,000 songs. Choose a smaller collection.');return;}
    failedEntries.current.clear();
    const entries=tracks.map(track=>({id:crypto.randomUUID(),track}));
    const first=entries.find(e=>usable(e.track));if(!first){setError('No playable songs are available in this selection.');return;}
    update(old=>({...old,queue:entries,order:old.shuffle?[first.id,...randomized(entries.filter(e=>e!==first).map(e=>e.id))]:[],previous:[]}));
    start(first);
  }
  function add(track:Track,next=false){
    if(queue.length>=1000){setError('The queue is full. Remove a song before adding another.');return;}
    const entry={id:crypto.randomUUID(),track};
    function insert<T>(list:T[],index:number,item:T){return [...list.slice(0,index),item,...list.slice(index)];}
    update(old=>({...old,queue:insert(old.queue,next?old.queue.findIndex(e=>e.id===old.active_id)+1:old.queue.length,entry),
      order:old.shuffle?insert(old.order,next?old.order.indexOf(old.active_id||'')+1:old.order.length,entry.id):[]}));
  }
  function step(delta:1|-1,ended=false){
    if(delta===-1&&seconds.current>3){seek(0);return;}
    if(ended&&repeat==='one'&&current&&usable(current.track)){start(current);return;}
    const ordered=shuffle?model.order:queue.map(e=>e.id);
    if(delta===-1&&shuffle&&model.previous.length){
      const previous=[...model.previous];
      while(previous.length){
        const id=previous.pop();
        const entry=queue.find(e=>e.id===id&&usable(e.track));
        if(entry){update(old=>({...old,previous}));start(entry);return;}
      }
    }
    const byId=new Map(queue.map(e=>[e.id,e]));
    let i=ordered.indexOf(active_id||'');
    for(let count=0;count<ordered.length;count++){
      i+=delta;
      if(i<0||i>=ordered.length){if(repeat!=='all')break;i=(i+ordered.length)%ordered.length;}
      const entry=byId.get(ordered[i]);
      if(entry&&usable(entry.track)&&!failedEntries.current.has(entry.id)){
        if(shuffle&&active_id&&delta===1)update(old=>({...old,previous:[...old.previous,active_id].slice(-1000)}));
        start(entry);return;
      }
    }
    audio.current?.pause();
    if(!queue.some(e=>usable(e.track)))setError('No playable songs remain. Reconnect the SSD and scan your music.');
  }
  async function mediaError(){
    const node=audio.current;
    if(!current||!node?.getAttribute('src'))return;
    const version=attempt.current;
    setPlaying(false);
    try{
      const response=await fetch(audioPath(current.track),{method:'HEAD',cache:'no-store'});
      if(version!==attempt.current)return;
      if(response.ok||[404,409,415].includes(response.status)){
        failedEntries.current.add(current.id);
        setError(`Could not play ${current.track.title}. Check its file or open it in VLC.`);
        step(1);
        return;
      }
    }catch{/* Loss of the service or drive preserves the current selection. */}
    if(version===attempt.current)setError('Audio is unavailable. Reconnect the SSD and relaunch to resume.');
  }
  function toggle(){
    const node=audio.current;if(!node)return;
    if(!node.paused){node.pause();return;}
    if(!current){step(1);return;}
    if(!usable(current.track)){setError('This song is unavailable. Reconnect the drive and scan your music.');return;}
    if(node.error||!node.getAttribute('src')){failedEntries.current.delete(current.id);start(current);return;}
    if(!session.current.id||node.ended)beginSession(current.track);
    checkpoints.dirty.current=true;setError('');
    void node.play().catch(()=>setError('Playback is unavailable. Reconnect the drive, then retry.'));
  }
  function remove(id:string){
    if(id===active_id){
      ++attempt.current;audio.current?.pause();audio.current?.removeAttribute('src');audio.current?.load();
      positionAt(0);setDuration(0);resumeAt.current=0;
    }
    update(old=>({...old,queue:old.queue.filter(e=>e.id!==id),order:old.order.filter(key=>key!==id),
      previous:old.previous.filter(key=>key!==id),active_id:old.active_id===id?null:old.active_id}));
  }
  function closePlayer(){
    ++attempt.current;
    audio.current?.pause();
    audio.current?.removeAttribute('src');
    audio.current?.load();
    checkpoints.dirty.current=true;
    setModel(old=>({...old,queue:[],active_id:null,order:[],previous:[]}));
    positionAt(0);setDuration(0);resumeAt.current=0;
    setPlaying(false);setShowQueue(false);setExpanded(false);setShowVolume(false);setError('');
    failedEntries.current.clear();
    session.current.id='';
  }
  function move(id:string,delta:number){update(old=>{
    const from=old.queue.findIndex(e=>e.id===id),to=from+delta;
    if(from<0||to<0||to>=old.queue.length)return old;
    const copy=[...old.queue];[copy[from],copy[to]]=[copy[to],copy[from]];return {...old,queue:copy};
  });}
  async function refreshPersonal(){
    try{
      const [favorites,history]=await Promise.all([api<{items:string[]}>('/api/music/favorites'),api<{history_revision:number}>('/api/music/history?limit=1')]);
      setFavorites(favorites.items);checkpoints.historyRevision.current=history.history_revision;
    }catch{/* Playback remains available during a failed personal-library request. */}
  }
  useEffect(()=>{
    if(!enabled)return;
    void refreshPersonal();
    window.addEventListener('music-personal-changed',refreshPersonal);
    return ()=>window.removeEventListener('music-personal-changed',refreshPersonal);
  },[enabled]);
  async function favorite(){
    if(!current)return;
    try{await api('/api/music/favorites/'+current.track.track_id,'PUT',{favorite:!favorites.includes(current.track.track_id)});
      window.dispatchEvent(new Event('music-personal-changed'));
    }catch(error){setError((error as Error).message);}
  }
  function tick(){
    const node=audio.current;if(!node)return;
    positionAt(node.currentTime);
    const listen=session.current,now=performance.now();
    if(!node.paused&&!node.seeking&&listen.clock){
      const delta=node.currentTime-listen.last;
      if(delta>0&&delta<=(now-listen.clock)/1000+.25)listen.heard+=delta;
    }
    listen.clock=now;listen.last=node.currentTime;
    if(node.paused||node.seeking||!listen.id||listen.finished||listen.pending||listen.heard<listen.threshold||now<listen.retryAt)return;
    listen.pending=true;
    listen.attempts++;
    void api<{saved:boolean}>('/api/music/history','POST',{
      session_id:listen.id,track_id:listen.track,listened_seconds:listen.heard,history_revision:listen.historyRevision
    }).then(result=>{
      listen.finished=true;
      if(result.saved)window.dispatchEvent(new Event('music-personal-changed'));
    }).catch((error:Error)=>{
      const transient=error instanceof TypeError||(error instanceof MusicApiError&&
        (error.status>=500||error.status===408||error.status===429));
      if(transient&&listen.attempts<4){
        listen.retryAt=performance.now()+1000*2**(listen.attempts-1);
      }else{
        listen.finished=true;
        if(session.current===listen)setError(error.message);
      }
    }).finally(()=>{listen.pending=false;});
  }
  useEffect(()=>{if(audio.current){audio.current.volume=volume;audio.current.muted=muted;}},[volume,muted]);
  useEffect(()=>{
    if(!showVolume)return;
    function dismiss(event:PointerEvent){if(!volumeControl.current?.contains(event.target as Node))setShowVolume(false);}
    function escape(event:KeyboardEvent){if(event.key==='Escape')setShowVolume(false);}
    document.addEventListener('pointerdown',dismiss);
    document.addEventListener('keydown',escape);
    return()=>{document.removeEventListener('pointerdown',dismiss);document.removeEventListener('keydown',escape);};
  },[showVolume]);
  const actions=useRef({toggle,step,seek});actions.current={toggle,step,seek};
  useEffect(()=>{
    if(!('mediaSession' in navigator))return;
    const media=navigator.mediaSession;
    const handlers:Partial<Record<MediaSessionAction,MediaSessionActionHandler>>={
      play:()=>{if(audio.current?.paused)actions.current.toggle();},pause:()=>audio.current?.pause(),
      previoustrack:()=>actions.current.step(-1),nexttrack:()=>actions.current.step(1),
      seekto:e=>{if(e.seekTime!=null)actions.current.seek(e.seekTime);}
    };
    for(const action of Object.keys(handlers) as MediaSessionAction[]){
      try{media.setActionHandler(action,handlers[action]!);}catch{/* Optional platform action. */}
    }
    return ()=>{for(const action of Object.keys(handlers) as MediaSessionAction[]){try{media.setActionHandler(action,null);}catch{/* Optional platform action. */}}};
  },[]);
  useEffect(()=>{
    if(!('mediaSession' in navigator)||typeof MediaMetadata==='undefined')return;
    navigator.mediaSession.metadata=current?new MediaMetadata({title:current.track.title,artist:current.track.artist,album:current.track.album}):null;
    navigator.mediaSession.playbackState=current?(playing?'playing':'paused'):'none';
  },[current,playing]);
  return <Context.Provider value={{play,add,queue,current,showQueue,setShowQueue,select:start,remove,move}}>
    <div className={queue.length?'music-player-active':''}>{children}</div>
    <audio ref={audio} preload="metadata" onPlaying={()=>{setPlaying(true);session.current.clock=performance.now();session.current.last=audio.current?.currentTime||0;}}
      onPause={()=>{setPlaying(false);session.current.clock=0;void checkpoints.flush();}} onTimeUpdate={tick} onSeeking={()=>{session.current.clock=0;}}
      onLoadedMetadata={()=>{const node=audio.current;if(!node)return;const length=Number.isFinite(node.duration)?node.duration:0;setDuration(length);
        if(resumeAt.current&&length){node.currentTime=Math.min(resumeAt.current,length);resumeAt.current=0;}}}
      onEnded={()=>{setPlaying(false);step(1,true);}}
      onError={()=>void mediaError()}/>
    {enabled&&(!!queue.length||error)&&<section data-brand="offlink" className={`music-dock ${expanded?'is-expanded':''}`} aria-label="Music player">
      <Button variant="unstyled" className="music-now" onClick={()=>onOpen(current?.track.track_id)} aria-label={`Open Music: ${current?.track.title||'Queue'}`}>
        {current?.track.artwork_id?<img className="music-mini-art" alt="" src={'/api/music/artwork/'+current.track.artwork_id}/>:<span className="music-mini-art" aria-hidden="true">♪</span>}
        <span><strong>{current?.track.title||'Play queue'}</strong><small>{current?.track.artist}</small></span></Button>
      <div className="music-transport"><Button variant="quiet" aria-label="Previous song" onClick={()=>step(-1)}>⏮</Button><Button className="music-play" aria-label={playing?'Pause':'Play'} onClick={toggle}>{playing?'Ⅱ':'▶'}</Button><Button variant="quiet" aria-label="Next song" onClick={()=>step(1)}>⏭</Button></div>
      <div className="music-seek"><span>{time(position)}</span><input aria-label="Seek" type="range" min="0" max={duration} step="0.1" value={Math.min(position,duration)} disabled={!duration} onChange={e=>seek(Number(e.target.value))}/><span>{time(duration)}</span></div>
      <div className="music-extra-controls">
        <Button className="music-icon-control" title={shuffle?'Shuffle on':'Shuffle off'} aria-label={shuffle?'Shuffle on':'Shuffle off'} aria-pressed={shuffle} onClick={()=>update(old=>({...old,shuffle:!old.shuffle,previous:[],order:old.shuffle?[]:[...(old.active_id?[old.active_id]:[]),...randomized(old.queue.filter(e=>e.id!==old.active_id).map(e=>e.id))]}))}><PlayerIcon name="shuffle"/></Button>
        <Button className="music-icon-control" title={`Repeat ${repeat}`} aria-label={`Repeat ${repeat}`} onClick={()=>update(old=>({...old,repeat:old.repeat==='off'?'all':old.repeat==='all'?'one':'off'}))}><PlayerIcon name={repeat==='one'?'repeat-one':'repeat'}/>{repeat==='one'&&<span className="music-repeat-badge" aria-hidden="true">1</span>}</Button>
        <Button className="music-icon-control" disabled={!current} aria-label="Favorite current track" aria-pressed={!!current&&favorites.includes(current.track.track_id)} onClick={()=>void favorite()}>♥</Button>
        <div className="music-volume-control" ref={volumeControl}>
          <Button className="music-icon-control music-volume-toggle" title={showVolume?'Hide volume':'Show volume'} aria-label="Volume" aria-expanded={showVolume} aria-controls="music-volume-popover" onClick={()=>setShowVolume(value=>!value)}><PlayerIcon name="volume"/></Button>
          {showVolume&&<label id="music-volume-popover" className="music-volume"><span>Volume</span><input aria-label="Volume level" type="range" min="0" max="1" step="0.05" value={volume} onChange={e=>{const value=Number(e.target.value);update(old=>({...old,volume:value}));}}/></label>}
        </div>
        <Button className="music-icon-control music-mute-control" title={muted?'Unmute':'Mute'} aria-label={muted?'Unmute':'Mute'} aria-pressed={muted} onClick={()=>update(old=>({...old,muted:!old.muted}))}><PlayerIcon name="muted"/></Button>
      </div>
      <Button className="music-queue-toggle music-icon-control" title={showQueue?'Hide queue':'Show queue'} aria-label={showQueue?'Hide queue':'Show queue'} aria-pressed={showQueue} onClick={()=>{setShowQueue(!showQueue);onOpen();}}><PlayerIcon name="queue"/></Button>
      <Button variant="quiet" className="music-close" aria-label="Close player" onClick={closePlayer}>×</Button>
      <Button className="music-expand" aria-label={expanded?'Collapse player':'Expand player'} aria-expanded={expanded} onClick={()=>setExpanded(!expanded)}>{expanded?'⌄':'⌃'}</Button>
      {error&&<p role="alert" className="music-playback-error">{error} <Button onClick={()=>setError('')}>Dismiss</Button></p>}
    </section>}
  </Context.Provider>;
}
export function Queue(){const player=usePlayer();return <aside className="music-queue" aria-label="Play queue"><header><h2>Queue</h2><Button variant="quiet" aria-label="Close queue" onClick={()=>player.setShowQueue(false)}>×</Button></header>
  {!player.queue.length?<p>Play a song or add songs to your queue.</p>:<ol>{player.queue.map((entry,index)=><li key={entry.id} className={entry.id===player.current?.id?'is-current':''}>
    <Button disabled={!usable(entry.track)} onClick={()=>player.select(entry)}><strong>{entry.track.title}</strong><small>{entry.id===player.current?.id?'Now playing':entry.track.artist}</small></Button>
    <div><Button variant="quiet" aria-label={`Move ${entry.track.title} up`} disabled={index===0} onClick={()=>player.move(entry.id,-1)}>↑</Button><Button variant="quiet" aria-label={`Move ${entry.track.title} down`} disabled={index===player.queue.length-1} onClick={()=>player.move(entry.id,1)}>↓</Button><Button variant="quiet" aria-label={`Remove ${entry.track.title} from queue`} onClick={()=>player.remove(entry.id)}>×</Button></div>
  </li>)}</ol>}
</aside>;}
