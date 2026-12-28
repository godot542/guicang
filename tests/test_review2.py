import hashlib,json,pathlib,sys,tempfile,time,unittest
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]/'python'))
from core import Memory

def digest(s):return hashlib.sha256(s.encode()).hexdigest()
class IndependentReview(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix='review2-')
        self.m=Memory(self.tmp.name,actor='dsh',persona='demo',session_id='personal')
        self.i=0
    def tearDown(self):
        self.m.close();self.tmp.cleanup()
    def host(self,text,kind='episode',curated=True):
        self.i+=1;mid='m'+str(self.i)
        out=self.m.ingest_dsh([dict(session_id='personal',message_id=mid,role='user',source_kind='user',text=text,occurred_at=time.time(),seq=self.i)])
        self.assertEqual(out['accepted'],1)
        sid=digest('\0'.join(('host-event','local-user','demo','real',digest('personal'+'\0'+mid))))
        return (self.m.remember(text,sid,text,kind=kind,trust='user')['id'] if curated else 'gd_'+sid),sid
    def reported(self,text):
        sid=self.m.record(text,'fixture:'+text)['source_id']
        return self.m.remember(text,sid,text,kind='episode',trust='user')['id']
    def test_compound_stop_recall_and_normal_cue(self):
        i,_=self.host('我很喜欢在湖边散步。')
        self.assertEqual(self.m.surface_context('湖边散步')['memory']['id'],i)
        for q in ('以后不要再主动提湖边散步了','不要反复提湖边散步了','请不要回想湖边散步','别再让我想起湖边散步','别再聊起湖边散步了','不要再给我提醒湖边散步'):
            with self.subTest(q=q):self.assertIsNone(self.m.surface_context(q)['memory'])
    def test_experience_stop_is_empty_but_deliberate_search_works(self):
        i,_=self.host('湖边散步是一个虚构例子。')
        self.assertEqual(self.m.experience_context('以后不要再主动提湖边散步了')['episodes_and_memories'],[])
        self.assertTrue(any('湖边散步' in x['text'] for x in self.m.search('湖边散步')['results']))
    def test_cross_session_summary_cannot_launder_raw_or_reveal_suppressed(self):
        i,sid=self.host('虚构私有标记:湖边散步。',curated=False)
        self.m.thread_update('主题','虚构私有标记:湖边散步。',[i])
        self.assertIn('虚构私有标记',self.m.thread_read('主题')['current']['summary'])
        with self.assertRaises(ValueError):
            other=Memory(self.tmp.name,actor='dsh',persona='demo',session_id='work')
            try:other.read_source(sid)
            finally:other.close()
        other=Memory(self.tmp.name,actor='dsh',persona='demo',session_id='work')
        try:
            for include in (False,True):
                result=other.thread_read('主题',include_suppressed=include)
                self.assertIsNone(result['current'])
                self.assertNotIn('虚构私有标记',json.dumps(result,ensure_ascii=False))
        finally:other.close()
    def test_mixed_thread_and_chat_context_fail_closed_when_one_source_hidden(self):
        hidden,_=self.host('虚构私有标记:海边灯塔。',curated=False)
        public=self.reported('独立星空公园。')
        self.m.thread_update('混合','虚构私有标记:海边灯塔+星空公园',[hidden,public])
        self.m.thread_update('我对聊天分寸的理解','虚构私有标记:海边灯塔',[hidden])
        other=Memory(self.tmp.name,actor='dsh',persona='demo',session_id='work')
        try:
            out=other.experience_context('星空公园')
            self.assertIn(public,[x['id'] for x in out['episodes_and_memories']])
            self.assertEqual(out['relationship_threads'],[])
            self.assertNotIn('虚构私有标记',json.dumps(out,ensure_ascii=False))
            self.assertNotIn('虚构私有标记',json.dumps(other.chat_understanding_read(),ensure_ascii=False))
        finally:other.close()
    def test_user_reported_cannot_clip_negation(self):
        t='我一点都不害怕。';i,_=self.host(t)
        with self.assertRaises(ValueError):self.m.appraise(i,'害怕',perspective='user_reported')
        result=self.m.appraise(i,t,perspective='user_reported')
        self.assertTrue(result['subjective'])
        self.assertEqual(self.m.get(result['id'])['text'],t)
if __name__=='__main__': unittest.main()
