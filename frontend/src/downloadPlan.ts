import type {Health,IconName} from './Home';
import categoryFormats from '../../packages/contracts/category-formats.json' with {type:'json'};
export type Asset = {connector?:string; id:string; edition?:string; license?:string; notice?:string; status:string; estimated_bytes:number; max_bytes:number; destination:string; source_url?:string; source_page?:string; downloaded_bytes?:number|null; downloaded_at?:number|null; checked_at?:number|null; refresh_days?:number; local_sha256?:string|null; publisher_sha256?:string|null; publisher_sha256_verified?:boolean};
export type Pack = {id:string; manual_url?:string; plan_id?:string; storage_bytes?:number; description:string; estimated_bytes:number; max_bytes:number; assets:Asset[]; has_local_content?:boolean};
export const date=(value?:number|null)=>value?new Date(value*1000).toLocaleDateString(undefined,{year:'numeric',month:'short',day:'numeric'}):'Not recorded';
export const title=(id:string)=>id.split('-').map(word=>word.charAt(0).toUpperCase()+word.slice(1)).join(' ');
export const sourceName=(asset:Asset)=>{try{return new URL(asset.source_url||'').hostname;}catch{return 'Not recorded';}};
export const status=(pack:Pack)=>!pack.assets.length?'Setup needed':pack.assets.every(asset=>asset.status==='VERIFIED')?'Downloaded':pack.assets.some(asset=>['FAILED','ERROR'].includes(asset.status))?'Needs attention':'Download needed';
export const packCategory=(packId:string)=>Object.entries(categoryFormats.categories).find(([,rule])=>('pack_ids' in rule&&(rule.pack_ids as string[]).includes(packId)))?.[0];

export function size(bytes?:number|null, rounding:'nearest'|'down'='nearest') {
  if (!count(bytes)) return 'Not recorded';
  if (bytes<1000) return bytes+' B';
  const [unit,label]=bytes>=1e9?[1e9,'GB'] as const:bytes>=1e6?[1e6,'MB'] as const:[1e3,'KB'] as const;
  // A lower bound must never round up, even when the allowance is tiny relative to the drive.
  const value=rounding==='down'?Math.floor(bytes/(unit/100))/100:bytes/unit;
  return value.toLocaleString(undefined,{maximumFractionDigits:2})+' '+label;
}

function categoryFor(path:string) {
  if (!path || path.includes('\\') || path.split('/').some(part=>!part || part==='.' || part==='..')) return;
  if (path.startsWith('maps/')) return 'Maps';
  return Object.entries(categoryFormats.categories).find(([,rule])=>
    ('directories' in rule?rule.directories:[rule.directory]).some(dir=>path.startsWith(dir+'/')))?.[0];
}

export function categoryName(pack:Pack) {
  if (!pack.assets.length) return packCategory(pack.id) || (pack.manual_url?'Manual download':'Unconfigured');
  const targets=new Set(pack.assets.map(a=>categoryFor(a.destination)));
  const [category]=targets;
  return targets.size===1 && category?category:'Mixed content';
}
export function destination(pack:Pack) {
  if (!pack.assets.length) return 'Not set';
  const category=categoryName(pack);
  return category==='Mixed content'?'See individual file destinations':'Library → '+category;
}
export function packIcon(pack:Pack):IconName {
  const category=categoryName(pack);
  if (category==='Maps') return 'map';
  if (category==='Programming') return 'code';
  return 'read';
}

function count(n:unknown):n is number {
  return typeof n==='number' && Number.isSafeInteger(n) && n>=0;
}

export function availableBytes(health:(Health & {read_only?:boolean})|null) {
  if (!health || health.read_only || health.status!=='ready' || !count(health.free_bytes)) return;
  if (health.total_bytes!=null && (!count(health.total_bytes) || health.total_bytes===0 || health.free_bytes>health.total_bytes)) return;
  return health.free_bytes;
}

export type StorageStatus='ready'|'unknown'|'shortfall'|'stale'|'setup';
export function storageState(pack:Pack, available:number|undefined):StorageStatus {
  if (!pack.assets.length) return 'setup';
  if (!pack.plan_id || !/^[a-f0-9]{64}$/.test(pack.plan_id) ||
      !count(pack.max_bytes) || !pack.max_bytes || !count(pack.estimated_bytes) ||
      pack.estimated_bytes>pack.max_bytes || !count(pack.storage_bytes) || pack.storage_bytes<pack.max_bytes)
    return 'stale';
  if (!count(available)) return 'unknown';
  return available<pack.storage_bytes?'shortfall':'ready';
}

export function transferWarning(pack:Pack,online:boolean) {
  if (!pack.assets.length) return 'This pack needs source setup before it can be downloaded.';
  for (const asset of pack.assets) {
    if (asset.connector==='bundled') return 'Bundled files are installed locally and cannot be downloaded.';
    if (!asset.license || asset.license.split(';').some(value=>/^(?:not recorded|unknown|missing)?$/i.test(value.trim())))
      return 'A license is required for every file before downloading.';
    try {
      const url=new URL(asset.source_url||'');
      if (url.protocol!=='https:' || url.username || url.password) throw new Error();
    } catch {return 'A registered HTTPS source is required for every file.';}
  }
  if (pack.max_bytes>2_000_000_000) return 'This pack exceeds the browser transfer limit of 2 GB.';
  if (!online) return 'Your browser reports no network connection. Reconnect before transferring.';
  return '';
}

// Local verification timestamps and installed state can change without changing
// what the user approved. Compare the transfer terms and the installer plan ID.
export function planTerms(pack:Pack) {
  return JSON.stringify([pack.id,pack.plan_id,pack.estimated_bytes,pack.max_bytes,pack.storage_bytes,
    pack.assets.map(a=>[a.id,a.edition,a.source_url,a.destination,a.license,a.notice,a.publisher_sha256,
      a.connector,a.estimated_bytes,a.max_bytes])]);
}
