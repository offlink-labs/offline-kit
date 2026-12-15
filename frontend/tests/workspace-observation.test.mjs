// Run with node --test tests/workspace-observation.test.mjs in frontend.
import {test, beforeEach, afterEach} from 'node:test';
import assert from 'node:assert/strict';
import {registerHooks} from 'node:module';
import {readFileSync} from 'node:fs';

// Resolve the same extensionless import as Vite, without starting a server.
const hooks = registerHooks({resolve(name, context, next) {
  return next(['./localApi','./workspaceObservation'].includes(name) ? name+'.ts' : name, context);
}});
const {workspaceObservations} = await import('../src/workspaceObservation.ts');
const {estimate,calculate}=await import('../src/workspaceSize.ts');
hooks.deregister();

const fixtures = JSON.parse(readFileSync(new URL('../../tests/fixtures/dir-ui-observations.json', import.meta.url)));
const {ready} = fixtures;
const reader = () => workspaceObservations(()=>true);
const response = (body, status=200) => new Response(
  typeof body==='string' ? body : JSON.stringify(body),
  {status,headers:{'Content-Type':'application/json; charset=utf-8'}});
const original = globalThis.fetch;
let requests;
beforeEach(()=>{
  requests=[];
  globalThis.location={origin:'http://127.0.0.1:8000'};
  globalThis.fetch=async (path,options)=>{
    requests.push({path,options});
    return response(ready);
  };
});
afterEach(()=>{
  globalThis.fetch=original;
  delete globalThis.location;
  delete globalThis.sessionStorage;
});

test('both fixed routes use local authentication and refuse unrecognized commands',async()=>{
  const r=reader();
  for(const invalid of ['size','/etc','status?path=x','../verify']) {
    assert.deepEqual(await r.read(invalid),{state:'unsupported'});
  }
  assert.equal(requests.length,0);
  await r.read('status');
  assert.equal(requests[0].path,'/api/workspace/status');
  assert.equal(requests[0].options.cache,'no-store');
  const token='a'.repeat(43);
  globalThis.sessionStorage={getItem:key=>key==='offlink.launcher.session'?token:null};
  await r.read('verify');
  const {path,options}=requests[1];
  assert.equal(path.href,'http://127.0.0.1:8000/api/workspace/verify');
  assert.equal(options.method,'GET');
  assert.equal(options.headers.get('Authorization'),'Bearer '+token);
  assert.equal(options.credentials,'omit');
  assert.equal(options.redirect,'error');
});

test('status and verify observations match all applicable review fixtures',async()=>{
  for(const [name,observation] of Object.entries(fixtures)){
    if(observation.scope==='size') continue;
    const r=reader();
    globalThis.fetch=async()=>response(observation);
    const result=await r.read(observation.scope);
    assert.equal(result.state,'observed',name);
    assert.deepEqual(result.observation,observation);
    assert.equal(result.lastSuccess,observation.coverage==='complete'?observation.observed_utc:null);
    if(observation.connection!=='connected') assert.deepEqual(await r.read('status'),{state:'invalidated'});
  }
});

test('status and verification enforce the shared probe coverage matrix',async()=>{
  for (const scope of ['status','verify']) {
    const denied={...fixtures.access_denied,scope};
    const partial={...fixtures.catalog_missing,scope,capacity:null,
      issues:[...fixtures.catalog_missing.issues,...fixtures.capacity_unknown.issues]};
    for (const body of [partial,{...ready,scope,read_only:true},
      {...denied,issues:fixtures.unsupported.issues}]) {
      globalThis.fetch=async()=>response(body);
      assert.equal((await reader().read(scope)).state,'observed');
    }
    for (const body of [{...denied,capacity:ready.capacity},{...denied,catalog:'available'},
      {...denied,coverage:'partial'},{...partial,issues:fixtures.catalog_missing.issues},
      {...partial,coverage:'unavailable'},{...ready,scope,coverage:'partial',issues:fixtures.low_space.issues}]) {
      globalThis.fetch=async()=>response(body);
      assert.equal((await reader().read(scope)).state,'invalid');
    }
  }
});

test('malformed, ambiguous, invalid and private fields never reach the view',async()=>{
  const raw=JSON.stringify(ready);
  const invalid=[
    'not JSON',' '.repeat(16385)+raw,raw.replace('{','{"schema_ve\\u0072sion":2,'),
    raw.replace('"free_bytes":','"free_bytes":0,"free_bytes":'),
    raw.replace(String(ready.capacity.free_bytes),'1e-400'),
    raw.replace(String(ready.capacity.free_bytes),'100000000000.0000001'),
    raw.replace('"schema_version":1','"schema_version":1.0000000000000001'),
    {...ready,schema_version:2},{...ready,request_id:'private'},
    {...ready,scope:'verify'},{...ready,path:'/private/example'},
    {...ready,observed_utc:'2026-02-29T02:10:00Z'},
    {...ready,coverage:'partial'},{...ready,categories:{}},
    {...ready,catalog:'unsafe'},{...ready,catalog:'missing'},
    {...ready,connection:'changed'},{...ready,read_only:0},
    {...ready,issues:[{code:'low_space',severity:'warning',action:'delete'}]},
    {...ready,issues:[{code:'unknown',severity:'error',action:'retry'}]},
    {...ready,issues:[...fixtures.low_space.issues,...fixtures.low_space.issues]},
    {...ready,issues:fixtures.capacity_unknown.issues},
    {...ready,capacity:{...ready.capacity,debug:'private'}},
    ...[[-1,5],[6,5],[0,0],[2.5,10],[0,2**53]].map(([free_bytes,total_bytes])=>
      ({...ready,capacity:{free_bytes,total_bytes}})),
  ];
  for(const body of invalid){
    globalThis.fetch=async()=>response(body);
    assert.deepEqual(await reader().read('status'),{state:'invalid',lastSuccess:null});
  }
});

test('missing capability is distinct from session loss',async()=>{
  for(const [status,body] of [[404,{}],[405,{}],[503,{code:'capability_unavailable'}],
    [503,{code:'capability_unavailable',detail:'The capability is unavailable.'}]]){
    const r=reader();
    globalThis.fetch=async()=>response(body,status);
    assert.deepEqual(await r.read('status'),{state:'unsupported'});
    globalThis.fetch=async()=>response(ready);
    assert.equal((await r.read('status')).state,'observed');
  }
  for(const status of [401,403,409,503]){
    const r=reader();
    globalThis.fetch=async()=>response(ready);
    await r.read('status');
    globalThis.fetch=async()=>response({detail:'private'},status);
    assert.deepEqual(await r.read('status'),{state:'invalidated'});
    globalThis.fetch=async()=>response(ready);
    assert.deepEqual(await r.read('status'),{state:'invalidated'});
  }
});

test('only an exact transient probe failure permits a retry after HTTP 503',async()=>{
  const r=reader();
  await r.read('status');
  globalThis.fetch=async()=>response({code:'workspace_check_unavailable'},503);
  assert.deepEqual(await r.read('verify'),{state:'unavailable',lastSuccess:ready.observed_utc});
  globalThis.fetch=async()=>response(ready);
  assert.equal((await r.read('status')).state,'observed');
  for (const body of [
    {code:'workspace_check_unavailable',path:'/private/example'},
    {code:'capability_unavailable',identity:1},
    '{"code":"changed","code":"workspace_check_unavailable"}',
  ]) {
    globalThis.fetch=async()=>response(body,503);
    assert.deepEqual(await reader().read('verify'),{state:'invalidated'});
  }
});

test('service failure retains only the same-session check time and makes no disconnect claim',async()=>{
  const r=reader();
  await r.read('status');
  globalThis.fetch=async()=>{throw Error('/private/example')};
  assert.deepEqual(await r.read('verify'),{state:'unavailable',lastSuccess:ready.observed_utc});
  globalThis.fetch=async()=>response(fixtures.workspace_changed);
  assert.equal((await r.read('status')).lastSuccess,null);
  assert.deepEqual(await r.read('status'),{state:'invalidated'});
});

test('late replies cannot replace the active result after navigation, replacement or a new request',async()=>{
  for(const transition of ['cancel','invalidate','replace','supersede']){
    let current=true, release, signal;
    const r=workspaceObservations(()=>current);
    globalThis.fetch=(_,options)=>new Promise(resolve=>{release=resolve;signal=options.signal});
    const pending=r.read('status');
    if(transition==='replace') current=false;
    else if(transition==='supersede'){
      globalThis.fetch=async()=>response(ready);
      assert.equal((await r.read('status')).state,'observed');
    } else r[transition]();
    if(transition!=='replace') assert.equal(signal.aborted,true);
    release(response(fixtures.workspace_changed));
    assert.deepEqual(await pending,{state:'discarded'});
    current=true;
    globalThis.fetch=async()=>response(ready);
    const ended=['replace','invalidate'].includes(transition);
    assert.equal((await r.read('status')).state,ended?'invalidated':'observed');
  }
});

test('size validation rejects unknown categories, invalid totals, stale IDs and impossible coverage',()=>{
  const sample=fixtures.populated;
  const valid=v=>estimate(v,sample.request_id);
  assert.ok(valid(sample));
  assert.equal(estimate(fixtures.partial,fixtures.partial.request_id).rows.system,null);
  assert.equal(estimate(fixtures.logical_only,fixtures.logical_only.request_id).rows.personal.allocated_bytes,null);
  for (const change of [{request_id:'0'.repeat(32)},{scope:'verify'},{path:'/private'},
    {coverage:'partial'},{issues:[{code:'partial',severity:'warning',action:'retry'}]},
    ...[{maps:null},{debug:null},{system:{logical_bytes:1,allocated_bytes:-1}},
      {models:{logical_bytes:Number.MAX_SAFE_INTEGER,allocated_bytes:1}}]
      .map(fields=>({categories:{...sample.categories,...fields}}))]) {
    assert.equal(valid({...sample,...change}),null);
  }
});

test('size stream accepts chunk boundaries and rejects duplicate keys, reordered progress and trailing frames',async()=>{
  const {populated}=fixtures;
  const frame=entries=>JSON.stringify({request_id:populated.request_id,entries})+'\n';
  const end=JSON.stringify(populated)+'\n';
  const run=async text=>{
    const progress=[];
    globalThis.fetch=async (path,options)=>{
      if(path==='/api/session')return response({csrf_token:'test',workspace_size:1});
      assert.equal(path,'/api/workspace/size');
      assert.equal(options.method,'POST');
      assert.equal(options.headers['X-CSRF-Token'],'test');
      return new Response(new ReadableStream({start(controller){
        for(let i=0;i<text.length;i+=17)controller.enqueue(new TextEncoder().encode(text.slice(i,i+17)));
        controller.close();
      }}),{headers:{'Content-Type':'application/x-ndjson'}});
    };
    return [await calculate(new AbortController().signal,()=>true,n=>progress.push(n)),progress];
  };
  const [result,progress]=await run(frame(0)+frame(128)+end);
  assert.deepEqual(progress,[0,128]);
  assert.deepEqual(result.rows,populated.categories);
  for(const text of [end,frame(0)+frame(128)+frame(1)+end,frame(0)+end+end,
      frame(0)+end.replace('{','{"scope":"size",'),frame(0)+end.slice(0,-1)]) {
    assert.equal((await run(text))[0],'unavailable');
  }
});

test('a cancelled size request cannot post into a replacement session',async()=>{
  const controller=new AbortController();
  globalThis.fetch=async path=>{
    assert.equal(path,'/api/session');
    controller.abort();
    return response({csrf_token:'test',workspace_size:1});
  };
  assert.equal(await calculate(controller.signal,()=>true,()=>assert.fail()),'invalidated');
});

test('size capability and session checks precede the POST',async()=>{
  for (const [info,expected] of [[{csrf_token:'fixture'},'unsupported'],[{workspace_size:1},'unsupported'],
      [{workspace_size:1,csrf_token:'fixture'},'invalidated']]) {
    globalThis.fetch=async (path,options)=>{
      assert.equal(path,'/api/session');
      assert.equal(options.redirect,'error');
      assert.equal(options.cache,'no-store');
      return response(info);
    };
    assert.equal(await calculate(new AbortController().signal,()=>false,()=>assert.fail()),expected);
  }
});

test('cancelling within a buffered batch suppresses later progress and totals',async()=>{
  const controller=new AbortController();
  const result=fixtures.populated;
  const frames=[0,128,256].map(entries=>({request_id:result.request_id,entries}));
  const progress=[];
  globalThis.fetch=async (path,options)=>{
    if (path==='/api/session') return response({workspace_size:1,csrf_token:'fixture'});
    assert.equal(options.body,undefined);
    assert.equal(options.signal,controller.signal);
    const body=[...frames,result].map(value=>JSON.stringify(value)+'\n').join('');
    return new Response(body,{headers:{'Content-Type':'application/x-ndjson'}});
  };
  const value=await calculate(controller.signal,()=>true,n=>{
    progress.push(n);
    if (n===128) controller.abort();
  });
  assert.equal(value,'invalidated');
  assert.deepEqual(progress,[0,128]);
});
