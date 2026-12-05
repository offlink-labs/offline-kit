import {test} from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {groupMapItems, mapFormat} from '../src/mapCatalog.ts';
const {regions} = JSON.parse(readFileSync(new URL('../../config/map-regions.json', import.meta.url)));
const file = (id,path,size=10,kind='maps') => ({id,path,size,kind,name:path.split('/').pop()});
const region = regions.find(r=>r.id==='es-valencia');
const raw = file(1,region.raw_path,100);
const derived = file(2,region.derived_path,200);

test('registered original and conversion become one region, preserving file identities',()=>{
 const items=[raw,derived];
 const [group]=groupMapItems(items,regions);
 assert.equal(group.name,'Valencia, Spain');
 assert.equal(group.size,300);
 assert.deepEqual(group.mapFiles,[raw,derived]);
 assert.equal(raw.name,'es-valencia-latest.osm.pbf');
 assert.equal(items.length,2);
});
test('five regions replace ten files, hiding metadata and damaged/partial files',()=>{
 const items=regions.flatMap((r,i)=>[file(i*2,r.raw_path),file(i*2+1,r.derived_path)]);
 items.push(file(20,'maps/raw/georgia.osm.pbf.corrupt'),
 file(22,'maps/raw/a.osm.pbf.part'),file(23,'maps/.staging/a.gpkg'));
 assert.equal(groupMapItems(items,regions).length,5);
});
test('loading another page merges formats, deduplicates repeated IDs and preserves first card identity',()=>{
 const first=groupMapItems([derived],regions);
 const next=groupMapItems([derived,raw,derived],regions);
 assert.equal(next.length,1);
 assert.equal(next[0].id,first[0].id);
 assert.equal(next[0].mapFiles.length,2);
 assert.equal(next[0].size,300);
});
test('filtered results show only matching formats, never invented companions',()=>{
 const [group]=groupMapItems([raw],regions);
 assert.deepEqual(group.mapFiles,[raw]);
 assert.equal(group.size,100);
});
test('unregistered maps, distinct editions and non-map files stay separate',()=>{
 const items=[raw,file(3,'maps/imports/es-valencia-latest.gpkg'),
 file(4,'maps/raw/es-valencia-2025.osm.pbf'),file(5,'knowledge/.notes.txt',10,'knowledge')];
 const result=groupMapItems(items,regions);
 assert.equal(result.length,4);
 assert.equal(result[1],items[1]);
 assert.equal(result[3],items[3]);
});
test('unknown size is not presented as a complete total',()=>{
 assert.equal(groupMapItems([raw,{...derived,size:null}],regions)[0].size,null);
});
test('display labels retain the underlying source paths',()=>{
 assert.equal(mapFormat(raw.path),'Low resolution');
 assert.equal(mapFormat(derived.path),'High resolution');
});
