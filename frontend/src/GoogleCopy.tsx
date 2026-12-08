import {Button} from '../../packages/ui/src/primitives';
import {useConfirmation} from '../../packages/ui/src/confirm';
import React, {useEffect, useRef, useState} from 'react';
const formats:Record<string,string>={doc:'Docs',docx:'Docs',odt:'Docs',xls:'Sheets',xlsx:'Sheets',ods:'Sheets',ppt:'Slides',pptx:'Slides',odp:'Slides'};
async function post<T>(url:string, body:unknown={}):Promise<T>{
  const session=await fetch('/api/session',{cache:'no-store'});
  if(!session.ok)throw new Error('Local session unavailable.');
  const token=(await session.json()).csrf_token;
  const response=await fetch(url,{method:'POST',headers:{'Content-Type':'application/json','X-CSRF-Token':token},body:JSON.stringify(body),cache:'no-store'});
  const data=await response.json();
  if(!response.ok)throw new Error(typeof data.detail==='string'?data.detail:'Google action failed.');
  return data;
}
type GoogleCopyProps = {
  id:number|string; name:string; kind:string; available:boolean;
  children:(openGoogle:(()=>void)|undefined, busy:boolean)=>React.ReactNode;
};
export function GoogleCopy({id,name,kind,available,children}:GoogleCopyProps){
  const confirmAction = useConfirmation();

  const app=formats[name.split('.').pop()?.toLowerCase()||''];
  const [busy,setBusy]=useState(false),[message,setMessage]=useState(''),[url,setUrl]=useState('');
  const [authUrl,setAuthUrl]=useState('');
  const active=useRef(true);
  useEffect(()=>{active.current=true;return ()=>{active.current=false;};},[]);
  if(!available||typeof id!=='number'||!['projects','repositories'].includes(kind)||!app)return <>{children(undefined,false)}</>;
  async function upload(){
    if(busy)return;
    setBusy(true);setMessage('');setUrl('');
    try{
      const response=await fetch('/api/google/status',{cache:'no-store'});
      if(!response.ok)throw new Error('Google connection status unavailable.');
      const status=await response.json();
      if(!active.current)return;
      if(!status.connected){
        if(status.pending){setMessage('Finish Google sign-in, then repeat your Google action.');return;}
        if(!(await confirmAction("Connect Google Drive", 'Connect this kit to Google Drive? Google sign-in opens online. No document is uploaded until you confirm a specific copy.')))return;
        const auth=await post<{url:string}>('/api/google/connect',{confirm:true});
        setAuthUrl(auth.url);setMessage('Open Google sign-in below, then return and repeat your Google action.');return;
      }
      const preview=await post<{name:string;size:number;sha256:string;account:string;app:string}>(`/api/items/${id}/google/preview`);
      if(!active.current||!(await confirmAction("Upload copy", `Upload “${preview.name}” (${preview.size.toLocaleString()} bytes) to Google Drive for ${preview.account} and convert it to Google ${preview.app}? This creates a new cloud copy. Formatting may change. Your SSD original stays intact; edits do not sync back. Internet required.`)))return;
      const result=await post<{url:string}>(`/api/items/${id}/google/upload`,{confirm:true,sha256:preview.sha256,account:preview.account});
      if(!/^https:\/\/docs\.google\.com\/(document|spreadsheets?|presentation)\/d\/[A-Za-z0-9_-]+\/edit$/.test(result.url))throw new Error('Unexpected Google result. Check Drive before retrying.');
      const editUrl=result.url.replace('docs.google.com/spreadsheet/', 'docs.google.com/spreadsheets/');
      if(active.current)window.location.assign(editUrl);
      setUrl(editUrl);setAuthUrl('');setMessage('Cloud copy created. Open it below. Your local file is unchanged.');
    }catch(error){setMessage(error instanceof Error?error.message:'Upload failed. Check Drive before retrying.');}finally{setBusy(false);}
  }
  async function disconnect(){try{await post('/api/google/disconnect');setAuthUrl('');setMessage('Disconnected from this kit session. Existing Google copies remain.');}catch{setMessage('Could not disconnect.');}}
  return <>{children(()=>void upload(),busy)}<section className="google-copy"><p>Google {app} · Internet required · up to 5 MB</p><Button variant="quiet" type="button" className="google-disconnect" disabled={busy} onClick={()=>void disconnect()}>Disconnect Google</Button>{message&&<p role="status">{message}</p>}{authUrl&&<p><a href={authUrl} target="_blank" rel="noopener noreferrer">Sign in to Google</a></p>}{url&&<p><a href={url} target="_blank" rel="noopener noreferrer">Open Google {app} copy</a></p>}</section></>;
}
