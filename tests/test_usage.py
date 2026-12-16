import json
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts'))
from usage_ledger import codex_counts,neon_counts,reconcile


class Usage(unittest.TestCase):
    def test_duplicates_and_conflicts(self):
        r=[0,0,0,50,1000,0,12,4,'request_id',0,1,1,[]]
        r2=list(r)
        r2[0]=256
        c=neon_counts([r,r,r2],['provider'],'provider')
        self.assertEqual((c['calls'],c['rawRows'],c['u'],c['c'],c['o']),(1,3,50,1000,12))
        r2[4]=500
        with self.assertRaises(ValueError):
            neon_counts([r,r2],['provider'],'provider')

    def test_codex(self):
        with tempfile.TemporaryDirectory() as tmp:
            f=Path(tmp)/'session.jsonl'
            item={'type':'token_usage_record','payload':dict(thread_id='id',response_id='abc',
                  usage=dict(input_tokens=42,cached_input_tokens=14,output_tokens=5))}
            compact={'type':'compacted','payload':dict(window_id='a')}
            f.write_text('\n'.join(map(json.dumps,[item,item,compact,compact])))
            seen=set()
            counts,_=codex_counts([f,f],'id',seen)
            self.assertEqual((counts['calls'],counts['u'],counts['c'],counts['cmp']),(1,28,14,1))
            with self.assertRaises(ValueError):
                codex_counts([f],'id',seen)

    def test_lineage_and_missing_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            args=SimpleNamespace(t3_db=root/'data.db',project_id='proj',codex_home=root,agy_cache=root/'cache',exclude_conv_id=[])
            db=sqlite3.connect(args.t3_db)
            db.executescript('''
                CREATE TABLE orchestration_v2_projection_threads(thread_id,title,project_id,payload_json,deleted_at,created_at);
                CREATE TABLE orchestration_v2_projection_provider_threads(thread_id,provider_instance_id,payload_json,provider_thread_id);
                CREATE TABLE orchestration_v2_projection_runs(provider_thread_id,requested_at,completed_at);
            ''')
            for tid,title,origin in [('root','Demo Gauntlet — Cycle #3','root'),('child','Builder','root'),('unrelated','Game talk','unrelated')]:
                db.execute("INSERT INTO orchestration_v2_projection_threads VALUES(?,?,'proj',?,NULL,1)",
                        (tid,title,json.dumps(dict(lineage=dict(rootThreadId=origin)))))
                db.execute("INSERT INTO orchestration_v2_projection_provider_threads VALUES(?,'antigravity',?,?)",
                        (tid,json.dumps(dict(nativeThreadRef=dict(nativeId=tid))),tid))
            db.commit()
            db.close()
            entries,_,issues=reconcile(args,root,{},[{'cycle':3},{'cycle':10}],'',None,{})
            self.assertEqual({e['id'] for e in entries},{'root','child'})
            self.assertEqual(set(issues['missingUsageIds']),{'root','child'})
            self.assertEqual(len(issues['unlinkedSessions']),1)
