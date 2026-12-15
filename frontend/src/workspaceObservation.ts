// One reader per active session. The session owner invalidates it on replacement
// and cancels pending work on navigation. No reading outlives its session.
import schema from '../../schemas/dir-ui-observation.schema.json' with {type:'json'};
import {localApi} from './localApi';

type Scope = 'status' | 'verify';
type Issue = typeof schema.properties.issues.items.enum[number];
export type WorkspaceObservation = {
  schema_version: 1;
  scope: Scope;
  request_id: string;
  observed_utc: string;
  connection: 'connected' | 'disconnected' | 'changed' | 'unselected';
  catalog: 'available' | 'missing' | 'unsafe' | 'unavailable';
  coverage: 'complete' | 'partial' | 'unavailable';
  read_only: boolean;
  capacity: {total_bytes:number; free_bytes:number} | null;
  issues: Issue[];
};

export type WorkspaceResult =
  | {state:'observed'; observation:WorkspaceObservation; lastSuccess:string|null}
  | {state:'unavailable'|'invalid'; lastSuccess:string|null}
  | {state:'unsupported'|'invalidated'|'discarded'};

function exact(value:unknown, keys:string[]): value is Record<string,unknown> {
  return !!value && typeof value==='object' && !Array.isArray(value) &&
    Object.keys(value).length===keys.length && keys.every(key=>Object.hasOwn(value,key));
}

const bytes = (value:unknown):value is number =>
  typeof value==='number' && Number.isSafeInteger(value) && value>=0;

export function validWorkspaceObservation(value:unknown, scope:Scope):value is WorkspaceObservation {
  if (!exact(value,schema.required) || value.schema_version!==1 || value.scope!==scope ||
      typeof value.read_only!=='boolean' || typeof value.request_id!=='string' ||
      !/^[a-f0-9]{32}$/.test(value.request_id)) return false;
  const {observed_utc:utc,connection,catalog,coverage,capacity,issues} = value;
  if (typeof utc!=='string' || !/^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$/.test(utc) ||
      utc.startsWith('0000') || !Number.isFinite(Date.parse(utc)) ||
      new Date(utc).toISOString()!==utc.slice(0,-1)+'.000Z') return false;
  const fields = schema.properties;
  if (typeof connection!=='string' || !fields.connection.enum.includes(connection) ||
      typeof catalog!=='string' || !fields.catalog.enum.includes(catalog) ||
      typeof coverage!=='string' || !fields.coverage.enum.includes(coverage)) return false;
  if (capacity!==null && (!exact(capacity,['total_bytes','free_bytes']) ||
      !bytes(capacity.total_bytes) || !bytes(capacity.free_bytes) ||
      capacity.total_bytes===0 || capacity.free_bytes>capacity.total_bytes)) return false;
  if (!Array.isArray(issues) || issues.length>fields.issues.maxItems) return false;
  const codes = new Set<string>();
  for (const item of issues) {
    if (!exact(item,['code','severity','action']) || typeof item.code!=='string' ||
        codes.has(item.code) || (item.severity==='error' && !value.read_only) ||
        !fields.issues.items.enum.some(i=>i.code===item.code && i.action===item.action &&
          i.severity===item.severity)) return false;
    codes.add(item.code);
  }
  if (connection!=='connected') {
    return value.read_only && capacity===null && catalog==='unavailable' &&
      coverage==='unavailable' && codes.size===1 &&
      codes.has(connection==='changed'?'workspace_changed':connection);
  }
  // A blocked probe cannot also have a measured capacity or a usable catalog.
  if (coverage==='unavailable') {
    return value.read_only && capacity===null && catalog==='unavailable' && codes.size===1 &&
      ['access_denied','interrupted_activation','unsupported'].some(code=>codes.has(code));
  }
  if (coverage==='complete') {
    return capacity!==null && catalog==='available' &&
      [...codes].every(code=>['low_space','interrupted_download','stale_plan'].includes(code));
  }
  // Partial status and verification preserve each independently checked field.
  const expected = new Set<string>();
  if (catalog==='unavailable') return false;
  if (catalog!=='available') {
    if (!value.read_only) return false;
    expected.add('catalog_'+catalog);
  }
  if (capacity===null) expected.add('capacity_unknown');
  return expected.size>0 && expected.size===codes.size && [...expected].every(code=>codes.has(code));
}

// JSON.parse silently collapses repeated keys. Count object members before and
// after parsing, ignoring quoted values (which may themselves contain colons).
async function decode(response:Response):Promise<unknown> {
  if (!response.body || response.headers.get('content-type')?.split(';')[0].trim()!=='application/json')
    return null;
  const reader = response.body.getReader();
  const decoder = new TextDecoder('utf-8',{fatal:true});
  let source='', length=0;
  try {
    while (true) {
      const {done,value} = await reader.read();
      if (done) break;
      length+=value.byteLength;
      if (length>16384) return null;
      source+=decoder.decode(value,{stream:true});
    }
    source+=decoder.decode();
    return parseObservationJSON(source);
  } catch {
    return null;
  } finally {
    await reader.cancel().catch(()=>{});
  }
}

export function parseObservationJSON(source:string):unknown {
  let members=0;
  try {
    const parsed:unknown = JSON.parse(source,function(key,value) {
      if (key && !Array.isArray(this)) members++;
      return value;
    });
    // The probe emits plain integer tokens. Floating point conversion can
    // silently turn a fraction into a safe integer or underflow it to zero.
    let keys=0;
    for (const [token] of source.matchAll(/"(?:[^"\\]|\\.)*"\s*:?|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?/g)) {
      if (token.endsWith(':')) keys++;
      else if (!token.startsWith('"') && !/^\d+$/.test(token)) return null;
    }
    return keys===members ? parsed : null;
  } catch { return null; }
}

export function workspaceObservations(isCurrent:()=>boolean) {
  let active:AbortController|undefined;
  let lastSuccess:string|null = null;
  let ended = false;

  function cancel() {
    active?.abort();
    active=undefined;
  }
  function invalidate() {
    ended=true;
    lastSuccess=null;
    cancel();
  }

  async function read(scope:Scope):Promise<WorkspaceResult> {
    if (ended || !isCurrent()) {
      invalidate();
      return {state:'invalidated'};
    }
    cancel();
    if (scope!=='status' && scope!=='verify') return {state:'unsupported'};
    const request = active = new AbortController();
    try {
      const response = await localApi('/api/workspace/'+scope,{
        method:'GET',cache:'no-store',redirect:'error',signal:request.signal
      });
      const body = [200,503].includes(response.status) ? await decode(response) : null;
      if (active!==request || !isCurrent()) return {state:'discarded'};
      if (response.status===503 && exact(body,['code']) && body.code==='workspace_check_unavailable')
        return {state:'unavailable',lastSuccess};
      if (response.status===404 || response.status===405 ||
          (response.status===503 && (exact(body,['code']) ||
           (exact(body,['code','detail']) && typeof body.detail==='string')) &&
           body.code==='capability_unavailable')) {
        lastSuccess=null;
        return {state:'unsupported'};
      }
      if ([401,403,409,503].includes(response.status)) {
        invalidate();
        return {state:'invalidated'};
      }
      if (response.status!==200) return {state:'unavailable',lastSuccess};
      if (!validWorkspaceObservation(body,scope)) return {state:'invalid',lastSuccess};
      if (body.connection!=='connected') invalidate();
      else if (body.coverage==='complete') lastSuccess=body.observed_utc;
      return {state:'observed',observation:body,lastSuccess};
    } catch {
      return active===request && isCurrent() ? {state:'unavailable',lastSuccess} : {state:'discarded'};
    } finally {
      if (active===request) active=undefined;
      if (!ended && !isCurrent()) invalidate();
    }
  }
  return {read,cancel,invalidate};
}
