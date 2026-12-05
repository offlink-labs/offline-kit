import {test} from 'node:test';
import assert from 'node:assert/strict';
import {shouldRefine,shouldLoadPreview,hasVisibleDetail} from '../src/mapRequestPolicy.ts';
test('latest view gets refinement; movement or newer work takes priority',()=>{
 const preview={prepared:true,overview:false,limited:true,refined:false};
 assert.equal(shouldRefine(preview,false,false,true),true);
 assert.equal(shouldRefine(preview,true,false,true),false);
 assert.equal(shouldRefine(preview,false,true,true),false);
 assert.equal(shouldRefine(preview,false,false,false),false);
 assert.equal(shouldRefine({...preview,refined:true},false,false,true),false);
 assert.equal(shouldRefine({...preview,overview:true},false,false,true),false);
 assert.equal(shouldRefine({...preview,limited:false},false,false,true),false);
});
test('preview coalescing keeps early and long-drag updates and never delays the final view',()=>{
 assert.equal(shouldLoadPreview(true,80,undefined),true);
 assert.equal(shouldLoadPreview(true,160,80),false);
 assert.equal(shouldLoadPreview(true,330,80),true);
 assert.equal(shouldLoadPreview(false,161,80),true);
});
test('visibility existence remains equivalent for every combination of visible layers',()=>{
 for(let mask=0;mask<8;mask++){
  const calls:string[]=[];
  const names=['regional-points','regional-roads','regional-areas'];
  const visible=hasVisibleDetail(layers=>{calls.push(layers[0]);return {length:mask&(1<<names.indexOf(layers[0]))?1:0};});
  assert.equal(visible,mask!==0);
  if(mask&1)assert.deepEqual(calls,['regional-points']);
 }
});
