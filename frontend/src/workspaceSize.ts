import {localApi} from './localApi';
import {parseObservationJSON,validWorkspaceObservation} from './workspaceObservation';

export const labels = {
  personal:'Personal files',downloaded:'Downloaded content',maps:'Maps',
  models:'AI models',system:'System & cache'
};
export type Category=keyof typeof labels;
export const categories=Object.keys(labels) as Category[];
type Measurement={allocated_bytes:number|null; logical_bytes:number};
export type Estimate={
  rows: Record<Category,Measurement|null>;
  partial:boolean;
  observed:string;
};

function record(value:unknown):value is Record<string,unknown> {
  return !!value && typeof value==='object' && !Array.isArray(value);
}
function count(value:unknown):value is number {
  return typeof value==='number' && Number.isSafeInteger(value) && value>=0;
}

export function estimate(value:unknown,id:string):Estimate|null {
  if (!record(value) || value.request_id!==id || value.scope!=='size' ||
      value.connection!=='connected' || !Array.isArray(value.issues) ||
      !record(value.categories) || Object.keys(value.categories).length!==categories.length) return null;
  const {categories:rows,...base}=value;
  const skipped=value.issues.filter(i=>i?.code==='partial');
  if (skipped.length>1) return null;
  if (skipped.length) {
    const [issue]=skipped;
    if (!record(issue) || Object.keys(issue).length!==3 || issue.severity!=='warning' ||
        issue.action!=='retry' || base.coverage!=='partial') return null;
    const remaining=value.issues.filter(i=>i?.code!=='partial');
    base.issues=remaining;
    if (!remaining.length) base.coverage='complete';
  }
  // Apply the same session, capacity and catalog checks as the status reader.
  base.scope='status';
  if (!validWorkspaceObservation(base,'status') || base.coverage==='unavailable') return null;
  let allocated=0, logical=0, checked=0;
  for (const key of categories) {
    const row=rows[key];
    if (row===null && skipped.length) continue;
    if (!record(row) || Object.keys(row).length!==2 || !count(row.logical_bytes) ||
        !(row.allocated_bytes===null || count(row.allocated_bytes))) return null;
    allocated+=row.allocated_bytes??0;
    logical+=row.logical_bytes;
    checked++;
  }
  if (!checked || !count(allocated) || !count(logical)) return null;
  return {rows:rows as Estimate['rows'],partial:value.coverage==='partial',observed:base.observed_utc};
}

export type Failure='busy'|'limit'|'invalidated'|'unavailable'|'unsupported';
export async function calculate(signal:AbortSignal, current:()=>boolean,
                                progress:(entries:number)=>void):Promise<Estimate|Failure> {
  const session=await localApi('/api/session',{signal,cache:'no-store',redirect:'error'});
  if (!session.ok) return [401,403,503].includes(session.status)?'invalidated':'unavailable';
  const {csrf_token,workspace_size}=await session.json();
  if (workspace_size!==1 || typeof csrf_token!=='string') return 'unsupported';
  if (signal.aborted || !current()) return 'invalidated';
  const response=await localApi('/api/workspace/size',{method:'POST',signal,cache:'no-store',
    redirect:'error',headers:{'X-CSRF-Token':csrf_token}});
  if ([401,403,503].includes(response.status)) return 'invalidated';
  if ([404,405].includes(response.status)) return 'unsupported';
  if (response.status!==200 || !response.body ||
      response.headers.get('content-type')?.split(';')[0]!=='application/x-ndjson') return 'unavailable';
  const reader=response.body.getReader();
  const decoder=new TextDecoder('utf-8',{fatal:true});
  let buffer='',id='',previous=-1,total=0;
  let result:Estimate|undefined;
  try {
    while (true) {
      const {value,done}=await reader.read();
      if (signal.aborted || !current()) return 'invalidated';
      if (done) return (buffer+decoder.decode())==='' && result ? result : 'unavailable';
      total+=value.length;
      if (total>131072) return 'unavailable';
      buffer+=decoder.decode(value,{stream:true});
      let end;
      while ((end=buffer.indexOf('\n'))!==-1) {
        if (signal.aborted || !current()) return 'invalidated';
        if (result || end>16384) return 'unavailable';
        const frame=parseObservationJSON(buffer.slice(0,end));
        buffer=buffer.slice(end+1);
        if (!record(frame)) return 'unavailable';
        if (Object.keys(frame).length===1 && (frame.error==='invalidated' ||
            frame.error==='limit' || frame.error==='busy')) return frame.error;
        if (!id && typeof frame.request_id==='string' && /^[a-f0-9]{32}$/.test(frame.request_id) &&
            frame.entries===0) id=frame.request_id;
        if (!id || frame.request_id!==id) return 'unavailable';
        if (Object.keys(frame).length===2 && count(frame.entries) && frame.entries>previous) {
          previous=frame.entries;
          progress(previous);
        } else {
          const parsed=estimate(frame,id);
          if (!parsed) return 'unavailable';
          result=parsed;
        }
      }
      if (buffer.length>16384) return 'unavailable';
    }
  } finally {await reader.cancel().catch(()=>{});}
}
