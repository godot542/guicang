import test from 'node:test';
import assert from 'node:assert/strict';
import {apply} from '../lib/index.js';
import {attachMemorySurface} from '../lib/surface-memory.js';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
const user=(id,text)=>({id,role:'user',source:{kind:'user'},content:[{type:'text',text}]});
function host(){
 const sections=new Map(),tools=new Map(),hooks=new Map();
 const add=(m,k,v)=>{m.set(k,v);return()=>m.delete(k)};
 const ctx={systemPrompt:{section:v=>add(sections,v.name,v),context:v=>add(sections,v.name,v)},tools:{register:v=>add(tools,v.name,v)},
 on(k,f){const a=hooks.get(k)||[];a.push(f);hooks.set(k,a);return()=>{const i=a.indexOf(f);if(i>=0)a.splice(i,1)}},logger:{warn(){},info(){},error(){}},provide(){return()=>{}}};
 const emit=(name,...args)=>{for(const fn of [...(hooks.get(name)||[])])fn(...args)};
 const session=id=>({id,header:{delegationDepth:0},surface:{nodes:[]},eventAt(){}});
 return {ctx,sections,tools,hooks,emit,session};
}
test('compound explicit stop retains veto when a second user message is claimed in the same turn',async()=>{
 const {ctx,hooks,emit,session}=host(),s=session('personal');let calls=0;
 const surface=attachMemorySurface(ctx,async()=>{calls++;return{memory:{id:'x',kind:'episode',source_id:'synthetic',text:'湖边散步'}}});
 const assemble=()=>hooks.get('system-prompt/assemble')[0]({}, {agent:{session:s},signal:new AbortController().signal},
    async()=>({contexts:[{name:'guicang:surface-memory',text:'stale payload'}]}));
 try{
  emit('agent/inbox/claimed',{agent:{session:s},turn:1,message:user('stop','以后不要再主动提湖边散步了')});
  emit('agent/inbox/claimed',{agent:{session:s},turn:1,message:user('next','湖边散步')});
  assert.equal((await assemble()).contexts[0].text,'');assert.equal(calls,0);
  emit('session/event',s,{type:'turn/end'});
  emit('agent/inbox/claimed',{agent:{session:s},turn:2,message:user('resume','请回忆湖边散步')});
  assert.match((await assemble()).contexts[0].text,/湖边散步/);assert.equal(calls,1);
 }finally{surface.dispose()}
});
test('actual DSH tool gate blocks recall on refusal, including in-flight reads and same-turn follow-up; new user turn and other session work',async()=>{
 const root=fs.mkdtempSync(path.join(os.tmpdir(),'guicang-review2-host-'));process.env.DSH_HOME=path.join(root,'dsh');
 const archive=path.join(root,'archive');fs.mkdirSync(path.join(archive,'归藏'),{recursive:true});
 const {ctx,tools,emit,session}=host(),s=session('personal'),other=session('work');
 const end=apply(ctx,{archiveRoot:archive,memoryDataDir:path.join(root,'db'),memoryPersona:'demo',memoryUser:'demo-user',memoryPython:process.env.GUICANG_PYTHON||'python3',appendToL4:false,memorySurface:true,injectStructure:false});
 try{
  for(let i=0;i<100&&!tools.has('guicang_search');i++)await new Promise(r=>setTimeout(r,20));
  assert.ok(tools.has('guicang_search'));
  const call=(n,a,sess=s)=>tools.get(n).execute(a,{agent:{session:sess},signal:new AbortController().signal});
  const text='虚构合成原话：湖边散步。';
  const src=await call('guicang_record',{text,source_uri:'synthetic:lake',speaker:'user'});
  const m=await call('guicang_remember',{text,evidence:text,source_id:src.source_id,trust:'user',kind:'episode'});
  assert.ok(m.id);
  const oldRead=call('guicang_search',{query:'湖边散步'});
  emit('agent/inbox/claimed',{agent:{session:s},turn:1,message:user('stop','不要反复提湖边散步了')});
  emit('agent/inbox/claimed',{agent:{session:s},turn:1,message:user('same','湖边散步')});
  assert.equal((await call('guicang_search',{query:'湖边散步'})).recall_paused,true);
  assert.equal((await call('guicang_experience',{query:'湖边散步'})).recall_paused,true);
  assert.equal((await call('guicang_memory_get',{id:m.id})).recall_paused,true);
  assert.equal((await call('guicang_source_read',{source_id:src.source_id})).recall_paused,true);
  assert.ok((await call('guicang_search',{query:'湖边散步'},other)).results.length);
  emit('session/event',s,{type:'turn/end'});
  emit('agent/inbox/claimed',{agent:{session:s},turn:2,message:user('resume','现在我想找回湖边散步')});
  assert.equal((await oldRead).recall_paused,true);
  assert.ok((await call('guicang_search',{query:'湖边散步'})).results.length);
 }finally{end()}
});
