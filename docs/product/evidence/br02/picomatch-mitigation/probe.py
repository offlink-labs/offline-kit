import argparse,hashlib,json,shutil,subprocess
from pathlib import Path
parser=argparse.ArgumentParser(description='Disposable Picomatch restriction experiment; does not change installed dependencies or advisory policy.')
parser.add_argument('--packages',type=Path,required=True,help='Directory with integrity-verified extracted 4.0.4 and 4.0.7 packages')
parser.add_argument('--output',type=Path,required=True,help='New directory for restricted copies and results')
parser.add_argument('--node',required=True,help='Pinned Node 22.23.5 executable')
args=parser.parse_args()
ROOT=args.packages.resolve()
OUT=args.output.resolve()
OUT.mkdir(exist_ok=False)
NODE=args.node
assert subprocess.check_output([NODE,'--version'],text=True).strip()=='v22.23.5'
EXPECTED={'4.0.4':'ce57c04e04994b83e2ca566170fa192e6fe19d710bea6da00ce2f76d01c0dea4',
          '4.0.7':'4e1e05447668aa1e94366c5516a2bcd8f5fff800cc92b1d0cd7d77703b8618c4'}
results=[]
patterns=['+(*a)','*(a*)','+(*?)','*(?*a)','+(a|aa)','**/+(*a)']
for version in ('4.0.4','4.0.7'):
 original=ROOT/version; patched=OUT/(version+'-restricted')
 shutil.copytree(original,patched)
 parser=patched/'lib/parse.js'; before=parser.read_text()
 assert hashlib.sha256(before.encode()).hexdigest()==EXPECTED[version], 'Unexpected parser bytes'
 guard="\n  if (typeof input === 'string' && /[()]/.test(input)) { throw new Error('OFFLINE_KIT_UNSUPPORTED_GLOB'); }"
 after=before
 for signature in ('const parse = (input, options) => {','parse.fastpaths = (input, options) => {'):
  assert after.count(signature)==1
  after=after.replace(signature,signature+guard)
 parser.write_text(after)
 row={'version':version,'parser_before_sha256':hashlib.sha256(before.encode()).hexdigest(),'parser_after_sha256':hashlib.sha256(after.encode()).hexdigest(),'cases':[]}
 for mode,pkg in [('original',original),('restricted',patched)]:
  for pattern in patterns:
   js='const p=require(process.argv[1]);try { const r=p.makeRe(process.argv[2]); console.log(JSON.stringify({matched:r.test("a".repeat(30)+"!")})); } catch(e) { console.log(JSON.stringify({error:e.message})); }'
   try:
    run=subprocess.run([NODE,'-e',js,str(pkg),pattern],capture_output=True,text=True,timeout=1,check=True)
    output=json.loads(run.stdout)
   except subprocess.TimeoutExpired: output={'timeout_seconds':1}
   if mode=='restricted': assert output=={'error':'OFFLINE_KIT_UNSUPPORTED_GLOB'},output
   row['cases'].append({'mode':mode,'pattern':pattern,**output})
 js=r'''const assert=require('node:assert/strict');const p=require(process.argv[1]);const parse=require(process.argv[1]+'/lib/parse');
const deny=['+(*a)','*(a*)','+(*?)','*(?*a)','+(a|aa)','**/+(*a)','+(*)','a\\(b\\)'];
for(const pattern of deny) for(const f of [()=>p(pattern),()=>p.makeRe(pattern),()=>p.parse(pattern),()=>parse(pattern),()=>parse.fastpaths(pattern,{})]) assert.throws(f,/OFFLINE_KIT_UNSUPPORTED_GLOB/);
assert.throws(()=>p(['*.js','+(*a)']),/OFFLINE_KIT_UNSUPPORTED_GLOB/);
assert.throws(()=>p('*.js',{ignore:'+(*a)'}),/OFFLINE_KIT_UNSUPPORTED_GLOB/);
const globs=['**/.env','**/.env.*','**/*.{crt,pem,key,p12,pfx,cer,der}','**/.npmrc','**/.yarnrc.yml','**/.git/**'];
const matches=['.env','src/.env.local','src/key.pem','src/.npmrc','src/.yarnrc.yml','src/.git/config'];
for(let i=0;i<globs.length;i++) assert.equal(p(globs[i],{dot:true})(matches[i]),true);
assert.equal(p(globs,{dot:true})('src/App.tsx'),false);
console.log(JSON.stringify({entrypoint_and_ignore_rejection:'passed',fixed_vite_patterns:'passed'}));'''
 run=subprocess.run([NODE,'-e',js,str(patched)],capture_output=True,text=True,timeout=5)
 assert run.returncode==0,run.stderr
 row['controls']=json.loads(run.stdout);results.append(row)
(OUT/'results.json').write_text(json.dumps({'node':'22.23.5','scope':'Disposable parser restriction prototype; not installed in build or runtime','results':results},indent=2)+'\n')
print(json.dumps(results,indent=2))
