"""Persistent, atomic per-adult quota. No credentials or application startup."""
import logging
import re
from fastapi import HTTPException

logger = logging.getLogger(__name__)

class DailyAiQuota:
    def __init__(self, db):
        self.db = db

    def check(self, owner):
        try:
            rows = self.db.rpc('tutor_check_daily_ai_quota', {'p_owner_id': str(owner)}).execute().data
            allowed = rows[0].get('allowed') if isinstance(rows,list) and len(rows)==1 and isinstance(rows[0],dict) else None
        except Exception as error:
            code = getattr(error, 'code', None)
            if not isinstance(code, str) or not re.fullmatch(r'(?:[0-9A-Z]{5}|PGRST[0-9]{3})', code):
                code = 'unavailable'
            logger.warning('daily_ai_quota rpc_failed code=%s', code)
            raise HTTPException(503, 'Не удалось проверить суточный лимит. Попробуй позже') from None
        # Fail closed on missing/malformed RPC results; never silently bypass the quota.
        if allowed is False:
            raise HTTPException(429, 'На сегодня использованы все 100 AI-запросов аккаунта. Новые запросы будут доступны после 00:00 по времени Казахстана (UTC+5). Сохранённые материалы можно читать.')
        if allowed is not True:
            logger.warning('daily_ai_quota invalid_response')
            raise HTTPException(503, 'Не удалось проверить суточный лимит. Попробуй позже')
