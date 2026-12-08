/** Synthetic review transport, imported only by the separate screen-review entry. */
export let scenario='ready';
export function setScenario(value:string){scenario=value;}
const items=[
 {id:1,name:'Field notes',path:'knowledge/field-notes.txt',kind:'knowledge',categories:['Read'],readiness:'Ready offline',ready_action:'Read the local text preview.',preview_available:true,download_pack:'programming'},
 {id:2,name:'Workshop handbook',path:'knowledge/workshop.pdf',kind:'knowledge',categories:['Read'],readiness:'App needed',ready_action:'A local PDF reader is needed. Opening details does not launch an app.',preview_available:false},
 {id:3,name:'Reference repository',path:'repositories/reference/README.md',kind:'repositories',categories:['Repos'],readiness:'Ready offline',ready_action:'Text preview available. Code is never executed.',preview_available:true},
 {id:4,name:'Regional atlas',path:'maps/region.gpkg',kind:'maps',categories:['Maps'],readiness:'Limited support',ready_action:'Inspect local map support before opening.',preview_available:false},
].map(item=>({...item,entry_type:'file',source_id:'fixture',source_url:null,source_version:null,license:null,source_verified_at:null,last_verified:null,size:24000,parse_status:item.preview_available?'indexed':'unsupported',locate_available:false,delete_available:false,handoffs:[]}));
const json=(value:unknown,status=200)=>new Response(JSON.stringify(value),{status,headers:{'Content-Type':'application/json'}});
window.fetch=async(input,init)=>{
 const url=new URL(typeof input==='string'?input:input instanceof URL?input.href:input.url,location.href);
 const method=init?.method||(input instanceof Request?input.method:'GET');
 if(!url.pathname.startsWith('/api/'))return json({detail:'Review transport blocks non-fixture requests'},503);
 if(url.pathname==='/api/session')return json({csrf_token:'synthetic-review-only'});
 if(method!=='GET')return url.pathname.endsWith('/recent')?json({saved:false}):json({detail:'Actions are disabled in this synthetic review'},403);
 if(url.pathname==='/api/health')return json(scenario==='unavailable'?{status:'mount_changed'}:{status:'ready',model:'Synthetic local model',model_available:true,total_bytes:500e9,free_bytes:320e9,used_bytes:180e9});
 if(scenario==='unavailable')return json({detail:'Synthetic source unavailable'},503);
 if(url.pathname==='/api/runtime')return json({model:'Synthetic local model',models:['Synthetic local model'],model_available:true,service_available:true,apps:[],storage:{free_bytes:320e9,total_bytes:500e9},catalog_status:'ready'});
 if(url.pathname==='/api/settings')return json({auto_save:false,retention_days:30,display_name:null});
 if(url.pathname==='/api/conversations')return json({items:scenario==='empty'?[]:[{id:'review-conversation',title:'Synthetic saved conversation with a long title for responsive review'}]});
 if(url.pathname==='/api/conversations/review-conversation')return json({id:'review-conversation',title:'Synthetic saved conversation',messages:[{role:'user',text:'How do I use my local references?'},{role:'assistant',text:'Synthetic answer. '+('Keep references available locally. '.repeat(50))},
  {role:'user',text:'What artists do I have?'},{role:'assistant',model:'Local catalog',text:'Fixture artist — 2 tracks'}]});
 if(url.pathname==='/api/packs')return json({packs:scenario==='empty'?[]:['programming','reference','travel'].map(id=>({id,description:'Synthetic registered pack for responsive choose and review validation. No real files are transferred.',estimated_bytes:1200000,max_bytes:2000000,assets:[{id:id+'-guide',edition:'Synthetic edition',license:'CC0-1.0',status:'PLANNED',estimated_bytes:1200000,max_bytes:2000000,destination:'knowledge/'+id+'/guide.txt',source_url:'https://example.invalid/'+id+'/guide.txt'}]}))});
 if(url.pathname==='/api/maps/status')return json({ready:false,detail:'No map package in this synthetic review.',recovery:'Use a local map package to review actual tiles.'});
 if(url.pathname==='/api/maps/regions')return json({regions:[]});
 if(url.pathname==='/api/home')return json({ready:scenario==='empty'?[]:items.filter(i=>i.preview_available),recent:scenario==='empty'?[]:[items[0]],settings:{auto_save:false,retention_days:30,display_name:null},memory_error:null});
 if(url.pathname==='/api/catalog'){
  const q=(url.searchParams.get('q')||'').toLowerCase(),category=url.searchParams.get('category'),readiness=url.searchParams.get('readiness');
  return json({items:scenario==='empty'?[]:items.filter(i=>i.name.toLowerCase().includes(q)&&(!category||i.categories.includes(category))&&(!readiness||i.readiness===readiness)),registered_items:[],next_offset:null,sources:['fixture'],warnings:[]});
 }
 const match=url.pathname.match(/^\/api\/items\/(\d+)(\/preview)?$/);
 if(match){const item=items.find(i=>i.id===Number(match[1]));return item?json(match[2]?{text:'Synthetic field notes.\nAvailable locally. No real source file was opened.',truncated:false}:item):json({},404);}
 return json({detail:'This service is outside the BR-02 review fixture'},503);
};
