import React from 'react';
import {Button} from '../../packages/ui/src/primitives';
import {Dropdown} from '../../packages/ui/src/Dropdown';
import {Icon} from './Home';
import {categoryName, date, destination, packIcon, size, status, title, type Pack, type StorageStatus} from './downloadPlan';

type Props = {
  packs:Pack[];
  pack?:Pack;
  reviewing:boolean;
  activePack?:string;
  busy:boolean;
  running:boolean;
  checking:boolean;
  warning:string;
  storageStatus:StorageStatus;
  available?:number;
  announcement:string;
  transferNotice?:React.ReactNode;
  onSelect:(id:string)=>void;
  onBrowse?:(category:string)=>void;
  onBack:()=>void;
  onStorage:()=>void;
  onCheck:()=>void;
  onStart:()=>void;
};

// Round up at the displayed precision. Even a single missing byte must remain visible.
export function shortfall(bytes:number) {
  if (bytes>=1e9) return Math.ceil(bytes/1e7)/100+' GB';
  if (bytes>=1e6) return Math.ceil(bytes/1e4)/100+' MB';
  return Math.ceil(bytes/1000)+' KB';
}

// A lower bound must never round up to more space than the drive will retain.
function minimumSpace(bytes:number) {
  const step=bytes>=1e9?1e7:bytes>=1e6?1e4:bytes>=1000?10:1;
  return size(Math.floor(bytes/step)*step);
}

function safeLink(url?:string) {
  try {
    const parsed=new URL(url||'');
    if (parsed.protocol==='https:' && !parsed.username && !parsed.password) return parsed.href;
  } catch { /* Keep unsupported publisher URLs inert. */ }
}

function Evidence({pack}:{pack:Pack}) {
  return <details className="download-evidence">
    <summary>Source, license and verification</summary>
    <dl><dt>Transfer limit</dt><dd>{size(pack.max_bytes)}</dd></dl>
    {pack.assets.map(asset=><section className="download-asset" key={asset.id} aria-label={'Source details for '+asset.id}>
      <dl>
        <dt>File</dt><dd>{asset.destination.split('/').at(-1)||title(asset.id)}</dd>
        <dt>Source</dt><dd>{asset.source_url||'Not recorded'}</dd>
        {safeLink(asset.source_page)&&<><dt>Publisher</dt><dd><a href={safeLink(asset.source_page)} target="_blank" rel="noopener noreferrer">Source page</a></dd></>}
        <dt>License</dt><dd>{asset.license||'Not recorded'}</dd>
        <dt>Edition</dt><dd>{asset.edition||'Not recorded'}</dd>
        <dt>Destination</dt><dd><code>{asset.destination}</code></dd>
        <dt>Last checked</dt><dd>{asset.checked_at?date(asset.checked_at):'Not yet checked'}{asset.refresh_days?' · Review every '+asset.refresh_days+' days':''}</dd>
        <dt>Local integrity</dt><dd>{asset.status==='VERIFIED'?(asset.local_sha256?'Local SHA-256 recorded':'No local checksum recorded'):
          ['FAILED','ERROR'].includes(asset.status)?'Check failed':'Checked after transfer'}</dd>
        <dt>Publisher checksum</dt><dd>{asset.publisher_sha256_verified?'Matched':
          asset.publisher_sha256?'Supplied, match unverified':'Not supplied'}</dd>
      </dl>
    </section>)}
  </details>;
}

function PackCard({pack,selected,active,onSelect}:{pack:Pack;selected:boolean;active:boolean;onSelect:Props['onSelect']}) {
  const state=status(pack);
  const availability=active?'Downloading':state==='Download needed'?'Available':state;
  return <article className={'download-pack'+(selected?' is-selected':'')}>
    <div className="download-pack-cover"><Icon name={packIcon(pack)}/></div>
    <div className="download-pack-copy">
      <h2>{title(pack.id)}</h2>
      <span>{categoryName(pack)}</span>
      {selected&&<span className="download-mobile-selected"> · ✓ Selected</span>}
    </div>
    <p className="download-pack-facts">{pack.assets.length?size(pack.estimated_bytes):'No estimate'} · {pack.assets.length} {pack.assets.length===1?'file':'files'}</p>
    <div className="download-card-footer">
      <span className="download-availability" data-ready={availability==='Downloaded'||availability==='Available'}>{availability}</span>
      <Button id={'download-pack-'+pack.id} className="download-preview" aria-label={'Preview plan for '+title(pack.id)}
        aria-pressed={selected} onClick={()=>onSelect(pack.id)}>
        {selected&&<span className="download-selected">✓&nbsp; Selected</span>}
        <span className="download-preview-label">Preview plan</span>
      </Button>
    </div>
  </article>;
}

function Plan({pack,storageStatus,available,checking,warning,busy,running,onStorage,onCheck,onStart,onBrowse,transferNotice}:Props & {pack:Pack}) {
  const setup=storageStatus==='setup';
  const allowance=pack.storage_bytes;
  const valid=storageStatus==='ready' || storageStatus==='shortfall';
  const measured=!checking && valid && available!=null && allowance!=null;
  const delta=measured?available-allowance:undefined;
  const needed=delta!=null && delta<0?shortfall(-delta):null;
  const recovery=!setup && (checking || storageStatus!=='ready');
  const label=checking?'Checking storage…':({
    ready:'Enough space',shortfall:'Not enough space',unknown:'Storage unavailable',stale:'Plan out of date',setup:'Setup needed'
  })[storageStatus];
  const manual=safeLink(pack.manual_url);
  const notices=[...new Set(pack.assets.map(asset=>asset.notice?.trim()).filter(Boolean))];
  // The same action moves beside the warning during recovery. Preserve keyboard
  // focus across that move, without stealing it when another control was used.
  const restoreStorage=React.useRef(false);
  const storageRef=React.useCallback((node:HTMLButtonElement|null)=>{
    if (!node) restoreStorage.current=document.activeElement?.id==='download-storage';
    else if (restoreStorage.current) {
      restoreStorage.current=false;
      node.focus({preventScroll:true});
    }
  },[]);
  const storageLink=<Button ref={storageRef} variant="quiet" id="download-storage" onClick={onStorage}>View storage</Button>;
  return <>
    <h3>{title(pack.id)}</h3>
    <p className="download-description">{pack.description}</p>
    <div className="download-storage-status">
      <strong data-state={checking?'checking':storageStatus}>
        {!checking&&storageStatus==='ready'&&<span aria-hidden="true">✓ </span>}{label}
      </strong>
      {!recovery&&!setup&&storageLink}
    </div>
    {!setup&&<dl className="download-plan-summary">
      <dt>Destination</dt><dd>{destination(pack)}</dd>
      <dt>Estimated transfer</dt><dd>{size(pack.estimated_bytes)}</dd>
      <dt>Storage allowance</dt><dd>{size(allowance)}</dd>
      <dt>Available on drive</dt><dd>{measured?size(available):'Unavailable'}</dd>
      <dt>{needed?'Additional space needed':'Space after transfer'}</dt>
      <dd>{needed || (delta!=null?'At least '+size(delta,'down'):'Unavailable')}</dd>
    </dl>}
    {manual&&<p><a href={manual} target="_blank" rel="noopener noreferrer">{pack.id==='survival'?'Scouting America Wilderness Survival pamphlet (personal download)':'Open publisher’s download page'}</a></p>}
    {pack.id==='translation'&&onBrowse&&<Button onClick={()=>onBrowse('Translate')}>Open Translate</Button>}
    {!!pack.assets.length&&<Evidence key={pack.id} pack={pack}/>}
    {notices.map(notice=><p key={notice} className="download-asset-note">{notice}</p>)}
    {warning&&<p className="download-warning" role="status">{warning}</p>}
    {recovery&&<div className="download-recovery">
      <p>{checking?'Checking the current plan and available space…':needed?'Free up at least '+needed+' on this drive, then check again.':
        storageStatus==='shortfall'?'Available space changed. Free up space on this drive and check again.':
        storageStatus==='stale'?'Refresh the plan and review the updated details before downloading.':'Reconnect your drive and check the available space again.'}</p>
      <Button id="download-check" aria-disabled={checking} onClick={()=>{if(!checking)onCheck();}}>Check again</Button>
      {storageLink}
    </div>}
    {transferNotice}
    <Button variant="primary" className="download-start" disabled={busy||running||checking||!!warning||storageStatus!=='ready'||!measured||!!needed} onClick={onStart}>
      {busy?'Please wait…':running?'Downloading…':'Start download'} <Icon name="downloads"/>
    </Button>
    {!setup&&<p className="download-network-note">You’ll confirm before any files are transferred.</p>}
  </>;
}

export function DownloadChooser(props:Props) {
  const {pack,packs,reviewing,onSelect,onBack,announcement}=props;
  return <>
    <header className="download-header">
      <div><h1 id="view-title" tabIndex={-1}>Download</h1>
        <p>Choose a pack and review its storage needs before downloading.</p>
      </div>
      {packs.length>0&&<div className="pack-picker">
        <label htmlFor="download-pack">Choose a pack</label>
        <Dropdown id="download-pack" value={pack?.id||''} onChange={event=>onSelect(event.target.value)}>
          {!pack&&<option value="" disabled>Select a pack</option>}
          {packs.map(item=><option key={item.id} value={item.id}>{title(item.id)}</option>)}
        </Dropdown>
      </div>}
    </header>
    <span className="sr-only" role="status" aria-atomic="true">{announcement}</span>
    {packs.length>0&&<div className="download-columns" data-reviewing={reviewing}>
      <section className="download-pack-list" aria-label="Registered content packs">
        {packs.map(item=><PackCard key={item.id} pack={item} selected={pack?.id===item.id}
          active={props.running&&item.id===props.activePack} onSelect={onSelect}/>)}
      </section>
      <aside className="download-plan" aria-labelledby="download-plan-title">
        <Button className="download-back" onClick={onBack}><span aria-hidden="true">←</span> Back to packs</Button>
        <h2 id="download-plan-title" tabIndex={-1}>Plan preview</h2>
        {pack?<Plan {...props} pack={pack}/>:<p>Select a registered pack to inspect its plan.</p>}
      </aside>
    </div>}
  </>;
}
