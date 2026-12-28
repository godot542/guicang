import hashlib,json,pathlib,subprocess,sys,tempfile,time,unittest
ROOT=pathlib.Path(__file__).resolve().parents[1]
SERVER=ROOT/"python"/"server.py"
class StdioMcp:
    def __init__(self,dir,session=None):
        argv=[sys.executable,"-B",str(SERVER),"--data-dir",dir,"--actor","dsh" if session else "codex","--persona","review","--user","local-user"]
        if session: argv+=["--session-id",session]
        self.p=subprocess.Popen(argv+["mcp"],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,encoding="utf8",bufsize=1)
        self.i=0
        result=self.rpc("initialize",{"protocolVersion":"2025-03-26","capabilities":{},"clientInfo":{"name":"review3","version":"1"}})
        assert result["serverInfo"]["version"]=="0.2.0-alpha.4"
        assert len(self.rpc("tools/list",{})["tools"])==15
    def rpc(self,method,params):
        self.i+=1; self.p.stdin.write(json.dumps({"jsonrpc":"2.0","id":self.i,"method":method,"params":params})+"\n");self.p.stdin.flush()
        r=json.loads(self.p.stdout.readline());assert r["id"]==self.i
        return r["result"]
    def call(self,name,args=None):
        r=self.rpc("tools/call",{"name":name,"arguments":args or {}})
        return json.loads(r["content"][0]["text"])
    def close(self):
        self.p.stdin.close();self.p.wait(timeout=5);self.p.stdout.close();self.p.stderr.close()
class Review3(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory(prefix="guicang-mcp-review3-");self.m=StdioMcp(self.tmp.name)
    def tearDown(self):self.m.close();self.tmp.cleanup()
    def add(self,text,key,start,rev=None,source=None,legacy=None):
        m=legacy or self.m
        sid=source or m.call("guicang_record",{"text":text,"source_uri":"fixture:"+text,"speaker":"user"})["source_id"]
        a={"text":text,"evidence":text,"source_id":sid,"trust":"user","kind":"fact","fact_key":key,"valid_from":start}
        if rev is not None:a["expected_revision"]=rev
        return m.call("guicang_remember",a),sid
    def facts(self,date):
        return [r["text"] for r in self.m.call("guicang_facts_current",{"as_of":date})["facts"]]
    def test_cancel_future_then_new_revision_monotonic_nonoverlap(self):
        a,_=self.add("City A","city","2020-01-01")
        b,_=self.add("City B","city","2099-01-01",1)
        self.assertEqual(self.m.call("guicang_retire",{"id":b["id"],"reason":"cancel future plan","expected_revision":2})["status"],"retired")
        self.assertIn("error",self.add("City C","city","2025-01-01",1)[0])
        c,_=self.add("City C","city","2025-01-01",2)
        self.assertEqual(c.get("revision"),3)
        self.assertEqual(self.facts("2026-01-01"),["City C"])
        self.assertEqual(self.facts("2024-01-01"),["City A"])
        self.assertEqual(self.facts("2100-01-01"),["City C"])
        self.assertEqual(self.m.call("guicang_memory_get",{"id":b["id"]})["status"],"retired")
    def test_new_key_requires_zero_or_omitted_revision(self):
        bad,_=self.add("Wrong revision","fresh","2020-01-01",99)
        self.assertIn("error",bad)
        good,_=self.add("Correct revision","fresh","2020-01-01",0)
        self.assertEqual(good.get("revision"),1)
    def test_exact_duplicate_and_deliberate_date_change_are_distinct(self):
        a,s=self.add("Same description","timeline","2020-01-01")
        again,_=self.add("Same description","timeline","2020-01-01",source=s)
        self.assertEqual(again.get("id"),a["id"]);self.assertTrue(again.get("noop"))
        b,_=self.add("Same description","timeline","2022-01-01",1,source=s)
        self.assertEqual(b.get("revision"),2)
        self.assertNotEqual(b.get("id"),a["id"])
        self.assertEqual(self.facts("2023-01-01"),["Same description"])
    def test_retired_pending_proposal_is_not_a_committed_version(self):
        s=self.m.call("guicang_record",{"text":"I do not drink coffee.","source_uri":"fixture:wrong","speaker":"user"})["source_id"]
        bad=self.m.call("guicang_remember",{"text":"I like coffee.","source_id":s,"evidence":"I do not drink coffee.","fact_key":"drink","kind":"preference","trust":"user"})
        self.assertEqual(bad["status"],"pending_confirmation")
        self.assertEqual(self.m.call("guicang_retire",{"id":bad["id"],"reason":"reject proposal","expected_revision":1})["status"],"retired")
        good,_=self.add("I prefer tea.","drink","2025-01-01",0)
        self.assertEqual(good.get("revision"),1)
    def host(self,text,session):
        msg="m";event={"session_id":session,"message_id":msg,"role":"user","source_kind":"user","text":text,"occurred_at":time.time(),"seq":1}
        a=[sys.executable,"-B",str(SERVER),"--data-dir",self.tmp.name,"--actor","dsh","--persona","review","--user","local-user","--session-id",session,"ingest"]
        p=subprocess.run(a,input=json.dumps({"events":[event]}),encoding="utf8",capture_output=True)
        self.assertEqual(p.returncode,0,p.stderr);self.assertEqual(json.loads(p.stdout)["accepted"],1)
        d=lambda t:hashlib.sha256(t.encode()).hexdigest()
        return d("\0".join(("host-event","local-user","review","real",d(session+"\0"+msg))))
    def test_retired_host_chain_still_cannot_be_rewritten_by_reported_quote(self):
        one=StdioMcp(self.tmp.name,"personal-a")
        try:
            sid=self.host("I prefer tea.","personal-a")
            a,_=self.add("I prefer tea.","drink","2020-01-01",source=sid,legacy=one)
            self.assertTrue(a["confirmed_by_host"])
            self.assertEqual(one.call("guicang_retire",{"id":a["id"],"reason":"hide this fact","expected_revision":1})["status"],"retired")
            forged,_=self.add("I prefer cola.","drink","2025-01-01",1)
            self.assertEqual(forged.get("status"),"pending_confirmation")
        finally:one.close()
    def test_host_session_isolation_is_explicit_and_shared_promotion_not_implicit(self):
        one=StdioMcp(self.tmp.name,"personal-a");two=StdioMcp(self.tmp.name,"personal-b")
        try:
            sid=self.host("I prefer black tea.","personal-a")
            a,_=self.add("I prefer black tea.","tea","2020-01-01",source=sid,legacy=one)
            self.assertTrue(a["confirmed_by_host"])
            self.assertEqual(len(one.call("guicang_facts_current")["confirmed"]),1)
            self.assertEqual(len(two.call("guicang_facts_current")["confirmed"]),1)
            self.assertIsNone(two.call("guicang_facts_current")["confirmed"][0]["source_id"])
            self.assertIn("error",two.call("guicang_source_read",{"source_id":sid}))
            self.assertIn("error",one.call("guicang_remember",{"text":"I prefer black tea.","evidence":"I prefer black tea.","source_id":sid,"trust":"user","kind":"preference","persona":"shared"}))
        finally:one.close();two.close()
if __name__=="__main__":unittest.main()
