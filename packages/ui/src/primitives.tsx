import React from 'react';
import type {Capability} from '../../contracts/src/contracts';
import {CapabilityStatus} from './components';

import {Button, type ButtonProps} from './Button';
export {SearchField, SearchForm, SearchInput} from './Search';
export {Button, type ButtonProps} from './Button';
/** Supporting composition surface; appearance never implies readiness or success. */
export function Surface({tone='plain',className='',...props}:React.HTMLAttributes<HTMLElement>&{tone?:'plain'|'tint'}) {
  return <section {...props} className={`ui-surface ui-surface--${tone} ${className}`.trim()}/>;
}
export function FilterChip({selected,children,...props}:Omit<ButtonProps,'variant'|'aria-pressed'>&{selected:boolean}) {
  return <Button {...props} className={`ui-filter ${props.className||''}`} aria-pressed={selected}>{children}</Button>;
}
/** Details affordance only; capability is supplied by the validated platform adapter. */
export function ContentCard({title,metadata,capability,onInspect}:{title:string;metadata:string;capability:Capability;onInspect:()=>void}) {
  return <article className="ui-content-card"><h3><Button variant="quiet" onClick={onInspect}>{title}</Button></h3>
    <p>{metadata}</p><CapabilityStatus capability={capability}/></article>;
}
