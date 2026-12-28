import hashlib,json,pathlib,subprocess,sys,tempfile,time,unittest
ROOT=pathlib.Path(__file__).parents[1]
sys.path.insert(0,str(ROOT/'python'))
from core import Memory
class OwnerPolicy(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory(prefix='guicang-owner-fixture-');self.dir=self.tmp.name;self.addCleanup(self.tmp.cleanup)
  self.policy=dict(enabled=True,user='demo',persona='role',world='real',sessions=['A','B'],legacy_exact=True)
  self.a=Memory(self.dir,actor='dsh',user='demo',persona='role',session_id='A')
  self.b=Memory(self.dir,actor='dsh',user='demo',persona='role',session_id='B')
  self.hostid=self.add_host(self.a,'A','meadow','我很喜欢虚构的青色草甸。')
  self.rawid=self.add_host(self.a,'A','raw','未整理的虚构鹭鸟记录。',False)
  self.otherid=self.add_host(self.b,'B','telescope','我喜欢虚构的望远镜。')
  self.w=Memory(self.dir,actor='dsh',user='demo',persona='role',session_id='W')
  self.workid=self.add_host(self.w,'W','work','虚构工作机械。')
  self.oldsid=self.a.record('我喜欢虚构红色风筝。','fixture:legacy')['source_id']
  self.oldid=self.a.remember('我喜欢虚构红色风筝。',self.oldsid,'我喜欢虚构红色风筝。',kind='preference',trust='user')['id']
  self.pending=self.a.remember('我不喜欢虚构红色风筝。',self.oldsid,'我喜欢虚构红色风筝。',kind='preference',trust='user')['id']
  self.policy['legacy_before']=time.time()
 def tearDown(self):
  for m in (self.a,self.b,self.w):m.close()

 def add_host(self,m,s,mid,t,curated=True):
  m.ingest_dsh([dict(session_id=s,message_id=mid,role='user',source_kind='user',text=t,seq=1,occurred_at=time.time())])
  d=lambda v:hashlib.sha256(v.encode()).hexdigest()
  sid=d('\0'.join(('host-event','demo','role','real',d(s+'\0'+mid))))
  if not curated:return sid
  return m.remember(t,sid,t,kind='episode',trust='user')['id']
 def scope(self,session='B',private=True,policy=None,**kw):
  return Memory(self.dir,actor='dsh',user=kw.get('user','demo'),persona=kw.get('persona','role'),world=kw.get('world','real'),session_id=session,owner_policy=policy or self.policy,owner_private=private)
 def use(self,*args,**kwargs):
  m=self.scope(*args,**kwargs);self.addCleanup(m.close);return m
 def ids(self,m,q):return [x['id'] for x in m.search(q)['results']]
 def test_two_private_curated_recall_raw_isolation(self):
  b=self.use(); result=b.search('青色草甸')['results'][0]
  self.assertEqual(result['id'],self.hostid);self.assertIsNone(result['source_id']);self.assertIsNone(result['evidence']);self.assertIsNone(result['source'])
  self.assertEqual(b.surface_context('青色草甸')['memory']['id'],self.hostid)
  self.assertTrue(b.get(self.hostid)['confirmed_by_host'])
  sid=self.a.get(self.hostid)['source_id']
  for x in (sid,self.rawid):
   with self.assertRaises(ValueError):b.read_source(x)
  self.assertEqual(self.ids(b,'鹭鸟'),[])
  self.assertEqual(self.ids(self.use('A'),'望远镜'),[self.otherid])
 def test_legacy_explicit_mode_pending_and_revocation(self):
  b=self.use()
  r=b.surface_context('红色风筝')['memory'];self.assertEqual(r['id'],self.oldid);self.assertEqual(r['confirmation_status'],'client_reported_exact');self.assertFalse(r['confirmed_by_host'])
  with self.assertRaises(ValueError):b.get(self.pending)
  with self.assertRaises(ValueError):b.read_source(self.oldsid)
  self.assertIsNone(self.use(policy={**self.policy,'legacy_exact':False}).surface_context('红色风筝')['memory'])
  revoked=self.use(policy={**self.policy,'enabled':False})
  self.assertIsNone(revoked.surface_context('青色草甸')['memory'])
  self.assertIsNone(revoked.surface_context('红色风筝')['memory'])
  # New legacy/unscoped records cannot join a prior owner-authorized baseline.
  time.sleep(.01);ss=self.a.record('后来虚构的孔雀。','fixture:newlegacy')['source_id'];mid=self.a.remember('后来虚构的孔雀。',ss,'后来虚构的孔雀。',kind='episode',trust='user')['id']
  self.assertNotIn(mid,self.ids(self.use(),'孔雀'))
  with self.assertRaises(ValueError):b.record('伪造的用户话','fixture:bad')
  sid=self.a.get(self.hostid)['source_id']
  self.assertEqual(self.use('A').record('我很喜欢虚构的青色草甸。','fixture:host-reuse')['source_id'],sid)
 def test_scope_isolation_and_unsupported_label(self):
  for m in [self.use('W'),self.use('B',False),self.use('B',user='another'),self.use('B',persona='other'),self.use('B',world='dream')]:
   self.assertEqual(self.ids(m,'青色草甸'),[]);self.assertIsNone(m.surface_context('红色风筝')['memory'])
  self.assertEqual(self.ids(self.use(),'工作机械'),[])
  with self.assertRaises(ValueError):self.use().search('青色草甸',persona='other')
 def test_unclassified_or_unlisted_cannot_reuse_own_raw_session_id(self):
  # Defense in depth: the trusted bridge strips the ID for work, but the core
  # must also refuse direct unclassified/unlisted requests with a known ID.
  source=self.a.get(self.hostid)['source_id']
  for m in (self.use('A',False),self.use('A',user='another')):
   with self.assertRaises(ValueError):m.read_source(source)
   self.assertEqual(self.ids(m,'青色草甸'),[])
   with self.assertRaises(ValueError):m.record('我很喜欢虚构的青色草甸。','fixture:bad')
  work_source=self.w.get(self.workid)['source_id']
  m=self.use('W')
  with self.assertRaises(ValueError):m.read_source(work_source)
  self.assertEqual(self.ids(m,'工作机械'),[])
  # Revoking cross-session sharing still permits the classified original session.
  local=self.use('A',policy={**self.policy,'enabled':False})
  self.assertTrue(local.read_source(source)['text'])
  self.assertIsNone(self.use('B',policy={**self.policy,'enabled':False}).surface_context('青色草甸')['memory'])
 def test_stop_retire_related_and_new_source_write(self):
  b=self.use()
  self.assertIsNone(b.surface_context('以后不要再主动提青色草甸')['memory'])
  sid=self.a.get(self.hostid)['source_id']
  self.a.retire(self.hostid,'synthetic stop',1)
  self.assertEqual(self.ids(b,'青色草甸'),[])
  self.assertIsNone(b.surface_context('青色草甸')['memory'])
  with self.assertRaises(ValueError):b.get(self.hostid)
  # Own session still writes a host-sourced curated episode; it becomes available in approved peer session without per-item approval.
  text='我喜欢合成的纸船。';m=self.add_host(b,'B','newpaper',text)
  self.assertEqual(self.ids(self.use('A'),'纸船'),[m])
 def test_subjectivity_stays_separate_and_source_private(self):
  meaning='这是角色自己对草甸的合成理解'
  self.a.appraise(self.hostid,meaning,perspective='self')
  b=self.use()
  m=b.surface_context('青色草甸')['memory']
  self.assertEqual(m['my_understanding'],meaning)
  self.assertTrue(m['confirmed_by_host']) # applies to the supporting episode, not the interpretation
  for x in b.inspiration('青色草甸',session='B',turn='turn')['optional_seeds']:
   if x['id']==self.hostid:self.assertIsNone(x['source_id'])
  with self.assertRaises(ValueError):b.appraise(self.hostid,'不允许伪造来源')
 def test_cli_policy_host_boundary_and_model_parameter(self):
  f=pathlib.Path(self.dir)/'owner.json';f.write_text(json.dumps(self.policy),encoding='utf8')
  def cli(private,args):
   cmd=[sys.executable,'-B',str(ROOT/'python/server.py'),'--data-dir',self.dir,'--actor','dsh','--persona','role','--user','demo','--session-id','B','--owner-policy',str(f)]
   if private:cmd.append('--owner-private')
   z=subprocess.run(cmd+['call'],input=json.dumps(dict(name='guicang_search',arguments=args)),capture_output=True,encoding='utf8')
   return json.loads(z.stdout)
  self.assertEqual(cli(False,{'query':'青色草甸'})['results'],[])
  self.assertIn('error',cli(False,{'query':'青色草甸','owner_private':True}))
  self.assertEqual(cli(True,{'query':'青色草甸'})['results'][0]['id'],self.hostid)
  f.write_text(json.dumps({**self.policy,'enabled':False}),encoding='utf8')
  self.assertEqual(cli(True,{'query':'青色草甸'})['results'],[])
if __name__=='__main__':unittest.main()


