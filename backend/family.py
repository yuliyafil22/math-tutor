"""Adult authentication and child-scoped data. No environment loading at import."""
from typing import Literal
from uuid import UUID

import httpx
from fastapi import APIRouter, Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field, SecretStr, validator
try:
    from .topic_states import summarize_topic_states
except ImportError:
    from topic_states import summarize_topic_states


class Credentials(BaseModel):
    email: str = Field(min_length=3, max_length=254)
    password: SecretStr

    @validator("email")
    def valid_email(cls, value):
        value = value.strip().lower()
        if value.count("@") != 1 or any(c.isspace() for c in value):
            raise ValueError("Введите корректный email")
        local, domain = value.split("@")
        if not local or "." not in domain or domain.startswith("."):
            raise ValueError("Введите корректный email")
        return value

    @validator("password")
    def valid_password(cls, value):
        if not 8 <= len(value.get_secret_value()) <= 128:
            raise ValueError("Пароль: от 8 до 128 символов")
        return value


class RefreshRequest(BaseModel):
    refresh_token: SecretStr


class ChildCreate(BaseModel):
    display_name: str = Field(min_length=1, max_length=40)
    avatar: Literal["panda", "fox", "cat", "rocket"] = "panda"
    grade: int = Field(default=5, ge=1, le=5, strict=True)

    @validator("display_name")
    def strip_name(cls, value):
        value = value.strip()
        if not value or any(ord(c) < 32 for c in value):
            raise ValueError("Укажите имя или псевдоним")
        return value


class ProgressSave(BaseModel):
    student_id: UUID
    topic_id: int = Field(gt=0)
    score: int = Field(ge=80, le=100)


class HistorySave(BaseModel):
    student_id: UUID
    topic_id: int = Field(gt=0)
    test_hash: str = Field(min_length=1, max_length=500)
    score: int = Field(ge=0, le=100)
    total_questions: int = Field(ge=1, le=20)
    answers: list[dict] = Field(max_items=20)

    @validator("answers")
    def bounded_answers(cls, value):
        import json
        if len(json.dumps(value, ensure_ascii=False)) > 50000:
            raise ValueError("Слишком большой результат теста")
        return value


class LessonEntry(BaseModel):
    student_id: UUID
    topic_id: int = Field(gt=0)
    id: UUID
    kind: Literal['explanation', 'question', 'answer', 'test']
    payload: dict

    @validator('payload')
    def bounded_payload(cls, value, values):
        import json
        if len(json.dumps(value, ensure_ascii=False).encode('utf-8')) > 180000:
            raise ValueError('Запись слишком большая')
        if values.get('kind') != 'test':
            if not isinstance(value.get('text'), str) or not value['text'].strip():
                raise ValueError('Нужен текст записи')
        else:
            questions = value.get('questions')
            if value.get('state') not in ('draft', 'completed', 'cancelled'):
                raise ValueError('Неизвестное состояние теста')
            if not isinstance(questions, list) or len(questions) not in (5,10):
                raise ValueError('Нужны пять вопросов темы или десять контрольной')
            for question in questions:
                if not isinstance(question, dict) or not isinstance(question.get('text'), str):
                    raise ValueError('Некорректный вопрос')
                if not isinstance(question.get('correct'), (str, int, float)):
                    raise ValueError('Нужен правильный ответ')
                options = question.get('options')
                if options is not None and (not isinstance(options, list) or len(options) != 4 or any(not isinstance(o,str) for o in options)):
                    raise ValueError('Некорректные варианты ответа')
            answers = value.get('answers', [])
            if not isinstance(answers, list) or len(answers) > len(questions):
                raise ValueError('Некорректные ответы')
            if value['state'] == 'completed' and (len(answers) != len(questions) or any(not isinstance(a,dict) or not isinstance(a.get('is_correct'),bool) for a in answers)):
                raise ValueError('Некорректный результат')
        return value


class AuthGateway:
    """Isolated REST calls: never sign in on the shared service-role DB client."""

    def __init__(self, url, public_key):
        self.url = (url or "").rstrip("/")
        self.public_key = public_key

    def request(self, method, path, payload=None, token=None):
        if not self.url or not self.public_key:
            raise HTTPException(503, "Авторизация ещё не настроена")
        headers = {"apikey": self.public_key}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        try:
            with httpx.Client(timeout=15) as client:
                response = client.request(
                    method, f"{self.url}/auth/v1/{path}",
                    headers=headers, json=payload,
                )
        except httpx.RequestError:
            raise HTTPException(503, "Сервис входа временно недоступен") from None
        if response.status_code >= 400:
            if response.status_code == 429:
                raise HTTPException(429, "Слишком много попыток. Попробуйте позже")
            if response.status_code >= 500:
                raise HTTPException(503, "Сервис входа временно недоступен")
            # Never forward provider payloads, credentials or account-existence details.
            raise HTTPException(401, "Не удалось выполнить вход. Проверьте данные и подтверждение email")
        return response.json() if response.content else {}


def session_response(data):
    if not data.get("access_token"):
        return {"confirmation_required": True,
                "message": "Проверьте почту, подтвердите email, затем войдите"}
    return {key: data[key] for key in
            ("access_token", "refresh_token", "expires_in", "token_type") if key in data}


def family_dependencies(db, auth):
    bearer = HTTPBearer(auto_error=False)

    def adult(credentials: HTTPAuthorizationCredentials = Depends(bearer)):
        if not credentials or credentials.scheme.lower() != "bearer":
            raise HTTPException(401, "Войдите в аккаунт взрослого")
        user = auth.request("GET", "user", token=credentials.credentials)
        try:
            return str(UUID(user["id"]))
        except (KeyError, ValueError, TypeError):
            raise HTTPException(401, "Войдите заново") from None

    def execute(query):
        try:
            return query.execute().data or []
        except Exception:
            raise HTTPException(503, "Не удалось обратиться к данным. Попробуйте позже") from None

    def owned_child(student_id, owner_id):
        rows = execute(db.table("tutor_profiles").select("id")
                       .eq("id", str(student_id)).eq("owner_id", owner_id))
        if not rows:
            raise HTTPException(404, "Профиль не найден")

    return adult, owned_child, execute


def create_family_router(db, auth):
    router = APIRouter()
    bearer = HTTPBearer(auto_error=False)
    adult, owned_child, execute = family_dependencies(db, auth)

    @router.post("/auth/register")
    def register(request: Credentials):
        return session_response(auth.request("POST", "signup", {
            "email": request.email, "password": request.password.get_secret_value(),
        }))

    @router.post("/auth/login")
    def login(request: Credentials):
        return session_response(auth.request("POST", "token?grant_type=password", {
            "email": request.email, "password": request.password.get_secret_value(),
        }))

    @router.post("/auth/refresh")
    def refresh(request: RefreshRequest):
        return session_response(auth.request("POST", "token?grant_type=refresh_token", {
            "refresh_token": request.refresh_token.get_secret_value(),
        }))

    @router.post("/auth/logout")
    def logout(credentials: HTTPAuthorizationCredentials = Depends(bearer)):
        if not credentials:
            raise HTTPException(401, "Войдите в аккаунт взрослого")
        auth.request("POST", "logout?scope=local", token=credentials.credentials)
        return {"success": True}

    @router.get("/profiles")
    def profiles(owner_id: str = Depends(adult)):
        return {"profiles": execute(db.table("tutor_profiles")
                .select("id, display_name, avatar, grade")
                .eq("owner_id", owner_id).order("created_at"))}

    @router.post("/profiles", status_code=201)
    def create_profile(request: ChildCreate, owner_id: str = Depends(adult)):
        rows = execute(db.table("tutor_profiles").insert({
            "owner_id": owner_id, "display_name": request.display_name,
            "avatar": request.avatar, "grade": request.grade,
        }))
        if not rows:
            raise HTTPException(503, "Не удалось создать профиль")
        return {"profile": {key: rows[0][key] for key in
                            ("id", "display_name", "avatar", "grade")}}

    @router.get("/get-progress")
    def get_progress(student_id: UUID, owner_id: str = Depends(adult)):
        owned_child(student_id, owner_id)
        rows = execute(db.table("student_progress").select("topic_id, score, completed")
                       .eq("student_id", str(student_id)))
        def read_pages(table, columns):
            result, offset = [], 0
            while True:
                page = execute(db.table(table).select(columns).eq('student_id', str(student_id))
                               .order('created_at').order('id').range(offset, offset + 499))
                result.extend(page)
                if len(page) < 500:
                    return result
                offset += 500
        # Project JSON fields only: explanation text is not needed for the sidebar.
        entries = read_pages('tutor_lesson_entries', 'student_id,topic_id,kind,state:payload->>state,score:payload->score,answers:payload->answers,scope:payload->scope')
        attempts = read_pages('tutor_test_history', 'topic_id,score')
        return {"topic_states": summarize_topic_states(entries, attempts), "progress": {row["topic_id"]: {
            "score": row["score"], "completed": row["completed"],
        } for row in rows}}

    @router.post("/save-progress")
    def save_progress(request: ProgressSave, owner_id: str = Depends(adult)):
        owned_child(request.student_id, owner_id)
        # RPC preserves the best score and handles concurrent saves atomically.
        rows = execute(db.rpc("tutor_save_progress", {
            "p_owner_id": owner_id, "p_student_id": str(request.student_id),
            "p_topic_id": request.topic_id, "p_score": request.score,
        }))
        return {"success": True, "score": rows[0]["score"] if rows else request.score}

    @router.post("/save-test-history")
    def save_history(request: HistorySave, owner_id: str = Depends(adult)):
        owned_child(request.student_id, owner_id)
        execute(db.table("tutor_test_history").insert({
            **request.dict(exclude={"student_id"}), "student_id": str(request.student_id),
        }))
        return {"success": True}

    @router.get('/lesson-entries')
    def lesson_entries(student_id: UUID, topic_id: int, offset: int = 0, owner_id: str = Depends(adult)):
        if topic_id <= 0 or offset < 0:
            raise HTTPException(422, 'Некорректная тема или страница')
        owned_child(student_id, owner_id)
        rows = execute(db.table('tutor_lesson_entries').select('id,kind,payload,created_at')
                       .eq('student_id', str(student_id)).eq('topic_id', topic_id)
                       .order('created_at').order('id').range(offset, offset + 99))
        return {'entries': rows}

    @router.post('/lesson-entries')
    def save_lesson_entry(request: LessonEntry, owner_id: str = Depends(adult)):
        owned_child(request.student_id, owner_id)
        execute(db.table('tutor_lesson_entries').upsert({
            **request.dict(exclude={'student_id', 'id'}),
            'student_id': str(request.student_id), 'id': str(request.id),
        }, on_conflict='student_id,topic_id,id'))
        return {'success': True}

    @router.get('/test-history')
    def test_history(student_id: UUID, topic_id: int, offset: int = 0, owner_id: str = Depends(adult)):
        if topic_id <= 0 or offset < 0:
            raise HTTPException(422, 'Некорректная тема или страница')
        owned_child(student_id, owner_id)
        return {'entries': execute(db.table('tutor_test_history')
            .select('id,answers,score,total_questions,created_at').eq('student_id', str(student_id))
            .eq('topic_id', topic_id).order('created_at').order('id').range(offset, offset + 99))}

    return router
