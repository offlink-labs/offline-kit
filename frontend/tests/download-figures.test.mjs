import assert from 'node:assert/strict';
import test from 'node:test';
import {availableBytes, size} from '../src/downloadPlan.ts';

test('the minimum remaining space never rounds up to the original free space',()=>{
  assert.equal(size(282_000_000_000-1_800_000,'down'),(281.99).toLocaleString()+' GB');
  assert.equal(size(1_999_999,'down'),(1.99).toLocaleString()+' MB');
  assert.equal(size(999_999,'down'),(999.99).toLocaleString()+' KB');
  assert.equal(size(0,'down'),'0 B');
  assert.equal(size(1,'down'),'1 B');
});

test('read-only health cannot authorize a download even if capacity is known',()=>{
  const health={status:'ready',total_bytes:1000,free_bytes:500};
  assert.equal(availableBytes({...health,read_only:true}),undefined);
  assert.equal(availableBytes({...health,read_only:false}),500);
});

import {destination, planTerms, storageState, transferWarning} from '../src/downloadPlan.ts';

const asset={id:'guide',license:'CC0',source_url:'https://example.invalid/guide',destination:'knowledge/books/guide.epub'};
const pack={id:'guide',plan_id:'a'.repeat(64),estimated_bytes:10,max_bytes:20,storage_bytes:30,assets:[asset]};

test('capacity uses the full allowance and rejects invalid data',()=>{
  assert.equal(storageState(pack,30),'ready');
  assert.equal(storageState(pack,29),'shortfall');
  for(const bytes of [undefined,-1,NaN,Infinity,Number.MAX_SAFE_INTEGER+1])
    assert.equal(storageState(pack,bytes),'unknown');
  for(const invalid of [{plan_id:''},{storage_bytes:19},{estimated_bytes:21},{max_bytes:0}])
    assert.equal(storageState({...pack,...invalid},30),'stale');
});

test('a pack name cannot override an ambiguous or unsafe destination',()=>{
  assert.equal(destination(pack),'Library → Books');
  for(const path of ['maps/imports/map.osm','knowledge/books/../other','unknown/file'])
    assert.equal(destination({...pack,assets:[asset,{...asset,destination:path}]}),'See individual file destinations');
});

test('rights, sources and connectivity are independent of free space',()=>{
  assert.equal(transferWarning(pack,true),'');
  assert.ok(transferWarning(pack,false));
  for(const change of [{license:'CC0; Not recorded'},{source_url:'http://example.invalid'},{connector:'bundled'}]){
    const changed={...pack,assets:[{...asset,...change}]};
    assert.ok(transferWarning(changed,true));
    assert.notEqual(planTerms(changed),planTerms(pack));
  }
  assert.equal(planTerms({...pack,assets:[{...asset,checked_at:123}]}),planTerms(pack));
});
