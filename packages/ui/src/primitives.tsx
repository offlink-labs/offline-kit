import React,{useId} from 'react';
import type {Capability} from '../../contracts/src/contracts';
import {CapabilityStatus} from './components';

export type ButtonProps=React.ButtonHTMLAttributes<HTMLButtonElement>&{
  variant?:'pill'|'signature'|'primary'|'secondary'|'quiet'|'destructive'; busy?:boolean; busyLabel?:string;
};
/** Native button semantics, no implicit submission; busy blocks duplicate activation. */
export function Button({variant='secondary',busy=false,busyLabel='Working…',disabled,className='',children,type='button',...props}:ButtonProps) {
  return <button {...props} type={type} className={`ui-button ui-button--${variant} ${className}`.trim()}
    disabled={disabled||busy} aria-busy={busy||undefined}>{variant==='signature'?<><span className="ui-button-label">{busy?busyLabel:children}</span><span className="ui-button-orb" aria-hidden="true">→</span></>:busy?busyLabel:children}</button>;
}
/** Supporting composition surface; appearance never implies readiness or success. */
export function Surface({tone='plain',className='',...props}:React.HTMLAttributes<HTMLElement>&{tone?:'plain'|'tint'}) {
  return <section {...props} className={`ui-surface ui-surface--${tone} ${className}`.trim()}/>;
}
export function FilterChip({selected,children,...props}:Omit<ButtonProps,'variant'|'aria-pressed'>&{selected:boolean}) {
  return <Button {...props} className={`ui-filter ${props.className||''}`} aria-pressed={selected}>{children}</Button>;
}
export function SearchField({label,value,onChange,onSearch,disabled=false,busy=false,description}:{
  label:string;value:string;onChange:(value:string)=>void;onSearch:(value:string)=>void;
  disabled?:boolean;busy?:boolean;description?:string;
}) {
  const id=useId();
  return <form className="ui-search" onSubmit={event=>{event.preventDefault();if(!disabled&&!busy)onSearch(value);}}>
    <label htmlFor={id}>{label}</label>
    {description&&<p id={`${id}-description`}>{description}</p>}
    <div className="ui-actions"><input id={id} type="search" value={value} disabled={disabled||busy}
      aria-describedby={description?`${id}-description`:undefined} onChange={event=>onChange(event.target.value)}/>
      <Button type="submit" variant="signature" disabled={disabled} busy={busy} busyLabel="Searching…">Search</Button>
      {value&&<Button disabled={disabled||busy} onClick={()=>onChange('')} aria-label={`Clear ${label}`}>Clear</Button>}
    </div></form>;
}
/** Details affordance only; capability is supplied by the validated platform adapter. */
export function ContentCard({title,metadata,capability,onInspect}:{title:string;metadata:string;capability:Capability;onInspect:()=>void}) {
  return <article className="ui-content-card"><h3><Button variant="quiet" onClick={onInspect}>{title}</Button></h3>
    <p>{metadata}</p><CapabilityStatus capability={capability}/></article>;
}
