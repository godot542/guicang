import json, os, pathlib, sqlite3, subprocess, tempfile, unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
SERVER=ROOT/'python'/'server.py'
import sys
class Alpha2Contracts(unittest.TestCase):
    def setUp(self): self.temp=tempfile.TemporaryDirectory(prefix='alpha2-contract-'); self.data=pathlib.Path(self.temp.name); self.seq=0
    def tearDown(self): self.temp.cleanup()
    def req(self,command,body=None,session='s1',persona='alpha',ok=True,server=SERVER):
        argv=[sys.executable,'-B',str(server),'--data-dir',str(self.data),'--actor','dsh','--persona',persona]
        if session: argv+=['--session-id',session]
        p=subprocess.run(argv+[command],input=json.dumps(body or {},ensure_ascii=False),encoding='utf8',capture_output=True,env={**os.environ,'PYTHONUTF8':'1','PYTHONDONTWRITEBYTECODE':'1'})
        result=json.loads(p.stdout)
        if ok:self.assertEqual(p.returncode,0,p.stdout+p.stderr)
        else:self.assertNotEqual(p.returncode,0,p.stdout)
        return result
    def call(self,name,args={},**kw):return self.req('call',{'name':name,'arguments':args},**kw)
    def record(self,text,**kw):return self.call('guicang_record',{'text':text,'source_uri':'synthetic:'+text,'speaker':'user'},**kw)['source_id']
    def host(self,text,session='s1',persona='alpha',when='2020-01-01T00:00:00Z'):
        import hashlib
        digest=lambda t: hashlib.sha256(t.encode()).hexdigest()
        self.seq+=1; msg='m'+str(self.seq)
        r=self.req('ingest',{'events':[{'session_id':session,'message_id':msg,'role':'user','text':text,'source_kind':'user','occurred_at':when,'seq':self.seq}]},session=session,persona=persona)
        self.assertEqual(r['accepted'],1)
        return digest('\0'.join(('host-event','local-user',persona,'real',digest(session+'\0'+msg))))
    def remember(self,text,*,source=None,evidence=None,kind='preference',session='s1',persona='alpha',host=True,**kw):
        if source is None: source=self.host(text,session,persona) if host else self.record(text,session=session,persona=persona)
        return self.call('guicang_remember',{'text':text,'evidence':text if evidence is None else evidence,'source_id':source,'trust':'user','kind':kind,**kw},session=session,persona=persona)
    def facts(self,as_of=None,**kw):return self.call('guicang_facts_current',{'as_of':as_of} if as_of is not None else {},**kw)
    def surf(self,query,**kw):return self.req('surface-context',{'query':query},**kw)['memory']
    def test_full_quote_and_host_confirmation_distinct_from_paraphrase(self):
        text='我不喝咖啡，只喝茶。';sid=self.host(text)
        exact=self.remember(text,source=sid,fact_key='drink')
        bad=self.remember('我爱喝咖啡。',source=sid,evidence=text,fact_key='drink',expected_revision=1)
        clipped=self.remember('喝咖啡',source=sid,evidence='喝咖啡',fact_key='drink',expected_revision=1)
        self.assertEqual(bad['status'],'pending_confirmation')
        self.assertEqual(clipped['status'],'pending_confirmation')
        f=self.facts()
        self.assertEqual([r['id'] for r in f['confirmed']],[exact['id']])
        self.assertEqual({r['id'] for r in f['candidates']},{bad['id'],clipped['id']})
        self.assertEqual(self.surf('不喝咖啡')['id'],exact['id'])
        self.assertNotIn('我爱喝咖啡。',str(self.call('guicang_search',{'query':'我爱喝咖啡','k':10})))
        self.assertEqual(self.call('guicang_memory_get',{'id':bad['id']})['confirmation_status'],'pending_confirmation')
    def test_client_report_and_feedback_do_not_authenticate_user(self):
        report=self.remember('我很喜欢湖边散步。',host=False,fact_key='walk')
        f=self.facts();self.assertEqual(f['confirmed'],[])
        self.assertEqual(f['facts'][0]['confirmation_status'],'client_reported_exact')
        self.assertEqual(f['facts'][0]['source_attribution'],'client_reported')
        self.assertEqual(self.surf('湖边散步')['confirmation_status'],'client_reported_exact')
        self.call('guicang_feedback',{'id':report['id'],'session':'s1','turn':'t','signal':'confirmed'})
        self.assertEqual(self.facts()['confirmed'],[])
        self.assertEqual(self.surf('湖边散步')['confirmation_status'],'client_reported_exact')
        src=self.record('假装是真人确认')
        self.call('guicang_remember',{'text':'假装是真人确认','source_id':src,'evidence':'假装是真人确认','trust':'user','confirmed':True},ok=False)
    def test_candidate_same_key_cannot_cover_host_statement(self):
        first=self.remember('我爱喝茶。',fact_key='drink',valid_from='2020-01-01T00:00:00Z')
        second=self.remember('我爱喝咖啡。',host=False,fact_key='drink',expected_revision=1,valid_from='2021-01-01T00:00:00Z')
        self.assertEqual(second['status'],'pending_confirmation')
        self.assertEqual([r['id'] for r in self.facts()['confirmed']],[first['id']])
        self.assertEqual([r['id'] for r in self.facts('2022-01-01T00:00:00Z')['confirmed']],[first['id']])
    def test_future_revision_and_explicit_now_agree(self):
        old=self.remember('我现在住苏州。',fact_key='city',valid_from='2020-01-01T00:00:00Z')
        future=self.remember('我现在住杭州。',fact_key='city',expected_revision=1,valid_from='2099-01-01T00:00:00Z')
        self.assertEqual([r['id'] for r in self.facts()['confirmed']],[old['id']])
        import datetime
        now=datetime.datetime.now(datetime.timezone.utc).isoformat()
        self.assertEqual([r['id'] for r in self.facts(now)['confirmed']],[old['id']])
        self.assertEqual([r['id'] for r in self.facts('2100-01-01T00:00:00Z')['confirmed']],[future['id']])
        self.assertEqual(self.surf('目前住苏州')['id'],old['id'])
        self.assertIsNone(self.surf('住杭州'))
    def test_bounded_old_interval_never_widens(self):
        old=self.remember('我读旧课。',fact_key='course',valid_from='2022-01-01T00:00:00Z',valid_to='2022-06-01T00:00:00Z')
        new=self.remember('我读新课。',fact_key='course',expected_revision=1,valid_from='2025-01-01T00:00:00Z')
        self.assertEqual(self.facts('2023-01-01T00:00:00Z')['facts'],[])
        self.assertEqual([r['id'] for r in self.facts('2022-05-01T00:00:00Z')['confirmed']],[old['id']])
        self.assertEqual([r['id'] for r in self.facts()['confirmed']],[new['id']])
        self.assertEqual(self.call('guicang_memory_get',{'id':old['id']})['valid_to'],1654041600)
    def test_automatic_stop_request_and_generic_frame(self):
        old=self.remember('我很喜欢湖边散步。',kind='episode')
        self.assertEqual(self.surf('湖边散步')['id'],old['id'])
        for q in ('别再提湖边散步了','不要提湖边散步了','不想再听湖边散步','我很喜欢这首歌'):
            self.assertIsNone(self.surf(q),q)
        # Intentional manual search remains possible.
        self.assertIn(old['id'],[x['id'] for x in self.call('guicang_search',{'query':'湖边散步'})['results']])
    def test_retire_related_suppresses_recall_but_explicit_archive_readable(self):
        s=self.host('一起去灯塔散步。')
        root=self.remember('一起去灯塔散步。',source=s,kind='episode')
        a=self.call('guicang_appraise',{'episode_id':root['id'],'meaning':'灯塔象征一个共同经历'})
        other=self.remember('另一个相关联的灯塔片段。',kind='episode',links=[root['id']])
        self.call('guicang_thread_update',{'topic':'灯塔叙事','summary':'共同灯塔经历的摘要','episode_ids':[root['id']]})
        result=self.call('guicang_retire',{'id':root['id'],'reason':'用户不想被主动提醒','expected_revision':1})
        self.assertEqual(result['status'],'retired')
        search=self.call('guicang_search',{'query':'灯塔','k':20})
        self.assertFalse({root['id'],a['id'],other['id']} & {x['id'] for x in search['results']})
        self.assertNotIn('一起去灯塔散步。',str(search))
        self.assertIsNone(self.surf('灯塔散步'))
        self.assertEqual(self.call('guicang_thread_read',{'topic':'灯塔叙事'})['current'],None)
        history=self.call('guicang_thread_read',{'topic':'灯塔叙事','include_suppressed':True})
        self.assertEqual(history['current']['summary'],'共同灯塔经历的摘要')
        self.assertEqual(self.call('guicang_memory_get',{'id':root['id']})['status'],'retired')
        self.assertEqual(self.call('guicang_source_read',{'source_id':s})['text'],'一起去灯塔散步。')
    def test_legacy_poisoned_row_conservatively_read(self):
        src=self.record('我不喝咖啡，只喝茶。')
        # Explicitly simulate the alpha.1 persisted native claim without opening any live DB.
        old=self.call('guicang_remember',{'source_id':src,'evidence':'我不喝咖啡，只喝茶。','text':'我爱喝咖啡。','trust':'user','kind':'preference','fact_key':'drink'})
        with sqlite3.connect(self.data/'memory.sqlite3') as db:
            db.execute("UPDATE memories SET status='active',trust='user' WHERE id=?",(old['id'],))
        db.close()
        self.assertEqual(self.facts()['facts'],[])
        self.assertEqual(self.facts()['confirmed'],[])
        self.assertEqual(self.facts()['candidates'][0]['id'],old['id'])
        self.assertIsNone(self.surf('我爱喝咖啡'))
        self.assertEqual(self.call('guicang_memory_get',{'id':old['id']})['text'],'我爱喝咖啡。')
    def test_read_only_counters_legacy_no_text_or_migration(self):
        import hashlib
        exact=self.remember('私有合成标记甲',host=False,kind='fact')
        host=self.remember('私有合成标记乙',kind='fact')
        src=self.record('私有合成标记丙')
        bad=self.remember('虚构错误陈述',source=src,evidence='私有合成标记丙',kind='fact')
        with sqlite3.connect(self.data/'memory.sqlite3') as db:
            db.execute("UPDATE memories SET status='active',trust='user' WHERE id=?",(bad['id'],))
        db.close()
        p=self.data/'memory.sqlite3'
        before=hashlib.sha256(p.read_bytes()).hexdigest()
        audit=self.req('audit-confirmation')
        after=hashlib.sha256(p.read_bytes()).hexdigest()
        self.assertEqual(before,after);self.assertFalse(audit['mutated'])
        self.assertTrue(audit['read_only']);self.assertEqual(audit['total_native'],3)
        self.assertEqual(audit['confirmation_counts'],{'client_reported_exact':1,'host_user_exact':1,'pending_confirmation':1})
        self.assertNotIn('私有合成标记',json.dumps(audit,ensure_ascii=False))
        self.assertNotIn('虚构错误陈述',json.dumps(audit,ensure_ascii=False))
    def test_retire_only_this_record_and_scope(self):
        s=self.host('灯塔散步合成原话')
        root=self.remember('灯塔散步合成原话',source=s,kind='episode')
        app=self.call('guicang_appraise',{'episode_id':root['id'],'meaning':'灯塔散步主观印象'})
        other=self.remember('灯塔散步合成第二角色',kind='episode',persona='beta')
        self.call('guicang_retire',{'id':root['id'],'reason':'只退役本条','expected_revision':1,'related':False})
        rows=self.call('guicang_search',{'query':'灯塔散步'})['results']
        self.assertNotIn(root['id'],[r['id'] for r in rows])
        self.assertIn(app['id'],[r['id'] for r in rows])
        self.assertIn(other['id'],[r['id'] for r in self.call('guicang_search',{'query':'灯塔散步'},persona='beta')['results']])
        self.call('guicang_retire',{'id':root['id'],'reason':'明确扩展关联','expected_revision':1,'related':True})
        self.assertNotIn(app['id'],[r['id'] for r in self.call('guicang_search',{'query':'灯塔散步'})['results']])
    def test_related_thread_and_appraisal_not_attached_to_unrelated_remaining_experience(self):
        hidden=self.remember('灯塔之旅',kind='episode')
        live=self.remember('独立星空公园',kind='episode')
        self.call('guicang_appraise',{'episode_id':live['id'],'meaning':'灯塔影响这次星空认识','changed_by':[hidden['id']]})
        self.call('guicang_thread_update',{'topic':'并列经历','summary':'灯塔和独立星空公园的总叙事','episode_ids':[hidden['id'],live['id']]})
        self.call('guicang_retire',{'id':hidden['id'],'reason':'不再主动提起','expected_revision':1})
        ctx=self.call('guicang_experience',{'query':'独立星空公园'})
        self.assertIn(live['id'],[r['id'] for r in ctx['episodes_and_memories']])
        self.assertEqual(ctx['interpretations'],[])
        self.assertEqual(ctx['relationship_threads'],[])
        self.assertNotIn('灯塔',json.dumps(ctx,ensure_ascii=False))
    def test_unkeyed_facts_are_explicitly_visible(self):
        item=self.remember('我喜欢青色。',kind='fact')
        self.assertIn(item['id'],[x['id'] for x in self.facts()['confirmed']])
if __name__=='__main__':unittest.main(verbosity=2)

