"""RPC adapter tests, no real database or main.py import."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from fastapi import HTTPException
from daily_quota import DailyAiQuota
from test_family import Database,ADULT_A,ADULT_B

class DailyQuotaTests(unittest.TestCase):
    def test_one_hundred_allowed_next_blocked_and_owner_isolated(self):
        db=Database();quota=DailyAiQuota(db)
        for _ in range(100):quota.check(ADULT_A)
        with self.assertRaises(HTTPException) as error:quota.check(ADULT_A)
        self.assertEqual(error.exception.status_code,429)
        quota.check(ADULT_B)
        self.assertEqual(db.quota_counts[ADULT_A],100)
        self.assertEqual(db.quota_counts[ADULT_B],1)
    def test_new_adapter_keeps_database_counter(self):
        db=Database();db.quota_counts[ADULT_A]=100
        for _ in range(2):
            with self.assertRaises(HTTPException):DailyAiQuota(db).check(ADULT_A)
    def test_only_owner_is_sent_no_client_date_or_limit(self):
        db=Mock();db.rpc.return_value.execute.return_value.data=[{'allowed':True}]
        DailyAiQuota(db).check(ADULT_A)
        db.rpc.assert_called_once_with('tutor_check_daily_ai_quota',{'p_owner_id':ADULT_A})
    def test_bad_rpc_results_fail_closed(self):
        for result in [None,[],{},'true',1,True,[{'allowed':1}],[{'allowed':'true'}],[{'allowed':True},{'allowed':True}]]:
            db=Mock();db.rpc.return_value.execute.return_value.data=result
            with self.assertRaises(HTTPException) as error:DailyAiQuota(db).check(ADULT_A)
            self.assertEqual(error.exception.status_code,503)
    def test_rpc_diagnostic_logs_only_safe_code(self):
        for code, expected in [('42501','42501'),('PGRST202','PGRST202'),('private details','unavailable')]:
            db=Mock();error=RuntimeError('sensitive provider payload')
            error.code=code
            db.rpc.side_effect=error
            with self.assertLogs('daily_quota',level='WARNING') as logs:
                with self.assertRaises(HTTPException):DailyAiQuota(db).check(ADULT_A)
            output=' '.join(logs.output)
            self.assertIn('code='+expected,output)
            self.assertNotIn('sensitive',output)
            self.assertNotIn('private details',output)
            self.assertNotIn(ADULT_A,output)

    def test_real_postgrest_response_parser(self):
        import httpx
        from postgrest._sync.request_builder import SyncQueryRequestBuilder
        from httpx import Headers,QueryParams
        def database_with_response(payload):
            session=Mock()
            session.request.return_value=httpx.Response(200,json=payload,request=httpx.Request('POST','https://offline.invalid/rpc/quota'))
            db=Mock()
            db.rpc.return_value=SyncQueryRequestBuilder(session,'/rpc/quota','POST',Headers(),QueryParams(),{})
            return db
        # Reproduces the original incompatibility: real SDK cannot parse scalar bool.
        with self.assertRaises(Exception):
            database_with_response(True).rpc('quota',{}).execute()
        DailyAiQuota(database_with_response([{'allowed':True}])).check(ADULT_A)
        with self.assertRaises(HTTPException) as error:
            DailyAiQuota(database_with_response([{'allowed':False}])).check(ADULT_A)
        self.assertEqual(error.exception.status_code,429)

    def test_migration_has_atomic_increment_and_service_only_execution(self):
        sql=(Path(__file__).resolve().parents[1]/'migrations/004_daily_ai_quota.sql').read_text(encoding='utf-8-sig').lower()
        for clause in ["on conflict (owner_id, usage_day) do update",'where usage.request_count < 100','return found',"at time zone 'asia/qyzylorda'",'security invoker','enable row level security','from public, anon, authenticated','to service_role','begin;','commit;']:
            self.assertIn(clause,sql)

if __name__=='__main__':unittest.main()
