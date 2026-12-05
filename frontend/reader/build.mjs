import {rolldown} from 'rolldown';
import {createHash} from 'node:crypto';
import {mkdir,writeFile,readFile} from 'node:fs/promises';
const provenance=JSON.parse(await readFile('vendor/foliate-js/PROVENANCE.json','utf8'));
for(const [name,expected] of Object.entries(provenance.files)) {
  const actual=createHash('sha256').update(await readFile('vendor/foliate-js/'+name)).digest('hex');
  if(actual!==expected)throw new Error(`Vendored reader source changed: ${name}`);
}
// Single inline bundle: the sandbox needs no authenticated asset fetches or module imports.
const build = await rolldown({input:'reader/engine.js',plugins:[{name:'external-pdf-only',resolveId(source){if(source==='./pdf.js')return '\0pdf-disabled';},load(id){if(id==='\0pdf-disabled')return 'export function makePDF(){throw new Error("Use Preview for PDFs")}';}}]});
const result = await build.generate({format:'iife',codeSplitting:false});
const code = result.output.find(value=>value.type==='chunk').code.replace(/<\/script/gi,'<\\/script');
const hash = createHash('sha256').update(code).digest('base64');
const csp = `default-src 'none'; script-src 'sha256-${hash}'; style-src 'unsafe-inline' blob:; img-src blob: data:; font-src blob: data:; connect-src blob:; frame-src blob:; object-src 'none'; base-uri 'none'; form-action 'none'`;
await mkdir('public',{recursive:true});
await writeFile('public/reader.html',`<!doctype html><html lang="en"><head><meta charset="UTF-8"><meta http-equiv="Content-Security-Policy" content="${csp}"><meta name="viewport" content="width=device-width, initial-scale=1"><title>Book content</title><style>html,body{margin:0;width:100%;height:100%;overflow:hidden}foliate-view{display:block;width:100%;height:100%}</style></head><body><script>${code}</script></body></html>`);
const notices=await Promise.all(['LICENSE','ZIP-LICENSE','FFLATE-LICENSE'].map(name=>readFile('vendor/foliate-js/'+name,'utf8')));
await writeFile('public/reader-notices.txt',notices.join('\n\n'));
await build.close();
console.log('Built isolated offline ebook renderer');
