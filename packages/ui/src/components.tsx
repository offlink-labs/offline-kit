import {Button} from './Button';
import {ChoiceDropdown} from './Dropdown';
import React,{useEffect,useId,useRef,useState} from 'react';
import type {Capability,Operation} from '../../contracts/src/contracts';
import {capabilityView,operationView,recoveryLabels,stateMessages,type Provenance,type StateCode} from './presentation';
import {applyPreferences,defaults,loadPreferences,savePreferences,type Presentation} from './preferences';

export function Badge({label,tone='neutral',icon}:{label:string;tone?:'neutral'|'ready'|'warning'|'danger';icon?:React.ReactNode}) {
  return <span className={`ui-badge ui-badge-${tone}`}>{icon??<svg className="icon" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{tone==='ready'?<><circle cx="12" cy="12" r="9"/><path d="m7 12 3 3 7-7"/></>:tone==='neutral'?<><path d="M3 3h8l10 10-8 8L3 11Z"/><circle cx="7" cy="7" r="1"/></>:<><circle cx="12" cy="12" r="9"/><path d="M12 7v6m0 4h.01"/></>}</svg>}{label}</span>;
}
export function CapabilityStatus({capability,onRecover}:{capability:Capability;onRecover?:(action:string)=>void}) {
  const state=capabilityView(capability);
  return <div className="ui-capability"><Badge label={state.label} tone={state.ready_offline?'ready':'warning'}/>
    {state.locations.map(location=><Badge key={location} label={location}/>)}
    {state.recovery&&onRecover&&<Button type="button" onClick={()=>onRecover(state.recovery!)}>{recoveryLabels[state.recovery]}</Button>}</div>;
}
export function StatePanel({code,title,detail,actionLabel,onAction}:{code:StateCode;title?:string;detail?:string;actionLabel?:string;onAction?:()=>void}) {
  const messages=stateMessages[code];
  return <div className="ui-state" data-state={code} role={['loading','empty','no_results','cancelled'].includes(code)?'status':'alert'}>
    <h3>{title||messages[0]}</h3><p>{detail||messages[1]}</p>
    {onAction&&actionLabel&&<Button type="button" onClick={onAction}>{actionLabel}</Button>}</div>;
}
function ProvenanceLink({url,label}:{url?:string|null;label?:string|null}) {
  const safe=!!url&&/^https:\/\/[^\s]+$/i.test(url);
  return safe?<a href={url!} target="_blank" rel="noopener noreferrer">{label||url}</a>:<>{label||url||'Not recorded'}</>;
}
export function ProvenanceDetails({value,origin}:{value:Provenance;origin?:string}) {
  return <dl className="ui-provenance">
    {value.application?<>
      <dt>Official website</dt><dd><ProvenanceLink url={value.website}/></dd>
      <dt>Download source</dt><dd><ProvenanceLink url={value.download}/></dd>
    </>:<><dt>Source</dt><dd>{value.source||'Source not recorded'}</dd></>}
    {origin&&<><dt>Origin</dt><dd>{origin}</dd></>}
    <dt>License</dt><dd><ProvenanceLink url={value.licenseUrl} label={value.license||'License not recorded'}/></dd>
    <dt>{value.application?'Version':'Edition'}</dt><dd>{value.edition||(value.application?'Version unavailable':'Edition not recorded')}</dd>
    <dt>Publication date</dt><dd>{value.published||'Publication date unknown'}</dd>
    <dt>Source review</dt><dd>{value.reviewed||'Source review date unknown'}</dd>
    <dt>Local integrity check</dt><dd>{value.integrity||'Local integrity check not recorded'}</dd>
    <dt>Publisher authentication</dt><dd>{value.publisherVerified?'Publisher checksum matched':'Publisher authentication not established'}</dd>
    {value.path&&<><dt>Local path</dt><dd>{value.path}</dd></>}
    {value.notice&&<><dt>Source notice</dt><dd>{value.notice}</dd></>}
  </dl>;
}
export function OperationProgress({operation,onCancel,onRecover}:{operation:Operation;onCancel?:()=>void;onRecover?:(action:string)=>void}) {
  const view=operationView(operation);
  return <section className="ui-operation" aria-label={view.title}><h3>{view.title}</h3>
    <p role="status">{view.state}{operation.done_bytes!=null?` · ${operation.done_bytes} bytes${operation.total_bytes!=null?` of ${operation.total_bytes}`:''}`:''}</p>
    {!['completed','cancelled','failed'].includes(operation.state)&&<progress aria-label={`${view.title} progress`} value={view.progress} max={1}/>}
    {operation.can_cancel&&onCancel&&<Button type="button" onClick={onCancel}>Cancel operation</Button>}
    {operation.error&&<StatePanel code={operation.error.code in stateMessages?operation.error.code as StateCode:'unknown'}
      actionLabel={recoveryLabels[operation.error.recovery]} onAction={onRecover?()=>onRecover(operation.error!.recovery):undefined}/>}
  </section>;
}
export function Confirmation({open,title,description,affected,confirmLabel,destructive=true,pillActions=false,busy=false,error,onCancel,onConfirm}:{open:boolean;title:string;description:string;
  affected:string[];confirmLabel:string;destructive?:boolean;pillActions?:boolean;busy?:boolean;error?:string;onCancel:()=>void;onConfirm:()=>void}) {
  const dialog=useRef<HTMLDialogElement>(null),cancel=useRef<HTMLButtonElement>(null);const id=useId();
  useEffect(()=>{
    if(!open)return;
    const origin=document.activeElement instanceof HTMLElement?document.activeElement:null;
    const node=dialog.current!;node.showModal();cancel.current?.focus();
    return()=>{node.close();if(origin?.isConnected)origin.focus();};
  },[open]);
  return <dialog ref={dialog} className="ui-dialog" aria-busy={busy||undefined} tabIndex={-1} aria-labelledby={`${id}-title`} aria-describedby={`${id}-description`}
    onKeyDown={event=>{if(event.key!=='Tab')return;const buttons=Array.from(dialog.current!.querySelectorAll<HTMLButtonElement>('button:not(:disabled)'));
      const first=buttons[0],last=buttons.at(-1);if(!first){event.preventDefault();return;}
      if(event.shiftKey&&document.activeElement===first){event.preventDefault();last?.focus();}
      else if(!event.shiftKey&&document.activeElement===last){event.preventDefault();first.focus();}}}
    onCancel={event=>{event.preventDefault();if(!busy)onCancel();}}>
    <h2 id={`${id}-title`}>{title}</h2><p id={`${id}-description`}>{description}</p>
    {error&&<p role="alert">{error}</p>}
    {affected.length>0&&<ul>{affected.map(item=><li key={item}>{item}</li>)}</ul>}<div className="ui-actions">
      <Button type="button" ref={cancel} className={pillActions?"ui-dialog-pill-cancel":undefined} disabled={busy} onClick={onCancel}>Cancel</Button>
      <Button type="button" variant={destructive?"destructive":pillActions?"pill":"primary"} className={destructive?"ui-danger":undefined} disabled={busy} onClick={onConfirm}>{confirmLabel}</Button>
    </div></dialog>;
}
export function PresentationSettings() {
  const [value,setValue]=useState<Presentation>(()=>{try{return loadPreferences(window.localStorage);}catch{return {...defaults};}});
  const [notice,setNotice]=useState('');const id=useId();
  function update(next:Presentation) {
    setValue(next);applyPreferences(next);
    let saved=false;try{saved=savePreferences(window.localStorage,next);}catch{/* denied storage remains session-local */}
    setNotice(saved?'Appearance saved on this device.':'Appearance changed for this session. Browser storage is unavailable.');
  }
  return <section className="panel ui-preferences" aria-label="Appearance"><h2>Appearance</h2>
    <p>These preferences stay in this browser. Content and activity are not stored here.</p>
    <div className="ui-preference-controls"><div className="ui-preference-row"><label htmlFor={`${id}-theme`}>Theme</label><ChoiceDropdown id={`${id}-theme`} label="Theme" value={value.theme} options={[{value:'light',label:'Light'},{value:'dark',label:'Dark'},{value:'contrast',label:'High contrast'}]} onChange={theme=>update({...value,theme:theme as Presentation['theme']})}/></div>
    <div className="ui-preference-row"><label htmlFor={`${id}-size`}>Text size</label><ChoiceDropdown id={`${id}-size`} label="Text size" value={String(value.textSize)} options={[100,125,150,200].map(size=>({value:String(size),label:`${size}%`}))} onChange={size=>update({...value,textSize:Number(size) as Presentation['textSize']})}/></div>
    <div className="ui-preference-row"><label htmlFor={`${id}-motion`}>Motion</label><ChoiceDropdown id={`${id}-motion`} label="Motion" value={value.motion} options={[{value:'system',label:'Follow system'},{value:'reduce',label:'Reduce motion'}]} onChange={motion=>update({...value,motion:motion as Presentation['motion']})}/></div></div>
    <Button type="button" onClick={()=>update({...defaults})}>Reset appearance</Button>
    {notice&&<p role="status">{notice}</p>}</section>;
}
