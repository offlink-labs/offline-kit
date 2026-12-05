// Hold only a listener/timer, never another geometry snapshot. A queued preview
// must give the current source a chance to render instead of continually
// invalidating it. The deadline preserves progress during continuous movement.
export function waitForDetailFrame(map:{on:(event:'render',fn:()=>void)=>unknown;off:(event:'render',fn:()=>void)=>unknown;isSourceLoaded:(name:string)=>boolean;triggerRepaint:()=>unknown},signal:AbortSignal,deadlineMs=160):Promise<void>{
  if(signal.aborted)return Promise.resolve();
  return new Promise(resolve=>{
    const done=()=>{clearTimeout(timer);map.off('render',render);signal.removeEventListener('abort',done);resolve();};
    const render=()=>{if(map.isSourceLoaded('regional'))done();};
    const timer=setTimeout(done,deadlineMs);
    signal.addEventListener('abort',done,{once:true});map.on('render',render);map.triggerRepaint();
  });
}
