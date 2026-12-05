// Only scalar diagnostics are retained. No map geometry or location history.
export type DetailSample = {id:number;kind:'initial'|'gesture';firstVisibleMs:number|null;settledMs:number|null;state:'pending'|'settled'|'interrupted'|'error';zoom:number;breakdown:{queueMs:number|null;fetchMs:number;serverMs:number;workerMs:number;firstRenderWaitMs:number|null;settledRenderWaitMs:number|null;requests:number;reused:number}};
export class MapPerformance {
  samples:DetailSample[]=[];
  private started=0;
  private sequence=0;
  private appliedAt=0;
  begin(now:number,zoom:number,kind:DetailSample['kind']='gesture') {
    const previous=this.current;
    if(previous?.state==='pending')previous.state='interrupted';
    this.started=now;this.appliedAt=0;
    this.samples.push({id:++this.sequence,kind,firstVisibleMs:null,settledMs:null,state:'pending',zoom,breakdown:{queueMs:null,fetchMs:0,serverMs:0,workerMs:0,firstRenderWaitMs:null,settledRenderWaitMs:null,requests:0,reused:0}});
    if(this.samples.length>40)this.samples.shift();
    return this.sequence;
  }
  request(id:number,now:number){
    const s=this.current;if(s?.id!==id||s.state!=='pending')return;
    if(s.breakdown.queueMs===null)s.breakdown.queueMs=now-this.started;
    s.breakdown.requests++;
  }
  fetched(id:number,ms:number,serverMs:number){
    const s=this.current;if(s?.id!==id||s.state!=='pending')return;
    s.breakdown.fetchMs+=ms;s.breakdown.serverMs+=serverMs;
  }
  applied(id:number,now:number,workerMs:number,reused=false){
    const s=this.current;if(s?.id!==id||s.state!=='pending')return;
    this.appliedAt=now;s.breakdown.workerMs+=workerMs;if(reused)s.breakdown.reused++;
  }
  get current(){return this.samples.at(-1);}
  visible(id:number,now:number){
    const sample=this.current;
    if(sample?.id===id&&sample.state==='pending'&&sample.firstVisibleMs===null){sample.firstVisibleMs=Math.round((now-this.started)*10)/10;sample.breakdown.firstRenderWaitMs=this.appliedAt?now-this.appliedAt:null;}
  }
  settle(id:number,now:number,zoom:number){
    const sample=this.current;
    if(sample?.id!==id||sample.state!=='pending')return;
    sample.breakdown.settledRenderWaitMs=this.appliedAt?now-this.appliedAt:null;
    sample.settledMs=Math.round((now-this.started)*10)/10;sample.zoom=zoom;sample.state='settled';
  }
  fail(){if(this.current?.state==='pending')this.current.state='error';}
}
