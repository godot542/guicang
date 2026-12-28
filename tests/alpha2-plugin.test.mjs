import test from 'node:test';
import assert from 'node:assert/strict';
import {attachMemorySurface} from '../lib/surface-memory.js';
test('explicit stop cue suppresses real inbox/assemble lookup and reunion cue',async()=>{
 const sections=new Map(),hooks=new Map();let calls=0;
 const ctx={systemPrompt:{context:x=>{sections.set(x.name,x);return()=>sections.delete(x.name)}},on(k,v){hooks.set(k,v);return()=>hooks.delete(k)}};
 const s={id:'s1',header:{delegationDepth:0},surface:{nodes:[]},eventAt(){}};
 const ext=attachMemorySurface(ctx,async()=>{calls++;return{memory:{id:'m1',kind:'episode',text:'一起去湖边散步',source_id:'source'}}});
 try{
  for(const text of ['别再提湖边散步了','不要提湖边散步了','不想再听湖边散步']){
   const message={role:'user',source:{kind:'user'},content:[{type:'text',text}]};
   hooks.get('agent/inbox/claimed')({agent:{session:s},message,turn:text});
   const result=await hooks.get('system-prompt/assemble')({}, {agent:{session:s},signal:new AbortController().signal},async()=>({contexts:[{name:'guicang:surface-memory',text:''}]}));
   assert.equal(result.contexts[0].text,'');assert.equal(ext.cue(s,text),undefined);
  }
  assert.equal(calls,0);
 }finally{ext.dispose()}
});


import {apply} from '../lib/index.js';
import {createHash} from 'node:crypto';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
test('actual DSH apply + host archive/index + Python CLI: host exact eligible, stop veto and retirement invalidate chat summary',async()=>{
 const root=fs.mkdtempSync(path.join(os.tmpdir(),'guicang-alpha2-host-'));process.env.DSH_HOME=path.join(root,'dsh');
 const archive=path.join(root,'archive');fs.mkdirSync(path.join(archive,'归藏'),{recursive:true});
 const sections=new Map(),tools=new Map(),hooks=new Map();
 const add=(m,k,v)=>{m.set(k,v);return()=>m.delete(k)};
 const ctx={systemPrompt:{section:v=>add(sections,v.name,v),context:v=>add(sections,v.name,v)},tools:{register:v=>add(tools,v.name,v)},
  on(k,f){const a=hooks.get(k)||[];a.push(f);hooks.set(k,a);return()=>{const i=a.indexOf(f);if(i>=0)a.splice(i,1)}},logger:{warn(){},info(){},error(){}},provide(){return()=>{}}};
 const emit=(name,...args)=>{for(const fn of [...(hooks.get(name)||[])])fn(...args)};
 const s={id:'s1',header:{delegationDepth:0},surface:{nodes:[]},eventAt(){}};
 const user=(id,text)=>({id,role:'user',source:{kind:'user'},content:[{type:'text',text}]});
 const chatText=()=>sections.get('guicang:chat-understanding')?.text({agent:{session:s}})||'';
 const end=apply(ctx,{archiveRoot:archive,memoryDataDir:path.join(root,'db'),memoryPersona:'demo',memoryUser:'demo-user',memoryPython:process.env.GUICANG_PYTHON||'python3',appendToL4:true,memorySurface:true,injectStructure:false});
 try{
   const sleep=ms=>new Promise(r=>setTimeout(r,ms));
   for(let i=0;i<80&&!tools.has('guicang_remember');i++)await sleep(25);
   assert.ok(tools.has('guicang_remember'));
   const call=(n,a)=>tools.get(n).execute(a,{agent:{session:s},signal:new AbortController().signal});
   const text='我很喜欢湖边散步。';
   emit('session/event',s,{type:'user/message',time:Date.now(),seq:1,data:user('m1',text)});
   const hash=t=>createHash('sha256').update(t).digest('hex');
   const sid=hash(['host-event','demo-user','demo','real',hash('s1\0m1')].join('\0'));
   let source;for(let i=0;i<40;i++){source=await call('guicang_source_read',{source_id:sid});if(source.text)break;await sleep(50)}
   assert.equal(source.text,text);
   const mem=await call('guicang_remember',{text,source_id:sid,evidence:text,trust:'user',kind:'episode'});
   assert.equal(mem.confirmation_status,'host_user_exact');
   const assemble=async(text,turn)=>{
     emit('agent/inbox/claimed',{agent:{session:s},message:user('cue'+turn,text),turn});
     const a=await hooks.get('system-prompt/assemble')[0]({}, {agent:{session:s},signal:new AbortController().signal},async()=>({contexts:[{name:'guicang:surface-memory',text:''}]}));
     emit('session/event',s,{type:'turn/end'});return a.contexts[0].text;
   };
   assert.match(await assemble('湖边散步',1),/host_user_exact/);
   assert.equal(await assemble('别再提湖边散步了',2),'');
   const feedback='请以后聊天保持一点虚构的温柔';
   emit('session/event',s,{type:'user/message',time:Date.now(),seq:2,data:user('m2',feedback)});
   const f=await call('guicang_chat_feedback',{quote:feedback,understanding:'记住虚构的温柔表达',expected_revision:0});
   assert.equal(f.ok,true,JSON.stringify(f));assert.match(chatText(),/记住虚构的温柔表达/);
   emit('agent/inbox/claimed',{agent:{session:s},message:user('stop','别再提聊天时温柔了'),turn:3});
   assert.equal(chatText(),'');
   emit('agent/inbox/claimed',{agent:{session:s},message:user('new','我们聊聊别的'),turn:4});
   const thread=await call('guicang_thread_read',{topic:'我对聊天分寸的理解'});
   assert.ok(thread.current.episode_ids[0]);
   const retired=await call('guicang_retire',{id:thread.current.episode_ids[0],reason:'取消主动提起',expected_revision:1});
   assert.equal(retired.status,'retired');assert.doesNotMatch(chatText(),/记住虚构的温柔表达/);
 }finally{end()}
});

