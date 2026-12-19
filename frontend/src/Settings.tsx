import {localApi, hasLauncherSession, signOutLauncher} from './localApi';
import {Button} from '../../packages/ui/src/primitives';
import {useConfirmation} from '../../packages/ui/src/confirm';
import {Dropdown} from '../../packages/ui/src/Dropdown';
import React, {useEffect, useRef, useState} from 'react';
import {Icon} from './Home';
import {Diagnostics} from './Diagnostics';
import './settings.css';
import {StorageSummary} from './StorageDetail';
import type {WorkspaceView} from './useWorkspace';
import {Confirmation,PresentationSettings} from '../../packages/ui/src/components';

type Preferences = {auto_save:boolean; retention_days:number; display_name:string|null};
type Runtime = {model:string;models:string[];model_available:boolean;service_available:boolean};
async function settingsRequest<T>(path:string, method:string, body:unknown, current:()=>boolean):Promise<T> {
  if (!current()) throw new Error('Workspace changed. Reopen it to continue.');
  const headers:Record<string,string> = {};
  if(method!=='GET') {
    const session=await localApi('/api/session',{cache:'no-store'});
    if(!session.ok)throw new Error('Local session unavailable. Please retry.');
    headers['X-CSRF-Token']=(await session.json()).csrf_token;
    headers['Content-Type']='application/json';
  }
  // Session exchange and confirmation can outlive the original Settings view.
  if (!current()) throw new Error('Workspace changed. Reopen it to continue.');
  const response=await localApi(path,{method,headers,cache:'no-store',body:body===undefined?undefined:JSON.stringify(body)});
  if(!response.ok){let message='Local settings unavailable. Check the SSD and retry.';try{message=(await response.json()).detail||message;}catch{/* no response body */}throw new Error(message);}
  return response.json();
}
export function Settings({workspace,onStorage}:{workspace:WorkspaceView;onStorage:()=>void}) {
  const confirmAction = useConfirmation();

  const [sessionEnded,setSessionEnded]=useState(false);
  const [deletePreview,setDeletePreview]=useState(false);
  const [preferences,setPreferences]=useState<Preferences|null>(null),[runtime,setRuntime]=useState<Runtime|null>(null);
  const [name,setName]=useState(''),[retention,setRetention]=useState('90'),[notice,setNotice]=useState(''),[error,setError]=useState('');
  const [busy,setBusy]=useState(false),[loading,setLoading]=useState(true);
  const loadVersion=useRef(0), alive=useRef(true);
  function request<T>(path:string, method='GET', body?:unknown) {
    return settingsRequest<T>(path,method,body,()=>{
      if (!alive.current) return false;
      if (!workspace.isCurrent()) {
        workspace.invalidate();
        return false;
      }
      return !workspace.invalidated || path==='/api/session/revoke';
    });
  }
  function accept(value:Preferences){if(!alive.current)return;setPreferences(value);setName(value.display_name||'');setRetention(String(value.retention_days));}
  async function load(){const version=++loadVersion.current;setLoading(true);setRuntime(null);setError('');try{const [p,r]=await Promise.all([request<Preferences>('/api/settings'),request<Runtime>('/api/runtime')]);if(alive.current&&version===loadVersion.current){accept(p);setRuntime(r);}}catch(e){if(alive.current&&version===loadVersion.current){setPreferences(null);setRuntime(null);setError(String(e instanceof Error?e.message:e));}}finally{if(alive.current&&version===loadVersion.current)setLoading(false);}}
  useEffect(()=>{
    alive.current=true;
    if (workspace.invalidated) setLoading(false);
    else void load();
    return ()=>{alive.current=false;loadVersion.current++;};
  },[workspace.invalidated]);
  async function action(work:()=>Promise<void>, success:string){setBusy(true);setError('');setNotice('');try{await work();setNotice(success);}catch(e){setError(String(e instanceof Error?e.message:e));}finally{setBusy(false);}}
  function update(change:Partial<Preferences>,message:string){void action(async()=>accept(await request<Preferences>('/api/settings','PUT',change)),message);}
  async function changeRetention(event:React.FormEvent){event.preventDefault();const days=Number(retention);if(!Number.isInteger(days)||days<1||days>3650){setError('Enter a whole number from 1 through 3650 days.');return;}if(days===preferences?.retention_days){setNotice('Memory retention is unchanged.');return;}if(!(await confirmAction("Change retention", `Change memory retention to ${days} days? Expired conversations, owned files, recent items, activity and saved reading progress/bookmarks are removed now. Previously deleted memory cannot be restored. Cited SSD source files remain.`, true)))return;update({retention_days:days},'Memory retention updated.');}
  async function changeModel(model:string){if(!model||model===runtime?.model)return;if(!(await confirmAction("Change model", `Use ${model} as the default local model? This changes a preference only; no model is downloaded.`)))return;void action(async()=>setRuntime(await request<Runtime>('/api/runtime','PUT',{confirm:true,model})),'Default local model saved.');}
  if(sessionEnded)return <section className="settings-page" aria-label="Settings"><section className="panel settings-card"><h2>Session ended</h2><p role="status">{notice}</p><p>Only unplug the drive after Terminal confirms “Safe to unplug”. If ejection is blocked, close the listed apps and retry there.</p></section></section>;
  return <section className="settings-page" aria-label="Settings">
    <header className="page-header"><h1 id="view-title" tabIndex={-1}>Settings</h1><p>A local workspace. No account required.</p></header>
    <PresentationSettings/>
    {hasLauncherSession()&&<section className="panel settings-card" aria-label="Browser session"><h2>Browser session</h2>
      <p>Sign out ends browser access to this open workspace. Closing a tab or restoring the browser does not reliably sign you out. Saved files and preferences remain.</p>
      <Button disabled={busy} onClick={()=>{void action(async()=>{
        if(await confirmAction('Sign out', 'End all browser sessions and pending sign-in links for this open workspace? This does not stop downloads or eject the drive.'))await signOutLauncher();
      },'');}}>Sign out</Button></section>}
    <Confirmation open={deletePreview} title="Delete memory" description="Delete the saved memory listed below? Preferences, operational logs and referenced SSD source files remain."
      affected={['Saved conversations and messages','Conversation-owned files','Recent items and user activity','Music listening history and saved playback','Reading progress, bookmarks and per-book appearance settings']} confirmLabel="Delete memory" busy={busy} error={error}
      onCancel={()=>setDeletePreview(false)} onConfirm={()=>{void action(async()=>{await request('/api/memory','DELETE');setDeletePreview(false);},'Saved memory deleted. Preferences and SSD source files remain.');}}/>
    {notice&&<p role="status" className="settings-notice">{notice}</p>}
    {error&&<div role="alert" className="settings-error"><p>{error}</p><Button disabled={busy||loading} onClick={()=>void load()}>Retry settings</Button></div>}
    {workspace.invalidated&&<p role="status">{workspace.message}</p>}
    {loading&&!preferences&&<p role="status">Loading local settings…</p>}
    <div className="settings-grid">{preferences&&<div className="settings-column">
      <section className="panel settings-card"><h2><Icon name="home"/>User info</h2><form onSubmit={event=>{event.preventDefault();update({display_name:name.trim()||null},'Display name saved.');}}><label htmlFor="display-name">Display name (optional)</label><input id="display-name" value={name} maxLength={120} autoComplete="off" placeholder="Your name" disabled={busy||loading} onChange={event=>setName(event.target.value)}/><Button variant="primary" type="submit" className="settings-save-name" disabled={busy||loading}>Save name</Button></form></section>
      {!hasLauncherSession()&&<section className="panel settings-card settings-session"><h2><Icon name="drive"/>Session &amp; drive</h2>
        <p className="settings-help">End your browser session, or safely eject the drive when you’re finished.</p>
        <div className="settings-session-actions">
          <Button disabled={busy||loading} onClick={async()=>{
            if(!(await confirmAction('End browser session','Sign out of this browser? The drive stays connected. Restart Offline Kit to sign in again.')))return;
            void action(async()=>{await request('/api/session/revoke','POST');window.location.replace('/');},'Browser session ended.');
          }}>End browser session</Button>
          <Button variant="destructive" disabled={busy||loading} onClick={async()=>{
            if(!(await confirmAction('Eject drive','End this session and stop Offline Kit services to safely eject the drive? Save your work first. Terminal will show the result; wait for “Safe to unplug” before disconnecting.')))return;
            void action(async()=>{await request('/api/drive/eject','POST',{confirm:true});setNotice('Session ended. Safe eject is running in Terminal. Wait for “Safe to unplug” before disconnecting the drive.');setSessionEnded(true);},'Session ended. Check Terminal for the eject result.');
          }}>Eject drive</Button>
        </div>
        <p className="settings-help">Eject opens Terminal to show progress and any apps keeping the drive in use.</p>
      </section>}
    </div>}<div className="settings-column">
      {preferences&&<>
      <section className="panel settings-card"><h2><Icon name="chat"/>Local model</h2><label htmlFor="selected-model">Selected model</label><Dropdown id="selected-model" value={runtime?.model||''} disabled={busy||loading||!runtime?.models.length} onChange={event=>changeModel(event.target.value)}>{(!runtime?.model||!runtime.models.includes(runtime.model))&&<option value={runtime?.model||''}>{runtime?.model?`${runtime.model} — unavailable`:'No model configured'}</option>}{runtime?.models.map(model=><option key={model} value={model}>{model}</option>)}</Dropdown><p className={`settings-readiness ${runtime?.model_available?'is-ready':''}`}><Icon name="check"/>{runtime?.model_available?'Runtime: Ready offline':runtime?.service_available?'Selected model unavailable':'Local runtime unavailable'}</p><p className="settings-help">Choose an installed model that fits available memory. Downloads and runtime installation are separate.</p><Button variant="quiet" type="button" className="settings-link" disabled={busy||loading} onClick={()=>{workspace.refresh();void load();}}>Refresh local status</Button></section>
      <section className="panel settings-card"><h2><Icon name="drive"/>Memory</h2><div className="settings-save"><div><label htmlFor="auto-save">Auto-save conversations</label><p>{preferences.auto_save?'Chats, listening history and playback progress are saved on this SSD.':'New chats and Music playback activity stay in this session.'}</p></div><label className="settings-switch"><input id="auto-save" type="checkbox" role="switch" checked={preferences.auto_save} disabled={busy||loading} onChange={event=>update({auto_save:event.target.checked},event.target.checked?'Auto-save enabled.':'Auto-save disabled. Existing history remains until deletion or expiry.')}/><span aria-hidden="true" className="settings-switch-track"/><span aria-hidden="true">{preferences.auto_save?'On':'Off'}</span></label></div><div className="settings-divider"/><form onSubmit={changeRetention}><label htmlFor="retention">Memory retention (days)</label><div className="settings-retention"><input id="retention" type="number" min="1" max="3650" step="1" required value={retention} disabled={busy||loading} onChange={event=>setRetention(event.target.value)}/><Button variant="primary" type="submit" disabled={busy||loading}>Change memory</Button></div><p className="settings-help">Changes require confirmation. Source files are preserved.</p></form><div className="settings-divider"/><Button variant="destructive" className="settings-wide" disabled={busy||loading} onClick={()=>setDeletePreview(true)}>Delete memory</Button></section>
      </>}
      <StorageSummary workspace={workspace} onStorage={onStorage} serviceAvailable={runtime?.service_available}/>
    </div></div>
    {preferences&&<div className="settings-reset"><Button className="settings-wide" disabled={busy||loading} onClick={async ()=>{if(!(await confirmAction("Reset local settings", 'Reset local settings, including display name, auto-save, retention, default model and app paths configured in Library → Apps? Saved conversations and SSD source files remain.', true)))return;void action(async()=>{accept(await request<Preferences>('/api/settings/reset','POST',{}));setRuntime(await request<Runtime>('/api/runtime'));},'Local settings reset. Saved conversations remain.');}}>Reset local settings</Button><p>Confirmation required. Resets preferences only.</p></div>}
    <Diagnostics workspace={workspace}/>
  </section>;
}
