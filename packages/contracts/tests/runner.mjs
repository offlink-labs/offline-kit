import fs from 'node:fs';
import {pathToFileURL} from 'node:url';
const c=await import(pathToFileURL(process.argv[2]).href);
const inputs=JSON.parse(fs.readFileSync(0,'utf8'));
const outputs=[];
for(const i of inputs) {
  try {
    let value;
    if(i.action==='validate') {c.validate(i.name,i.value);value={valid:true};}
    else if(i.action==='search')value=await c.metadataSearch(i.catalogs,i.request,i.capabilities??[]);
    else if(i.action==='readiness')value=c.readiness(i.value);
    else if(i.action==='job')value=c.adaptJob(i.value);
    else if(i.action==='normalize')value=c.normalize(i.value);
    else if(i.action==='parse')value=c.parse(i.value);
    else throw Error('Unknown test action');
    outputs.push(value);
  } catch(e) {
    if(!(e instanceof c.ContractError))throw e;
    outputs.push({error:e.code});
  }
}
process.stdout.write(JSON.stringify(outputs));
