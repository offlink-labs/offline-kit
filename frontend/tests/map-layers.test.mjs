import assert from 'node:assert/strict';
import {test} from 'node:test';
import {layers,namedFlavor} from '@protomaps/basemaps';
import {featureFilter} from '@maplibre/maplibre-gl-style-spec';
import {composeRegionalLayers} from '../src/mapLayers.ts';
const base=layers('world',namedFlavor('light'),{lang:'en'});
const region=layers('detail',namedFlavor('light'),{lang:'en'});
const result=composeRegionalLayers(base,region,[-10,-10,10,10],'region');
function accepts(layer,lon,lat,kind='locality') {
 const x=(lon+180)/360*8192;
 const y=(1-Math.log(Math.tan(Math.PI/4+lat*Math.PI/360))/Math.PI)/2*8192;
 return featureFilter(layer.filter,'test').filter({zoom:5},{type:1,properties:{kind},geometry:[[{x,y}]]},{z:0,x:0,y:0});
}
test('label ownership inside, outside and exactly on the boundary',()=>{
 const global=result.find(x=>x.id==='places_locality');
 const local=result.find(x=>x.id==='region-places_locality');
 for(const [lon,lat,inside] of [[0,0,true],[11,0,false],[-11,0,false],[0,11,false],[0,-11,false]]) {
  assert.equal(accepts(local,lon,lat),inside);
  assert.equal(accepts(global,lon,lat),!inside);
 }
 assert.notEqual(accepts(local,10,0),accepts(global,10,0),'quantized edge belongs to exactly one source');
 assert.equal(accepts(local,0,0,'country'),false,'original kind filter remains enforced');
});
test('one background, all geometry before labels, every filter compiles',()=>{
 assert.equal(result.filter(x=>x.type==='background').length,1);
 const first=result.findIndex(x=>x.type==='symbol');
 assert.ok(result.slice(first).every(x=>x.type==='symbol'));
 for(const layer of result)if(layer.filter)assert.doesNotThrow(()=>featureFilter(layer.filter,layer.id));
 assert.equal(base.find(x=>x.id==='places_locality').filter[0],'==','input not mutated');
});

test('cross-boundary line labels conservatively use global source',()=>{
 const line={id:'road',type:'symbol',source:'world','source-layer':'roads',filter:['==','kind','road'],layout:{'text-field':'{name}'}};
 const composed=composeRegionalLayers([line],[{...line,source:'detail'}],[-10,-10,10,10],'region');
 const geometry=[[-1,1],[-1,20]].map(pair=>pair.map(lon=>({x:(lon+180)/360*8192,y:4096})));
 for(let i=0;i<geometry.length;i++) {
  const feature={type:2,properties:{kind:'road'},geometry:[geometry[i]]};
  const passes=composed.map(layer=>featureFilter(layer.filter,'road').filter({zoom:8},feature,{z:0,x:0,y:0}));
  assert.deepEqual(passes,i===0?[false,true]:[true,false]);
 }
});
