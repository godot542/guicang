import json, os, pathlib, subprocess, tempfile, unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
SERVER=ROOT/'python'/'server.py'
import sys
PYTHON=sys.executable
class MemoryContracts(unittest.TestCase):
    def setUp(self): self.data=pathlib.Path(tempfile.mkdtemp(prefix='guicang-synthetic-db-'))
    def req(self, command, body=None, persona='alpha', session=None, world='real', ok=True):
        args=[str(PYTHON),'-B',str(SERVER),'--data-dir',str(self.data),'--actor','dsh','--persona',persona,'--world',world]
        if session:args+=['--session-id',session]
        p=subprocess.run(args+[command], input=json.dumps(body or {},ensure_ascii=False),text=True,encoding='utf8',capture_output=True,env={**os.environ,'PYTHONUTF8':'1','PYTHONDONTWRITEBYTECODE':'1'})
        result=json.loads(p.stdout)
        if ok:self.assertEqual(p.returncode,0,p.stdout+p.stderr)
        else:self.assertNotEqual(p.returncode,0,p.stdout)
        return result
    def call(self,name,args,**kw): return self.req('call',{'name':name,'arguments':args},**kw)
    def record(self,text,**kw): return self.call('guicang_record',{'text':text,'source_uri':'synthetic:'+text,'speaker':'user'},**kw)['source_id']
    def remember(self,text,kind='episode',**kw):
        src=self.record(text)
        return self.call('guicang_remember',{'text':text,'evidence':text,'source_id':src,'trust':'user','kind':kind,**kw})
    def test_revision_history_and_current(self):
        old=self.remember('我喜欢蓝色','preference',fact_key='color',valid_from='2025-01-01T00:00:00Z')
        new=self.remember('我现在喜欢青色','preference',fact_key='color',expected_revision=1,valid_from='2026-01-01T00:00:00Z')
        self.assertEqual(new['revision'],2)
        view=self.call('guicang_facts_current',{})['facts'];self.assertEqual([x['text'] for x in view],['我现在喜欢青色'])
        history=self.call('guicang_facts_current',{'as_of':'2025-06-01T00:00:00Z'})['facts'];self.assertEqual([x['text'] for x in history],['我喜欢蓝色'])
    def test_reflection_is_role_own_and_versioned(self):
        e=self.remember('海边看到晚霞，我们聊起了旅行')
        r=self.call('guicang_appraise',{'episode_id':e['id'],'meaning':'我理解这次相处很平静'})
        r2=self.call('guicang_appraise',{'episode_id':e['id'],'meaning':'重读后我觉得这是对自由的向往','changed_by':[e['id']],'expected_revision':1})
        self.assertEqual(r2['revision'],2)
        self.assertEqual(self.call('guicang_memory_get',{'id':e['id']})['text'],'海边看到晚霞，我们聊起了旅行')
        self.assertEqual(self.call('guicang_facts_current',{})['facts'],[])
        self.call('guicang_memory_get',{'id':r2['id']},persona='beta',ok=False)
    def test_surface_cue_and_abstention_and_persona(self):
        import hashlib
        h=lambda t: hashlib.sha256(t.encode()).hexdigest()
        text='海边晚霞很漂亮，我们骑马看天空'
        def observed(session,message):
            self.req('ingest',{'events':[{'session_id':session,'message_id':message,'role':'user','source_kind':'user','occurred_at':'2020-01-01T00:00:00Z','text':text,'seq':1}]})
            sid=h('\0'.join(('host-event','local-user','alpha','real',h(session+'\0'+message))))
            return self.call('guicang_remember',{'text':text,'source_id':sid,'evidence':text,'trust':'user','kind':'episode'},session=session)
        e=observed('s1','m1')
        self.assertIsNotNone(self.req('surface-context',{'query':'海边晚霞'},session='s1')['memory'])
        self.assertIsNone(self.req('surface-context',{'query':'编译器报错'},session='s1')['memory'])
        self.assertIsNone(self.req('surface-context',{'query':'海边晚霞'},persona='beta',session='s1')['memory'])
        self.call('guicang_feedback',{'id':e['id'],'session':'s1','turn':'1','signal':'injected'},session='s1')
        self.assertIsNone(self.req('surface-context',{'query':'海边晚霞'},session='s1')['memory'])
        self.assertEqual(self.req('surface-context',{'query':'海边晚霞'},session='s2')['memory']['id'],e['id'])
        observed('s2','m2')
        self.assertIsNotNone(self.req('surface-context',{'query':'海边晚霞'},session='s2')['memory'])
    def test_raw_archive_never_surfaces_across_session(self):
        self.req('ingest',{'events':[{'session_id':'s1','message_id':'m1','role':'user','source_kind':'user','occurred_at':'2026-12-27T00:00:00Z','text':'星空旅行测试','seq':1}]})
        self.assertIsNone(self.req('surface-context',{'query':'星空旅行'},session='s2')['memory'])
        self.assertEqual(self.call('guicang_search',{'query':'星空旅行'},session='s2')['results'],[])
    def test_dedup_and_weak_cannot_override(self):
        old=self.remember('我喜欢青色','preference',fact_key='color')
        duplicate=self.remember('我喜欢青色','preference',fact_key='color')
        self.assertEqual(old['id'],duplicate['id']);self.assertTrue(duplicate['noop'])
        src=self.record('我暂时在看红色')
        self.call('guicang_remember',{'text':'他喜欢红色','source_id':src,'evidence':'我暂时在看红色','trust':'inferred','kind':'preference','fact_key':'color','expected_revision':1},ok=False)
if __name__=='__main__': unittest.main(verbosity=2)



