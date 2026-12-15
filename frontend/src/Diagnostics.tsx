import React, {useEffect, useRef, useState} from 'react';
import {Button} from '../../packages/ui/src/primitives';
import {useConfirmation} from '../../packages/ui/src/confirm';
import {localApi} from './localApi';
import type {WorkspaceView} from './useWorkspace';
import './diagnostics.css';

type Report = {
  schema_version:number; created_at:string;
  application:{name:string; mode:string; build:string};
  system:{os:string; os_version:string|null; architecture:string};
  workspace:{status:string; free_gb:number|null; total_gb:number|null};
  components:{catalog:string; model_service:string; selected_model:string};
  diagnostics:{status:string; events:Record<string,unknown>[]};
};
const PREVIEW_LIFETIME = 10 * 60 * 1000;
const MAX_REPORT_BYTES = 1024 * 1024;

async function diagnosticRequest(path:string, method:string, current:()=>boolean) {
  if (!current()) throw new Error('Workspace changed. Reopen it to continue.');
  const session = await localApi('/api/session', {cache:'no-store'});
  if (!session.ok) throw new Error('Your local session is unavailable. Reopen Offline Kit and retry.');
  const token=(await session.json()).csrf_token;
  if (!current()) throw new Error('Workspace changed. Reopen it to continue.');
  const response = await localApi(path, {method, cache:'no-store', headers:{
    'X-CSRF-Token':token,
  }});
  if (!response.ok) throw new Error('Diagnostics are unavailable. Check the SSD and retry.');
  return response.json();
}

export function Diagnostics({workspace}:{workspace:WorkspaceView}) {
  const confirm = useConfirmation();
  const [report,setReport] = useState<Report|null>(null);
  const [includeEvents,setIncludeEvents] = useState(true);
  const [busy,setBusy] = useState(false), [error,setError] = useState(''), [notice,setNotice] = useState('');
  const [expires,setExpires] = useState(0);
  const generation = useRef(0), createButton = useRef<HTMLButtonElement>(null), heading = useRef<HTMLHeadingElement>(null);
  const alive=useRef(true), currentWorkspace=useRef(workspace);
  currentWorkspace.current=workspace;
  function isCurrent() {
    if (!alive.current || currentWorkspace.current.invalidated) return false;
    if (!currentWorkspace.current.isCurrent()) {
      currentWorkspace.current.invalidate();return false;
    }
    return true;
  }
  const preview = report ? JSON.stringify({...report, diagnostics:includeEvents ? report.diagnostics :
    {status:'excluded', events:[]}}, null, 2) + '\n' : '';

  useEffect(()=>{alive.current=true;return()=>{alive.current=false;generation.current++;};},[]);
  useEffect(()=>{
    if(workspace.invalidated) {generation.current++;setReport(null);setBusy(false);setNotice('');}
  },[workspace.invalidated]);
  useEffect(()=>{
    if (!report) return;
    heading.current?.focus();
    const timer = window.setTimeout(()=>{
      setReport(null);setNotice('The preview expired. Create a new report to review and export.');
      createButton.current?.focus();
    }, Math.max(0,expires-Date.now()));
    return ()=>window.clearTimeout(timer);
  },[report,expires]);

  async function create() {
    const current = ++generation.current;
    setBusy(true);setError('');setNotice('');setReport(null);
    try {
      const value:Report = await diagnosticRequest('/api/diagnostics/report','POST',()=>current===generation.current&&isCurrent());
      if (new Blob([JSON.stringify(value)]).size > MAX_REPORT_BYTES) throw new Error('The report is too large to preview. Clear diagnostics and retry.');
      if (current !== generation.current || !isCurrent()) return;
      setIncludeEvents(true);setExpires(Date.now()+PREVIEW_LIFETIME);setReport(value);
    } catch (e) {if(current===generation.current)setError(e instanceof Error?e.message:'Report unavailable. Retry.');}
    finally {if(current===generation.current)setBusy(false);}
  }

  function close() {
    setReport(null);setNotice('Preview discarded.');createButton.current?.focus();
  }

  function exportReport() {
    if (!isCurrent()) {setReport(null);setError('Workspace changed. Reopen it to continue.');return;}
    if (!report || Date.now() >= expires) {
      setReport(null);setNotice('The preview expired. Create a new report to review and export.');return;
    }
    const url = URL.createObjectURL(new Blob([preview],{type:'application/json;charset=utf-8'}));
    const link = document.createElement('a');
    link.href=url;link.download='offline-kit-support-report.json';
    document.body.append(link);link.click();link.remove();
    window.setTimeout(()=>URL.revokeObjectURL(url),1000);
    setNotice('Report download requested. Share the saved file only when you choose.');
  }

  async function clear() {
    if (!(await confirm('Clear diagnostics', 'Remove local diagnostic events? Saved conversations and source files stay on the SSD. Copies you already exported remain where you saved them.', true))) return;
    if (!isCurrent()) return;
    const current=++generation.current;
    setBusy(true);setError('');setNotice('');setReport(null);
    try {
      await diagnosticRequest('/api/diagnostics','DELETE',()=>current===generation.current&&isCurrent());
      if(current===generation.current)setNotice('Local diagnostics cleared. Previously exported copies remain where you saved them.');
    } catch (e) {if(current===generation.current)setError(e instanceof Error?e.message:'Diagnostics could not be cleared. Retry.');}
    finally {if(current===generation.current)setBusy(false);}
  }

  return <section className="panel settings-card diagnostics-card" aria-labelledby="diagnostics-title">
    <div className="diagnostics-intro">
      <div><h2 id="diagnostics-title">Diagnostics &amp; support</h2>
        <p>Diagnostics stay on this device. Nothing is sent automatically.</p>
        <p className="settings-help">Create a report of local health and recent startup and indexing results. Review it before saving a copy to share.</p></div>
      <aside className="diagnostics-boundary" aria-label="Report privacy">
        <strong>You choose what to share</strong>
        <p>Reports leave out prompts, conversations, file names, paths, credentials and raw logs.</p>
        <p>Events follow your memory retention setting, up to 2,000 records. Clearing memory keeps diagnostics; you can clear them here.</p>
      </aside>
    </div>
    <div className="diagnostics-actions">
      <Button ref={createButton} variant="signature" disabled={workspace.invalidated} busy={busy} busyLabel="Working locally…" onClick={()=>void create()}>Create support report</Button>
      <Button variant="destructive" disabled={busy||workspace.invalidated} onClick={()=>void clear()}>Clear diagnostics</Button>
    </div>
    {error&&<p className="settings-error" role="alert">{error}</p>}
    {notice&&<p className="settings-notice" role="status">{notice}</p>}
    {workspace.invalidated&&<p role="status">Workspace changed. Reopen it to continue.</p>}
    {report&&!workspace.invalidated&&<section className="diagnostics-preview" aria-labelledby="report-preview-title">
      <h3 id="report-preview-title" tabIndex={-1} ref={heading}>Preview support report</h3>
      <p>Everything in the saved file is shown below. This snapshot expires after 10 minutes.</p>
      <dl className="diagnostics-summary">
        <dt>Workspace</dt><dd>{report.workspace.status==='connected'?'Connected':'Unavailable'}</dd>
        <dt>Catalog</dt><dd>{report.components.catalog.replaceAll('_',' ')}</dd>
        <dt>Local model service</dt><dd>{report.components.model_service==='not_enabled'?'Not enabled in this app':report.components.model_service}</dd>
        <dt>Recent diagnostics</dt><dd>{report.diagnostics.status==='available'?`${report.diagnostics.events.length} ${report.diagnostics.events.length===1?'event':'events'}`:'Unavailable — the rest of this report can still be exported'}</dd>
      </dl>
      <label className="diagnostics-include"><input type="checkbox" checked={includeEvents} onChange={e=>setIncludeEvents(e.target.checked)}/><span>Include recent diagnostic events</span></label>
      <pre className="diagnostics-json" tabIndex={0} aria-label="Complete support report">{preview}</pre>
      <div className="diagnostics-actions"><Button variant="signature" onClick={exportReport}>Export report</Button><Button onClick={close}>Discard preview</Button></div>
      <p className="settings-help">Saves a readable JSON file through your browser’s download controls. Exported copies are outside Offline Kit’s retention controls.</p>
    </section>}
  </section>;
}
