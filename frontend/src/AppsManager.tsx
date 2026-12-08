import {Button} from '../../packages/ui/src/primitives';
import {useConfirmation} from '../../packages/ui/src/confirm';
import React, {useEffect, useRef, useState} from 'react';
import './settings.css';

type RuntimeApp={id:string;name:string;path:string;available:boolean};
type Runtime={apps:RuntimeApp[]};
async function runtimeRequest<T>(path:string,method='GET',body?:unknown):Promise<T>{
  const headers:Record<string,string>={};
  if(method!=='GET'){
    const session=await fetch('/api/session',{cache:'no-store'});
    if(!session.ok)throw new Error('Local session unavailable. Please retry.');
    headers['X-CSRF-Token']=(await session.json()).csrf_token;
    headers['Content-Type']='application/json';
  }
  const response=await fetch(path,{method,headers,cache:'no-store',body:body===undefined?undefined:JSON.stringify(body)});
  if(!response.ok){let message='App settings unavailable. Check the SSD and retry.';try{message=(await response.json()).detail||message;}catch{/* no response body */}throw new Error(message);}
  return response.json();
}
const bundleNames:Record<string,string>={kiwix:'Kiwix.app',vscode:'Visual Studio Code.app',opencode:'OpenCode.app',zed:'Zed.app',word:'Microsoft Word.app',excel:'Microsoft Excel.app',powerpoint:'Microsoft PowerPoint.app',onlyoffice:'ONLYOFFICE.app',libreoffice:'LibreOffice.app',vlc:'VLC.app',calibre:'calibre.app/Contents/ebook-viewer.app',preview:'Preview.app'};

export function AppsManager({appId,setup=false,onClose,onSaved}:{appId:string;setup?:boolean;onClose:()=>void;onSaved:()=>void}){
  const confirmAction = useConfirmation();

  const [app,setApp]=useState<RuntimeApp|null>(null),[path,setPath]=useState(''),[loading,setLoading]=useState(true),[busy,setBusy]=useState(false),[error,setError]=useState('');
  const [setupInfo,setSetupInfo]=useState<{name:string;description?:string;license?:string;website_url?:string;license_url?:string;download_url:string|null;installers:{id:string;path:string;ready_action:string}[];warnings:string[]}|null>(null);
  const [notice,setNotice]=useState('');
  const alive=useRef(true);
  useEffect(()=>{
    if(!setup)return;
    let active=true;
    void runtimeRequest<NonNullable<typeof setupInfo>>(`/api/runtime/apps/${encodeURIComponent(appId)}/setup`)
      .then(value=>{if(active)setSetupInfo(value);}).catch(reason=>{if(active)setError(String(reason));});
    return()=>{active=false;};
  },[appId,setup]);
  async function checkAgain(){
    setBusy(true);setError('');
    try{
      const runtime=await runtimeRequest<Runtime>('/api/runtime');
      if(!alive.current)return;
      const found=runtime.apps.find(entry=>entry.id===appId);
      if(!found)throw new Error('This app is no longer configurable. Refresh the library.');
      setApp(found);onSaved();
      if(found.available)onClose();
      else setNotice('App not found at the configured path. Find the installed app or finish installation, then check again.');
    }catch(reason){if(alive.current)setError(String(reason));}
    finally{if(alive.current)setBusy(false);}
  }
  useEffect(()=>{
    alive.current=true;
    void runtimeRequest<Runtime>('/api/runtime').then(runtime=>{
      if(!alive.current)return;
      const found=runtime.apps.find(entry=>entry.id===appId);
      if(!found)throw new Error('This app is no longer configurable. Refresh the library.');
      setApp(found);setPath(found.path);
    }).catch(reason=>{if(alive.current)setError(reason instanceof Error?reason.message:String(reason));})
      .finally(()=>{if(alive.current)setLoading(false);});
    return()=>{alive.current=false;};
  },[appId]);
  async function saveApp(event:React.FormEvent){
    event.preventDefault();
    if(!app||!(await confirmAction("Save app path", `Use this local application for ${app.name}?\n${path}\nThis saves its path only. It does not install or launch the app.`)))return;
    setBusy(true);setError('');
    try{
      await runtimeRequest<Runtime>('/api/runtime','PUT',{confirm:true,app_paths:{[app.id]:path}});
      onSaved();onClose();
    }catch(reason){setError(reason instanceof Error?reason.message:String(reason));}
    finally{if(alive.current)setBusy(false);}
  }
  async function browseFiles(){
    if(!app)return;
    setBusy(true);setError('');
    try{
      const result=await runtimeRequest<{cancelled:boolean;path?:string}>(`/api/runtime/apps/${encodeURIComponent(app.id)}/browse`,'POST');
      if(!result.cancelled&&result.path)setPath(result.path);
    }catch(reason){setError(reason instanceof Error?reason.message:String(reason));}
    finally{if(alive.current)setBusy(false);}
  }
  return <div className="app-path-editor" aria-label="App path configuration">
    {loading&&<p role="status">Checking app path…</p>}
    {error&&<p role="alert" className="settings-error">{error}</p>}
    {notice&&<p role="status">{notice}</p>}
    {setup&&app&&<section aria-label={`Install ${app.name}`}>
      <h3>Install {app.name}</h3>
      {setupInfo?.description&&<p>{setupInfo.description}</p>}
      {setupInfo?.license&&<p>License: {setupInfo.license}</p>}
      {setupInfo?.website_url?.startsWith('https://')&&<p><a href={setupInfo.website_url} target="_blank" rel="noopener noreferrer">Program website</a></p>}
      {setupInfo?.license_url?.startsWith('https://')&&<p><a href={setupInfo.license_url} target="_blank" rel="noopener noreferrer">License details</a></p>}
      {setupInfo?.installers.map(installer=><details key={installer.id}><summary>Review staged installer</summary><p>{installer.path}</p><p>{installer.ready_action}</p><p>Locate this file on the SSD in Finder. Verify its publisher and compatibility before opening it. Follow the macOS installation prompts, then check again below.</p></details>)}
      {setupInfo&&!setupInfo.installers.length&&<p>No matching staged installer is registered for this app.</p>}
      {setupInfo?.warnings.map(warning=><p key={warning} role="status">{warning}</p>)}
      {setupInfo?.download_url?<a href={setupInfo.download_url} target="_blank" rel="noopener noreferrer">Download app — official website (internet required)</a>:setupInfo&&<p>No separate download is registered. For apps included with macOS, check the system Applications folder.</p>}
      <p>After installation, select <strong>Check again</strong>. Use the path field below if the app was installed in another location.</p>
      <div className="app-path-actions app-setup-actions">
        <button type="button" className="secondary-button" disabled={busy} onClick={()=>void checkAgain()}>Check again</button>
        <button type="button" className="secondary-button" disabled={busy} onClick={onClose}>Close</button>
      </div>
    </section>}
    {app&&<details open={setup?undefined:true}><summary>{setup?'Already installed? Find the app':'Application path'}</summary><form onSubmit={event=>void saveApp(event)}>
      <label htmlFor={`app-path-${app.id}`}>Application path for {app.name}</label>
      <div className="app-path-picker"><input id={`app-path-${app.id}`} value={path} required disabled={busy} onChange={event=>setPath(event.target.value)}/><Button type="button" disabled={busy} onClick={()=>void browseFiles()}>Browse files</Button></div>
      <p className="settings-help">Choose the installed {bundleNames[app.id]||app.name} folder. Saving a path does not install or launch the app.</p>
      <div className="app-path-actions"><Button type="submit" disabled={busy}>Save app path</Button><Button variant="quiet" type="button" disabled={busy} onClick={onClose}>Cancel</Button></div>
    </form></details>}
    {!app&&!loading&&<Button variant="quiet" type="button" onClick={onClose}>Close</Button>}
  </div>;
}
