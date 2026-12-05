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
    <button id={id} ref={trigger} type="button" className="ui-choice-trigger" aria-label={`${label}: ${options[selectedIndex]?.label}`} aria-haspopup="listbox" aria-expanded={open}
      onClick={()=>setOpen(current=>!current)} onKeyDown={event=>{if(event.key==='Escape'){setOpen(false);}else if(event.key==='ArrowDown'||event.key==='ArrowUp'){event.preventDefault();setOpen(true);requestAnimationFrame(()=>focusOption(selectedIndex+(event.key==='ArrowDown'?1:-1)));}}}>
      <span>{options[selectedIndex]?.label}</span><span className="ui-choice-chevron" aria-hidden="true"/>
    </button>
    {open&&<div className="ui-choice-list" role="listbox" aria-label={label} onKeyDown={event=>{
      const index=optionRefs.current.indexOf(document.activeElement as HTMLButtonElement);
      if(event.key==='Escape'){event.preventDefault();setOpen(false);trigger.current?.focus();}
      else if(event.key==='ArrowDown'||event.key==='ArrowUp'){event.preventDefault();focusOption(index+(event.key==='ArrowDown'?1:-1));}
      else if(event.key==='Home'||event.key==='End'){event.preventDefault();focusOption(event.key==='Home'?0:options.length-1);}
    }}>{options.map((option,index)=><button key={option.value} ref={node=>{optionRefs.current[index]=node;}} type="button" role="option" aria-selected={option.value===value}
      onClick={()=>choose(option.value)}>{option.label}</button>)}</div>}
  </div>;
}
