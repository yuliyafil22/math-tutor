"""Offline API tests. No application import, .env, network or real database."""
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))
import httpx
from fastapi import FastAPI
from fastapi.testclient import TestClient
from family import AuthGateway, Credentials, create_family_router

ADULT_A = "10000000-0000-0000-0000-000000000001"
ADULT_B = "10000000-0000-0000-0000-000000000002"
CHILD_A = "20000000-0000-0000-0000-000000000001"
CHILD_B = "20000000-0000-0000-0000-000000000002"


class Query:
    def __init__(self, db, table):
        self.db, self.table, self.filters = db, table, {}
        self.payload = None
        self.bounds = None
        self.memberships = {}

    def select(self, *_): return self
    def eq(self, key, value):
        self.filters[key] = value
        return self
    def order(self, *_, **kwargs): return self
    def limit(self, count):
        self.bounds=(0,count-1)
        return self
    def in_(self, key, values):
        self.memberships[key]=values
        return self
    def range(self, start, end):
        self.bounds=(start,end)
        return self
    def upsert(self, payload, **_): return self.insert(payload)
    def insert(self, payload):
        self.payload = payload
        return self
    def execute(self):
        if self.payload is not None:
            row = {"id": CHILD_A, **self.payload}
            self.db.writes.append((self.table, row))
            return SimpleNamespace(data=[row])
        rows = self.db.rows.get(self.table, [])
        rows=[r for r in rows if all(r.get(k) == v for k, v in self.filters.items())]
        rows=[r for r in rows if all(r.get(k) in v for k,v in self.memberships.items())]
        if self.bounds: rows=rows[self.bounds[0]:self.bounds[1]+1]
        return SimpleNamespace(data=rows)


class Database:
    def __init__(self):
        self.rows = {
            "tutor_profiles": [
                {"id": CHILD_A, "owner_id": ADULT_A, "display_name": "Александр", "avatar": "panda", "grade": 5},
                {"id": CHILD_B, "owner_id": ADULT_B, "display_name": "Александр", "avatar": "fox", "grade": 5},
            ],
            "student_progress": [
                {"student_id": CHILD_A, "topic_id": 102, "score": 100, "completed": True},
                {"student_id": CHILD_B, "topic_id": 102, "score": 80, "completed": True},
                {"student_id": None, "student_name": "Александр", "topic_id": 103, "score": 100, "completed": True},
            ],
        }
        self.writes = []
        self.quota_counts = {}
    def table(self, table): return Query(self, table)
    def rpc(self, name, params):
        if name == 'tutor_check_daily_ai_quota':
            owner=params['p_owner_id']
            count=self.quota_counts.get(owner,0)
            allowed=count < 100
            if allowed:self.quota_counts[owner]=count+1
            return SimpleNamespace(execute=lambda:SimpleNamespace(data=[{'allowed':allowed}]))
        self.writes.append((name, params))
        return SimpleNamespace(execute=lambda: SimpleNamespace(data=[{"score": params["p_score"]}]))


class Auth:
    def __init__(self): self.calls = []
    def request(self, method, path, payload=None, token=None):
        self.calls.append((method, path))
        if path == "user":
            from fastapi import HTTPException
            if token not in ("adult-a", "adult-b"):
                raise HTTPException(401, "Войдите заново")
            return {"id": ADULT_A if token == "adult-a" else ADULT_B}
        if path == "signup": return {"id": ADULT_A}
        return {"access_token": "test-access", "refresh_token": "test-refresh", "expires_in": 3600}


class FamilyTests(unittest.TestCase):
    def test_sidebar_states_are_scoped_and_restore_failed_attempts(self):
        self.db.rows['tutor_lesson_entries']=[
            {'student_id':CHILD_A,'topic_id':101,'kind':'explanation','payload':{'text':'Example'}},
            {'student_id':CHILD_A,'topic_id':103,'kind':'test','payload':{'state':'draft','answers':['0','','','','']}},
            {'student_id':CHILD_A,'topic_id':104,'kind':'test','payload':{'state':'draft','answers':[]}},
            {'student_id':CHILD_B,'topic_id':999,'kind':'explanation','payload':{'text':'Other family'}}]
        self.db.rows['tutor_test_history']=[
            {'student_id':CHILD_A,'topic_id':102,'score':60},
            {'student_id':CHILD_A,'topic_id':102,'score':40},
            {'student_id':CHILD_A,'topic_id':105,'score':0},
            {'student_id':CHILD_B,'topic_id':999,'score':100}]
        states=self.client.get(f'/get-progress?student_id={CHILD_A}',headers=self.headers).json()['topic_states']
        self.assertTrue(states['101']['started'])
        self.assertEqual(states['102']['best_score'],60)
        self.assertTrue(states['103']['draft'])
        self.assertFalse(states['104']['started'])
        self.assertFalse(states['104']['draft'])
        self.assertEqual(states['105']['best_score'],0)
        self.assertNotIn('999',states)

    def test_sidebar_summary_reads_past_the_first_page(self):
        self.db.rows['tutor_lesson_entries']=[{'student_id':CHILD_A,'topic_id':i+1,'kind':'explanation'} for i in range(501)]
        states=self.client.get(f'/get-progress?student_id={CHILD_A}',headers=self.headers).json()['topic_states']
        self.assertEqual(len(states),501)
        self.assertTrue(states['501']['started'])

    def test_ten_question_checkpoint_journal_is_saved(self):
        questions=[{'type':'number','text':f'Question {i}','correct':'1'} for i in range(10)]
        payload={'student_id':CHILD_A,'topic_id':900001,'id':CHILD_A,'kind':'test',
            'payload':{'state':'draft','questions':questions,'answers':['1']+['']*9}}
        self.assertEqual(self.client.post('/lesson-entries',headers=self.headers,json=payload).status_code,200)
        self.assertEqual(len(self.db.writes[-1][1]['payload']['questions']),10)
        payload['payload'].update(state='completed',answers=[{'is_correct':i<8} for i in range(10)])
        self.assertEqual(self.client.post('/lesson-entries',headers=self.headers,json=payload).status_code,200)
        payload['payload']['questions']=questions[:6]
        self.assertEqual(self.client.post('/lesson-entries',headers=self.headers,json=payload).status_code,422)

    def test_lesson_owner_and_size(self):
        payload = {'student_id': CHILD_B, 'topic_id':102, 'id': CHILD_A,
                   'kind':'explanation', 'payload':{'text':'Example'}}
        self.assertEqual(self.client.post('/lesson-entries',headers=self.headers,json=payload).status_code,404)
        self.assertEqual(self.db.writes,[])
        self.assertEqual(self.client.get(f'/lesson-entries?student_id={CHILD_B}&topic_id=102',headers=self.headers).status_code,404)
        self.assertEqual(self.client.get(f'/test-history?student_id={CHILD_B}&topic_id=102',headers=self.headers).status_code,404)
        payload['student_id'] = CHILD_A
        self.assertEqual(self.client.post('/lesson-entries',headers=self.headers,json=payload).status_code,200)
        self.assertEqual(self.db.writes[-1][1]['student_id'],CHILD_A)
        payload['payload']['text']='я'*180001
        self.assertEqual(self.client.post('/lesson-entries',headers=self.headers,json=payload).status_code,422)
        payload.update(kind='test',payload={'state':'draft','questions':[]})
        self.assertEqual(self.client.post('/lesson-entries',headers=self.headers,json=payload).status_code,422)

    def test_lesson_reads_are_scoped(self):
        self.db.rows['tutor_lesson_entries'] = [
            {'student_id':CHILD_A,'topic_id':102,'id':'a'},
            {'student_id':CHILD_B,'topic_id':102,'id':'b'},
            {'student_id':CHILD_A,'topic_id':103,'id':'c'}]
        data=self.client.get(f'/lesson-entries?student_id={CHILD_A}&topic_id=102',headers=self.headers)
        self.assertEqual([e['id'] for e in data.json()['entries']],['a'])

    def setUp(self):
        self.db, self.auth = Database(), Auth()
        app = FastAPI()
        app.include_router(create_family_router(self.db, self.auth))
        self.client = TestClient(app)
        self.headers = {"Authorization": "Bearer adult-a"}

    def test_requires_login(self):
        for path in ("/profiles", f"/get-progress?student_id={CHILD_A}"):
            self.assertEqual(self.client.get(path).status_code, 401)

    def test_rejects_invalid_token(self):
        self.assertEqual(self.client.get('/profiles', headers={"Authorization": "Bearer invalid"}).status_code, 401)

    def test_profiles_are_scoped_despite_same_name(self):
        a = self.client.get('/profiles', headers=self.headers).json()['profiles']
        b = self.client.get('/profiles', headers={"Authorization": "Bearer adult-b"}).json()['profiles']
        self.assertEqual([r['id'] for r in a], [CHILD_A])
        self.assertEqual([r['id'] for r in b], [CHILD_B])

    def test_child_creation_ignores_injected_owner(self):
        response = self.client.post('/profiles', headers=self.headers, json={
            "display_name": "  Александр  ", "avatar": "cat", "owner_id": ADULT_B,
        })
        self.assertEqual(response.status_code, 201)
        self.assertEqual(self.db.writes[0][1]['owner_id'], ADULT_A)
        self.assertEqual(response.json()['profile']['display_name'], 'Александр')

    def test_name_cannot_be_blank(self):
        self.assertEqual(self.client.post('/profiles', headers=self.headers, json={"display_name": "   "}).status_code, 422)

    def test_avatar_allowlist(self):
        self.assertEqual(self.client.post('/profiles', headers=self.headers, json={"display_name": "Test", "avatar": "<script>"}).status_code, 422)

    def test_create_profiles_for_each_grade(self):
        for grade in range(1, 6):
            with self.subTest(grade=grade):
                response = self.client.post('/profiles', headers=self.headers,
                    json={"display_name": "Test", "grade": grade})
                self.assertEqual(response.status_code, 201)
                self.assertEqual(response.json()['profile']['grade'], grade)
                self.assertEqual(self.db.writes[-1][1]['grade'], grade)

    def test_invalid_grades_rejected(self):
        for grade in (0, 6, -1, 2.5, True, "3", None):
            with self.subTest(grade=grade):
                response = self.client.post('/profiles', headers=self.headers,
                    json={"display_name": "Test", "grade": grade})
                self.assertEqual(response.status_code, 422)

    def test_default_grade_remains_five(self):
        response = self.client.post('/profiles', headers=self.headers,
                                    json={"display_name": "Test"})
        self.assertEqual(response.json()['profile']['grade'], 5)

    def test_own_progress(self):
        response = self.client.get(f'/get-progress?student_id={CHILD_A}', headers=self.headers)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['progress']['102']['score'], 100)
        self.assertNotIn('103', response.json()['progress'])

    def test_same_named_children_have_separate_existing_table_progress(self):
        a = self.client.get(f'/get-progress?student_id={CHILD_A}', headers=self.headers).json()
        b = self.client.get(f'/get-progress?student_id={CHILD_B}', headers={"Authorization": "Bearer adult-b"}).json()
        self.assertEqual(a['progress']['102']['score'], 100)
        self.assertEqual(b['progress']['102']['score'], 80)
        self.assertEqual(len(self.db.rows['student_progress']), 3)

    def test_legacy_rows_not_reassigned_on_profile_creation(self):
        self.client.post('/profiles', headers=self.headers, json={"display_name": "Александр"})
        self.assertIsNone(self.db.rows['student_progress'][2]['student_id'])

    def test_foreign_progress_hidden(self):
        self.assertEqual(self.client.get(f'/get-progress?student_id={CHILD_B}', headers=self.headers).status_code, 404)

    def test_legacy_name_no_longer_accepted(self):
        self.assertEqual(self.client.get('/get-progress?student_name=Alex', headers=self.headers).status_code, 422)

    def test_save_foreign_progress_denied(self):
        response = self.client.post('/save-progress', headers=self.headers, json={"student_id": CHILD_B, "topic_id": 102, "score": 100})
        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.db.writes, [])

    def test_passing_score_is_required_and_bounded(self):
        for score in (None, 60, 101):
            body = {"student_id": CHILD_A, "topic_id": 102}
            if score is not None: body['score'] = score
            self.assertEqual(self.client.post('/save-progress', headers=self.headers, json=body).status_code, 422)

    def test_save_uses_checked_owner_in_rpc(self):
        response = self.client.post('/save-progress', headers=self.headers, json={"student_id": CHILD_A, "topic_id": 102, "score": 80})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.db.writes[0][1]['p_owner_id'], ADULT_A)

    def test_failed_attempt_can_be_saved(self):
        response = self.client.post('/save-test-history', headers=self.headers, json={
            "student_id": CHILD_A, "topic_id": 102, "test_hash": "attempt", "score": 40,
            "total_questions": 5, "answers": [],
        })
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.db.writes[0][1]['student_id'], CHILD_A)

    def test_foreign_history_write_denied(self):
        response = self.client.post('/save-test-history', headers=self.headers, json={
            "student_id": CHILD_B, "topic_id": 102, "test_hash": "attempt", "score": 40,
            "total_questions": 5, "answers": [],
        })
        self.assertEqual(response.status_code, 404)

    def test_registration_confirmation(self):
        response = self.client.post('/auth/register', json={"email": " adult@example.org ", "password": "example-test-password"})
        self.assertTrue(response.json()['confirmation_required'])
        self.assertNotIn('access_token', response.json())

    def test_password_is_redacted_in_model_repr(self):
        obj = Credentials(email="adult@example.org", password="example-test-password")
        self.assertNotIn('example-test-password', repr(obj))

    def test_refresh_and_local_logout(self):
        self.assertEqual(self.client.post('/auth/refresh', json={"refresh_token": "test"}).status_code, 200)
        self.assertEqual(self.client.post('/auth/logout', headers=self.headers).status_code, 200)
        self.assertIn(('POST', 'logout?scope=local'), self.auth.calls)

    def test_provider_error_body_is_not_exposed(self):
        gateway = AuthGateway('https://example.invalid', 'public-placeholder')
        response = httpx.Response(400, json={"error": "private-provider-detail"})
        with patch('family.httpx.Client') as client:
            client.return_value.__enter__.return_value.request.return_value = response
            from fastapi import HTTPException
            with self.assertRaises(HTTPException) as error:
                gateway.request('POST', 'signup', {})
            self.assertNotIn('private-provider-detail', error.exception.detail)


if __name__ == '__main__': unittest.main()
