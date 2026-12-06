"""Real PostgreSQL tests. Explicitly skipped only when DATABASE_URL is absent."""
import os
from pathlib import Path
import sys
import unittest
from concurrent.futures import ThreadPoolExecutor
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'src'))
from voiceguard.contracts import Call, PolicyBundle
from test_engine import call_at


@unittest.skipUnless(os.environ.get('DATABASE_URL'),'Requires real PostgreSQL')
class PostgresTests(unittest.TestCase):
    def setUp(self):
        from voiceguard.storage import Store
        self.store=Store(os.environ['DATABASE_URL']);self.store.migrate()
        with self.store.connect() as conn: conn.execute('TRUNCATE review_actions,audit_jobs,artifacts CASCADE')
        self.bundle=PolicyBundle.from_json((ROOT/'policies/baseline.json').read_text())
        self.model=(ROOT/'models/semantic.json').read_text()
        self.call=Call.from_dict(call_at())

    def add(self,call=None): return self.store.enqueue(call or self.call,self.bundle,self.model)[0]

    def test_concurrent_duplicates_have_one_job(self):
        with ThreadPoolExecutor(max_workers=8) as pool: ids=list(pool.map(lambda _:self.add(),range(16)))
        self.assertEqual(len(set(ids)),1)
        self.assertEqual(self.store.metrics()['processing']['QUEUED'],1)

    def test_conflict_and_capacity(self):
        from voiceguard.storage import Conflict,QueueFull,Store
        self.add(); other=Call.from_dict(call_at(language='fr'))
        with self.assertRaises(Conflict): self.add(other)
        bounded=Store(os.environ['DATABASE_URL'],capacity=1)
        with self.assertRaises(QueueFull): bounded.enqueue(Call.from_dict(call_at(call_id='new')),self.bundle,self.model)
        self.assertFalse(bounded.enqueue(self.call,self.bundle,self.model)[1])

    def test_claim_race_and_stale_fencing(self):
        audit_id=self.add()
        with ThreadPoolExecutor(max_workers=4) as pool: claims=list(pool.map(lambda _:self.store.claim(),range(4)))
        self.assertEqual(sum(c is not None for c in claims),1)
        old=next(c for c in claims if c)
        with self.store.connect() as conn:
            conn.execute("UPDATE audit_jobs SET lease_until=clock_timestamp()-interval '1 second' WHERE id=%s",(audit_id,))
        recovered=self.store.claim()
        self.assertNotEqual(old['lease_token'],recovered['lease_token'])
        self.assertFalse(self.store.finish(audit_id,old['lease_token'],{'safety_status':'PASS'}))
        self.assertTrue(self.store.finish(audit_id,recovered['lease_token'],{'safety_status':'REVIEW_REQUIRED'}))

    def test_snapshot_worker_and_immutable_review(self):
        from voiceguard.worker import run_one
        audit_id=self.add()
        self.assertTrue(run_one(self.store));first=self.store.get(audit_id)
        self.assertEqual(first['status'],'COMPLETED')
        self.assertEqual(first['result']['policy_hash'],self.bundle.digest)
        self.assertTrue(self.store.review(audit_id,'disputed','Test reviewer explanation','test'))
        second=self.store.get(audit_id)
        self.assertEqual(first['result'],second['result'])
        self.assertEqual(len(second['reviews']),1)

    def test_attempt_limit_and_restart(self):
        from voiceguard.storage import Store
        audit_id=self.add(); reconnected=Store(os.environ['DATABASE_URL'])
        self.assertEqual(reconnected.get(audit_id)['status'],'QUEUED')
        with self.store.connect() as conn:
            conn.execute("UPDATE audit_jobs SET status='RUNNING',attempts=3,lease_until=clock_timestamp()-interval '1 second' WHERE id=%s",(audit_id,))
        self.assertIsNone(self.store.claim());self.assertEqual(self.store.get(audit_id)['status'],'FAILED')

    def test_transcript_secrets_not_stored_in_plaintext(self):
        data=call_at();data['events'][0]['text']='OTP: 123456 email me at user@example.com'
        row=self.store.get(self.add(Call.from_dict(data)))
        text=row['call']['events'][0]['text']
        self.assertNotIn('123456',text);self.assertNotIn('user@example.com',text)


@unittest.skipUnless(os.environ.get('DATABASE_URL'),'Requires real PostgreSQL and locked API dependencies')
class ApiTests(unittest.TestCase):
    def setUp(self):
        from fastapi.testclient import TestClient
        from voiceguard.api import create_app
        os.environ['VOICEGUARD_API_KEY']='test-key-abcdefghijklmnopqrstuvwxyz'
        os.environ['VOICEGUARD_DEMO']='1'
        self.client=TestClient(create_app());self.client.__enter__()
        self.headers={'X-API-Key':os.environ['VOICEGUARD_API_KEY']}
        with self.client.app.state.store.connect() as conn: conn.execute('TRUNCATE review_actions,audit_jobs,artifacts CASCADE')

    def tearDown(self): self.client.__exit__(None,None,None)

    def test_auth_and_public_health(self):
        self.assertEqual(self.client.get('/api/v1/metrics').status_code,401)
        self.assertEqual(self.client.get('/health/ready').status_code,200)

    def test_ingest_poll_replay_and_conflict(self):
        from voiceguard.worker import run_one
        response=self.client.post('/api/v1/calls',json=call_at(),headers=self.headers)
        self.assertEqual(response.status_code,202,response.text);audit_id=response.json()['audit_id']
        replay=self.client.post('/api/v1/calls',json=call_at(),headers=self.headers)
        self.assertEqual(replay.json()['audit_id'],audit_id);self.assertFalse(replay.json()['created'])
        conflict=self.client.post('/api/v1/calls',json=call_at(language='fr'),headers=self.headers)
        self.assertEqual(conflict.status_code,409)
        run_one(self.client.app.state.store)
        result=self.client.get('/api/v1/audits/'+audit_id,headers=self.headers)
        self.assertEqual(result.json()['status'],'COMPLETED')

    def test_bounds_and_trust_forgery(self):
        bad=self.client.post('/api/v1/calls',json=call_at(trusted=True),headers=self.headers)
        self.assertEqual(bad.status_code,422)
        huge=self.client.post('/api/v1/calls',content=b'x'*2000001,headers=self.headers)
        self.assertEqual(huge.status_code,413)

    def test_simulation_and_review(self):
        from voiceguard.worker import run_one
        r=self.client.post('/api/v1/simulations',json={'seed':42,'scenario':1},headers=self.headers)
        self.assertEqual(r.status_code,202,r.text);audit_id=r.json()['audit_id']
        run_one(self.client.app.state.store)
        r=self.client.patch('/api/v1/incidents/'+audit_id,json={'disposition':'confirmed','reason':'Verified synthetic mismatch'},headers=self.headers)
        self.assertEqual(r.status_code,200,r.text)


if __name__=='__main__': unittest.main()
