import {SearchInput} from './Search';
import {Button} from './Button';
import React,{useEffect,useRef,useState} from 'react';
import './dropdown.css';

export function Dropdown({className = '', ...props}: React.SelectHTMLAttributes<HTMLSelectElement>) {
  return <select {...props} className={`ui-dropdown ${className}`.trim()}/>;
}

/** Styled menu for controls whose open options must match the app in native-picker browsers. */
export function ChoiceDropdown({id,label,value,options,onChange}:{id:string;label:string;value:string;options:{value:string;label:string}[];onChange:(value:string)=>void}) {
  const [open,setOpen]=useState(false);
  const root=useRef<HTMLDivElement>(null);
  const trigger=useRef<HTMLButtonElement>(null);
  const optionRefs=useRef<(HTMLButtonElement|null)[]>([]);
  const selectedIndex=Math.max(0,options.findIndex(option=>option.value===value));
  useEffect(()=>{
    if(!open)return;
    const dismiss=(event:PointerEvent)=>{if(!root.current?.contains(event.target as Node))setOpen(false);};
    document.addEventListener('pointerdown',dismiss);
    return()=>document.removeEventListener('pointerdown',dismiss);
  },[open]);
  function focusOption(index:number){optionRefs.current[(index+options.length)%options.length]?.focus();}
  function choose(next:string){onChange(next);setOpen(false);trigger.current?.focus();}
  return <div className="ui-choice-dropdown" ref={root}>
    <Button variant="unstyled" id={id} ref={trigger} type="button" className="ui-choice-trigger" aria-label={`${label}: ${options[selectedIndex]?.label}`} aria-haspopup="listbox" aria-expanded={open}
      onClick={()=>setOpen(current=>!current)} onKeyDown={event=>{if(event.key==='Escape'){setOpen(false);}else if(event.key==='ArrowDown'||event.key==='ArrowUp'){event.preventDefault();setOpen(true);requestAnimationFrame(()=>focusOption(selectedIndex+(event.key==='ArrowDown'?1:-1)));}}}>
      <span>{options[selectedIndex]?.label}</span><span className="ui-choice-chevron" aria-hidden="true"/>
    </Button>
    {open&&<div className="ui-choice-list" role="listbox" aria-label={label} onKeyDown={event=>{
      const index=optionRefs.current.indexOf(document.activeElement as HTMLButtonElement);
      if(event.key==='Escape'){event.preventDefault();setOpen(false);trigger.current?.focus();}
      else if(event.key==='ArrowDown'||event.key==='ArrowUp'){event.preventDefault();focusOption(index+(event.key==='ArrowDown'?1:-1));}
      else if(event.key==='Home'||event.key==='End'){event.preventDefault();focusOption(event.key==='Home'?0:options.length-1);}
    }}>{options.map((option,index)=><Button variant="unstyled" key={option.value} ref={node=>{optionRefs.current[index]=node;}} type="button" role="option" aria-selected={option.value===value}
      onClick={()=>choose(option.value)}>{option.label}</Button>)}</div>}
  </div>;
}

/** Searchable single-choice menu using the Song filter's embedded-search pattern. */
export function SearchDropdown({id,label,value,options,onChange,onFindDownloads}:{id:string;label:string;value:string;options:{value:string;label:string;available:boolean}[];onChange:(value:string)=>void;onFindDownloads:(query:string)=>void}) {
  const [query,setQuery]=useState('');
  const root=useRef<HTMLDetailsElement>(null);
  const visible=options.filter(option=>option.label.toLocaleLowerCase().includes(query.trim().toLocaleLowerCase()));
  useEffect(()=>{
    const dismiss=(event:PointerEvent)=>{if(!root.current?.contains(event.target as Node)&&root.current)root.current.open=false;};
    document.addEventListener('pointerdown',dismiss);
    return()=>document.removeEventListener('pointerdown',dismiss);
  },[]);
  return <details className="ui-search-dropdown" ref={root} onKeyDown={event=>{if(event.key==='Escape'&&root.current){root.current.open=false;root.current.querySelector('summary')?.focus();}}}>
    <summary id={id}>{options.find(option=>option.value===value)?.label||label}</summary>
    <div className="ui-search-dropdown-panel">
      <SearchInput aria-label={`Search ${label.toLowerCase()}`} placeholder="Search locations" value={query} maxLength={200} onChange={event=>setQuery(event.target.value)}/>
      <div className="ui-search-dropdown-options" role="group" aria-label={label}>
        {visible.map(option=><Button variant="unstyled" type="button" key={option.value} aria-pressed={value===option.value} onClick={()=>{onChange(option.value);if(root.current){root.current.open=false;root.current.querySelector('summary')?.focus();}}}>{option.label}<small>{option.available?'Available offline':'Search data not installed'}</small></Button>)}
      </div>
      {!visible.length&&<p>No installed search coverage matches this location.</p>}
      {query.trim()&&<Button type="button" onClick={()=>{onFindDownloads(query.trim());if(root.current)root.current.open=false;}}>Find downloads for “{query.trim()}”</Button>}
    </div>
  </details>;
}
