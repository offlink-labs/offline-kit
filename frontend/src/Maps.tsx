import CustomArea from './CustomArea';
import {useConfirmation} from '../../packages/ui/src/confirm';
import {Button, SearchForm, SearchInput} from '../../packages/ui/src/primitives';
import {Icon} from './Home';
import RegionalMap from './RegionalMap';
import {MapSourceBrowser, installationPreview} from './MapSourceBrowser';
import React, {useEffect, useRef, useState} from 'react';
import * as maplibregl from 'maplibre-gl';
import type {Map as MapInstance, StyleSpecification, ExpressionSpecification} from 'maplibre-gl';
import {FetchSource, PMTiles, Protocol} from 'pmtiles';
import {SharedArchiveSource} from './sharedArchiveSource';
import {layers, namedFlavor} from '@protomaps/basemaps';
import 'maplibre-gl/dist/maplibre-gl.css';
import './maps.css';
import {composeRegionalLayers} from './mapLayers';
import workerUrl from 'maplibre-gl/dist/maplibre-gl-worker.mjs?worker&url';

maplibregl.setWorkerUrl(workerUrl);
maplibregl.setWorkerCount(1);
type Status = {ready:boolean;detail?:string;recovery?:string;name?:string;edition?:string;max_zoom?:number;bytes?:number};
type Region = {id:string;name:string;edition:string;source_snapshot_date:string;bounds:number[];min_zoom:number;max_zoom:number;bytes:number;disk_required_bytes:number;license:string;attribution:string;renderer_profile?:'protomaps'|'shortbread';installed:boolean;installed_edition?:string;verification_state:string};
type RegionTransfer = {job_id:string;package_id:string;state:string;bytes_done:number;bytes_total:number;error:string|null;detail?:string};
type LocalDownload = {id:string;artifact_id:string;edition:string;name:string;format:string;source_snapshot_date:string|null;bytes:number;file_bytes:number;sha256:string;license:string;attribution:string;source_page:string;path:string;state:'downloaded'|'changed'|'missing';installable:boolean;renderer_profile?:'protomaps'|'shortbread'|null;inner_bytes?:number|null};
type LocalMapFile = {path:string;name:string;format:string;bytes:number;category:'download'|'import'|'package'|'local'};
type LocalGeoPackage = {id:string;name:string;edition:string;path:string;bytes:number;sha256:string;license:string;attribution:string;source_page:string;source_snapshot_date:string|null;state:'downloaded'|'installed'|'missing';installed:boolean};
type MapSourceRow = {key:string;name:string;format:string;bytes:number;path:string;kind:'download'|'file'|'installed'|'geopackage';edition?:string;regionId?:string;state?:'downloaded'|'changed'|'missing';sourcePage?:string;license?:string;snapshot?:string|null;download?:LocalDownload;geopackage?:LocalGeoPackage};
type MapGroup = {key:string;name:string;sources:MapSourceRow[];statuses:Set<'Downloaded'|'Installed'|'Available Offline'|'Download changed'|'Download missing'>;regions:Region[];geopackages:LocalGeoPackage[]};
type MapImport = {path:string;id?:string;edition?:string;state:'valid'|'conflict'|'rejected';errors:string[];metadata?:{name:string;source_snapshot_date:string;bytes:number;sha256:string;license:string;attribution:string;bounds:number[];min_zoom:number;max_zoom:number;renderer_profile?:'protomaps'|'shortbread'}};
type ImportScan = {imports:MapImport[];scanned_count:number;bytes_scanned:number;truncated:boolean};
type PlaceResult = {id:string;kind:string;name:string;country:string;admin1:string;lon:number;lat:number;match:string};
type SearchStatus = {ready:boolean;state?:string;source_snapshot_date?:string;latest_source_snapshot_date?:string;detail?:string;scope:string;edition?:string;record_count?:number;coverage?:string;attribution?:string};
type NamedPointIndex = {bundled_fixture?:boolean;region:string;name:string;state:string;edition:string;base_edition:string;base_compatible?:boolean;selected_edition?:string;latest_source_snapshot_date?:string;record_count:number;coverage:string;attribution:string;license:string;bytes:number;disk_required_bytes:number;sha256:string;content_classes:string[];source_snapshot_date?:string;recovery?:string|null;reviewed_updates?:{edition:string;source_snapshot_date?:string;sha256:string;bytes:number;license:string}[]};
async function postMapChange(path:string, body?:object) {
  const sessionResponse=await fetch('/api/session',{cache:'no-store'});
  if(!sessionResponse.ok)throw new Error('Local write confirmation is unavailable. Sign in again and retry.');
  const session=await sessionResponse.json();
  return fetch(path,{method:'POST',cache:'no-store',
    headers:{'Content-Type':'application/json','X-CSRF-Token':session.csrf_token},
    body:body!==undefined?JSON.stringify(body):undefined});
}
function mapGroupName(value:string) {
  return value.replace(/\.(?:osm\.)?(?:pmtiles|mbtiles|gpkg|geojson|json|pbf|shp|kml|kmz|tiff?|zip)$/i,'')
    .replace(/^[a-z]{2}[-_]/i,'').replace(/[-_](?:latest|regional|map)$/i,'').replace(/[-_]+/g,' ').trim();
}
function mapGroupKey(value:string) { return mapGroupName(value).toLocaleLowerCase().replace(/[^\p{L}\p{N}]+/gu,' ').trim(); }
function mapGroupLabel(value:string) { return mapGroupName(value).replace(/\b\p{L}/gu,letter=>letter.toLocaleUpperCase()); }
function mapFileSize(bytes:number) { return bytes>=1_000_000_000?`${(bytes/1_000_000_000).toFixed(2)} GB`:`${(bytes/1_000_000).toFixed(1)} MB`; }
function shortbreadLayers(source:string):StyleSpecification['layers'] {
  return [
    {id:'shortbread-land',type:'fill',source,'source-layer':'land',paint:{'fill-color':'#f2ecdd'}},
    {id:'shortbread-water',type:'fill',source,'source-layer':'water_polygons',paint:{'fill-color':'#b8cece'}},
    {id:'shortbread-sites',type:'fill',source,'source-layer':'sites',paint:{'fill-color':'#e5dfcf','fill-opacity':0.65}},
    {id:'shortbread-street-polygons',type:'fill',source,'source-layer':'street_polygons',paint:{'fill-color':'#faf8f2'}},
    {id:'shortbread-boundaries',type:'line',source,'source-layer':'boundaries',paint:{'line-color':'#b7a996','line-width':1}},
    {id:'shortbread-water-lines',type:'line',source,'source-layer':'water_lines',paint:{'line-color':'#9cb9bf','line-width':1.2}},
    {id:'shortbread-streets',type:'line',source,'source-layer':'streets',paint:{'line-color':'#d0c8b7','line-width':['interpolate',['linear'],['zoom'],8,0.5,14,2]}},
    {id:'shortbread-buildings',type:'fill',source,'source-layer':'buildings',minzoom:13,paint:{'fill-color':'#ddd5c5','fill-outline-color':'#c9beaa'}},
    ...(['place_labels','street_labels','street_labels_points','pois','water_polygons_labels'] as const).map(sourceLayer=>({
      id:`shortbread-label-${sourceLayer}`,type:'symbol' as const,source,'source-layer':sourceLayer,
      layout:{'text-field':['coalesce',['get','name:en'],['get','name']] as ExpressionSpecification, 'text-font':['Noto Sans Regular'],'text-size':12,'text-max-width':9},
      paint:{'text-color':'#343833','text-halo-color':'#f8f5ec','text-halo-width':1.2},
    })),
  ];
}
function canSearchIndex(index: NamedPointIndex) {
  return index.state === 'verified' || index.state === 'stale';
}

function newerSearchEditions(index: NamedPointIndex) {
  // The catalog lists each region's reviewed updates in release order.
  const updates = index.reviewed_updates || [];
  const currentPosition = updates.findIndex(update => update.edition === index.edition);
  return updates.filter((update, position) => position > currentPosition || (
    index.state === 'stale' && update.source_snapshot_date && index.source_snapshot_date &&
    update.source_snapshot_date > index.source_snapshot_date
  ));
}

export function OverviewMaps({onFiles,initialQuery='',initialRegion}:{onFiles?:()=>void;initialQuery?:string;initialRegion?:string}) {
  const confirmAction = useConfirmation();

  const [manager,setManager] = useState<'find'|'regions'|'search'|'imports'|null>(null);
  const [regionQuery,setRegionQuery] = useState('');
  const managerHeading = useRef<HTMLHeadingElement>(null);
  const managerTrigger = useRef<HTMLElement|null>(null);
  const openManager = (section: 'find'|'regions'|'search'|'imports') => { managerTrigger.current=document.activeElement as HTMLElement; setManager(section); };
  const closeManager = () => { setManager(null); managerTrigger.current?.focus(); };
  useEffect(()=>{ if(manager) managerHeading.current?.focus(); },[manager]);
  const container = useRef<HTMLDivElement>(null);
  const [frame,setFrame]=useState<[number,number]>([64,60]);
  const [custom,setCustom]=useState(false);
  const mapRef = useRef<MapInstance|null>(null);
  const [attempt,setAttempt] = useState(0);
  const [status,setStatus] = useState<Status|null>(null);
  const [mapFailed,setMapFailed] = useState(false);
  const [message,setMessage] = useState('Checking local map assets…');
  const [loaded,setLoaded] = useState(false);
  const [outsideCoverage,setOutsideCoverage] = useState(false);
  const [regionsReady,setRegionsReady] = useState(false);
  const [regions,setRegions] = useState<Region[]>([]);
  const [localDownloads,setLocalDownloads] = useState<LocalDownload[]>([]);
  const [localDownloadsMessage,setLocalDownloadsMessage] = useState('');
  const [localGeoPackages,setLocalGeoPackages] = useState<LocalGeoPackage[]>([]);
  const [activeGeoPackage,setActiveGeoPackage] = useState<string|null>(null);
  const [localMapFiles,setLocalMapFiles] = useState<LocalMapFile[]>([]);
  const [localMapFilesMessage,setLocalMapFilesMessage] = useState('');
  const [regionMessage,setRegionMessage] = useState('');
  const [regionBusy,setRegionBusy] = useState<string|null>(null);
  const [regionTransfer,setRegionTransfer] = useState<RegionTransfer|null>(null);
  const [activeRegion,setActiveRegion] = useState<string|null>(initialRegion??null);
  const [importScan,setImportScan] = useState<ImportScan|null>(null);
  const [importBusy,setImportBusy] = useState(false);
  const [importInstallId,setImportInstallId] = useState<string|null>(null);
  const [importMessage,setImportMessage] = useState('');
  const [searchStatus,setSearchStatus] = useState<SearchStatus|null>(null);
  const [namedPointIndexes,setNamedPointIndexes] = useState<NamedPointIndex[]>([]);
  const [indexBusy,setIndexBusy] = useState<string|null>(null);
  const searchScopeRef = useRef<HTMLDivElement>(null);
  const [downloadQuery,setDownloadQuery] = useState('');
  const [searchScope,setSearchScope] = useState('global');
  const [searchOpen,setSearchOpen] = useState(false);
  const [searchBusy,setSearchBusy] = useState(false);
  const searchRevision=useRef(0);
  const [manageLocation,setManageLocation]=useState('');
  const [searchQuery,setSearchQuery] = useState(initialQuery);
  const [searchResults,setSearchResults] = useState<PlaceResult[]>([]);
  const [searchMessage,setSearchMessage] = useState('');
  const [selectedPlace,setSelectedPlace] = useState<PlaceResult|null>(null);
  useEffect(()=>{fetch('/api/maps/search/status',{cache:'no-store'}).then(r=>r.json()).then(setSearchStatus).catch(()=>setSearchStatus({ready:false,scope:'cities and countries',detail:'Local search service unavailable'}));},[]);
  const refreshSearchIndexes=()=>fetch('/api/maps/search/regions',{cache:'no-store'}).then(r=>r.json()).then(data=>setNamedPointIndexes(data.indexes||[])).catch(()=>setNamedPointIndexes([]));
  useEffect(()=>{refreshSearchIndexes();},[]);
  // The reviewed Lisbon address package includes the named-point base. Keep
  // older installations manageable, without advertising two overlapping installs.
  const hasLisbonCombined = namedPointIndexes.some(index=>index.region==='pt-lisbon-addresses');
  const isLegacySearchIndex = (index:NamedPointIndex) => hasLisbonCombined && index.region==='pt-lisbon';
  const searchIndexName = (index:NamedPointIndex) => index.region==='pt-lisbon-addresses'?'Lisbon places and addresses':index.name||index.region;
  const changeSearchIndex=async(index:NamedPointIndex,action:'install'|'remove'|'update'|'rollback',candidate?:{edition:string;sha256:string;bytes:number;license:string})=>{
    const verb={install:'Install',remove:'Remove',update:'Update',rollback:'Roll back'}[action];
    const edition=action==='update'?candidate?.edition:index.edition;
    const hash=action==='update'?candidate?.sha256:index.sha256;
    const bytes=action==='update'?candidate?.bytes:index.bytes;
    if(action==='update'&&!candidate)return;
    const source=index.bundled_fixture?'Bundled synthetic data. No download required.':action==='install'||action==='update'?`Place the reviewed index at maps/imports/places-index/${index.region}/${edition}/places.sqlite first. The import source and previous edition will be preserved.\nExpected SHA-256: ${hash}\n`:'';
    if(!(await confirmAction(verb, `${verb} ${index.region} index (${((bytes||0)/1e6).toFixed(1)} MB)?\n${source}Free space required: ${(((bytes||0)+20*1024*1024)/1e6).toFixed(1)} MB.\nLicense: ${candidate?.license||index.license}. ${index.attribution}.`, action==='remove')))return;
    const trigger = document.activeElement;
    setIndexBusy(index.region);
    try{
      const response=await postMapChange(`/api/maps/search/regions/${encodeURIComponent(index.region)}/${action}`,{consent:true,edition,sha256:hash});
      const data=await response.json();if(!response.ok)throw new Error(data.detail||`${verb} failed`);
      if(searchScope===index.region){setSearchResults([]);setSelectedPlace(null);if(action==='remove')setSearchScope('global');}
      setSearchMessage(`${index.region} index ${action==='rollback'?'rolled back':action==='remove'?'removed':action==='update'?'updated':'installed'}; previous edition and import source preserved where applicable.`);
      await refreshSearchIndexes();
      if ((action==='update'||action==='rollback') && (document.activeElement===trigger||document.activeElement===document.body)) {
        if (searchScopeRef.current?.getClientRects().length) searchScopeRef.current.focus();
      }
    }catch(e){setSearchMessage(e instanceof Error?e.message:`${verb} failed`);}
    finally{setIndexBusy(null);}
  };
  const searchPlaces=async(event:React.FormEvent)=>{
    event.preventDefault();const query=searchQuery.trim();if(!query)return;
    const revision=++searchRevision.current;
    setSearchOpen(true);setDownloadQuery(query);setSearchResults([]);setSelectedPlace(null);setSearchBusy(true);setSearchMessage('');
    const endpoints=[...(searchStatus?.ready?['/api/maps/search']:[]),...namedPointIndexes.filter(index=>canSearchIndex(index)&&!index.bundled_fixture&&!isLegacySearchIndex(index)).map(index=>'/api/maps/search/regions/'+encodeURIComponent(index.region))];
    const results:PlaceResult[]=[];let failed=false;
    for(const endpoint of endpoints){
      try{const response=await fetch(endpoint+'?q='+encodeURIComponent(query),{cache:'no-store'});if(!response.ok)throw new Error();const data=await response.json();results.push(...(data.results||[]));}catch{failed=true;}
      if(revision!==searchRevision.current)return;
    }
    setSearchResults(results);setSearchBusy(false);
    if(failed)setSearchMessage('Some offline place searches could not be completed. Your maps and source listings are still available below.');
  };
  const selectPlace=(place:PlaceResult)=>{
    if(!mapRef.current){setSearchMessage('Map unavailable. Restore the verified overview and retry to view this place.');return;}
    setSelectedPlace(place);
    mapRef.current.flyTo({center:[place.lon,place.lat],zoom:custom?12:Math.min(place.kind==='city'?4:place.kind==='country'?2.5:14,mapRef.current.getMaxZoom()),essential:true});
  };
  const refreshRegions=()=>fetch('/api/maps/regions',{cache:'no-store'}).then(async r=>{if(!r.ok)throw new Error('Regional package list unavailable');const data=await r.json();setRegions(data.packages||[]);setRegionsReady(true);setRegionMessage('');}).catch(e=>setRegionMessage(e instanceof Error?e.message:'Regional package list unavailable'));
  const refreshLocalDownloads=()=>fetch('/api/maps/downloads/local',{cache:'no-store'}).then(async r=>{if(!r.ok)throw new Error('Downloaded map list unavailable');const data=await r.json();setLocalDownloads(data.downloads||[]);setLocalDownloadsMessage(data.truncated?'Some downloads were omitted because the local map list reached its safety limit.':'');}).catch(e=>setLocalDownloadsMessage(e instanceof Error?e.message:'Downloaded map list unavailable'));
  const refreshGeoPackages=()=>fetch('/api/maps/geopackages',{cache:'no-store'}).then(async r=>{if(!r.ok)throw new Error('Local GeoPackage list unavailable');const data=await r.json();setLocalGeoPackages(data.geopackages||[]);}).catch(()=>setLocalGeoPackages([]));
  const refreshLocalMapFiles=()=>fetch('/api/maps/files/local',{cache:'no-store'}).then(async r=>{if(!r.ok)throw new Error('Map files on this SSD are unavailable');const data=await r.json();setLocalMapFiles(data.files||[]);setLocalMapFilesMessage(data.truncated?'The SSD map inventory reached its scan limit; some files may be omitted.':'');}).catch(e=>setLocalMapFilesMessage(e instanceof Error?e.message:'Map files on this SSD are unavailable'));
  useEffect(()=>{refreshRegions();},[]);
  useEffect(()=>{refreshLocalDownloads();},[]);
  useEffect(()=>{refreshGeoPackages();},[]);
  useEffect(()=>{refreshLocalMapFiles();},[]);
  const scanMapImports=async()=>{
    setImportBusy(true);setImportMessage('Scanning the import folder…');setImportScan(null);
    try{
      const response=await postMapChange('/api/maps/imports/scan');
      const data=await response.json();if(!response.ok)throw new Error(data.detail||'Map import scan failed');
      setImportScan(data);setImportMessage(`Scanned ${data.scanned_count} candidate${data.scanned_count===1?'':'s'}; ${(data.bytes_scanned/1e6).toFixed(1)} MB verified.`);
    }catch(e){setImportMessage(e instanceof Error?e.message:'Map import scan failed');}
    finally{setImportBusy(false);}
  };
  const installMapImport=async(item:MapImport)=>{
    if(!item.id||!item.edition||!item.metadata)return;
    const metadata=item.metadata;
    const confirmed=(await confirmAction("Install map", `Install ${metadata.name} (${item.edition})?\nSnapshot: ${metadata.source_snapshot_date}\nBounds: ${metadata.bounds.join(', ')}\nSize: ${(metadata.bytes/1e6).toFixed(1)} MB\nLicense: ${metadata.license}\nAttribution: ${metadata.attribution}\nThe verified package is copied into managed storage. The imported original is preserved.`, false, true));
    if(!confirmed)return;
    setImportInstallId(item.id);setImportMessage('Preparing verified import…');
    try{
      const response=await postMapChange(`/api/maps/imports/${encodeURIComponent(item.id)}/${encodeURIComponent(item.edition)}/install`,{consent:true,sha256:metadata.sha256});
      let job:RegionTransfer=await response.json();if(!response.ok)throw new Error((job as any).detail||'Map import installation failed');
      setRegionTransfer(job);
      while(['queued','copying','verifying','activating'].includes(job.state)){
        await new Promise(resolve=>setTimeout(resolve,250));
        const status=await fetch(`/api/maps/regions/jobs/${encodeURIComponent(job.job_id)}`,{cache:'no-store'});
        job=await status.json();if(!status.ok)throw new Error(job.detail||'Import status unavailable');
        setRegionTransfer(job);
      }
      if(job.state!=='installed')throw new Error(job.error||'Import was not installed; the source file was preserved.');
      setImportMessage(`${metadata.name} installed and verified. The original import remains in maps/imports.`);
      await refreshRegions();await scanMapImports();
    }catch(e){setImportMessage(e instanceof Error?e.message:'Map import installation failed');}
    finally{setImportInstallId(null);setRegionTransfer(null);}
  };
  const changeRegion=async(region:Region,action:'install'|'remove')=>{
    const disk=action==='install'?`\nRequired free space, including staging and safety headroom: ${(region.disk_required_bytes/1e9).toFixed(2)} GB.`:'';
    if(!(await confirmAction(action==='install'?'Install region':'Remove region', `${action==='install'?'Install':'Remove'} ${region.name} (${region.edition})?${disk}\nLicense: ${region.license}\n${action==='remove'?'This removes only this regional package.':'The source is checksum-verified before activation.'} The worldwide overview and saved user data are kept.`, action==='remove')))return;
    setRegionBusy(region.id);setRegionMessage('');
    try{
      const r=await postMapChange(`/api/maps/regions/${encodeURIComponent(region.id)}/${action}`,{consent:true});
      let data=await r.json();if(!r.ok)throw new Error(data.detail||`${action} failed`);
      if(action==='install'){
        let transfer:RegionTransfer=data;setRegionTransfer(transfer);
        while(['queued','downloading','verifying','activating'].includes(transfer.state)){
          await new Promise(resolve=>setTimeout(resolve,400));
          const status=await fetch(`/api/maps/regions/jobs/${encodeURIComponent(transfer.job_id)}`,{cache:'no-store'});
          transfer=await status.json();if(!status.ok)throw new Error(transfer.detail||'Transfer status unavailable');
          setRegionTransfer(transfer);
        }
        if(transfer.state==='cancelled')throw new Error('Transfer cancelled. You can retry when ready.');
        if(transfer.state!=='installed')throw new Error(transfer.error||'Transfer failed. You can retry after checking storage and connection.');
        setRegionMessage(`${region.name} installed and verified.`);
      }else {if(activeRegion===region.id)setActiveRegion(null);setRegionMessage(`${region.name} removed.`);}
      await refreshRegions();
    }
    catch(e){setRegionMessage(e instanceof Error?e.message:`${action} failed; retry after checking storage and connection.`);}
    finally{setRegionBusy(null);setRegionTransfer(null);}
  };
  const cancelRegionTransfer=async()=>{
    if(!regionTransfer)return;
    const transfer=regionTransfer;
    try{
      const r=await postMapChange(`/api/maps/regions/jobs/${encodeURIComponent(transfer.job_id)}/cancel`);
      if(r.ok)setRegionMessage('Cancelling transfer…');
      else setRegionMessage('Could not cancel the transfer. Check its status before retrying.');
    }catch{setRegionMessage('Could not contact the transfer service. Check its status before retrying.');}
  };
  const installLocalDownload=async(item:LocalDownload)=>{
    if(item.state!=='downloaded'||!item.installable||regionBusy)return;
    setRegionBusy(item.id);setRegionMessage('');
    try{
      const preview=await installationPreview(item);
      if(!(await confirmAction("Install map", `${preview}\n\nThe original remains at ${item.path}.`, false, true)))return;
      const response=await postMapChange(`/api/maps/downloads/${encodeURIComponent(item.id)}/${encodeURIComponent(item.edition)}/install`,{consent:true,sha256:item.sha256});
      let transfer:RegionTransfer=await response.json();if(!response.ok)throw new Error((transfer as any).detail||'Map installation failed');
      setRegionTransfer(transfer);
      while(['queued','copying','verifying','activating'].includes(transfer.state)){
        await new Promise(resolve=>setTimeout(resolve,300));
        const status=await fetch(`/api/maps/regions/jobs/${encodeURIComponent(transfer.job_id)}`,{cache:'no-store'});
        transfer=await status.json();if(!status.ok)throw new Error(transfer.detail||'Map installation status unavailable');setRegionTransfer(transfer);
      }
      if(transfer.state!=='installed')throw new Error(transfer.error||'Map installation failed; the original download remains on the SSD.');
      setRegionMessage(`${item.name} installed and verified. Its original download remains on the SSD.`);
      await Promise.all([refreshRegions(),refreshLocalDownloads(),refreshLocalMapFiles()]);
    }catch(error){setRegionMessage(error instanceof Error?error.message:'Map installation failed.');}
    finally{setRegionBusy(null);setRegionTransfer(null);}
  };
  const installGeoPackage=async(item:LocalGeoPackage)=>{
    if(item.state!=='downloaded'||regionBusy)return;
    if(!(await confirmAction("Install map", `Install ${item.name} (${(item.bytes/1e9).toFixed(2)} GB)?\nEdition: ${item.edition}\nLicense: ${item.license}\n\nOffline Kit will verify this existing GeoPackage and register it for the bounded regional viewer. The file stays in place; no conversion or extra copy is made.`, false, true)))return;
    setRegionBusy(item.id);setRegionMessage('Verifying and installing GeoPackage…');
    try{
      const response=await postMapChange(`/api/maps/geopackages/${encodeURIComponent(item.id)}/install`,{consent:true,sha256:item.sha256});
      const data=await response.json();if(!response.ok)throw new Error(data.detail||'GeoPackage installation failed');
      setRegionMessage(`${item.name} verified and installed for offline regional viewing.`);
      await Promise.all([refreshGeoPackages(),refreshLocalMapFiles()]);
    }catch(error){setRegionMessage(error instanceof Error?error.message:'GeoPackage installation failed.');}
    finally{setRegionBusy(null);}
  };
  const selected=regions.find(region=>region.id===activeRegion&&region.installed&&region.verification_state==='verified');
  useEffect(()=>{
    // The GeoPackage viewer replaces this component's map canvas. Tear down the
    // world map while it is open, then recreate it when returning so MapLibre
    // never keeps a map bound to a detached DOM node.
    if(activeGeoPackage)return;
    const controller = new AbortController();
    // A PMTiles cache can retain a rejected archive header until it is replaced.
    const protocol = new Protocol();
    if(selected){
      const overview = new FetchSource(location.origin+'/api/maps/assets/world.pmtiles');
      protocol.add(new PMTiles(new SharedArchiveSource(overview)));
    }
    maplibregl.addProtocol('pmtiles',protocol.tile);
    let map:MapInstance|undefined;
    let resizeObserver:ResizeObserver|undefined;
    let hadError=false, motionStarted=0, frames=0;
    let renderTimeout: number | undefined;
    setOutsideCoverage(false);
    setStatus(null);setLoaded(false);setMapFailed(false);setMessage('Checking local map assets…');
    fetch('/api/maps/status',{cache:'no-store',signal:controller.signal}).then(async response=>{
      if(!response.ok)throw new Error('Map service unavailable. Reconnect the SSD and retry.');
      const result:Status=await response.json();
      if(controller.signal.aborted)return;
      setStatus(result);
      if(!result.ready){
        setMapFailed(true);
        setMessage(result.detail === 'Catalog file unavailable or unsafe'
          ? 'The world map package could not be found or read. Check that the SSD is connected and the package is installed.'
          : [result.detail, result.recovery].filter(Boolean).join(' '));
        return;
      }
      setMessage('Loading the installed map…');
      const base=location.origin+'/api/maps/assets/';
      const flavor={...namedFlavor('light'),water:'#b8cece',earth:'#f2ecdd'};
      let mapLayers=layers('protomaps',flavor,{lang:'en'}) as StyleSpecification['layers'];
      const sources:StyleSpecification['sources']={protomaps:{type:'vector',url:'pmtiles://'+base+'world.pmtiles',attribution:'© OpenStreetMap contributors · Protomaps · Natural Earth'}};
      if(selected){
        const regionSource=`region-${selected.id}`;
        sources[regionSource]={type:'vector',url:`pmtiles://${location.origin}/api/maps/regions/${encodeURIComponent(selected.id)}/region.pmtiles`,bounds:selected.bounds as [number,number,number,number],maxzoom:selected.max_zoom,attribution:selected.attribution};
        const regionLayers=selected.renderer_profile==='shortbread'?shortbreadLayers(regionSource):layers(regionSource,flavor,{lang:'en'}) as StyleSpecification['layers'];
        mapLayers=composeRegionalLayers(mapLayers,regionLayers,selected.bounds,regionSource);
      }
      const maxZoom=Math.max(result.max_zoom!,selected?.max_zoom||0);
      // Omit layers outside the entire zoom range of this map instance.
      mapLayers=mapLayers.filter(layer=>(layer.minzoom??0)<=maxZoom);
      const style:StyleSpecification={version:8,glyphs:base+'fonts/{fontstack}/{range}.pbf',sprite:base+'sprites/v4/light',
        sources,layers:mapLayers};
      map = new maplibregl.Map({container:container.current!,style,center:[0,20],zoom:1.3,minZoom:0,maxZoom,
        fadeDuration:0,maxTileCacheSize:32,attributionControl:false,renderWorldCopies:false,
        transformRequest:(url)=>{
          const actual=url.startsWith('pmtiles://')?url.slice(10):url;
          const parsed=new URL(actual,location.origin);
          if(parsed.origin!==location.origin || !(parsed.pathname.startsWith('/api/maps/assets/')||/^\/api\/maps\/regions\/[a-z0-9-]+\/region\.pmtiles(?:\/\d+\/\d+\/\d+)?$/.test(parsed.pathname)))throw new Error(`External map request blocked: ${parsed.href}`);
          return {url};
        }});
      mapRef.current=map;
      // Catalog details can hide this mounted panel without a window resize.
      // Re-measure when it reappears or the responsive content width changes.
      resizeObserver=new ResizeObserver(()=>{
        if(!controller.signal.aborted&&container.current?.clientWidth&&container.current.clientHeight)map?.resize();
      });
      resizeObserver.observe(container.current!);
      if(selected){
        // The provider rectangle includes territorial waters south of Monaco.
        // Frame the city on open while retaining the full coverage for panning.
        const [w,s,e,n]=selected.bounds;
        const city=selected.id==='monaco-shortbread-pmtiles' &&
          w<=7.409 && s<=43.727 && e>=7.44 && n>=43.751;
        map.fitBounds(city ? [[7.409,43.727],[7.44,43.751]] : [[w,s],[e,n]],{padding:32,duration:0});
      }
      map.addControl(new maplibregl.AttributionControl({compact:false}),'bottom-left');
      map.addControl(new maplibregl.NavigationControl({visualizePitch:false}),'top-right');
      map.getCanvas().setAttribute('aria-label','Offline world map. Use arrow keys to pan and plus or minus to zoom.');
      map.on('movestart',()=>{motionStarted=performance.now();container.current!.dataset.mapIdle='false';});
      const viewer=map;
      if(selected){
        const [west,south,east,north]=selected.bounds;
        const updateCoverage=()=>{
          if(controller.signal.aborted)return;
          const {lng,lat}=viewer.getCenter();
          setOutsideCoverage(lng<west || lng>east || lat<south || lat>north);
        };
        updateCoverage();
        viewer.on('move',updateCoverage);
      }
      const onFirstMapFrame=()=>{
        if(hadError || controller.signal.aborted || !viewer.isStyleLoaded() || !viewer.areTilesLoaded())return;
        const source=selected?`region-${selected.id}`:'protomaps';
        const fromSource=(feature:{source:string})=>feature.source===source;
        // Most views have land or water at the center. Avoid materializing every
        // visible feature on first render unless the center misses the source.
        const center=viewer.project(viewer.getCenter());
        if(!viewer.queryRenderedFeatures(center).some(fromSource) &&
           !viewer.queryRenderedFeatures().some(fromSource))return;
        viewer.off('render',onFirstMapFrame);
        window.clearTimeout(renderTimeout);
        setMapFailed(false);
        setLoaded(true);setMessage(selected?`${selected.name} detail ready offline.`:'Worldwide overview ready offline.');
      };
      viewer.on('render',onFirstMapFrame);
      renderTimeout=window.setTimeout(()=>{
        if(!hadError && !controller.signal.aborted){
          setMapFailed(true);
          setMessage('The installed map is taking longer than expected to display.');
        }
      },15000);
      map.on('idle',()=>{
        if(hadError || controller.signal.aborted)return;
        const node=container.current!;node.dataset.mapIdle='true';node.dataset.mapFrame=String(++frames);node.dataset.mapZoom=String(map!.getZoom());
        if(motionStarted)node.dataset.mapSettleMs=String(performance.now()-motionStarted);
      });
      map.on('error',event=>{hadError=true;setLoaded(false);setMapFailed(true);const reason=event.error instanceof Error?` ${event.error.message}`:'';setMessage(`Map could not load completely.${reason} Reconnect the SSD or restore the verified package, then retry.`);});
      map.on('webglcontextlost',()=>{hadError=true;setLoaded(false);setMapFailed(true);setMessage('Graphics context lost. Close other graphics-heavy apps and retry.');});
    }).catch(error=>{if(!controller.signal.aborted){setMapFailed(true);setMessage(error instanceof Error?error.message:'Map unavailable');}});
    return()=>{controller.abort();window.clearTimeout(renderTimeout);resizeObserver?.disconnect();if(mapRef.current===map)mapRef.current=null;map?.remove();maplibregl.removeProtocol('pmtiles');};
  },[attempt,selected,activeGeoPackage]);
  const mapGroups=new Map<string,MapGroup>();
  const groupFor=(rawName:string,fallback:string)=>{
    const key=mapGroupKey(rawName)||fallback;
    let group=mapGroups.get(key);
    if(!group){group={key,name:mapGroupLabel(rawName)||rawName,sources:[],statuses:new Set(),regions:[],geopackages:[]};mapGroups.set(key,group);}
    return group;
  };
  for(const item of localDownloads){
    const group=groupFor(item.name,item.id);
    if(item.state==='downloaded')group.statuses.add('Downloaded');
    else if(item.state==='changed')group.statuses.add('Download changed');
    else group.statuses.add('Download missing');
    group.sources.push({key:`download:${item.id}:${item.edition}`,name:item.name,format:item.format.toUpperCase(),bytes:item.file_bytes||item.bytes,path:item.path,kind:'download',edition:item.edition,state:item.state,sourcePage:item.source_page,license:item.license,snapshot:item.source_snapshot_date,download:item});
  }
  const representedPaths=new Set([...localDownloads.map(item=>item.path),...localGeoPackages.map(item=>item.path)]);
  const installedPaths=new Set(regions.filter(region=>region.installed).map(region=>`maps/packages/regions/${region.id}/${region.installed_edition}/region.pmtiles`));
  for(const file of localMapFiles){
    if(representedPaths.has(file.path)||installedPaths.has(file.path))continue;
    const group=groupFor(file.name,file.path);
    group.statuses.add('Downloaded');
    group.sources.push({key:`file:${file.path}`,name:file.name,format:file.format,bytes:file.bytes,path:file.path,kind:'file'});
  }
  for(const region of regions.filter(item=>item.installed)){
    const group=groupFor(region.name,region.id);
    group.statuses.add('Installed');
    if(region.verification_state==='verified')group.statuses.add('Available Offline');
    group.regions.push(region);
    group.sources.push({key:`installed:${region.id}:${region.installed_edition}`,name:region.name,format:'PMTiles',bytes:region.bytes,path:`maps/packages/regions/${region.id}/${region.installed_edition}/region.pmtiles`,kind:'installed',edition:region.installed_edition,regionId:region.id,license:region.license,snapshot:region.source_snapshot_date});
  }
  for(const item of localGeoPackages){
    if(item.state==='missing')continue;
    const group=groupFor(item.path.split('/').pop()||item.name,item.id);
    group.geopackages.push(item);
    group.statuses.add('Downloaded');
    if(item.installed){group.statuses.add('Installed');group.statuses.add('Available Offline');}
    group.sources.push({key:`gpkg:${item.id}`,name:item.name,format:'GPKG',bytes:item.bytes,path:item.path,kind:'geopackage',edition:item.edition,license:item.license,snapshot:item.source_snapshot_date,sourcePage:item.source_page,geopackage:item});
  }
  const groupedMaps=[...mapGroups.values()].sort((a,b)=>a.name.localeCompare(b.name));
  if(activeGeoPackage)return <RegionalMap regionId={activeGeoPackage} onClose={()=>setActiveGeoPackage(null)}/>;
  return <section className="maps-panel maps-workspace" aria-label="Offline maps" id="offline-map-viewer">
    <div className="maps-heading"><h2>Maps</h2></div>
    <div className={`maps-layout ${manager?'has-manager':''}`}>
    <div className="maps-main">
      <section className="map-unified-search" aria-label="Search maps and places" ref={searchScopeRef} tabIndex={-1}>
        <SearchForm onSubmit={searchPlaces} className="map-search-bar"><SearchInput aria-label="Search a city, region, or place" placeholder="Search a city, region, or place…" value={searchQuery} maxLength={160} onFocus={()=>setSearchOpen(true)} onChange={event=>{setSearchQuery(event.target.value);setSearchOpen(true);setDownloadQuery('');setSearchResults([]);searchRevision.current++;setSearchBusy(false);}} onKeyDown={event=>{if(event.key==='Escape')setSearchOpen(false);}}/><Button type="submit" variant="signature" busy={searchBusy}>Search</Button></SearchForm>
        {searchOpen&&<div className="map-search-results">
          <div className="maps-heading"><h3>Locations</h3><Button variant="quiet" onClick={()=>setSearchOpen(false)}>Close results</Button></div>
          {groupedMaps.filter(group=>group.name.toLocaleLowerCase().includes(searchQuery.trim().toLocaleLowerCase())).map(group=><div className="map-location-result" key={group.key}><div><strong>{group.name}</strong><small>{group.statuses.has('Available Offline')?'Available offline':group.statuses.has('Installed')?'Installed':'Downloaded'}</small></div><Button onClick={()=>{const gpkg=group.geopackages.find(item=>item.installed);const region=group.regions.find(item=>item.verification_state==='verified');if(gpkg)setActiveGeoPackage(gpkg.id);else if(region){setActiveRegion(region.id);setSearchOpen(false);}else{const card=document.getElementById('map-city-'+group.key) as HTMLDetailsElement|null;if(card){card.open=true;card.scrollIntoView({block:'center',behavior:'smooth'});card.querySelector('summary')?.focus();}setSearchOpen(false);}}}>{group.statuses.has('Available Offline')?'View map':'Review and install'}</Button></div>)}
          {searchResults.map((place,index)=><div className="map-location-result" key={index}><span>{place.name}{place.admin1?`, ${place.admin1}`:''}{place.country?`, ${place.country}`:''}</span><Button onClick={()=>{selectPlace(place);setSearchOpen(false);}}>Show on map</Button></div>)}
          {searchMessage&&<p role="status">{searchMessage}</p>}
          {downloadQuery?<MapSourceBrowser key={downloadQuery} initialQuery={downloadQuery} compact onDownloaded={()=>{void refreshLocalDownloads();void refreshLocalMapFiles();}} onView={regionId=>{void refreshRegions().then(()=>{setActiveRegion(regionId);setSearchOpen(false);});}}/>:<p>Search to find offline places and available map downloads.</p>}
        </div>}
        {selectedPlace&&<p role="status">Showing {selectedPlace.name} on the map.</p>}
      </section>
      <section className="map-world" aria-labelledby="map-world-title">
        <div className="map-world-heading">
          <h3 id="map-world-title">{selected?.name ?? 'World map'}</h3>
          <div className="map-world-actions">
            {loaded&&!selected&&!custom&&<Button onClick={()=>{if(selectedPlace)mapRef.current?.jumpTo({center:[selectedPlace.lon,selectedPlace.lat]});setCustom(true)}}>Custom area</Button>}
            {loaded && <span className="map-ready-tag">Available offline</span>}
            {loaded && <Button variant="quiet" onClick={()=>{
              setSelectedPlace(null);
              if(selected)setActiveRegion(null);
              else mapRef.current?.flyTo({center:[0,20],zoom:1.3});
            }}>{selected?'Back to world map':'Reset view'}</Button>}
          </div>
        </div>
        <div className="map-viewport"><div ref={container} className="map-canvas" data-awaiting-package={!status?.ready} aria-hidden={!status?.ready}/>{custom&&!selected&&<div className="area-frame" style={{inset:`${(100-frame[1])/2}% ${(100-frame[0])/2}%`}}/>}</div>
        <p className="map-attribution map-visible-attribution" aria-label="Map attribution">© <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">OpenStreetMap contributors</a> · <a href="https://opendatacommons.org/licenses/odbl/1-0/" target="_blank" rel="noreferrer">ODbL 1.0</a> · Protomaps · Natural Earth{selected?.attribution&&<span> · {selected.attribution}</span>}</p>
        {custom&&!selected&&loaded&&mapRef.current&&<CustomArea frame={frame} resize={setFrame} map={mapRef.current} initialName={selectedPlace?.name||''} post={postMapChange}
          close={()=>{setCustom(false);mapRef.current?.setMaxZoom(status?.max_zoom||5)}}
          view={async id=>{await refreshRegions();setCustom(false);setActiveRegion(id);}}/>}
        <div className="map-viewer-footer" data-visible={!loaded || !!(selected && outsideCoverage)}>
          <p className="map-overview-status" role="status" data-map-ready={loaded}>{selected&&loaded&&outsideCoverage?`Outside coverage for ${selected.name} · worldwide overview.`:message}</p>
          {mapFailed && <Button onClick={()=>setAttempt(x=>x+1)}>Retry map</Button>}
        </div>
      </section>
      <div className="maps-heading map-library-heading">
        <h3 className="maps-library-title">Regional maps</h3>
        <div className="map-world-actions">
          {onFiles&&<Button variant="quiet" onClick={onFiles}>Files on SSD <Icon name="arrow"/></Button>}
          <Button onClick={()=>openManager('find')}>Find maps</Button>
        </div>
      </div>
      {groupedMaps.map(group=>{
        const installSources=group.sources.filter(source=>source.download?.installable&&source.download.state==='downloaded');
        return <details className="map-installed map-city-card" id={'map-city-'+group.key} key={group.key}>
          <summary className="map-city-summary">
            <Icon name="map"/>
            <div className="map-city-heading"><strong>{group.name}</strong><small>{group.sources.length} source{group.sources.length===1?'':'s'}</small></div>
            <div className="map-city-tags" aria-label={`${group.name} map status`}>
              {(['Available Offline','Downloaded','Installed','Download changed','Download missing'] as const).filter(state=>group.statuses.has(state)).map(state=><span key={state} className={`ui-badge ${state==='Available Offline'?'ui-badge-ready':''}`}>{state}</span>)}
            </div>
            <span className="ui-button ui-button--secondary map-city-summary-hint">Details</span>
          </summary>
          <div className="map-city-expanded">
            <div className="map-capabilities"><strong>Map detail</strong><span>{group.statuses.has('Available Offline')?'Available offline':'Installation required'}</span>
            <strong>Places and addresses</strong><span>{namedPointIndexes.some(index=>!index.bundled_fixture&&!isLegacySearchIndex(index)&&index.name?.toLocaleLowerCase().includes(group.name.toLocaleLowerCase())&&canSearchIndex(index))?'Available offline':'Not installed'}</span>
            {namedPointIndexes.some(index=>!index.bundled_fixture&&index.name?.toLocaleLowerCase().includes(group.name.toLocaleLowerCase()))?<Button variant="quiet" onClick={()=>{setManageLocation(group.name);openManager('search');}}>Manage search data</Button>:<small>No reviewed place-search package is available for this location.</small>}</div>
            {(installSources.length>0||(installSources.length===0&&group.geopackages.length===0&&group.statuses.has('Downloaded'))||group.regions.length>0)&&<div className="map-city-action-row"><span/><span/><span/><div className="map-city-action-buttons">
              {installSources.map(source=><Button key={source.key} disabled={!!regionBusy} title={`Install ${source.name} · ${source.edition}`} onClick={()=>void installLocalDownload(source.download!)}>{regionBusy===source.download?.id?'Installing…':'Install map'}</Button>)}
              {installSources.length===0&&group.geopackages.length===0&&group.statuses.has('Downloaded')&&<Button disabled title="This SSD file is not yet a verified map package that Offline Kit can install.">Install map</Button>}
              {group.regions.map(region=><Button key={`open-${region.id}`} disabled={region.verification_state!=='verified'} onClick={()=>setActiveRegion(region.id)}>Open map</Button>)}
              {group.regions.length>0&&<Button variant="quiet" onClick={()=>openManager('regions')}>Manage</Button>}
            </div></div>}
            <ul className="map-city-source-list">{group.sources.map(source=><li key={source.key}>
              <div className="map-source-info"><strong>{source.format}{source.edition?` · ${source.edition}`:''}</strong><small>{mapFileSize(source.bytes)} · {source.kind==='installed'?'Installed package':source.kind==='download'?'Downloaded source':'Map file on SSD'}</small><small>{source.path}</small>
                {source.license&&<small>License: {source.license}</small>}{source.snapshot&&<small>Snapshot: {source.snapshot}</small>}
                {source.sourcePage&&<a href={source.sourcePage} target="_blank" rel="noreferrer">Original source details</a>}
                {source.state==='changed'&&<small role="status">File size differs from the reviewed download.</small>}{source.state==='missing'&&<small role="status">The recorded download is missing from the SSD.</small>}
              </div>
              {source.geopackage&&source.geopackage.state==='downloaded'&&<Button disabled={!!regionBusy} title={`Verify and install ${source.geopackage.name} GeoPackage`} onClick={()=>void installGeoPackage(source.geopackage!)}>{regionBusy===source.geopackage.id?'Verifying…':'Install map'}</Button>}
              {source.geopackage?.installed&&<Button onClick={()=>setActiveGeoPackage(source.geopackage!.id)}>View map</Button>}
              {source.kind==='file'&&source.path.startsWith('maps/imports/')&&<Button variant="quiet" onClick={()=>openManager('imports')}>Review import</Button>}
            </li>)}</ul>
          </div>
        </details>;
      })}
      {localDownloadsMessage&&<p role="status">{localDownloadsMessage}</p>}
      {(localDownloadsMessage || localMapFilesMessage || !regionsReady) &&
        <Button variant="quiet" onClick={()=>void Promise.all([refreshRegions(),refreshLocalDownloads(),refreshLocalMapFiles(),refreshGeoPackages()])}>Refresh list</Button>}
      {localMapFilesMessage&&<p role="status">{localMapFilesMessage}</p>}
      {regionsReady&&groupedMaps.length===0&&!localDownloadsMessage&&!localMapFilesMessage&&<p className="map-library-empty">No regional maps on this SSD yet.</p>}
      {regionTransfer&&<div className="ui-operation" role="status"><p>{regionTransfer.package_id}: {regionTransfer.state}</p><progress aria-label="Map transfer" max={regionTransfer.bytes_total||1} value={regionTransfer.bytes_done}/><Button onClick={cancelRegionTransfer}>Cancel transfer</Button></div>}
      {!manager&&regionMessage&&<p role="status">{regionMessage}</p>}
      <details className="map-global-search">
        <summary>Worldwide place search · {searchStatus?.ready?'Available offline':'Not installed'}</summary>
        <Button variant="quiet" onClick={()=>{setManageLocation('');openManager('search');}}>Manage worldwide search data</Button>
      </details>
      <details className="map-sources"><summary>Sources and licenses</summary><p>Map data and asset notices are bundled in resources/maps/DATA_NOTICE.md. Attribution links require internet.</p><p>{status?.edition}. Map viewing and place searches use local data. Complete addresses and directions are not available.</p></details>
    </div>
    {manager&&<aside id="map-data-manager" className="map-data-manager" aria-labelledby="map-manager-title" onKeyDown={event=>{if(event.key==='Escape'){event.stopPropagation();closeManager();}}}>
      <div className="maps-heading"><h3 id="map-manager-title" ref={managerHeading} tabIndex={-1}>{manager==='imports'?'Import from SSD':manager==='search'?`${manageLocation||'Worldwide'} search data`:manager==='regions'?'Manage map detail':'Map downloads'}</h3><Button variant="quiet" aria-label="Close map data panel" onClick={closeManager}><Icon name="close"/></Button></div>

      {manager==='find'&&<div><MapSourceBrowser key={downloadQuery} initialQuery={downloadQuery} onDownloaded={()=>{void refreshLocalDownloads();void refreshLocalMapFiles();}} onView={regionId=>{closeManager();void Promise.all([refreshRegions(),refreshLocalDownloads(),refreshLocalMapFiles()]).then(()=>setActiveRegion(regionId));}}/></div>}
      <div hidden={manager!=='regions'}>    <section className="region-packages" aria-labelledby="region-packages-title">
      <h3 id="region-packages-title">Detailed maps</h3><p>Download a region for more detail offline.</p>{regions.length>0&&<label className="map-region-filter">Find a region<SearchInput value={regionQuery} onChange={event=>setRegionQuery(event.target.value)} placeholder="Search countries or cities"/></label>}
      <details><summary>About map coverage</summary><p>Coverage follows the listed rectangle. Roads and landcover can extend past its bounds to the edge of the last map tile. Beyond that edge, the worldwide overview provides detail through zoom 5.</p></details>
      {regionMessage&&<p role="status">{regionMessage} <Button onClick={refreshRegions}>Retry region list</Button></p>}{!regionsReady&&!regionMessage&&<p role="status">Loading regions…</p>}
      {regionsReady&&regions.length===0&&!regionMessage&&<div className="map-empty"><Icon name="map"/><h4>Regional downloads are being prepared.</h4><p>You can import a map from this SSD.</p><Button variant="signature" onClick={()=>setManager('imports')}>Import a map</Button></div>}
      {regions.length>0&&!regions.some(region=>region.name.toLowerCase().includes(regionQuery.toLowerCase()))&&<p>No regions match your search.</p>}
      {regions.filter(region=>region.name.toLowerCase().includes(regionQuery.toLowerCase())).map(region=><article className="region-package" key={region.id}>
        <div><h4>{region.name}</h4><details><summary>Coverage, size and source</summary><p>{region.edition} · snapshot {region.source_snapshot_date}</p>
          <p>Coverage bounds (west, south, east, north): {region.bounds.join(', ')} · zoom {region.min_zoom}–{region.max_zoom}</p>
          <p>{(region.bytes/1e9).toFixed(2)} GB package · {(region.disk_required_bytes/1e9).toFixed(2)} GB free space required for atomic installation</p>
          <p>License: {region.license}. {region.attribution}</p>
          </details><p>Status: {region.installed?`${region.verification_state==='verified'?'Verified':'Integrity check: '+region.verification_state}, ${region.installed_edition} installed`:'Available for installation'}</p>
          {region.installed&&region.verification_state==='verified'&&<Button aria-pressed={activeRegion===region.id} onClick={()=>setActiveRegion(activeRegion===region.id?null:region.id)}>{activeRegion===region.id?'Hide regional detail':'Use as detailed layer'}</Button>}
          {regionTransfer?.package_id===region.id&&<div aria-live="polite"><p>{regionTransfer.state==='verifying'?'Verifying package…':regionTransfer.state==='activating'?'Activating verified package…':`Downloading ${(regionTransfer.bytes_done/1e6).toFixed(1)} of ${(regionTransfer.bytes_total/1e6).toFixed(1)} MB`}</p><progress aria-label={`Installing ${region.name}`} max={regionTransfer.bytes_total} value={regionTransfer.bytes_done}/></div>}
        </div><div className="region-package-actions"><Button disabled={regionBusy===region.id} onClick={()=>changeRegion(region,region.installed&&region.installed_edition===region.edition?'remove':'install')}>{regionBusy===region.id?'Working…':region.installed&&region.installed_edition!==region.edition?'Review and update':region.installed?'Remove region':'Review and install'}</Button>
          {regionTransfer?.package_id===region.id&&['queued','downloading','verifying'].includes(regionTransfer.state)&&<Button onClick={cancelRegionTransfer}>Cancel transfer</Button>}</div>
      </article>)}
    </section>
</div>
      <section hidden={manager!=='search'} className="map-search-packages"><h3>Place search</h3><p>Add names and places to search offline. Search coverage is separate from map detail.</p><details hidden={!!manageLocation}><summary>Cities and countries: {searchStatus?.ready?'available':'unavailable'}</summary><p>{searchStatus?.detail||searchStatus?.coverage||'Checking local search data…'}</p><p>{searchStatus?.edition} {searchStatus?.attribution}</p></details>
      {namedPointIndexes.filter(index=>!index.bundled_fixture&&!isLegacySearchIndex(index)&&(!manageLocation||index.name?.toLocaleLowerCase().includes(manageLocation.toLocaleLowerCase()))).map(index=>{
        const searchable = canSearchIndex(index);
        const incompatibleSelection = searchable && index.recovery==='incompatible_schema' && index.selected_edition && index.selected_edition!==index.edition;
        const canRollback = searchable && index.base_compatible!==false && (index.edition!==index.base_edition || incompatibleSelection);
        return <article className="map-data-card" key={index.region}><h4>{searchIndexName(index)}</h4><p>{(index.bytes/1e6).toFixed(1)} MB · {index.record_count.toLocaleString()} searchable records</p>{index.region==='pt-lisbon-addresses'&&<p>Includes named places and street-numbered addresses. Address coverage is incomplete.</p>}<p>Installs from a reviewed file on this SSD. No download is included.</p><details><summary>Coverage and source details</summary><p>
          {index.name||index.region}: {index.state} · {index.record_count} records · {index.content_classes?.join(' and ')} · snapshot {index.source_snapshot_date||'not recorded'} · {index.edition} · {(index.bytes/1e6).toFixed(1)} MB · {index.license}.{' '}
          {index.state==='stale'&&`Newer reviewed snapshot: ${index.latest_source_snapshot_date}. `}
          {index.state==='incompatible'&&'A compatible index is required for search. Use a reviewed compatible edition or a version of the app that supports this index. '}
          {incompatibleSelection?`Selected edition ${index.selected_edition} is incompatible. Using ${index.edition}. `:index.recovery&&`Recovered using previous edition (${index.recovery}). `}
          </p></details><div className="ui-actions">{index.state!=='incompatible'&&!incompatibleSelection&&<Button disabled={indexBusy===index.region} onClick={()=>changeSearchIndex(index,searchable?'remove':'install')}>{indexBusy===index.region?'Working…':searchable?'Remove index':'Review and install'}</Button>}{' '}
          </div><details><summary>Updates and recovery</summary><div className="ui-actions">{(searchable||index.state==='incompatible')&&newerSearchEditions(index).map(update=><Button key={update.edition} disabled={indexBusy===index.region} onClick={()=>changeSearchIndex(index,'update',update)}>Review and update to {update.edition}</Button>)}{' '}
          {canRollback&&<Button disabled={indexBusy===index.region} onClick={()=>changeSearchIndex(index,'rollback')}>Roll back to {index.base_edition}</Button>}
        </div></details></article>;
      })}
{namedPointIndexes.some(isLegacySearchIndex)&&<details className="map-legacy-search" hidden={!!manageLocation}><summary>Older search packages</summary><p>The combined Lisbon package includes these named places. Existing installations can still be used or removed here.</p>      {namedPointIndexes.filter(isLegacySearchIndex).map(index=>{
        const searchable = canSearchIndex(index);
        const incompatibleSelection = searchable && index.recovery==='incompatible_schema' && index.selected_edition && index.selected_edition!==index.edition;
        const canRollback = searchable && index.base_compatible!==false && (index.edition!==index.base_edition || incompatibleSelection);
        return <article className="map-data-card" key={index.region}><h4>{index.name||index.region}</h4><details><summary>Coverage and source details</summary><p>
          {index.name||index.region}: {index.state} · {index.record_count} records · {index.content_classes?.join(' and ')} · snapshot {index.source_snapshot_date||'not recorded'} · {index.edition} · {(index.bytes/1e6).toFixed(1)} MB · {index.license}.{' '}
          {index.state==='stale'&&`Newer reviewed snapshot: ${index.latest_source_snapshot_date}. `}
          {index.state==='incompatible'&&'A compatible index is required for search. Use a reviewed compatible edition or a version of the app that supports this index. '}
          {incompatibleSelection?`Selected edition ${index.selected_edition} is incompatible. Using ${index.edition}. `:index.recovery&&`Recovered using previous edition (${index.recovery}). `}
          </p></details><div className="ui-actions">{index.state!=='incompatible'&&!incompatibleSelection&&<Button disabled={indexBusy===index.region} onClick={()=>changeSearchIndex(index,searchable?'remove':'install')}>{indexBusy===index.region?'Working…':searchable?'Remove index':'Review and install index'}</Button>}{' '}
          {(searchable||index.state==='incompatible')&&newerSearchEditions(index).map(update=><Button key={update.edition} disabled={indexBusy===index.region} onClick={()=>changeSearchIndex(index,'update',update)}>Review and update to {update.edition}</Button>)}{' '}
          {canRollback&&<Button disabled={indexBusy===index.region} onClick={()=>changeSearchIndex(index,'rollback')}>Roll back to {index.base_edition}</Button>}
        </div></article>;
      })}
</details>}
<details hidden={!!manageLocation}><summary>Evaluation data</summary>      {namedPointIndexes.filter(index=>index.bundled_fixture).map(index=>{
        const searchable = canSearchIndex(index);
        const incompatibleSelection = searchable && index.recovery==='incompatible_schema' && index.selected_edition && index.selected_edition!==index.edition;
        const canRollback = searchable && index.base_compatible!==false && (index.edition!==index.base_edition || incompatibleSelection);
        return <article className="map-data-card" key={index.region}><h4>{index.name||index.region}</h4><details><summary>Coverage and source details</summary><p>
          {index.name||index.region}: {index.state} · {index.record_count} records · {index.content_classes?.join(' and ')} · snapshot {index.source_snapshot_date||'not recorded'} · {index.edition} · {(index.bytes/1e6).toFixed(1)} MB · {index.license}.{' '}
          {index.state==='stale'&&`Newer reviewed snapshot: ${index.latest_source_snapshot_date}. `}
          {index.state==='incompatible'&&'A compatible index is required for search. Use a reviewed compatible edition or a version of the app that supports this index. '}
          {incompatibleSelection?`Selected edition ${index.selected_edition} is incompatible. Using ${index.edition}. `:index.recovery&&`Recovered using previous edition (${index.recovery}). `}
          </p></details><div className="ui-actions">{index.state!=='incompatible'&&!incompatibleSelection&&<Button disabled={indexBusy===index.region} onClick={()=>changeSearchIndex(index,searchable?'remove':'install')}>{indexBusy===index.region?'Working…':searchable?'Remove index':'Review and install index'}</Button>}{' '}
          {(searchable||index.state==='incompatible')&&newerSearchEditions(index).map(update=><Button key={update.edition} disabled={indexBusy===index.region} onClick={()=>changeSearchIndex(index,'update',update)}>Review and update to {update.edition}</Button>)}{' '}
          {canRollback&&<Button disabled={indexBusy===index.region} onClick={()=>changeSearchIndex(index,'rollback')}>Roll back to {index.base_edition}</Button>}
        </div></article>;
      })}
</details>{searchMessage&&<p role="status">{searchMessage}</p>}</section>
      <div hidden={manager!=='imports'}>    <section className="map-imports" aria-labelledby="map-imports-title">
      <h3 id="map-imports-title">Import from SSD</h3>
      <p>Scan the maps/imports folder, review a map, then install it. Your original files stay in place.</p>
      <Button className="map-scan" disabled={importBusy} onClick={scanMapImports}>{importBusy?'Scanning…':'Scan map imports'}</Button>
      {importMessage&&<p role="status">{importMessage}</p>}
      {importScan?.truncated&&<p role="status">The scan limit was reached. Review the listed results and scan again after reducing the import folder contents.</p>}
      {importScan&&importScan.imports.length===0&&<p>No map import packages found.</p>}
      {importScan&&importScan.imports.length>0&&<ul className="map-import-list">{importScan.imports.map((item,index)=><li key={`${item.path}-${index}`}>
        <strong>{item.metadata?.name||item.path}</strong> <span>({item.state})</span>
        {item.metadata&&<p>{item.edition} · snapshot {item.metadata.source_snapshot_date} · {(item.metadata.bytes/1e6).toFixed(1)} MB · bounds {item.metadata.bounds.join(', ')} · zoom {item.metadata.min_zoom}–{item.metadata.max_zoom} · {item.metadata.license}. {item.metadata.attribution}</p>}
        {item.errors.length>0&&<ul>{item.errors.map((error,i)=><li key={i}>{error}</li>)}</ul>}
        {item.state==='valid'&&<><p>Manifest and archive verified. Installation creates a managed copy; the import source stays in place.</p><Button disabled={importInstallId===item.id} onClick={()=>installMapImport(item)}>{importInstallId===item.id?'Installing…':'Review and install import'}</Button></>}
        {regionTransfer&&regionTransfer.package_id===item.id&&<div aria-live="polite"><p>{regionTransfer.state==='copying'?`Copying ${(regionTransfer.bytes_done/1e6).toFixed(1)} of ${(regionTransfer.bytes_total/1e6).toFixed(1)} MB`:regionTransfer.state==='verifying'?'Verifying import…':regionTransfer.state==='activating'?'Activating verified import…':regionTransfer.state}</p><progress aria-label={`Installing ${item.metadata?.name||item.path}`} max={regionTransfer.bytes_total} value={regionTransfer.bytes_done}/><Button onClick={cancelRegionTransfer}>Cancel installation</Button></div>}
      </li>)}</ul>}
    </section>
</div>
    </aside>}
    </div>
  </section>;
}

export default function Maps({regionId,onClose,onFiles,initialQuery}:{regionId?:string;onClose?:()=>void;onFiles?:()=>void;initialQuery?:string}) {
  return regionId?<RegionalMap regionId={regionId} onClose={onClose}/>:<OverviewMaps onFiles={onFiles} initialQuery={initialQuery}/>;
}
