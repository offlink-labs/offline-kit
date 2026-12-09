import {schemas, unicode} from './data.js';

export type Item = {
  id:string; revision:string; title:string; path:string; mime_type:string;
  size_bytes:number; sha256:string; source_kind:'personal'|'registered';
  integrity_verified_at:string; publisher_sha256_verified:boolean;
  source_id?:string; source_url?:string; license?:string; edition?:string;
  published_at?:string; verified_at?:string; publisher_sha256?:string; notice?:string;
  tags?:string[]; categories?:string[];
};
export type Catalog = {schema_version:1; library_id:string; revision:string; generated_at:string;
  items:Item[]; packs:{id:string; title:string; item_ids:string[]}[]};
export type ItemRef = {library_id:string; item_id:string; revision:string};
export type SearchRequest = {contract_version:1; query:string; limit?:number; offset?:number; snapshot?:string;
  filters?:Partial<Record<'library_ids'|'source_ids'|'mime_types'|'categories'|'availability',string[]>>};
export type Capability = {contract_version:1; target:ItemRef; action:'read'|'copy'|'share';
  locations:('ssd'|'phone'|'provider')[]; access:'catalog_known'|'selection_required'|'readable'|'unavailable';
  reader:'supported'|'unsupported'|'app_needed'|'runtime_needed'|'online_required';
  copy_state:'absent'|'queued'|'copying'|'verifying'|'ready'|'failed'|'deleting'};
export type Operation = {contract_version:1; id:string; kind:'download'|'index'|'copy'|'remove';
  destination:'ssd'|'phone'|'index'; state:'queued'|'running'|'verifying'|'deleting'|'completed'|'cancelled'|'failed';
  can_cancel:boolean; target?:ItemRef; done_bytes?:number; total_bytes?:number; verified?:boolean;
  temporary?:{owner_operation_id:string; paths:string[]};
  error?:{code:string; retryable:boolean; recovery:'retry'|'reselect'|'reconnect'|'free_space'|'inspect'|'upgrade'|'reconcile'}};

export class ContractError extends Error {
  constructor(public code='invalid_contract') {super(code);}
}
const fail=(code='invalid_contract'):never=>{throw new ContractError(code);};
const MAX_BYTES=8*1024*1024;
const object=(v:any):v is Record<string,any>=>v!==null && typeof v==='object' && !Array.isArray(v);
const scalarLength=(s:string)=>[...s].length;
function checkJson(v:any, depth=0):void {
  if(depth>24) fail();
  if(v===null || typeof v==='boolean') return;
  if(typeof v==='number') {if(!Number.isFinite(v)||Math.abs(v)>Number.MAX_SAFE_INTEGER) fail();}
  else if(typeof v==='string') {for(const c of v) if(c.codePointAt(0)!>=0xd800&&c.codePointAt(0)!<=0xdfff) fail();}
  else if(Array.isArray(v)) {for(const x of v) checkJson(x,depth+1);}
  else if(object(v)) {for(const [k,x] of Object.entries(v)) {checkJson(k,depth+1);checkJson(x,depth+1);}}
  else fail();
}
function bounded(v:any):void {checkJson(v);if(new TextEncoder().encode(JSON.stringify(v)).length>MAX_BYTES) fail();}
export function parse(text:string):unknown {
  if(typeof text!=='string'||new TextEncoder().encode(text).length>MAX_BYTES) fail();
  try {const v=JSON.parse(text);bounded(v);return v;} catch {return fail();}
}
function validDate(s:string):boolean {
  const m=/^([0-9]{4})-([0-9]{2})-([0-9]{2})T([0-9]{2}):([0-9]{2}):([0-9]{2})(?:\.[0-9]{1,6})?(Z|[+-]([0-9]{2}):([0-9]{2}))$/.exec(s);
  if(!m||m[0]!==s) return false;
  const y=+m[1],mo=+m[2],d=+m[3];
  const days=[31,(y%4===0&&(y%100!==0||y%400===0))?29:28,31,30,31,30,31,31,30,31,30,31];
  return y>=1&&mo>=1&&mo<=12&&d>=1&&d<=days[mo-1]&&+m[4]<24&&+m[5]<60&&+m[6]<60&&(!m[8]||(+m[8]<24&&+m[9]<60));
}
function validUri(s:string):boolean {
  if(/[\x00-\x20\x7f]/.test(s))return false;
  if(!/^[A-Za-z][A-Za-z0-9+.-]*:[A-Za-z0-9._~:/?#\[\]@!$&'()*+,;=%-]+$/.test(s)||/%(?![0-9A-Fa-f]{2})/.test(s)) return false;
  if(/^https?:/i.test(s)) {
    const m=/^https?:\/\/([^/?#]+)/i.exec(s);if(!m)return false;
    const authority=/^[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?(?::([0-9]{1,5}))?$/.exec(m[1]);
    return !!authority&&(!authority[1]||+authority[1]<=65535);
  }
  return true;
}
function validateSchema(v:any,s:any,root:any):void {
  if(s.$ref) {const parts=s.$ref.split('/');if(parts.length!==3||parts[0]!=='#'||parts[1]!=='$defs') fail();return validateSchema(v,root.$defs[parts[2]],root);}
  const kinds:Record<string,boolean>={object:object(v),array:Array.isArray(v),string:typeof v==='string',boolean:typeof v==='boolean',integer:Number.isSafeInteger(v)};
  if(s.type&&!kinds[s.type]) fail();
  if('const' in s&&v!==s.const) fail();
  if(s.enum&&!s.enum.includes(v)) fail();
  if(object(v)) {
    if((s.required??[]).some((k:string)=>!Object.hasOwn(v,k))) fail();
    for(const [k,x] of Object.entries(v)) {
      if(Object.hasOwn(s.properties??{},k)) validateSchema(x,s.properties[k],root);
      else if(s.additionalProperties===false) fail();
    }
  }
  if(Array.isArray(v)) {
    if(v.length>(s.maxItems??Number.MAX_SAFE_INTEGER)) fail();
    if(s.uniqueItems&&new Set(v.map(x=>JSON.stringify(x))).size!==v.length) fail();
    for(const x of v) validateSchema(x,s.items??{},root);
  }
  if(typeof v==='string') {
    if(scalarLength(v)<(s.minLength??0)||scalarLength(v)>(s.maxLength??Number.MAX_SAFE_INTEGER)) fail();
    if(s.pattern&&!new RegExp(s.pattern).test(v)) fail();
    if(s.format==='date-time'&&!validDate(v)) fail();
    if(s.format==='uri'&&!validUri(v)) fail();
  }
  if(typeof v==='number'&&(v<(s.minimum??-Number.MAX_SAFE_INTEGER)||v>(s.maximum??Number.MAX_SAFE_INTEGER))) fail();
  for(const clause of s.allOf??[]) {
    try {validateSchema(v,clause.if,root);} catch(e) {if(e instanceof ContractError) continue;throw e;}
    validateSchema(v,clause.then,root);
  }
}
export function safePath(s:string):string {
  if(typeof s!=='string'||!s||/[\\:%\x00-\x1f\x7f]/.test(s)||s.split('/').some(x=>['','.','..'].includes(x))) fail();
  return s;
}
export function validate(name:string,v:any):any {
  bounded(v);
  const versionKey=['catalog','identity'].includes(name)?'schema_version':'contract_version';
  if(object(v)&&versionKey in v&&typeof v[versionKey]!=='number')fail();
  if(object(v)&&versionKey in v&&v[versionKey]!==1) fail('incompatible_version');
  if(!Object.hasOwn(schemas,name)) fail();
  validateSchema(v,schemas[name],schemas[name]);
  if(name==='catalog') {
    const ids=new Set(),paths=new Set(),packs=new Set();
    for(const item of v.items) {
      const path=safePath(item.path);
      if(ids.has(item.id)||paths.has(path)) fail();ids.add(item.id);paths.add(path);
      if(item.publisher_sha256_verified&&item.publisher_sha256!==item.sha256) fail('integrity_failed');
    }
    for(const pack of v.packs) {
      if(packs.has(pack.id)||pack.item_ids.some((id:string)=>!ids.has(id))) fail();packs.add(pack.id);
    }
  }
  if(name==='operation') {
    if(['cancelled','failed'].includes(v.state)&&!v.error)fail();
    if(v.state==='deleting'&&v.kind!=='remove')fail();
    if(v.temporary) {
      if(v.temporary.owner_operation_id!==v.id)fail();
      v.temporary.paths.forEach(safePath);
    }
    if((v.done_bytes??0)>(v.total_bytes??Number.MAX_SAFE_INTEGER)) fail();
    if(v.state==='completed'&&['copy','download'].includes(v.kind)&&v.verified!==true) fail('integrity_failed');
    if(['completed','cancelled','failed'].includes(v.state)&&v.can_cancel) fail();
  }
  if(name==='identity') {
    const roots=new Set(),libraries=new Set();
    for(const library of v.libraries) {
      safePath(library.root);
      if(roots.has(library.root)||libraries.has(library.library_id))fail();
      roots.add(library.root);libraries.add(library.library_id);
      const keys=new Set(),ids=new Set(),paths=new Set();
      for(const item of library.items) {
        safePath(item.path);
        if(keys.has(item.key)||ids.has(item.id)||paths.has(item.path))fail();
        keys.add(item.key);ids.add(item.id);paths.add(item.path);
      }
    }
  }
  return v;
}
function assigned(n:number):boolean {
  let lo=0,hi=unicode.assigned_ranges.length;
  while(lo<hi) {const mid=(lo+hi)>>>1;if(unicode.assigned_ranges[mid][0]<=n)lo=mid+1;else hi=mid;}
  return lo>0&&n<=unicode.assigned_ranges[lo-1][1];
}
export function normalize(s:string):string {
  let run='',out='';
  for(const c of s) {if(assigned(c.codePointAt(0)!))run+=c;else{out+=run.normalize('NFKC')+c;run='';}}
  out+=run.normalize('NFKC');
  return [...out].map(c=>unicode.casefold[String(c.codePointAt(0))]??c).join('');
}
export function readiness(input:Capability) {
  const c=validate('capability',input) as Capability;
  const local=(c.locations.includes('phone')&&c.copy_state==='ready')||(c.locations.includes('ssd')&&c.access==='readable');
  if(c.copy_state==='deleting'&&!local)return {ready_offline:false,reason:'source_unavailable',recovery:'retry'};
  if(c.reader!=='supported')return {ready_offline:false,reason:'unsupported_capability',recovery:({app_needed:'configure_reader',runtime_needed:'configure_runtime',online_required:'connect_online'} as Record<string,string>)[c.reader]??'choose_reader'};
  if(local)return {ready_offline:true,reason:null,recovery:null};
  if(c.access==='selection_required')return {ready_offline:false,reason:'permission_required',recovery:'reselect'};
  return {ready_offline:false,reason:'source_unavailable',recovery:'reconnect'};
}
export function adaptJob(job:any):Operation {
  bounded(job);
  if(!object(job)||!['id','kind','state'].every(key=>Object.hasOwn(job,key)))fail();
  const states:Record<string,string>={queued:'queued',running:'running',verifying:'verifying',completed:'completed',done:'completed',succeeded:'completed',cancelled:'cancelled',failed:'failed',deleting:'deleting'};
  if(!Object.hasOwn(states,job.state))fail();
  const state=states[job.state],kind=job.kind;
  const out:any={contract_version:1,id:job.id,kind,state,destination:job.destination??(kind==='index'?'index':'ssd'),can_cancel:['queued','running','verifying'].includes(state)};
  for(const key of ['target','done_bytes','total_bytes','verified','temporary'])if(Object.hasOwn(job,key))out[key]=job[key];
  if(state==='failed')out.error=object(job.error)?job.error:{code:'unknown',retryable:false,recovery:'inspect'};
  if(state==='cancelled')out.error={code:'cancelled',retryable:true,recovery:'retry'};
  return validate('operation',out);
}
const compare=(a:string,b:string):number=>{const x=[...a].map(c=>c.codePointAt(0)!),y=[...b].map(c=>c.codePointAt(0)!);for(let i=0;i<Math.min(x.length,y.length);i++)if(x[i]!==y[i])return x[i]-y[i];return x.length-y.length;};
export async function metadataSearch(catalogs:Catalog[],request:SearchRequest,capabilities:Capability[]=[]) {
  validate('search',request);bounded(catalogs);bounded(capabilities);
  if(!Array.isArray(capabilities))fail();
  if(!Array.isArray(catalogs)||catalogs.length>100)fail();
  catalogs.forEach(c=>validate('catalog',c));
  if(new Set(catalogs.map(c=>c.library_id)).size!==catalogs.length)fail();
  const caps=new Map<string,boolean>();
  for(const c of capabilities) {
    validate('capability',c);const key=JSON.stringify([c.target.library_id,c.target.item_id,c.target.revision,c.action]);
    if(caps.has(key))fail();caps.set(key,readiness(c).ready_offline);
  }
  const rows:{library:string;item:Item;ready:boolean}[]=[],fingerprint:any[]=[];
  for(const c of [...catalogs].sort((a,b)=>compare(a.library_id,b.library_id))) {
    const prints:any[]=[];
    for(const i of [...c.items].sort((a,b)=>compare(a.id,b.id))) {
      const ready=caps.get(JSON.stringify([c.library_id,i.id,i.revision,'read']))??false;
      prints.push([i.id,i.revision,i.title,i.path,i.mime_type,i.source_id??'',i.tags??[],i.categories??[],i.sha256,ready]);
      rows.push({library:c.library_id,item:i,ready});
    }
    fingerprint.push([c.library_id,c.revision,prints]);
  }
  const digest=await globalThis.crypto.subtle.digest('SHA-256',new TextEncoder().encode(JSON.stringify(fingerprint)));
  const token='v1:'+Array.from(new Uint8Array(digest),b=>b.toString(16).padStart(2,'0')).join('');
  if((request.snapshot??token)!==token||((request.offset??0)>0&&!request.snapshot))fail('conflict');
  const filters=request.filters??{};
  if(filters.availability?.some(x=>!['ready_offline','unavailable'].includes(x)))fail();
  const terms=normalize(request.query).split(/[\u0009-\u000d\u0020\u0085\u00a0\u1680\u2000-\u200a\u2028\u2029\u202f\u205f\u3000]+/).filter(Boolean);
  const matches=rows.filter(({library,item,ready})=>{
    const values=[normalize(item.title),normalize(item.path.split('/').at(-1)!),...(item.tags??[]).map(normalize)];
    if(!terms.every(t=>values.some(v=>v.includes(t))))return false;
    const fields:Record<string,string[]>={library_ids:[library],source_ids:[item.source_id??''],mime_types:[item.mime_type],categories:item.categories??[],availability:[ready?'ready_offline':'unavailable']};
    return Object.entries(filters).every(([key,wanted])=>!wanted?.length||wanted.some(x=>fields[key].includes(x)));
  });
  matches.sort((a,b)=>compare(normalize(a.item.title),normalize(b.item.title))||compare(a.library,b.library)||compare(a.item.id,b.item.id));
  const offset=request.offset??0,limit=request.limit??50;
  return {contract_version:1,snapshot:token,total:matches.length,refs:matches.slice(offset,offset+limit).map(({library,item})=>({library_id:library,item_id:item.id,revision:item.revision})),next_offset:offset+limit<matches.length?offset+limit:null};
}


/** Additive desktop citation records; historical string citations remain valid. */
export type ReceiptCitation = {
  kind:'installed_passage'; label:string; document_id:string; document_edition:string;
  title:string; receipt_id:string; catalog_release:string; packs:{id:string;edition:string}[];
  asset_id:string; asset_version:string; sha256:string; path:string; member:string|null;
  locator:string; source_url:string|null; published_at:string|null; source_verified_at:string|null;
  publisher_sha256_verified:boolean; excerpt_sha256:string;
  credits:{name:string;role:string}[]; rights:Record<string,unknown>; notice:string|null;
};
export type MetadataCitation = {
  kind:'catalog_metadata'|'receipt_metadata'; label:string; document_id:string;
  document_edition:string; catalog_release:string; catalog_digest:string;
  receipt_ids:string[]; title:string; source_url:string|null;
};
export type SupportingExcerpt = {file_id:number; sha256:string; excerpt:string; excerpt_sha256:string; basis:'retrieved_context'};
export type AnswerCitation = string | ((ReceiptCitation | MetadataCitation | {kind:'library_navigation';label:string;category:string;query?:string;track_id?:string} | {kind:'local_file';label:string;path:string;item_id?:number}) & {support?:SupportingExcerpt});
export type ChatScope = {file_ids:number[]; repository_id?:string|null};
export type ConversationContext = {version:1; scope:ChatScope; source_versions:Record<string,string>; source_labels?:Record<string,string>; anchor:string; recent_questions:string[]};
export type RequirementEvidence = {retrieval_missing_sources?:string[]; review_excerpts?:{source_index:number; path?:string|null; text:string; excerpt_sha256:string}[]; id:string; label:string; status:'evidence_found'|'not_established'|'budget_limited'|'incomplete_coverage'|'error'; source_checks?:{source_index:number; status:string; evidence_kind?:'instruction_text'; rejection_reason?:string; support_span?:{text:string; start:number; end:number; sha256:string}; path?:string|null; excerpt_sha256:string}[]; conflict_status:'not_assessed'|'not_reconciled'; reason?:string; evidence:{source_index:number; evidence_kind?:'instruction_text'; path?:string|null; source_sha256?:string|null; excerpt_sha256:string; excerpt_start:number; excerpt_end:number; text:string}[]};
export type ChatAnswer = {answer:string; citations:AnswerCitation[]; conversation_id:string|null; saved:boolean; context?:ConversationContext; resolved_question?:string; outcome?:'answered'|'partial'|'unsupported'|'evidence_only'|'needs_clarification'|'error'; unresolved_parts?:string[]; requirement_records?:RequirementEvidence[]};

/** Plain indexed text segments. Render as text/mark elements, never HTML. */
export type SearchHighlightPart = {text:string; match:boolean};
export type SearchPassage = {excerpt?:string; excerpt_parts?:SearchHighlightPart[]; passage_parts?:SearchHighlightPart[]};
