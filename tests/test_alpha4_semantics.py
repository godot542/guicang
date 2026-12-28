import hashlib,json,pathlib,subprocess,sys,tempfile,time,unittest
ROOT=pathlib.Path(__file__).parents[1];SERVER=ROOT/'python/server.py'
class SemanticContracts(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(prefix='alpha4-synthetic-');self.dir=self.tmp.name;self.i=0
 def tearDown(self):self.tmp.cleanup()
 def req(self,command,body=None,session='A',user='demo',persona='role',world='real',ok=True):
  cmd=[sys.executable,'-B',str(SERVER),'--data-dir',self.dir,'--actor','dsh','--user',user,'--persona',persona,'--world',world]
  if session:cmd+=['--session-id',session]
  p=subprocess.run(cmd+[command],input=json.dumps(body or {},ensure_ascii=False),encoding='utf8',capture_output=True)
  out=json.loads(p.stdout);self.assertEqual(p.returncode==0,ok,(out,p.stderr));return out
 def call(self,name,args=None,**kw):return self.req('call',dict(name=name,arguments=args or {}),**kw)
 def host(self,text,session='A',curated=True):
  self.i+=1;mid='m'+str(self.i);d=lambda s:hashlib.sha256(s.encode()).hexdigest()
  self.req('ingest',{'events':[dict(session_id=session,message_id=mid,role='user',source_kind='user',text=text,seq=self.i,occurred_at=time.time())]},session=session)
  sid=d('\0'.join(('host-event','demo','role','real',d(session+'\0'+mid))))
  if not curated:return 'gd_'+sid,sid
  m=self.call('guicang_remember',dict(text=text,evidence=text,source_id=sid,kind='episode',trust='user'),session=session)
  return m['id'],sid
 def surf(self,q,**kw):return self.req('surface-context',{'query':q},**kw)['memory']
 def search(self,q,**kw):return self.call('guicang_search',{'query':q},**kw)['results']
 def test_default_peer_recall_raw_private_and_redacted(self):
  i,s=self.host('我喜欢纸鸢飞舞。');raw,rs=self.host('未整理金丝雀。',curated=False)
  x=self.search('纸鸢',session='B')[0];self.assertEqual(x['id'],i);self.assertIsNone(x['source_id']);self.assertIsNone(x['source']);self.assertIsNone(x['evidence'])
  self.assertEqual(self.surf('纸鸢飞舞',session='B')['id'],i)
  self.assertIsNone(self.call('guicang_memory_get',{'id':i},session='B')['source_id'])
  self.call('guicang_source_read',{'source_id':s},session='B',ok=False)
  self.call('guicang_source_read',{'source_id':rs},session='B',ok=False)
  self.call('guicang_memory_get',{'id':raw},session='B',ok=False)
  self.assertEqual(self.search('金丝雀',session='B'),[])
  self.assertEqual(self.call('guicang_source_read',{'source_id':s},session='A')['text'],'我喜欢纸鸢飞舞。')
 def test_role_world_user_scope_and_unverified_candidates(self):
  i,s=self.host('我不喜欢咖啡，只喜欢茶。')
  for kw in ({'user':'other'},{'persona':'other'},{'world':'dream'}):self.assertEqual(self.search('咖啡',session='B',**kw),[])
  self.call('guicang_search',{'query':'咖啡','persona':'other'},ok=False)
  for trust in ('user','assistant','inferred'):
   m=self.call('guicang_remember',dict(text='我喜欢咖啡。',evidence='我不喜欢咖啡，只喜欢茶。',source_id=s,trust=trust,kind='fact'))
   self.assertEqual(m['status'],'pending_confirmation')
   self.assertNotIn(m['id'],[x['id'] for x in self.search('咖啡',session='B')])
  self.assertEqual(self.surf('不喜欢咖啡',session='B')['id'],i)
 def test_client_report_recalls_but_never_confirms(self):
  t='我喜欢珊瑚海岸。';s=self.call('guicang_record',dict(text=t,source_uri='fixture:reported'))['source_id']
  m=self.call('guicang_remember',dict(text=t,evidence=t,source_id=s,trust='user',kind='preference',fact_key='hobby'))
  r=self.surf('珊瑚海岸',session='B');self.assertEqual(r['id'],m['id']);self.assertEqual(r['confirmation_status'],'client_reported_exact');self.assertFalse(r['confirmed_by_host'])
  self.assertEqual(self.call('guicang_facts_current',session='B')['confirmed'],[])
 def test_cross_session_self_meaning_and_revision_not_fact(self):
  i,s=self.host('一起看月亮。')
  a=self.call('guicang_appraise',dict(episode_id=i,meaning='我感到这份安宁很珍贵。'),session='B')
  r=self.call('guicang_memory_get',{'id':a['id']},session='C');self.assertTrue(r['subjective']);self.assertEqual(r['perspective'],'self');self.assertIsNone(r['source_id'])
  v=self.call('guicang_appraise',dict(episode_id=i,meaning='我重新理解为一种陪伴。',changed_by=[i],expected_revision=1),session='C')
  self.assertEqual(v['revision'],2)
  self.assertEqual(self.surf('一起看月亮',session='B')['my_understanding'],'我重新理解为一种陪伴。')
  ex=self.call('guicang_experience',{'query':'月亮'},session='C');self.assertTrue(any(x['id']==v['id'] and x['subjective'] for x in ex['interpretations']))
  self.assertEqual(self.call('guicang_facts_current',session='B')['confirmed'],[])
  self.call('guicang_appraise',dict(episode_id=i,meaning='月亮',perspective='user_reported'),session='B',ok=False)
  self.call('guicang_remember',dict(text='伪造',evidence='一起看月亮。',source_id=s,kind='reflection',trust='assistant',_appraisal={'episode_id':i}),session='B',ok=False)
  self.call('guicang_remember',dict(text='直接跨原话',evidence='一起看月亮。',source_id=s,kind='reflection',trust='assistant'),session='B',ok=False)
 def test_raw_reference_cannot_cross_appraise_or_threads(self):
  i,_=self.host('一起看灯塔。');r,_=self.host('未整理黑砂岩。',curated=False)
  self.call('guicang_thread_update',dict(topic='长线',summary='我理解灯塔是一段共同经历。',episode_ids=[i]),session='B')
  self.assertTrue(self.call('guicang_thread_read',{'topic':'长线'},session='C')['current']['subjective'])
  self.call('guicang_thread_update',dict(topic='混合',summary='未整理黑砂岩',episode_ids=[i,r]))
  self.assertIsNone(self.call('guicang_thread_read',{'topic':'混合'},session='B')['current'])
  self.call('guicang_appraise',dict(episode_id=r,meaning='跨源理解'),session='B',ok=False)
  self.call('guicang_appraise',dict(episode_id=i,meaning='夹带原文',changed_by=[r]),session='B',ok=False)
  self.call('guicang_appraise',dict(episode_id=i,meaning='我观察黑砂岩',changed_by=[r]),session='A')
  out=self.call('guicang_experience',{'query':'灯塔'},session='B')
  self.assertNotIn('黑砂岩',json.dumps(out,ensure_ascii=False))
 def test_reverse_source_derived_memory_cannot_launder_peer_raw(self):
  i,_=self.host('一起看北斗七星。')
  raw,_=self.host('未整理的银色松鼠。',session='B',curated=False)
  a=self.call('guicang_appraise',dict(episode_id=i,meaning='角色联想到银色松鼠。',changed_by=[raw]),session='B')
  self.call('guicang_memory_get',{'id':a['id']},session='A',ok=False)
  self.assertNotIn('银色松鼠',json.dumps(self.call('guicang_experience',{'query':'北斗七星'},session='A'),ensure_ascii=False))
  self.assertNotIn('my_understanding',self.surf('北斗七星',session='A'))
 def test_cross_session_retirement_and_stop(self):
  i,_=self.host('一起走过竹林。')
  self.assertIsNone(self.surf('以后不要再主动提竹林',session='B'))
  self.call('guicang_appraise',dict(episode_id=i,meaning='我珍惜竹林'),session='B')
  self.call('guicang_retire',dict(id=i,reason='synthetic optout',expected_revision=1),session='B')
  self.assertEqual(self.search('竹林',session='C'),[])
  self.assertIsNone(self.surf('走过竹林',session='C'))
if __name__=='__main__':unittest.main()


