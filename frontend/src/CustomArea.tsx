import React, {useEffect, useRef, useState} from 'react';
import type {Map as MapInstance} from 'maplibre-gl';
import {Button} from '../../packages/ui/src/primitives';

type Estimate={token:string;bounds:number[];zoom:number;edition:string;count:number;transfer:number;required:number;free:number};
type Job={token:string;name:string;state:string;done:number;total:number;region?:string;error?:string};
type Props={map:MapInstance;frame:[number,number];resize:(value:[number,number])=>void;initialName:string;post:(path:string,body?:object)=>Promise<Response>;close:()=>void;view:(id:string)=>void};
const mb=(bytes:number)=>(bytes/1e6).toFixed(1)+' MB';
const base='/api/maps/custom/';
async function read<T>(response:Response):Promise<T>{
  const data=await response.json();
  if(!response.ok)throw new Error(data.detail||'Could not complete this step.');
  return data;
}

export default function CustomArea({map,frame,resize,initialName,post,close,view}:Props){
  const [name,setName]=useState(initialName);
  const [zoom,setZoom]=useState(13);
  const [bounds,setBounds]=useState<number[]>([]);
  const [extent,setExtent]=useState('');
  const [coords,setCoords]=useState('');
  const [quote,setQuote]=useState<Estimate>();
  const [job,setJob]=useState<Job>();
  const [error,setError]=useState('');
  const [busy,setBusy]=useState(false);
  const revision=useRef(0);
  const running=!!job&&['Queued','Downloading','Installing'].includes(job.state);
  const reset=()=>{revision.current++;setQuote(undefined);setError('')};
  useEffect(()=>{
    const update=()=>{
      reset();
      const {clientWidth:w,clientHeight:h}=map.getCanvas();
      const x=w*(100-frame[0])/200,y=h*(100-frame[1])/200;
      const sw=map.unproject([x,h-y]),ne=map.unproject([w-x,y]);
      setBounds([sw.lng,sw.lat,ne.lng,ne.lat].map(v=>Number(v.toFixed(7))));
      const c=map.getCenter();
      const width=(ne.lng-sw.lng)*111.32*Math.cos(c.lat*Math.PI/180);
      setExtent(width>0?width.toFixed(1)+' km wide × '+((ne.lat-sw.lat)*111.32).toFixed(1)+' km high':'Split this area at the date line');
      setCoords(c.lat.toFixed(5)+', '+c.lng.toFixed(5));
    };
    update();map.on('move',update);map.on('resize',update);
    return ()=>{map.off('move',update);map.off('resize',update)};
  },[map,frame]);
  useEffect(()=>{
    map.stop();map.setMaxZoom(16);
    map.dragRotate.disable();map.touchZoomRotate.disableRotation();
    map.jumpTo({bearing:0,pitch:0,zoom:initialName?12:map.getZoom()});
    return ()=>{map.dragRotate.enable();map.touchZoomRotate.enableRotation()};
  },[map]);
  useEffect(()=>{
    let active=true;
    const poll=async()=>{
      try{
        const data=await read<Job>(await fetch(base+'status',{cache:'no-store'}));
        if(active&&data.token&&(data.token===job?.token||['Queued','Downloading','Installing'].includes(data.state)))setJob(data);
      }catch{if(active)setError('Reconnect to Offline Kit to check the transfer.')}
    };
    if(!job)void poll();
    const timer=running?window.setInterval(poll,750):undefined;
    return ()=>{active=false;window.clearInterval(timer)};
  },[job?.token,running]);
  const check=async()=>{
    setBusy(true);setError('');setJob(undefined);const current=revision.current;
    try{
      const result=await read<Estimate>(await post(base+'estimate',{consent:true,bounds,zoom}));
      if(current===revision.current)setQuote(result);
      else setError('The selection moved. Check the new area again.');
    }catch(e){setError((e as Error).message)}finally{setBusy(false)}
  };
  const download=async()=>{
    setBusy(true);setError('');
    try{setJob(await read<Job>(await post(base+'download',{token:quote?.token,consent:true,name:name.trim()})))}
    catch(e){reset();setError((e as Error).message)}finally{setBusy(false)}
  };
  const go=()=>{
    const parts=coords.split(',').map(v=>v.trim());
    const [lat,lon]=parts.map(Number);
    if(parts.length!==2||parts.some(v=>!v)||!(Math.abs(lat)<=85.0511287&&Math.abs(lon)<=180)){
      setError('Enter latitude, longitude in decimal degrees.');return;
    }
    map.jumpTo({center:[lon,lat],zoom:Math.max(map.getZoom(),12),bearing:0,pitch:0});
  };
  const finished=job?.state==='Installed';
  return <section className="custom-area" aria-label="Custom area">
    <div className="maps-heading"><h3>{finished?'Installed and ready offline':'Download a custom area'}</h3>
      <Button variant="quiet" disabled={busy} onClick={close}>{running?'Hide':'Close'}</Button></div>
    {!running&&!finished&&<>
      <p>Pan and zoom to frame the area inside the green rectangle. The world overview is simplified. Street detail appears after installation.</p>
      <div className="area-size"><strong>{extent}</strong>
        <label>Width <input type="range" min="15" max="90" value={frame[0]} onChange={e=>resize([+e.target.value,frame[1]])}/></label>
        <label>Height <input type="range" min="15" max="90" value={frame[1]} onChange={e=>resize([frame[0],+e.target.value])}/></label>
      </div>
      <div className="area-fields">
        <label>Map name<input maxLength={72} value={name} placeholder="My area" onChange={e=>setName(e.target.value)}/></label>
        <label>Center (latitude, longitude)<input value={coords} onChange={e=>{reset();setCoords(e.target.value)}} onKeyDown={e=>{if(e.key==='Enter')go()}}/></label>
        <Button variant="quiet" onClick={go}>Center map</Button>
        <label>Detail<select value={zoom} onChange={e=>{reset();setZoom(Number(e.target.value))}}>
          <option value={10}>Overview · zoom 10</option><option value={13}>Streets · zoom 13</option><option value={15}>Buildings · zoom 15</option>
        </select></label>
      </div>
      {!quote?<><p>Checking size contacts Protomaps for the tile index. Requests can reveal the approximate area. Your map name stays on this device.</p>
        <Button disabled={busy||bounds.length!==4} onClick={check}>{busy?'Checking size…':'Check download size'}</Button></>:
        <div className="area-review"><strong>Protomaps · {quote.edition} · {quote.count} tiles</strong>
          <p>Download {mb(quote.transfer)} · Free space needed {mb(quote.required)} including the original, installed copy and reserve.</p>
          <p>© OpenStreetMap contributors (ODbL 1.0) · Protomaps · Natural Earth</p>
          {quote.free<quote.required?<p>Free up space on the SSD or select a smaller area.</p>:<>
            {!name.trim()&&<p>Give the area a name before downloading.</p>}
            <Button disabled={busy||!name.trim()} onClick={download}>Download and install</Button></>}
        </div>}
    </>}
    {job&&running&&<div role="status"><p>{job.state} · {job.name} · {mb(job.done)} of {mb(job.total)}</p>
      <progress value={job.done} max={job.total}/>{job.state!=='Installing'&&<Button variant="quiet" onClick={()=>post(base+'cancel',{token:job.token}).then(read).catch(e=>setError(e.message))}>Cancel transfer</Button>}</div>}
    {job&&finished&&<div role="status"><p>{job.name} · {mb(job.total)} downloaded · Original saved in maps/imports</p>
      <Button onClick={()=>view(job.region!)}>View map</Button></div>}
    {(error||job?.error)&&<p role="alert">{error||job?.error}</p>}
  </section>
}
