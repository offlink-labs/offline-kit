import {Button} from '../../packages/ui/src/primitives';
import React, {useEffect, useRef, useState} from 'react';
import * as maplibregl from 'maplibre-gl';
import type {FeatureCollection} from 'geojson';
import type {Map as MapInstance, StyleSpecification} from 'maplibre-gl';
import {Protocol} from 'pmtiles';
import {layers, namedFlavor} from '@protomaps/basemaps';
import 'maplibre-gl/dist/maplibre-gl.css';
import './maps.css';
import {regionalMapError} from './mapErrors';
import {MapPerformance} from './mapPerformance';
import {shouldRefine,shouldLoadPreview,hasVisibleDetail} from './mapRequestPolicy';
import {waitForDetailFrame} from './mapRenderBarrier';
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url';

maplibregl.setWorkerUrl(workerUrl);
maplibregl.setWorkerCount(1);
type Status = {ready:boolean;detail?:string;recovery?:string;name?:string;edition?:string;max_zoom?:number;bytes?:number};
export default function Maps({regionId,onClose}:{regionId?:string;onClose?:()=>void}) {
  const container = useRef<HTMLDivElement>(null);

  const [attempt,setAttempt] = useState(0);
  const [status,setStatus] = useState<Status|null>(null);
  const [message,setMessage] = useState('Checking local map assets…');
  const [loaded,setLoaded] = useState(false);
  const [failed,setFailed] = useState(false);
  const [regionName,setRegionName] = useState('');
  const [regionalMessage,setRegionalMessage] = useState('');
  const [featureName,setFeatureName] = useState('');
  useEffect(()=>{
    const controller = new AbortController();
    const protocol = new Protocol();
    maplibregl.addProtocol('pmtiles', protocol.tile);
    if(container.current){
      container.current.dataset.regionalReady='false';
      container.current.dataset.mapIdle='false';
      container.current.dataset.mapPerformance='[]';
    }
    let map:MapInstance|undefined;
    let featureRequest:AbortController|undefined;
    let revision=0;
    let refreshTimer:ReturnType<typeof setTimeout>|undefined;
    let queryRunning=false, refreshPending=false;
    let hadError=false, motionStarted=0, frames=0;
    const timings=new MapPerformance();
    let renderedRevision=0, finalRevision=0, renderedSample=0;
    const publishTimings=()=>{
      if(!container.current)return;
      container.current.dataset.mapPerformance=JSON.stringify(timings.samples);
      // Optional Chromium estimate: scalar only, no geometry or forced GC.
      // This is JS heap, not total renderer/GPU memory; unsupported engines say so.
      const memory=(performance as Performance & {memory?:{usedJSHeapSize:number;totalJSHeapSize:number;jsHeapSizeLimit:number}}).memory;
      container.current.dataset.mapMemory=JSON.stringify(memory?{usedJSHeapSize:memory.usedJSHeapSize,totalJSHeapSize:memory.totalJSHeapSize,jsHeapSizeLimit:memory.jsHeapSizeLimit,scope:'Chromium JS heap estimate; excludes GPU/native allocations'}:{scope:'JS heap measurement unavailable'});
    };
    setFailed(false);setRegionName('');setRegionalMessage('');setFeatureName('');
    setStatus(null);setLoaded(false);setMessage('Checking local map assets…');
    fetch('/api/maps/status',{cache:'no-store',signal:controller.signal}).then(async response=>{
      if(!response.ok)throw new Error('Map service unavailable. Reconnect the SSD and retry.');
      const result:Status=await response.json();
      if(controller.signal.aborted)return;
      setStatus(result);
      if(!result.ready){setMessage(`${result.detail}. ${result.recovery}`);return;}
      let region:{name:string;center:[number,number];overview_tiles?:boolean}|undefined;
      if(regionId){
        const response=await fetch(`/api/maps/regions/${encodeURIComponent(regionId)}`,{cache:'no-store',signal:controller.signal});
        if(!response.ok){
          const error=await response.json().catch(()=>({detail:''}));
          throw new Error(regionalMapError(response.status,typeof error.detail==='string'?error.detail:''));
        }
        region=await response.json();
        if(controller.signal.aborted)return;
        setRegionName(region!.name);
      }
      const base=location.origin+'/api/maps/assets/';
      const style:StyleSpecification={version:8,glyphs:base+'fonts/{fontstack}/{range}.pbf',sprite:base+'sprites/v4/light',
        sources:{protomaps:{type:'vector',url:'pmtiles://'+base+'world.pmtiles',attribution:'© OpenStreetMap contributors · Protomaps · Natural Earth'}},
        layers:layers('protomaps',{...namedFlavor('light'),water:'#b8cece',earth:'#f2ecdd'},{lang:'en'}) as StyleSpecification['layers']};
      map = new maplibregl.Map({container:container.current!,style,center:region?.center||[0,20],zoom:region?15:1.3,minZoom:region?(region.overview_tiles?8:14):0,maxZoom:region?18:result.max_zoom!,
        fadeDuration:0,maxTileCacheSize:32,attributionControl:false,renderWorldCopies:false,
        transformRequest:(url)=>{
          const actual=url.startsWith('pmtiles://')?url.slice(10):url;
          const parsed=new URL(actual,location.origin);
          if(parsed.origin!==location.origin || !parsed.pathname.startsWith('/api/maps/assets/'))throw new Error('External map request blocked');
          return {url};
        }});
      map.addControl(new maplibregl.AttributionControl({compact:false}),'bottom-left');
      map.addControl(new maplibregl.NavigationControl({visualizePitch:false}),'top-right');
      map.getCanvas().setAttribute('aria-label',`${region?.name||'Offline world'} map. Use arrow keys to pan and plus or minus to zoom.`);
      if(regionId){
        const empty:FeatureCollection={type:'FeatureCollection',features:[]};
        type Detail=FeatureCollection&{limited:boolean;overview?:boolean;prepared?:boolean;tileToken?:string;serverMs?:number};
        // Metadata for the ONE displayed source only. Never retain a second
        // feature collection or an unbounded viewport/geometry cache.
        let displayed:{key:string;limited:boolean;overview?:boolean;prepared?:boolean;tileToken?:string;count:number;refined:boolean}|undefined;
        let lastMovingPreview:number|undefined;
        const viewKey=()=>{const b=map!.getBounds();return [b.getWest(),b.getSouth(),b.getEast(),b.getNorth(),map!.getZoom()].join(',');};
        timings.begin(performance.now(),map.getZoom(),'initial');publishTimings();
        const scheduleRefresh=()=>{
          clearTimeout(refreshTimer);
          refreshTimer=undefined;
          void refresh();
        };
        const refresh=async()=>{
          if(controller.signal.aborted)return;
          const moving=map!.isMoving(),now=performance.now();
          if(!shouldLoadPreview(moving,now,lastMovingPreview))return;
          if(queryRunning){refreshPending=true;return;}
          if(moving)lastMovingPreview=now;
          featureRequest?.abort();const request=new AbortController();featureRequest=request;
          const current=++revision;
          const sampleId=timings.current!.id;
          const key=viewKey();
          const source=map!.getSource('regional') as maplibregl.GeoJSONSource;
          const bounds=map!.getBounds();
          const west=Math.max(-180,bounds.getWest()),east=Math.min(180,bounds.getEast());
          const south=Math.max(-85,bounds.getSouth()),north=Math.min(85,bounds.getNorth());
          container.current!.dataset.regionalReady='false';
          setFeatureName('');
          const wide=!!region?.overview_tiles&&map!.getZoom()<14;
          if((!wide&&(map!.getZoom()<14 || east-west>.5 || north-south>.5)) || west>=east){
            setRegionalMessage('Regional zoom limit reached. Zoom in for more detail, or use Back to world overview.');
            return;
          }
          queryRunning=true;
          // Keep the last bounded result on screen until its replacement is ready.
          setRegionalMessage('Updating local regional detail…');
          try{
            const params=new URLSearchParams({west:String(west),east:String(east),south:String(south),north:String(north),zoom:String(map!.getZoom())});
            const fetchDetail=async()=>{
              const start=performance.now();timings.request(sampleId,start);
              const response=await fetch(`/api/maps/regions/${encodeURIComponent(regionId)}/features?${params}`,{cache:'no-store',signal:request.signal});
              if(!response.ok)throw new Error('Regional detail could not load. Zoom in or retry the map.');
              const payload:Detail&{unchanged?:boolean}=await response.json();
              timings.fetched(sampleId,performance.now()-start,payload.serverMs||0);
              return payload;
            };
            const apply=async(data:Detail)=>{
              const start=performance.now();displayed=undefined;await source.setData(data);
              if(request.signal.aborted||controller.signal.aborted||current!==revision)return false;
              timings.applied(sampleId,performance.now(),performance.now()-start);
              displayed={key,limited:data.limited,overview:data.overview,prepared:data.prepared,tileToken:data.tileToken,count:data.features.length,refined:!data.prepared};
              renderedRevision=current;renderedSample=sampleId;
              await waitForDetailFrame(map!,controller.signal);
              return !request.signal.aborted&&!controller.signal.aborted&&current===revision;
            };
            if(displayed?.key!==key){
              if(displayed?.tileToken)params.set('previous',displayed.tileToken);
              const data=await fetchDetail();
              if(request.signal.aborted||controller.signal.aborted||current!==revision)return;
              if(data.unchanged&&displayed&&data.tileToken===displayed.tileToken){
                displayed.key=key;displayed.refined=false;
                timings.applied(sampleId,performance.now(),0,true);
              }else if(!await apply(data))return;
            }else timings.applied(sampleId,performance.now(),0,true);
            renderedRevision=current;renderedSample=sampleId;map!.triggerRepaint();
            // A newer view always takes priority over refining this preview.
            // Keep one in-flight query; never abort transport then overlap work.
            if(shouldRefine(displayed,map!.isMoving(),refreshPending,key===viewKey())){
              params.set('prepared','false');params.delete('previous');
              const refined=await fetchDetail();
              if(request.signal.aborted||controller.signal.aborted||current!==revision)return;
              if(!await apply(refined))return;
            }
            if(current===revision)finalRevision=current;
            map!.triggerRepaint();
            const data=displayed!;
            setRegionalMessage(data.overview?`${regionId==='us-georgia'?'Atlanta':region?.name||'Regional'} metro overview · ${data.count?'simplified roads, water, green areas and places':'outside prepared metro coverage'}.${data.limited?' Some detail is omitted to stay within memory limits.':''}`:data.limited?'Showing partial detail. Zoom in to load a smaller area.':data.count?`${data.count} local features shown. Select a feature to inspect it.`:'No regional features in this area. Pan back into the downloaded region.');
          }catch(error){if(!request.signal.aborted&&!controller.signal.aborted&&current===revision){timings.fail();publishTimings();setRegionalMessage(error instanceof Error?error.message:'Regional detail unavailable.');}}
          finally{queryRunning=false;map?.triggerRepaint();if(refreshPending&&!controller.signal.aborted){refreshPending=false;clearTimeout(refreshTimer);refreshTimer=undefined;void refresh();}}
        };
        map.on('load',()=>{
          map!.addSource('regional',{type:'geojson',data:empty});
          map!.addLayer({id:'regional-areas',type:'fill',source:'regional',filter:['==',['geometry-type'],'Polygon'],paint:{'fill-color':['case',['==',['get','natural'],'land'],'#f2ecdd',['==',['get','coastal'],true],'#b8cece',['==',['get','natural'],'water'],'#86bdcd',['!=',['coalesce',['get','building'],''],''],'#c9b9a3','#c9d8b5'],'fill-opacity':['case',['==',['get','coastal'],true],1,.65],'fill-outline-color':['case',['==',['get','coastal'],true],'rgba(0,0,0,0)','#899980']}});
          map!.addLayer({id:'regional-roads',type:'line',source:'regional',filter:['==',['geometry-type'],'LineString'],paint:{'line-color':['case',['!=',['coalesce',['get','waterway'],''],''],'#4095b4',['match',['get','highway'],['motorway','trunk'],'#b87930',['primary','secondary'],'#ae8755',['case',['!=',['coalesce',['get','highway'],''],''],'#9b6b37','#89908a']]],'line-width':['interpolate',['linear'],['zoom'],8,['match',['get','highway'],['motorway','trunk'],1.5,0.7],13,['match',['get','highway'],['motorway','trunk'],3,['primary','secondary'],2,1],16,3,18,5]}});
          map!.addLayer({id:'regional-points',minzoom:15,type:'circle',source:'regional',filter:['==',['geometry-type'],'Point'],paint:{'circle-radius':4,'circle-color':'#244d42','circle-stroke-color':'#fff','circle-stroke-width':1}});
          map!.addLayer({id:'regional-road-labels',minzoom:10,type:'symbol',source:'regional',filter:['all',['==',['geometry-type'],'LineString'],['!=',['coalesce',['get','name'],''],'']],layout:{'symbol-placement':'line','text-field':['get','name'],'text-font':['Noto Sans Regular'],'text-size':11,'symbol-spacing':300,'text-padding':8},paint:{'text-color':'#66543a','text-halo-color':'#fff','text-halo-width':1.5}});
          map!.addLayer({id:'regional-place-labels',minzoom:8,maxzoom:16,type:'symbol',source:'regional',filter:['all',['!=',['coalesce',['get','name'],''],''],['!=',['coalesce',['get','place'],''],'']],layout:{'text-field':['get','name'],'text-font':['Noto Sans Regular'],'text-size':['interpolate',['linear'],['zoom'],8,12,14,15],'symbol-sort-key':['case',['==',['get','place'],'city'],0,['==',['get','place'],'town'],1,2],'text-padding':8},paint:{'text-color':'#34483c','text-halo-color':'#fff','text-halo-width':1.5}});
          map!.addLayer({id:'regional-area-labels',minzoom:11,maxzoom:16,type:'symbol',source:'regional',filter:['all',['==',['geometry-type'],'Polygon'],['!=',['coalesce',['get','name'],''],'']],layout:{'text-field':['get','name'],'text-font':['Noto Sans Regular'],'text-size':11,'text-padding':10},paint:{'text-color':'#405c4c','text-halo-color':'#fff','text-halo-width':1.5}});
          map!.addLayer({id:'regional-business-labels',minzoom:12,maxzoom:16,type:'symbol',source:'regional',filter:['all',['==',['geometry-type'],'Point'],['!=',['coalesce',['get','name'],''],''],['==',['coalesce',['get','place'],''],'']],layout:{'text-field':['get','name'],'text-font':['Noto Sans Regular'],'text-size':11,'text-padding':14},paint:{'text-color':'#34483c','text-halo-color':'#fff','text-halo-width':1.5}});
          map!.addLayer({id:'regional-labels',minzoom:16,type:'symbol',source:'regional',filter:['all',['!=',['get','name'],''],['!=',['geometry-type'],'LineString']],layout:{'text-field':['get','name'],'text-font':['Noto Sans Regular'],'text-size':12,'text-offset':[0,1.1]},paint:{'text-color':'#1b3029','text-halo-color':'#fff','text-halo-width':1.5}});
          map!.on('movestart',()=>{
            lastMovingPreview=undefined;
            timings.begin(performance.now(),map!.getZoom());publishTimings();
            // Let the bounded server query finish; invalidate its result rather
            // than aborting transport and starting overlapping server work.
            clearTimeout(refreshTimer);refreshTimer=undefined;refreshPending=false;++revision;
            container.current!.dataset.regionalReady='false';
          });
          // Throttle, rather than debounce, during a gesture. A single query
          // remains in flight and its bounded replacement uses the latest view.
          map!.on('move',()=>{
            if(refreshTimer)return;
            refreshTimer=setTimeout(()=>{refreshTimer=undefined;void refresh();},80);
          });
          map!.on('moveend',scheduleRefresh);
          map!.on('click',event=>{
            const feature=map!.queryRenderedFeatures(event.point,{layers:['regional-points','regional-roads','regional-areas']})[0];
            const props=feature?.properties;
            setFeatureName(props?`${props.name||'Unnamed feature'} · ${props.highway||props.waterway||props.natural||(props.building?'building':props.layer)}`:'');
          });
          void refresh();
        });
        // setData resolves after worker processing; observe a subsequent rendered
        // frame with loaded source tiles, rather than timing the HTTP response.
        map.on('render',()=>{
          if(renderedRevision!==revision||!map!.getSource('regional')||!map!.isSourceLoaded('regional'))return;
          if(timings.current?.state==='pending'&&timings.current.firstVisibleMs===null&&hasVisibleDetail(layers=>map!.queryRenderedFeatures({layers}))){
            timings.visible(renderedSample,performance.now());publishTimings();
          }
        });
        map.on('idle',()=>{
          if(finalRevision!==revision||renderedRevision!==revision||queryRunning||refreshPending||refreshTimer||map!.isMoving()||!map!.isSourceLoaded('regional'))return;
          timings.settle(renderedSample,performance.now(),map!.getZoom());publishTimings();
          if(container.current)container.current.dataset.regionalReady='true';
        });
      }
      map.on('movestart',()=>{motionStarted=performance.now();container.current!.dataset.mapIdle='false';});
      map.on('idle',()=>{
        if(hadError)return;
        setLoaded(true);setMessage('');
        const node=container.current!;node.dataset.mapIdle='true';node.dataset.mapFrame=String(++frames);node.dataset.mapZoom=String(map!.getZoom());
        if(motionStarted)node.dataset.mapSettleMs=String(performance.now()-motionStarted);
      });
      map.on('error',()=>{hadError=true;setLoaded(false);setMessage('Map could not load completely. Reconnect the SSD or restore the verified package, then retry.');});
      map.on('webglcontextlost',()=>{hadError=true;setLoaded(false);setMessage('Graphics context lost. Close other graphics-heavy apps and retry.');});
    }).catch(error=>{if(!controller.signal.aborted){setFailed(true);setLoaded(false);setMessage(error instanceof Error?error.message:'Map unavailable');}});
    return()=>{clearTimeout(refreshTimer);controller.abort();featureRequest?.abort();map?.remove();maplibregl.removeProtocol('pmtiles');};
  },[attempt,regionId]);
  return <section className="maps-panel" aria-label="Offline maps" id="offline-map-viewer">
    <div className="maps-heading"><div><h2>{regionId?regionName||'Regional map':'Worldwide overview'}</h2><p>{status?.edition||'Local map package'}</p></div><div className="maps-heading-actions">{regionId&&onClose&&<Button variant="pill" onClick={onClose}>Back to world overview</Button>}<Button variant="quiet" type="button" className="map-retry" aria-label="Retry map" title="Retry map" onClick={()=>setAttempt(x=>x+1)}><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true"><path d="M20 11a8 8 0 1 1-2.3-5.7M20 4v7h-7"/></svg></Button></div></div>
    {message&&<p role="status">{message}</p>}
    <div ref={container} className="map-canvas" hidden={!status?.ready||failed}/>
    {loaded&&<div className="map-ready-footer"><span className="map-ready-tag" role="status" data-map-ready="true">Ready offline</span></div>}
    {regionId&&<><p role="status">{regionalMessage}</p>{featureName&&<p role="status">{featureName}</p>}</>}
    <p className="map-attribution">© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap contributors</a> · <a href="https://protomaps.com" target="_blank" rel="noreferrer">Protomaps</a> · Natural Earth. OSM data: ODbL. Attribution links require internet.</p>
    {regionId&&<p>Regional features from your local GeoPackage. Detail is bounded to the visible area; dense areas may be partial. Place search and directions are not available.</p>}
  </section>;
}
