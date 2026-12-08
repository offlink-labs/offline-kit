import {Button} from '../../../packages/ui/src/primitives';
import React,{useState} from 'react';
import {api,canPlayTrack,time,type Track} from './api';
import {Cover,useBrowseControls} from './BrowseControls';
import {usePlayer} from './Player';

export function SearchTrackActions({track,tracks,onInspect,disabled=false}:{track:Track;tracks:Track[];onInspect:()=>void;disabled?:boolean}) {
  const player=usePlayer();
  const personal=useBrowseControls();
  const [busy,setBusy]=useState(false);
  const [notice,setNotice]=useState('');
  const playable=!disabled&&canPlayTrack(track);
  function play(){
    const available=tracks.filter(canPlayTrack);
    const index=available.findIndex(item=>item.track_id===track.track_id);
    player.play(index<0?[track]:[...available.slice(index),...available.slice(0,index)]);
  }
  async function openVlc(){
    setBusy(true);setNotice('');
    try{await api(`/api/music/tracks/${encodeURIComponent(track.track_id)}/open-vlc`,'POST');setNotice(`Opened ${track.title} in VLC.`);}
    catch(reason){setNotice((reason as Error).message);}
    finally{setBusy(false);}
  }
  return <div className="search-track-actions" onClick={event=>event.stopPropagation()}>
    <Button variant="primary" className="catalog-open" aria-label={`Play ${track.title}`} disabled={!playable} onClick={play}>▶ Play</Button>
    <Button variant="secondary" title="Add to queue" aria-label={`Add ${track.title} to queue`} disabled={!playable} onClick={()=>player.add(track)}><svg aria-hidden="true" viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M3.5 5.5h16M3.5 10.5h16M3.5 15.5h9"/><path d="M18 14v7m-3.5-3.5h7"/></svg></Button>
    <details className="music-row-menu"><summary aria-label={`More actions for ${track.title}`}>•••</summary><div className="music-row-actions">
      <Button disabled={!playable} onClick={()=>player.add(track,true)}>Play next</Button>
      {personal.vlc&&<Button disabled={disabled||busy||!track.available} onClick={()=>void openVlc()}>Open in VLC</Button>}
      <Button disabled={disabled||!personal.favorites||!!personal.busyId} aria-pressed={personal.favorites?.includes(track.track_id)||false} onClick={()=>void personal.favorite(track)}>{personal.favorites?.includes(track.track_id)?'Remove from favorites':'Add to favorites'}</Button>
      <Button onClick={onInspect}>Details</Button>
    </div></details>
    {notice&&<p className="search-track-notice" role="status">{notice}</p>}
  </div>;
}

export function SearchTrackRow({track,tracks,onInspect,disabled}:{track:Track;tracks:Track[];onInspect:()=>void;disabled:boolean}) {
  const unavailable=!track.available?'File unavailable. Reconnect the drive and scan.':!canPlayTrack(track)?track.reason||'This browser cannot play this format. Open in VLC.':'';
  return <article className="search-result search-track">
    <Cover id={track.artwork_id} small/>
    <div className="result-copy"><h2><Button onClick={onInspect}>{track.title}</Button></h2><p>{track.artist} · {track.album}{track.duration_ms!=null?` · ${time(track.duration_ms/1000)}`:''}</p>{unavailable&&<p>{unavailable}</p>}</div>
    <span className="search-type search-type-music">Music</span>
    <SearchTrackActions track={track} tracks={tracks} onInspect={onInspect} disabled={disabled}/>
  </article>;
}
