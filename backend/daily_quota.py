"""Persistent, atomic per-adult quota. No credentials or application startup."""
from fastapi import HTTPException

class DailyAiQuota:
    def __init__(self, db):
        self.db = db

    def check(self, owner):
        try:
            allowed = self.db.rpc('tutor_consume_daily_ai_quota', {'p_owner_id': str(owner)}).execute().data
        except Exception:
            raise HTTPException(503, 'Не удалось проверить суточный лимит. Попробуй позже') from None
        # Fail closed on missing/malformed RPC results; never silently bypass the quota.
        if allowed is False:
            raise HTTPException(429, 'На сегодня использованы все 100 AI-запросов аккаунта. Новые запросы будут доступны после 00:00 по времени Казахстана (UTC+5). Сохранённые материалы можно читать.')
        if allowed is not True:
            raise HTTPException(503, 'Не удалось проверить суточный лимит. Попробуй позже')
