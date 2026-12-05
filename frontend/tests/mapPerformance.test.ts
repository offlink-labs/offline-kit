import {test} from 'node:test';
import assert from 'node:assert/strict';
import {MapPerformance} from '../src/mapPerformance.ts';
test('first render precedes final refinement and is recorded once',()=>{
 const p=new MapPerformance(), id=p.begin(100,15);
 p.visible(id,150);p.visible(id,200);p.settle(id,400,16);
 assert.equal(p.current?.firstVisibleMs,50);assert.equal(p.current?.settledMs,300);assert.equal(p.current?.state,'settled');
 p.settle(id,900,16);assert.equal(p.current?.settledMs,300);
});
test('interrupted and stale responses cannot complete a new gesture',()=>{
 const p=new MapPerformance(), old=p.begin(0,15), latest=p.begin(10,16);
 p.visible(old,20);p.settle(old,30,15);
 assert.equal(p.samples[0].state,'interrupted');assert.equal(p.current?.firstVisibleMs,null);
 p.visible(latest,50);p.fail();p.settle(latest,60,16);assert.equal(p.current?.state,'error');
});
test('empty detail does not invent first visibility; history is bounded',()=>{
 const p=new MapPerformance();
 for(let i=0;i<100;i++){const id=p.begin(i*10,15);p.settle(id,i*10+5,15);}
 assert.equal(p.samples.length,40);assert.equal(p.current?.firstVisibleMs,null);assert.equal(p.current?.settledMs,5);
});

test('phase timings ignore stale requests and retain queue and worker durations',()=>{
 const p=new MapPerformance(), id=p.begin(100,15);
 p.request(id,140);p.fetched(id,20,10);p.applied(id,180,20);p.visible(id,190);
 p.request(id,200);p.fetched(id,50,30);p.applied(id,280,30);p.settle(id,300,16);
 assert.deepEqual(p.current?.breakdown,{queueMs:40,fetchMs:70,serverMs:40,workerMs:50,firstRenderWaitMs:10,settledRenderWaitMs:20,requests:2,reused:0});
 p.begin(400,16);p.fetched(id,999,999);assert.equal(p.current?.breakdown.fetchMs,0);
});
