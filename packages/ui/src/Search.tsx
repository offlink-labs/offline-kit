import React, {useId, useRef} from 'react';
import {Button} from './Button';

export function SearchForm({onSubmit, ...props}: React.ComponentProps<'form'>) {
  return <form {...props} role="search" onSubmit={event => {
    event.preventDefault();
    onSubmit?.(event);
  }}/>;
}

export function SearchInput({className='', ...props}: React.ComponentPropsWithRef<'input'>) {
  return <input type="search" {...props} className={`ui-search-input ${className}`.trim()}/>;
}

export function SearchField({id, label, value, onChange, onSearch, disabled=false, busy=false,
  description, icon, layout, className, clearable=true, onClear, maxLength}: {
  id?:string; label:string; value:string; onChange:(value:string)=>void; onSearch:(value:string)=>void;
  disabled?:boolean; busy?:boolean; description?:string; icon?:React.ReactNode; className?:string; layout?:'toolbar';
  clearable?:boolean; onClear?:()=>void; maxLength?:number;
}) {
  const toolbar = layout === 'toolbar';
  const generatedId=useId();
  const inputId=id ?? generatedId;
  const input=useRef<HTMLInputElement>(null);
  const submit=<Button type="submit" variant="signature" disabled={disabled} busy={busy} busyLabel="Searching…">Search</Button>;
  return <SearchForm className={className ?? 'ui-search'} onSubmit={()=>{if(!disabled&&!busy)onSearch(value);}}>
    <label className={toolbar?'sr-only':undefined} htmlFor={inputId}>{label}</label>
    {description&&<p id={`${inputId}-description`}>{description}</p>}
    <div className={toolbar?'search-input':'ui-actions'}>{icon}
      <SearchInput ref={input} id={inputId} type={toolbar?'text':'search'} placeholder={toolbar?label:undefined}
        value={value} maxLength={maxLength} disabled={disabled||busy} onChange={event=>onChange(event.target.value)}
        aria-describedby={description?`${inputId}-description`:undefined}/>
      {!toolbar&&submit}
      {clearable&&value&&<Button className={toolbar?'clear-query':undefined} variant={toolbar?'unstyled':'secondary'}
        disabled={disabled||busy} aria-label={toolbar?undefined:`Clear ${label}`} onClick={()=>{
          onChange(''); onClear?.(); input.current?.focus();
        }}>Clear</Button>}
    </div>
    {toolbar&&submit}
  </SearchForm>;
}
