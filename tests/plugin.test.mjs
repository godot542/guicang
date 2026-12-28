import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import {apply,bootReport} from '../lib/index.js';
import {attachMemorySurface} from '../lib/surface-memory.js';
const python=process.env.GUICANG_PYTHON || (process.platform==='win32'?'python':'python3');
function host(){
  const sections=new Map(),tools=new Map(),handlers=new Map();
  const reg=(m,k,v)=>{m.set(k,v);return()=>m.delete(k)};
  return {sections,toolMap:tools,handlers,
   systemPrompt:{section:v=>reg(sections,v.name,v),context:v=>reg(sections,v.name,v)},
   tools:{register:v=>reg(tools,v.name,v)},on(name,f){const a=handlers.get(name)||[];a.push(f);handlers.set(name,a);return()=>{const i=a.indexOf(f);if(i>=0)a.splice(i,1)}},
   logger:{warn(){},info(){},error(){}},provide(){return()=>{}},
   emit(name,...args){for(const f of handlers.get(name)||[])f(...args)},
   text(name,s){const v=sections.get(name)?.text;return typeof v==='function'?v({agent:{session:s}}):v||''}}
}
const session=id=>({id,header:{delegationDepth:0},surface:{nodes:[]},eventAt(){}});
const msg=text=>({role:'user',source:{kind:'user'},content:[{type:'text',text}]});
function fixture(){const root=fs.mkdtempSync(path.join(os.tmpdir(),'guicang-fixture-'));process.env.DSH_HOME=path.join(root,'dsh');const archive=path.join(root,'archive');fs.mkdirSync(path.join(archive,'归藏'),{recursive:true});return {root,archive}}
test('explicit archive required, no accidental personal file discovery',()=>{const c=host();const end=apply(c,{});try{assert.ok(bootReport().fatal.includes('archiveRoot'));assert.equal(c.sections.size,0)}finally{end()}});
test('retired nested subtree is not injected; active content retained without editing archived file',()=>{const {archive}=fixture();const original='## OLD <!-- observed: 2025-01-01 | status: superseded -->\nold\n### nested\nSTALE\n## ACTIVE\nCURRENT';
 fs.writeFileSync(path.join(archive,'归藏','USER.md'),original);fs.writeFileSync(path.join(archive,'归藏','Soul.md'),'Fictional persona');fs.writeFileSync(path.join(archive,'归藏','IDENTITY.md'),'Fictional identity');
 const c=host(),end=apply(c,{archiveRoot:archive,memoryEnabled:false,personaFileBudgets:{user:'full'}});
 try{const t=c.text('guicang:structure',session('s'));assert.match(t,/CURRENT/);assert.doesNotMatch(t,/STALE/);assert.equal(fs.readFileSync(path.join(archive,'归藏','USER.md'),'utf8'),original)}finally{end()}
});
test('real Python CLI and plugin tool registration; only synthetic memory',async()=>{
 const {archive,root}=fixture();const c=host(),end=apply(c,{archiveRoot:archive,memoryPython:python,memoryDataDir:path.join(root,'db'),memoryPersona:'demo',memoryUser:'demo-user',injectStructure:false});
 try{
  const until=Date.now()+5000;while(!c.toolMap.has('guicang_record')&&Date.now()<until)await new Promise(r=>setTimeout(r,40));assert.ok(c.toolMap.has('guicang_record'));
  const exec={agent:{session:session('s')},signal:new AbortController().signal};
  const call=(n,a)=>c.toolMap.get(n).execute(a,exec);const t='我喜欢湖边散步';
  const src=await call('guicang_record',{text:t,source_uri:'demo:one',speaker:'user'});assert.ok(src.source_id,JSON.stringify(src));
  const m=await call('guicang_remember',{text:t,source_id:src.source_id,evidence:t,kind:'preference',trust:'user',fact_key:'walk'});assert.ok(m.id,JSON.stringify(m));
  const f=await call('guicang_facts_current',{});assert.equal(f.facts[0].text,t);
 }finally{end()}
});
test('surface cool down across A-B-A with failed persistence',async()=>{const c=host(),s=session('s'),seq=['A','B','A'];const ext=attachMemorySurface(c,async command=>{if(command==='surface-context'){return {memory:{id:seq.shift(),kind:'episode',text:'synthetic',source_id:'test'}}}throw Error('simulated failure')});try{
 const out=[];for(let i=0;i<3;i++){c.emit('agent/inbox/claimed',{agent:{session:s},message:msg('今天在湖边散步'),turn:i});const fn=c.handlers.get('system-prompt/assemble')[0];const a=await fn({}, {agent:{session:s},signal:new AbortController().signal},async()=>({contexts:[{name:'guicang:surface-memory',text:''}]}));const t=a.contexts[0].text;out.push(t);if(t)c.emit('session/event',s,{type:'user/message',data:{source:{kind:'runtime-context',sections:[{name:'guicang:surface-memory',text:t}]}}});c.emit('session/event',s,{type:'turn/end'})}
 assert.match(out[0],/"id":"A"/);assert.match(out[1],/"id":"B"/);assert.equal(out[2],'')
 }finally{ext.dispose()}
});

