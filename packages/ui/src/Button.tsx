import React from 'react';

export type ButtonProps=React.ComponentPropsWithRef<'button'>&{
  variant?:'unstyled'|'pill'|'signature'|'primary'|'secondary'|'quiet'|'destructive'; busy?:boolean; busyLabel?:string;
};
/** Native button semantics, no implicit submission; busy blocks duplicate activation. */
export function Button({variant='secondary',busy=false,busyLabel='Working…',disabled,className='',children,type='button',...props}:ButtonProps) {
  return <button {...props} type={type} className={variant==='unstyled' ? className : `ui-button ui-button--${variant} ${className}`.trim()}
    disabled={disabled||busy} aria-busy={busy || props['aria-busy']}>{variant==='signature'?<><span className="ui-button-label">{busy?busyLabel:children}</span><span className="ui-button-orb" aria-hidden="true">→</span></>:busy?busyLabel:children}</button>;
}
