const vm=require('vm'), fs=require('fs'), assert=require('assert');
const T=s=>({seconds:s, get secs(){return this.seconds}});
function param(n,v,keys){return {displayName:n,v,keys:keys||[],isTimeVarying(){return this.keys.length>0},getKeys(){return this.keys.map(k=>T(k.t))},
  getValueAtKey(t){return this.keys.find(k=>k.t===t.seconds).v},getValue(){return this.v},setValue(x){this.v=x},setTimeVarying(){},addKey(t){this.keys.push({t:t.seconds})},setValueAtKey(t,x){this.keys.find(k=>k.t===t.seconds).v=x}}}
const list=a=>{const o={get numItems(){return a.length}};return new Proxy(o,{get:(t,k)=>k in t?t[k]:a[k]})};
const comps=(c)=>list(c); 
function motion(scale){return {displayName:'Motion',properties:list([param('Scale',scale)])}}
let seqs=[], placedLog=[], NODE=0, IGNORE=false;
function item(path,name){return {name,path,label:3,getMediaPath(){return this.path},getColorLabel(){return this.label},setColorLabel(l){this.label=l},moveBin(b){b.kids.push(this)},refreshMedia(){},
  getProjectColumnsMetadata(){return '<VideoInfo>3840 x 2160 (1.0)</VideoInfo>'},setInPoint(s){this.i=typeof s==='object'?s.seconds:Number(s)},setOutPoint(s){this.o=typeof s==='object'?s.seconds:Number(s)},getInPoint(){return {seconds:this.i}},getOutPoint(){return {seconds:IGNORE?this.o+50:this.o}},clearInPoint(){this.i=undefined},clearOutPoint(){this.o=undefined},isSequence(){return !!this.seq},isMulticamClip(){return false}}}
function clip(tracks,t,pi,start,end,inp,scale){const c={nodeId:'n'+(++NODE),getLinkedItems(){return list([])},name:pi.name,projectItem:pi,start:T(start),end:T(end),inPoint:T(inp),outPoint:T(inp+end-start),disabled:false,sel:false,
  components:comps([motion(scale||100)]),isSelected(){return this.sel},setSelected(v){this.sel=v},isAdjustmentLayer(){return false},getSpeed(){return 1},isSpeedReversed(){return 0},
  move(d){this.start=T(this.start.seconds+d.seconds);this.end=T(this.end.seconds+d.seconds)},remove(){const a=tracks[t].arr;a.splice(a.indexOf(this),1)}};tracks[t].arr.push(c);return c}
function tracks(n){const a=[];const o={get numTracks(){return a.length}};const p=new Proxy(o,{get:(x,k)=>k in x?x[k]:a[k]});
  const add=m=>{for(let i=0;i<m;i++){const arr=[];a.push({arr,clips:list(arr)})}};add(n);p.__add=add;return {p,a,add}}
function sequence(name,id){const v=tracks(3),a=tracks(3);const s={name,sequenceID:id,videoTracks:v.p,audioTracks:a.p,v,a,timebase:String(254016000000/24),
  getInPoint(){return '-400000'},getOutPoint(){return '-400000'},setInPoint(x){this.i=x},setOutPoint(x){this.o=x},getSettings(){return {videoFrameWidth:1920,videoFrameHeight:1080}},setSettings(st){this.st=st},
  overwriteClip(pi,time,vi,ai){const d=pi.seq?pi.o-pi.i:1; if(pi.seq){clip(v.a,vi,pi,time.seconds,time.seconds+d,pi.i);clip(a.a,ai,pi,time.seconds,time.seconds+d,pi.i)} else {clip(v.a,vi,pi,time.seconds,time.seconds+d,0);clip(a.a,ai,pi,time.seconds,time.seconds+d,0);placedLog.push([pi.path,time.seconds,vi])}},
  createSubsequence(){const sub=sequence('sub','sub'+seqs.length);const pi=item('','sub');pi.seq=sub;sub.projectItem=pi;
    // Like Premiere with track targeting ignored: every clip that touches the in/out range comes along, cut to it.
    const lo=Number(this.i),hi=Number(this.o),cut=(set,arr)=>arr.forEach((tr,t)=>tr.arr.forEach(c=>{const s0=c.start.seconds,e0=c.end.seconds;if(e0<=lo||s0>=hi)return;
      const a0=Math.max(s0,lo),b0=Math.min(e0,hi);const n=clip(set,t,c.projectItem,a0-lo,b0-lo,c.inPoint.seconds+(a0-s0));n.disabled=c.disabled}));
    cut(sub.v.a,v.a);cut(sub.a.a,a.a);return sub},
  exportAsFinalCutProXML(p){fs.writeFileSync(p,'x')},
  clone(){const c=sequence(this.name+' copy','copy'+seqs.length);v.a.forEach((tr,i)=>tr.arr.forEach(x=>clip(c.v.a,i,x.projectItem,x.start.seconds,x.end.seconds,x.inPoint.seconds,x.components[0].properties[0].v).disabled=x.disabled));
    a.a.forEach((tr,i)=>tr.arr.forEach(x=>clip(c.a.a,i,x.projectItem,x.start.seconds,x.end.seconds,x.inPoint.seconds).disabled=x.disabled));seqs.push(c);return true}};return s}
const main=sequence('cut','main');seqs=[main];
const A=item('/m/A001.mp4','A001.mp4'),B=item('/m/A002.mp4','A002.mp4'),C=item('/m/A003.mp4','A003.mp4'),M=item('/m/music.wav','music.wav'),D=item('/m/A004.mp4','A004.mp4');
clip(main.v.a,0,A,0,2,5,50);clip(main.a.a,0,A,0,2,5);clip(main.v.a,0,B,2,5,1,100);clip(main.a.a,0,B,2,5,1);
clip(main.v.a,0,C,5,7,0,100);                       // no audio at all
clip(main.v.a,0,D,7,9,0,100);clip(main.a.a,0,D,7.5,9.5,0.5);   // audio is half a second late
clip(main.v.a,1,M,0,9,0,100);clip(main.a.a,1,M,0,9,0);   // a clip and music that cover every nest range
main.v.a[0].arr[1].disabled=true; main.a.a[0].arr[1].disabled=true;
const bins=[];const root={get children(){return list(bins)},createBin(n){const b={name:n,type:2,kids:[],get children(){return list(this.kids)},createBin(m){const c={name:m,type:2,kids:[],get children(){return list(this.kids)},createBin:b.createBin};this.kids.push(c);return c}};bins.push(b);return b}};
let active=main;
const app={enableQE(){},project:{get activeSequence(){return active},get sequences(){const o={get numSequences(){return seqs.length}};return new Proxy(o,{get:(t,k)=>k in t?t[k]:seqs[k]})},
  rootItem:root,openSequence(id){active=seqs.find(s=>s.sequenceID===id)||active},save(){},importFiles(f,u,bin){bin.kids.push(item(f[0],f[0]));return true}}};
const qe={project:{getActiveSequence(){return {addTracks(){},getVideoTrackAt(){return {numItems:0}},getAudioTrackAt(){return {numItems:0}}}},getVideoEffectByName(){return null},getAudioEffectByName(){return null}}};
function File(p){this.fsName=p;this.exists=fs.existsSync(p)}
const ctx={app,qe,File,ProjectItemType:{BIN:2},Time:function(){this.seconds=0},encodeURIComponent,decodeURIComponent};vm.createContext(ctx);
vm.runInContext(fs.readFileSync(require('path').join(__dirname,'..','premiere','com.orbit.panel','jsx','host.jsx'),'utf8'),ctx);
const call=(f,o)=>{const r=JSON.parse(decodeURIComponent(ctx[f](encodeURIComponent(JSON.stringify(o)))));assert(!r.error,r.error);return r};
const list1=call('orbitPrepare',{mode:'timeline'});
const names=list1.clips.map(c=>c.name);
assert.deepStrictEqual(names.slice(0,4),['A001.mp4','A002.mp4','A003.mp4','A004.mp4']);
const subsBefore=seqs.length;
for(const c of list1.clips.filter(c=>c.track===1)){
  const r=call('orbitNest',{seqId:list1.seqId,bin:'NESTS',job:{track:c.track,start:c.start,label:c.name.split('.')[0],color:'/g/'+c.name,colorAt:0,pieces:[],body:c.end-c.start,handleFrames:24,hasAudio:true,useOriginal:false,disabled:c.disabled}});
  console.log(c.name,JSON.stringify(r));
}
const copy=seqs.find(s=>s.name==='cut_COLOR_v1');
assert.strictEqual(bins[0].name,'ORBIT');const nb=bins[0].kids.find(k=>k.name==='NESTS'),gb=bins[0].kids.find(k=>k.name==='GRADED');assert.ok(nb&&gb,'ORBIT/NESTS and ORBIT/GRADED exist');const subs=nb.kids.filter(k=>k.seq).map(k=>k.seq);
assert.strictEqual(subs.length,4);
// Only the clip's own picture and audio are inside each nest: the original (off), plus the graded file.
for(const sub of subs){
  const vids=sub.v.a.flatMap(t=>t.arr), auds=sub.a.a.flatMap(t=>t.arr);
  assert(vids.every(c=>!/A003|music/.test(c.projectItem.path)||/A003/.test(sub.name)),'no neighbour video in '+sub.name+': '+vids.map(c=>c.name));
  assert(!vids.some(c=>c.name==='music.wav'),'music video pruned from '+sub.name);
  assert(!auds.some(c=>c.name==='music.wav'),'music audio pruned from '+sub.name);
  assert(vids.filter(c=>!/^\/g\//.test(c.projectItem.path)).length===1,'one original picture in '+sub.name);
}
// The A003 clip had no audio: it was rebuilt in the nest, and plays because Resolve audio is the default only when present.
const nestC=subs.find(s=>/A003/.test(s.name)); assert(nestC.a.a.some(t=>t.arr.some(c=>c.projectItem.path==='/m/A003.mp4')),'audio remade for A003');
const nestD=subs.find(s=>/A004/.test(s.name)); assert(nestD.a.a.some(t=>t.arr.some(c=>c.projectItem.path==='/m/A004.mp4')),'audio remade for A004');
// Originals on the timeline are swapped for nests, the music stays.
assert.strictEqual(copy.v.a[1].arr.length,1); assert.strictEqual(copy.a.a[1].arr.length,1);
assert(copy.v.a[0].arr.every(c=>c.projectItem.seq),'every picture on V1 is a nest');
assert.deepStrictEqual(copy.v.a[0].arr.map(c=>!!c.disabled),[false,true,false,false]);
// A second import starts from the first copy and bumps the version.
call('orbitPrepare',{mode:'timeline'}); assert(seqs.some(s=>s.name==='cut_COLOR_v2'),'v2 '+seqs.map(s=>s.name));
assert(!seqs.some(s=>/_COLOR_v1_COLOR/.test(s.name)),'no stacking');
// If Premiere ignored the in/out points, Orbit must stop before placing anything.
const list3=call('orbitPrepare',{mode:'timeline'}); const c3=list3.clips[0]; IGNORE=true;
const ids=q=>q.v.a.concat(q.a.a).map(t=>t.arr.map(c=>c.nodeId).join(',')).join('|'); const snapshot=ids(seqs.find(s=>s.sequenceID===list3.seqId));
const bad=JSON.parse(decodeURIComponent(ctx.orbitNest(encodeURIComponent(JSON.stringify({seqId:list3.seqId,bin:'NESTS',job:{track:c3.track,start:c3.start,label:'x',color:'/g/x.mov',colorAt:0,pieces:[],handleFrames:24,hasAudio:true,disabled:''}})))));
IGNORE=false;
assert(/ignored the in\/out/.test(bad.error||''),'preflight message: '+JSON.stringify(bad));
assert(/Step: putting the nest on the timeline/.test(bad.error),'error names the step');
const v3=seqs.find(s=>s.sequenceID===list3.seqId); assert.strictEqual(ids(v3),snapshot,'nothing on the timeline changed');
console.log('HOST OK (mock)');
