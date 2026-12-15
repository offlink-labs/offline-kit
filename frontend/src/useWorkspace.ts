import {useCallback, useEffect, useLayoutEffect, useRef, useState} from 'react';
import {workspaceObservations, type WorkspaceObservation} from './workspaceObservation';

type Scope = WorkspaceObservation['scope'];
type Reading = {
  observation:WorkspaceObservation|null;
  lastSuccess:string|null;
  busy:Scope|null;
  failure:'unavailable'|'invalid'|'unsupported'|'invalidated'|'timeout'|null;
};

export type WorkspaceView = Omit<Reading,'failure'> & {
  message:string;
  summary:string;
  connection:string;
  catalog:string;
  capacity:string;
  canVerify:boolean;
  stale:boolean;
  invalidated:boolean;
  retryable:boolean;
  verify:()=>void;
  refresh:()=>void;
  invalidate:()=>void;
  isCurrent:()=>boolean;
};

const empty:Reading = {observation:null,lastSuccess:null,busy:null,failure:null};
const changed = 'Workspace changed. Reopen it to continue.';
const guidance:Record<string,string> = {
  disconnected:'Connect your workspace drive.',
  unselected:'Connect your workspace drive.',
  workspace_changed:changed,
  catalog_missing:'Catalog unavailable. Review catalog setup.',
  catalog_unsafe:'The catalog cannot be opened safely. Reopen the original workspace.',
  access_denied:'Access denied. Check access to the selected workspace.',
  interrupted_activation:'Workspace recovery required. Keep the original drive connected. Reopen the workspace before continuing.',
  partial:'Some locations could not be checked. Try again.',
  cancelled:'Check cancelled. Try again.',
  timed_out:'Check timed out. Try again.',
  unsupported:'This check is unavailable for this workspace.',
  low_space:'Storage is low. Review available space before downloading.',
  interrupted_download:'One download is incomplete. Keep the partial files for retry.',
  stale_plan:'Review the download plan again before transferring.',
  capacity_unknown:'Storage capacity unavailable. Try again.',
};
const failures = {
  invalidated:changed,
  timeout:'The workspace check timed out. Try again.',
  unsupported:'Workspace checks are unavailable in this version.',
  invalid:'The workspace response could not be verified. Try again.',
  unavailable:'Workspace check unavailable. Check the local service and try again.',
};

function requiresReopen(observation:WorkspaceObservation) {
  return observation.connection!=='connected' ||
    observation.issues.some(issue=>issue.code==='interrupted_activation');
}

export function formatBytes(bytes:number) {
  const units=['B','KB','MB','GB','TB','PB'];
  let index=0;
  while (bytes>=1000 && index<units.length-1) {
    bytes/=1000;
    index++;
  }
  return bytes.toLocaleString(undefined,{maximumFractionDigits:2})+' '+units[index];
}

// The launcher can replace a bearer without closing the tab. Only compare
// identities in memory, never expose the token to the view or history.
function launcherIdentity() {
  try { return sessionStorage.getItem('offlink.launcher.session'); }
  catch { return null; }
}

export function useWorkspace(detail:boolean):WorkspaceView {
  const [isCurrent] = useState(()=>{
    const initial=launcherIdentity();
    return ()=>launcherIdentity()===initial;
  });
  const [reading,setReading] = useState<Reading>(empty);
  const reader = useRef<ReturnType<typeof workspaceObservations>|null>(null);
  const pending = useRef<Scope|null>(null);
  const invalidate = useCallback(()=>{
    reader.current?.invalidate();
    reader.current=null;
    pending.current=null;
    setReading(previous=>previous.failure==='invalidated'?previous:{...empty,failure:'invalidated'});
  },[]);

  const check = useCallback(async(scope:Scope)=>{
    if (!isCurrent()) return invalidate();
    const active=reader.current;
    if (!active || pending.current) return;
    pending.current=scope;
    setReading(previous=>({...previous,busy:scope}));
    const result=await active.read(scope);
    if (reader.current!==active) return;
    if (!isCurrent() || result.state==='invalidated') return invalidate();
    if (result.state==='discarded') return;
    pending.current=null;
    if (result.state==='observed') {
      if (requiresReopen(result.observation)) {
        active.invalidate();
        reader.current=null;
      }
      setReading({...empty,observation:result.observation,lastSuccess:result.lastSuccess});
    } else if (result.state==='unsupported') {
      setReading({...empty,failure:'unsupported'});
    } else if (result.state==='invalid' || result.state==='unavailable') {
      setReading(previous=>({...previous,busy:null,failure:result.state,lastSuccess:result.lastSuccess}));
    }
  },[invalidate,isCurrent]);

  useEffect(()=>{
    reader.current=workspaceObservations(isCurrent);
    void check('status');
    const revalidate=()=>{ if (!isCurrent()) invalidate(); };
    window.addEventListener('storage',revalidate);
    window.addEventListener('focus',revalidate);
    window.addEventListener('pageshow',revalidate);
    return ()=>{
      window.removeEventListener('storage',revalidate);
      window.removeEventListener('focus',revalidate);
      window.removeEventListener('pageshow',revalidate);
      reader.current?.invalidate();
      reader.current=null;
      pending.current=null;
    };
  },[check,invalidate,isCurrent]);

  useLayoutEffect(()=>{
    if (!isCurrent()) invalidate();
    if (!detail && pending.current==='verify') {
      reader.current?.cancel();
      pending.current=null;
      setReading(previous=>({...previous,busy:null}));
    }
  });

  const {observation,lastSuccess,busy,failure}=reading;
  useEffect(()=>{
    if (!busy) return;
    const timer=window.setTimeout(()=>{
      if (pending.current!==busy) return;
      if (!isCurrent()) return invalidate();
      reader.current?.cancel();
      pending.current=null;
      setReading(previous=>({...previous,busy:null,failure:'timeout'}));
    },15000);
    return ()=>window.clearTimeout(timer);
  },[busy,invalidate,isCurrent]);

  const invalidated=failure==='invalidated' || (!!observation && requiresReopen(observation));
  const retryable=failure==='unsupported' || observation?.connection==='disconnected' || observation?.connection==='unselected';
  const unsupported=failure==='unsupported';
  const stale=!!observation && !!failure;
  // Verification feedback must not suspend replacement detection indefinitely.
  // Give each explicit check a full interval before returning to passive status.
  const verifying=busy==='verify';
  useEffect(()=>{
    if (invalidated || unsupported || verifying) return;
    const refreshVisible=()=>{ if (!document.hidden) void check('status'); };
    const timer=window.setInterval(refreshVisible,30000);
    document.addEventListener('visibilitychange',refreshVisible);
    return ()=>{
      window.clearInterval(timer);
      document.removeEventListener('visibilitychange',refreshVisible);
    };
  },[check,verifying,invalidated,unsupported]);

  const fallback=busy?'Checking…':'Unavailable';
  const connection=observation?{
    connected:'Connected',disconnected:'Disconnected',changed:'Changed',unselected:'No selection'
  }[observation.connection]:fallback;
  const catalog=observation?{
    available:'Available',missing:'Unavailable',unsafe:'Needs attention',unavailable:'Unavailable'
  }[observation.catalog]:fallback;
  const bytes=observation?.capacity;
  const capacity=bytes?formatBytes(bytes.free_bytes)+' free of '+formatBytes(bytes.total_bytes):fallback;
  const findings=observation?.issues.map(issue=>guidance[issue.code]??'Review the workspace before continuing.')??[];
  const warning=failure?failures[failure]:findings.join(' ');
  const summary=stale?'Last known values. The latest check failed.':
    warning.split('. ',1)[0] || (observation?.read_only?'Read-only workspace':'');
  const message=busy==='verify'?'Checking workspace…':stale?warning+' Previous reading is stale.':
    warning || (observation?.scope==='verify'?'No issues found in checked locations.':'');
  return {
    observation,busy,connection,catalog,capacity,summary,message,stale,invalidated,retryable,
    lastSuccess:lastSuccess?new Date(lastSuccess).toLocaleString(undefined,{dateStyle:'medium',timeStyle:'short'}):null,
    canVerify:!invalidated && !unsupported,
    verify:()=>{ if (detail) void check('verify'); },
    refresh:()=>{
      if (retryable && !reader.current) reader.current=workspaceObservations(isCurrent);
      void check('status');
    },
    invalidate,isCurrent,
  };
}
