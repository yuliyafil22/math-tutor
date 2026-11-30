"""Authenticated AI routes. Import-safe: DB, Auth and model are injected."""
from collections import deque
from threading import Lock
from time import monotonic
from typing import Literal
from uuid import UUID
import re

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, validator
from starlette.concurrency import run_in_threadpool
try:
    from .assessments import assessment_members
    from .daily_quota import DailyAiQuota
    from .family import family_dependencies
    from .ai_policy import conversational_reply, model_messages, safe_answer, redirect, SECRET_OUTPUT
except ImportError:
    from assessments import assessment_members
    from daily_quota import DailyAiQuota
    from family import family_dependencies
    from ai_policy import conversational_reply, model_messages, safe_answer, redirect, SECRET_OUTPUT

class TopicRequest(BaseModel):
    student_id: UUID
    topic_id: int = Field(gt=0)

class ExplainRequest(TopicRequest):
    reexplain: bool = False
    previous_explanation: str = Field(default='',max_length=8000)

class TestRequest(TopicRequest):
    difficulty: Literal['medium','hard'] = 'medium'
    previous_questions: list[str] = Field(default_factory=list,max_items=50)

    @validator('previous_questions')
    def bounded_history(cls,value):
        if any(len(text)>800 for text in value): raise ValueError('История слишком большая')
        return value

class ChatRequest(TopicRequest):
    question: str = Field(min_length=1,max_length=2000)
    exercise_number: str | None = Field(default=None,max_length=20)

    @validator('question')
    def nonempty(cls,value):
        value=value.strip()
        if not value: raise ValueError('Нужен вопрос')
        return value

    @validator('exercise_number')
    def valid_exercise(cls,value):
        if value is not None and not re.fullmatch(r'\d+[а-яa-z]?',value,re.I): raise ValueError('Некорректный номер задачи')
        return value

class AiRateLimiter:
    """Per-adult sliding windows within one server process; no prompt data is stored."""
    def __init__(self,clock=monotonic,minute_limit=12,hour_limit=80):
        self.clock=clock;self.minute_limit=minute_limit;self.hour_limit=hour_limit
        self.entries={};self.lock=Lock()

    def check(self,owner):
        now=self.clock()
        with self.lock:
            if len(self.entries)>=10000:
                self.entries={key:times for key,times in self.entries.items() if times and times[-1]>now-3600}
                if owner not in self.entries and len(self.entries)>=10000: raise HTTPException(429,'Сервис занят. Попробуйте позже')
            times=self.entries.setdefault(owner,deque())
            while times and times[0]<=now-3600: times.popleft()
            if len(times)>=self.hour_limit or sum(t>now-60 for t in times)>=self.minute_limit:
                raise HTTPException(429,'Слишком много запросов. Немного подожди и попробуй ещё раз')
            times.append(now)

def create_ai_router(db,auth,client,explain_handler,test_handler,limiter=None,daily_quota=None):
    router=APIRouter();adult,owned_child,execute=family_dependencies(db,auth)
    limiter=limiter or AiRateLimiter()
    daily_quota=daily_quota or DailyAiQuota(db)

    def scope(request,owner,check_prerequisites=False):
        owned_child(request.student_id,owner)
        topics=execute(db.table('topics').select('id,title,class,assessment_section,prerequisite_topic_ids').eq('id',request.topic_id))
        if not topics: raise HTTPException(404,'Тема не найдена')
        topic=topics[0]
        if topic.get('class') not in (1,2,3,4,5): raise HTTPException(422,'Материалы класса не поддерживаются')
        if check_prerequisites and topic.get('assessment_section'):
            topic['assessment_topics']=assessment_members(db,execute,topic,request.student_id)
        limiter.check(owner)
        daily_quota.check(owner)
        return topic

    @router.post('/explain')
    async def explain(request:ExplainRequest,owner:str=Depends(adult)):
        if request.reexplain and not request.previous_explanation.strip(): raise HTTPException(422,'Нет предыдущего объяснения')
        topic=scope(request,owner)
        if topic.get('assessment_section'):
            return {'explanation': '### '+topic['title']+'\n\nПроверка знаний по всему разделу. Сначала освой все темы перед этой контрольной. Затем нажми «Пройти тест».\n\nВ работе 10 заданий. Для прохождения нужны минимум 8 правильных ответов (80%). Результат и попытки сохраняются отдельно от тем. Работу можно проходить повторно.'}
        result = await explain_handler({'topic_id':topic['id'],'topic_title':topic['title'],'grade':topic['class'],
            'reexplain':request.reexplain,'previous_explanation':request.previous_explanation})
        if SECRET_OUTPUT.search(str(result.get('explanation',''))): raise HTTPException(503,'Не удалось подготовить объяснение. Попробуй позже')
        return result

    @router.post('/generate-tests')
    async def tests(request:TestRequest,owner:str=Depends(adult)):
        topic=scope(request,owner,check_prerequisites=True)
        result = await test_handler({'topic_id':topic['id'],'topic_title':topic['title'],'grade':topic['class'],
            'difficulty':request.difficulty,'previous_questions':request.previous_questions,
            'assessment_topics':topic.get('assessment_topics')})
        if SECRET_OUTPUT.search(str(result)): raise HTTPException(503,'Не удалось подготовить тест. Попробуй позже')
        return result

    @router.post('/chat')
    async def chat(request:ChatRequest,owner:str=Depends(adult)):
        topic=scope(request,owner);title=topic['title']
        local=conversational_reply(request.question,title)
        if local: return {'answer':local,'kind':'conversation'}
        number=request.exercise_number
        # Digits in an ordinary math question must not select a textbook task.
        if not number:
            match=re.fullmatch(r'\s*помоги\s+решить\s*№\s*(\d+[а-яa-z]?)\s*[.!?]?\s*',request.question,re.I)
            number=match[1] if match else None
        task=None
        if number:
            rows=execute(db.table('exercises').select('id,exercise_number,task_text')
                .eq('topic_id',topic['id']).eq('exercise_number',number).order('id').limit(1))
            if not rows: return {'answer':'Не нашёл эту задачу в текущей теме. Выбери её в заданиях учебника или напиши условие.','kind':'clarify'}
            task={'number':number,'text':str(rows[0]['task_text'])[:4000]}
        rows=execute(db.table('tutor_lesson_entries').select('kind,payload')
            .eq('student_id',str(request.student_id)).eq('topic_id',topic['id'])
            .in_('kind',['explanation','question','answer']).order('created_at',desc=True).order('id',desc=True).limit(16))
        messages=model_messages(title,topic['class'],request.question,rows,task)
        try:
            response=await run_in_threadpool(client.chat.completions.create,model='gpt-4o-mini',messages=messages,
                temperature=0.3,max_tokens=900 if task else 400)
            answer=safe_answer(response.choices[0].message.content,title)
            return {'answer':answer,'kind':'exercise' if task and answer != redirect(title) else 'conversation'}
        except Exception:
            raise HTTPException(503,'Не удалось подготовить ответ. Попробуй позже') from None

    return router
