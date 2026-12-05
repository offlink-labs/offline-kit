export function shouldRefine(detail:{prepared?:boolean;overview?:boolean;limited:boolean;refined:boolean}|undefined,moving:boolean,pending:boolean,latest:boolean){
  return !!detail?.prepared&&!detail.overview&&detail.limited&&!detail.refined&&!moving&&!pending&&latest;
}

// Keep the first moving preview early, but avoid rebuilding it on every
// animation tick. Long drags still refresh; the final viewport bypasses this.
export function shouldLoadPreview(moving:boolean,now:number,last:number|undefined){
  return !moving || last===undefined || now-last>=250;
}

// Rendered queries load hit-test geometry and allocate feature wrappers. Most
// detail views contain points; avoid also querying all roads and polygons.
export function hasVisibleDetail(query:(layers:string[])=>{length:number}){
  return query(['regional-points']).length>0 ||
    query(['regional-roads']).length>0 || query(['regional-areas']).length>0;
}
