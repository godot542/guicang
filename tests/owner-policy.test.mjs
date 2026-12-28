import test from 'node:test';
import assert from 'node:assert/strict';
import {apply} from '../lib/index.js';
import {createHash} from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
function host(){
 const sections=new Map(),tools=new Map(),hooks=new Map();
 const add=(m,k,v)=>{m.set(k,v);return()=>m.delete(k)};
 const ctx={systemPrompt:{section:v=>add(sections,v.name,v),context:v=>add(sections,v.name,v)},tools:{register:v=>add(tools,v.name,v)},
 on(k,f){const a=hooks.get(k)||[];a.push(f);hooks.set(k,a);return()=>{const i=a.indexOf(f);if(i>=0)a.splice(i,1)}},logger:{warn(){},info(){},error(){}},provide(){return()=>{}}};
 const emit=(name,...args)=>{for(const fn of [...(hooks.get(name)||[])])fn(...args)};
 const session=(id,depth=0,kind)=>({id,header:{delegationDepth:depth,kind,world:'real'},surface:{nodes:[]},eventAt(){}});
 return {ctx,sections,tools,hooks,emit,session};
}
const user=(id,text)=>({id,role:'user',source:{kind:'user'},content:[{type:'text',text}]});
const hash=t=>createHash('sha256').update(t).digest('hex');
const sleep=ms=>new Promise(r=>setTimeout(r,ms));
test('owner policy on actual public DSH apply: one scoped authorization, recall but no raw access, revocation before cache return',async()=>{
 const root=fs.mkdtempSync(path.join(os.tmpdir(),'guicang-alpha3-owner-'));process.env.DSH_HOME=path.join(root,'dsh');
 const archive=path.join(root,'archive');fs.mkdirSync(path.join(archive,'\u5f52\u85cf'),{recursive:true});
 const policy=path.join(root,'owner.json');const owner={enabled:true,user:'demo-user',persona:'demo',world:'real',sessions:['A','B'],legacy_exact:true,legacy_before:Date.now()/1000};
 fs.writeFileSync(policy,JSON.stringify(owner));
 const {ctx,tools,sections,hooks,emit,session}=host(),a=session('A'),b=session('B');
 const end=apply(ctx,{archiveRoot:archive,memoryDataDir:path.join(root,'db'),memoryOwnerPolicy:policy,memoryPersona:'demo',memoryUser:'demo-user',memoryPython:process.env.GUICANG_PYTHON||'python3',appendToL4:true,memorySurface:true,injectStructure:true,eventProbe:false,injectRecall:true});
 try{
   for(let i=0;i<100&&!tools.has('guicang_search');i++)await sleep(25);
   assert.ok(tools.has('guicang_search'));assert.ok(!tools.has('guicang_read_archive'));assert.ok(!sections.has('guicang:structure'));assert.ok(!sections.has('guicang:recall'));
   const call=(n,arg,s)=>tools.get(n).execute(arg,{agent:{session:s},signal:new AbortController().signal});
   const t='I like synthetic green meadow.';
   emit('session/event',a,{type:'user/message',time:Date.now(),seq:1,data:user('m1',t)});
   const sid=hash(['host-event','demo-user','demo','real',hash('A\0m1')].join('\0'));
   let source;for(let i=0;i<60;i++){source=await call('guicang_source_read',{source_id:sid},a);if(source.text)break;await sleep(40)}
   assert.equal(source.text,t);
   const m=await call('guicang_remember',{text:t,source_id:sid,evidence:t,trust:'user',kind:'episode'},a);assert.ok(m.id,JSON.stringify(m));
   const cross=await call('guicang_search',{query:'green meadow'},b);
   assert.equal(cross.results[0].id,m.id);assert.equal(cross.results[0].source_id,null);assert.equal(cross.results[0].evidence,null);
   assert.ok((await call('guicang_source_read',{source_id:sid},b)).error);
   for(const s of [session('A',0,'work'),session('A',0,'WORK'),session('A',1),session('A',0,'fiction'),session('C')]){
    assert.equal((await call('guicang_search',{query:'green meadow'},s)).results.length,0);
    assert.ok((await call('guicang_source_read',{source_id:sid},s)).error);
   }
   emit('agent/inbox/claimed',{agent:{session:b},message:user('cue','green meadow'),turn:1});
   const assemble=()=>hooks.get('system-prompt/assemble')[0]({}, {agent:{session:b},signal:new AbortController().signal},async()=>({contexts:[{name:'guicang:surface-memory',text:''}]}));
   assert.match((await assemble()).contexts[0].text,/green meadow/);
   fs.writeFileSync(policy,JSON.stringify({...owner,enabled:false}));
   assert.equal((await assemble()).contexts[0].text,'');
   assert.equal((await call('guicang_search',{query:'green meadow'},b)).results.length,0);
 }finally{end()}
});
test('default actual DSH memory: curated peer recall and role interpretation, raw sources remain in own session',async()=>{
 const root=fs.mkdtempSync(path.join(os.tmpdir(),'guicang-alpha4-default-'));process.env.DSH_HOME=path.join(root,'dsh');
 const archive=path.join(root,'archive');fs.mkdirSync(path.join(archive,'归藏'),{recursive:true});
 const {ctx,tools,hooks,emit,session}=host(),a=session('A'),b=session('B');
 const end=apply(ctx,{archiveRoot:archive,memoryDataDir:path.join(root,'db'),memoryPersona:'demo',memoryUser:'demo-user',memoryPython:process.env.GUICANG_PYTHON||'python3',appendToL4:true,memorySurface:true,injectStructure:false});
 try{
  for(let i=0;i<100&&!tools.has('guicang_search');i++)await sleep(25);
  assert.ok(tools.has('guicang_search'));
  const call=(n,arg,s)=>tools.get(n).execute(arg,{agent:{session:s},signal:new AbortController().signal});
  const text='We saw synthetic blue sailboats.';
  emit('session/event',a,{type:'user/message',time:Date.now(),seq:1,data:user('m1',text)});
  const sid=hash(['host-event','demo-user','demo','real',hash('A\0m1')].join('\0'));
  let source;for(let i=0;i<60;i++){source=await call('guicang_source_read',{source_id:sid},a);if(source.text)break;await sleep(40)}
  assert.equal(source.text,text);
  const m=await call('guicang_remember',{text,source_id:sid,evidence:text,trust:'user',kind:'episode'},a);assert.ok(m.id);
  const c=await call('guicang_search',{query:'blue sailboats'},b);assert.equal(c.results[0].id,m.id);assert.equal(c.results[0].source_id,null);
  assert.ok((await call('guicang_source_read',{source_id:sid},b)).error);
  const a1=await call('guicang_appraise',{episode_id:m.id,meaning:'I feel a quiet connection.'},b);assert.equal(a1.subjective,true);
  emit('agent/inbox/claimed',{agent:{session:b},message:user('cue','blue sailboats'),turn:1});
  const assemble=()=>hooks.get('system-prompt/assemble')[0]({}, {agent:{session:b},signal:new AbortController().signal},async()=>({contexts:[{name:'guicang:surface-memory',text:''}]}));
  assert.match((await assemble()).contexts[0].text,/quiet connection/);
  emit('agent/inbox/claimed',{agent:{session:b},message:user('stop','do not mention blue sailboats'),turn:1});
  assert.equal((await assemble()).contexts[0].text,'');
  assert.equal((await call('guicang_search',{query:'blue sailboats'},b)).recall_paused,true);
 }finally{end()}
});
