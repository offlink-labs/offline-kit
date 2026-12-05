import assert from 'node:assert/strict';
import {readFile} from 'node:fs/promises';
import {pathToFileURL} from 'node:url';
const base=process.argv[2];
const prefs=await import(pathToFileURL(`${base}/ui/src/preferences.js`));
const view=await import(pathToFileURL(`${base}/ui/src/presentation.js`));
let checks=0;
for(const raw of [null,'{','[]','x'.repeat(513),JSON.stringify({...prefs.defaults,version:2}),
  JSON.stringify({...prefs.defaults,textSize:999}),JSON.stringify({...prefs.defaults,path:'/private/file'})]) {
  assert.deepEqual(prefs.decodePreferences(raw),prefs.defaults);checks++;
}
const data=new Map();const store={getItem:key=>data.get(key)??null,setItem:(key,value)=>data.set(key,value),removeItem:key=>data.delete(key)};
const setting={version:1,theme:'dark',textSize:150,motion:'reduce'};
assert.equal(prefs.savePreferences(store,{...setting,query:'must never persist',path:'/private'}),true);
assert.deepEqual(JSON.parse(data.get(prefs.preferenceKey)),setting);assert.deepEqual(prefs.loadPreferences(store),setting);checks+=3;
const denied={getItem(){throw Error('denied');},setItem(){throw Error('denied');},removeItem(){throw Error('denied');}};
assert.deepEqual(prefs.loadPreferences(denied),prefs.defaults);assert.equal(prefs.savePreferences(denied,setting),false);checks+=2;
const capability={contract_version:1,target:{library_id:'lib',item_id:'item',revision:'1'},action:'read',locations:['ssd'],access:'selection_required',reader:'supported',copy_state:'absent'};
assert.equal(view.capabilityView(capability).label,'Select SSD folder');
assert.equal(view.capabilityView({...capability,locations:['phone'],copy_state:'ready'}).label,'Ready offline');
assert.equal(view.capabilityView({...capability,locations:['phone'],copy_state:'ready',reader:'unsupported'}).label,'Unsupported format');checks+=3;
assert.throws(()=>view.operationView({contract_version:1,id:'copy',kind:'copy',destination:'phone',state:'completed',can_cancel:false}),/integrity_failed/);checks++;
const css=await readFile(new URL('../../packages/ui/src/legacy-tokens.css',import.meta.url),'utf8');
assert.equal(await readFile(new URL('../../frontend/public/assets/licenses/Unicode-LICENSE.txt',import.meta.url),'utf8'),
  await readFile(new URL('../../schemas/product/UNICODE-LICENSE.txt',import.meta.url),'utf8'));checks++;
function colors(block){return Object.fromEntries([...block.matchAll(/--ui-([a-z-]+):\s*(#[a-f0-9]{6})/g)].map(m=>[m[1],m[2]]));}
const light=colors(css.split(':root[data-theme=')[0]);
function luminance(hex){return [1,3,5].map(i=>parseInt(hex.slice(i,i+2),16)/255).map(c=>c<=.04045?c/12.92:((c+.055)/1.055)**2.4).reduce((sum,v,i)=>sum+v*[.2126,.7152,.0722][i],0);}
for(const theme of ['light','dark','contrast']) {
  const match=css.match(new RegExp(':root\\[data-theme="'+theme+'"\\] \\{([^}]+)\\}'));
  const values={...light,...(match?colors(match[1]):{})};
  for(const [fg,bg] of [['text','canvas'],['text','surface'],['muted','surface'],['muted','canvas'],['on-accent','accent'],['success','success-surface'],['warning','warning-surface'],['danger','surface'],['info','info-surface'],['special','special-surface']]) {
    const a=luminance(values[fg]),b=luminance(values[bg]);const ratio=(Math.max(a,b)+.05)/(Math.min(a,b)+.05);
    assert.ok(ratio>=4.5,`${theme} ${fg}/${bg}: ${ratio}`);checks++;
  }
}
console.log(`PASS: ${checks} shared UI preference, state and token contrast assertions`);
