export const sourceLabel = (value:string) => ({local:'Local / unrecorded', 'configured-apps':'Configured apps',provisioning:'Staged installer registry'}[value]||value);
export const bytes = (value:number|null) => value==null?'Not recorded':value<1000?`${value} bytes`:value<1e6?`${(value/1e3).toFixed(1)} KB`:value<1e9?`${(value/1e6).toFixed(1)} MB`:`${(value/1e9).toFixed(2)} GB`;
