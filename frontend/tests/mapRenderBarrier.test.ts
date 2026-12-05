import {test} from 'node:test';
import assert from 'node:assert/strict';
import {waitForDetailFrame} from '../src/mapRenderBarrier.ts';
function fixture(){
 const listeners=new Set<()=>void>();let loaded=false;
 return {listeners,setLoaded:()=>{loaded=true;},emit:()=>listeners.forEach(fn=>fn()),on:(_e:string,fn:()=>void)=>listeners.add(fn),off:(_e:string,fn:()=>void)=>listeners.delete(fn),isSourceLoaded:()=>loaded,triggerRepaint:()=>{}};
}
test('waits for loaded source frame and removes listener',async()=>{
 const m=fixture();let finished=false;
 const p=waitForDetailFrame(m,new AbortController().signal).then(()=>{finished=true;});
 m.emit();await Promise.resolve();assert.equal(finished,false);
 m.setLoaded();m.emit();await p;assert.equal(finished,true);assert.equal(m.listeners.size,0);
});
test('aborted or nonrendering maps cannot retain the listener',async()=>{
 const m=fixture(),c=new AbortController();const p=waitForDetailFrame(m,c.signal);c.abort();await p;assert.equal(m.listeners.size,0);
 await waitForDetailFrame(m,c.signal);assert.equal(m.listeners.size,0);
 await waitForDetailFrame(m,new AbortController().signal,5);assert.equal(m.listeners.size,0);
});
