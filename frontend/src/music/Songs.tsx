import {useConfirmation} from '../../../packages/ui/src/confirm';
import React,{useEffect, useState} from 'react';
import {Button,Surface} from '../../../packages/ui/src/primitives';
import {api,canPlayTrack,resolveTracks,time,type Track} from './api';
import {usePlayer} from './Player';
import {Cover, LoadError,useBrowseControls} from './BrowseControls';
import {pageUrl,type Page,useResource} from './browseData';

export type Row = {key:string; track?:Track; note?:string};
type RowsProps = {
  rows:Row[];
  onInspect?:(id:string)=>void;
  ordered?:boolean;
  start?:number;
  controls?:(key:string)=>React.ReactNode;
  playPath?:string;
};

export function songRows(tracks:Track[]):Row[] {
  return tracks.map(track=>({key:track.track_id,track}));
}

export function useResolved(ids:string[], revision:number) {
  const signature=ids.join(',');
  const [attempt,setAttempt]=useState(0);
  const [result,setResult]=useState<{signature:string; values?:Map<string,Track>; busy:boolean; error?:string}>({signature:'',busy:true});
  useEffect(()=>{
    let active=true;
    const ids=signature?signature.split(','):[];
    setResult(old=>({signature,values:old.signature===signature?old.values:undefined,busy:true}));
    resolveTracks(ids).then(values=>{
      if(active)setResult({signature,values,busy:false});
    }).catch((reason:Error)=>{
      if(active)setResult(old=>({...old,busy:false,error:reason.message}));
    });
    return ()=>{active=false;};
  },[signature,revision,attempt]);
  return {...(result.signature===signature?result:{values:undefined,busy:true,error:undefined}),retry:()=>setAttempt(old=>old+1)};
}

export function Songs({rows,onInspect,ordered=false,start=0,controls,playPath}:RowsProps) {
  const player=usePlayer();
  const personal=useBrowseControls();
  const [message,setMessage]=useState('');
  const [opening,setOpening]=useState<string|null>(null);
  const [loading,setLoading]=useState(false);
  useEffect(()=>{
    function closeOutside(event:PointerEvent){
      const target=event.target;
      const menu=target instanceof Element?target.closest('.music-row-menu'):null;
      document.querySelectorAll<HTMLDetailsElement>('.music-row-menu[open]').forEach(open=>{
        if(open!==menu)open.removeAttribute('open');
      });
    }
    document.addEventListener('pointerdown',closeOutside);
    return()=>document.removeEventListener('pointerdown',closeOutside);
  },[]);
  async function playFrom(track:Track) {
    setLoading(true);setMessage('');
    try {
      let tracks=rows.flatMap(row=>row.track?[row.track]:[]);
      if(playPath) {
        tracks=[];
        const selectedOffset=start+rows.findIndex(row=>row.track?.track_id===track.track_id);
        let offset=selectedOffset;
        let wrapped=false;
        while(tracks.length<1000) {
          const remaining=wrapped?selectedOffset-offset:1000-tracks.length;
          if(remaining<=0)break;
          const page=await api<Page<Track>>(pageUrl(playPath,offset,Math.min(48,remaining,1000-tracks.length)));
          if(!page.items.length)break;
          tracks.push(...page.items);
          if(page.next_offset===null) {
            if(wrapped)break;
            wrapped=true;offset=0;
          } else if(page.next_offset<=offset) {
            throw new Error('The collection changed. Refresh it and try again.');
          } else offset=page.next_offset;
        }
        if(tracks[0]?.track_id!==track.track_id)throw new Error('The collection changed. Refresh it and try again.');
      } else {
        const selected=tracks.findIndex(item=>item.track_id===track.track_id);
        tracks=selected<0?[track]:[...tracks.slice(selected),...tracks.slice(0,selected)];
      }
      player.play(tracks);
    } catch(reason) {setMessage((reason as Error).message);}
    finally {setLoading(false);}
  }
  async function openVlc(track:Track) {
    setOpening(track.track_id);setMessage('');
    try{
      await api(`/api/music/tracks/${encodeURIComponent(track.track_id)}/open-vlc`,'POST');
      setMessage(`Opened ${track.title} in VLC.`);
    }catch(reason){setMessage((reason as Error).message);}
    finally{setOpening(null);}
  }
  const List=ordered?'ol':'ul';
  return <>
    {message&&<p role="status">{message}</p>}
    <List className="music-songs">
      {rows.map(({key,track,note},index)=>{
        const canPlay=!!track&&canPlayTrack(track);
        const unavailable=!track?.available?'File unavailable. Reconnect the drive and scan.'
          : !track.playable?track.reason:'This browser cannot play this audio format.';
        const starred=!!track&&!!personal.favorites?.includes(track.track_id);
        const vlc=!!track?.available&&personal.vlc;
        return <li key={key}>
          {ordered&&<span className="music-order">{start+index+1}</span>}
          <Cover id={track?.artwork_id} small/>
          <div className="music-song-title">
            {track?<>{onInspect?<Button variant="unstyled" data-music-target={`track-${key}`} className="music-title-button" onClick={()=>onInspect(track.track_id)}>{track.title}</Button>:<strong>{track.title}</strong>}
              <small>{track.artist} · {track.album}</small>
              {!canPlay&&<small>{unavailable}</small>}</>
              :<strong>Unavailable song</strong>}
            {note&&<small>{note}</small>}
          </div>
          {track&&<>
            <span className="music-time" aria-label="Time">Time {track.duration_ms==null?'—':time(Math.round(track.duration_ms/1000))}</span>
            <Button className="music-song-play" title={`Play ${track.title}`} aria-label={`Play ${track.title}`} disabled={!canPlay||loading} onClick={()=>void playFrom(track)}><svg aria-hidden="true" viewBox="0 0 24 24" width="20" height="20" fill="currentColor"><path d="M7 4.8c0-.75.82-1.2 1.46-.8l11.1 6.7a1.5 1.5 0 0 1 0 2.6l-11.1 6.7A.94.94 0 0 1 7 19.2z"/></svg></Button>
            <Button className="music-song-queue" title="Add to queue" aria-label={`Add ${track.title} to queue`} disabled={!canPlay} onClick={()=>player.add(track)}><svg aria-hidden="true" viewBox="0 0 24 24" width="22" height="22" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round"><path d="M3.5 5.5h16M3.5 10.5h16M3.5 15.5h9"/><path d="M18 14v7m-3.5-3.5h7"/></svg></Button>
            <details className="music-row-menu"><summary aria-label={`Queue actions for ${track.title}`}>•••</summary>
              <div className="music-row-actions">
                <Button disabled={!canPlay} onClick={()=>player.add(track,true)}>Play next</Button>
                {vlc&&<Button disabled={opening!==null} onClick={()=>void openVlc(track)}>Open in VLC</Button>}
                <Button disabled={!personal.favorites||!!personal.busyId} aria-pressed={starred} onClick={()=>void personal.favorite(track)}>{starred?'Remove from favorites':'Add to favorites'}</Button>
              </div>
            </details>
          </>}
          {controls&&<div className="music-entry-actions">{controls(key)}</div>}
        </li>;
      })}
    </List>
  </>;
}

type CatalogDetail = {path:string; source_url?:string|null; source_id?:string|null; license?:string|null; locate_available:boolean};
export function TrackDetail({id,onBack,revision}:{id:string;onBack:()=>void;revision:number}) {
  const confirmAction = useConfirmation();

  const detail=useResource<Track>(`/api/music/tracks/${encodeURIComponent(id)}`,revision);
  const track=detail.data;
  const catalog=useResource<CatalogDetail>(track?.catalog_id!=null?`/api/items/${track.catalog_id}`:null,revision);
  const [notice,setNotice]=useState('');
  async function locate() {
    if(!track||!(await confirmAction("Reveal in Finder", `Reveal “${track.title}” in Finder?`)))return;
    try{await api(`/api/music/tracks/${encodeURIComponent(track.track_id)}/locate`,'POST',{confirm:true});setNotice('Revealed in Finder.');}
    catch(reason){setNotice((reason as Error).message);}
  }
  return <Surface className="music-detail">
    <Button variant="quiet" onClick={onBack}>Back to collection</Button>
    {detail.busy&&!track&&<p role="status">Loading song…</p>}
    <LoadError message={detail.error} retry={detail.retry}/>
    {track&&<><h2 tabIndex={-1} data-music-detail-heading>{track.title}</h2>
      <Songs rows={songRows([track])}/>
      <dl className="music-facts">
        <dt>Album artist</dt><dd>{track.album_artist||track.artist}</dd>
        {track.disc_number!=null&&<><dt>Disc</dt><dd>{track.disc_number}</dd></>}
        {track.track_number!=null&&<><dt>Track</dt><dd>{track.track_number}</dd></>}
        {track.codec&&<><dt>Codec</dt><dd>{track.codec}</dd></>}
        <dt>File</dt><dd>{track.relative_path}</dd>
        {catalog.data&&<><dt>Source</dt><dd>{catalog.data.source_url||catalog.data.source_id||'Local file'}</dd>
          <dt>License</dt><dd>{catalog.data.license||'Unrecorded'}</dd></>}
      </dl>
      {track.available&&<Button onClick={()=>void locate()}>Locate in Finder</Button>}
      {track.catalog_id==null&&<p>Refresh the Library file index to view recorded provenance.</p>}
      <LoadError message={catalog.error} retry={catalog.retry}/>
      {notice&&<p role="status">{notice}</p>}
    </>}
  </Surface>;
}
