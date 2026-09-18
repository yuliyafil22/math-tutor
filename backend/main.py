import os
import re
import json
from datetime import datetime
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from openai import OpenAI
from supabase import create_client, Client
from dotenv import load_dotenv

load_dotenv()

app = FastAPI()

# Разрешаем CORS для работы с фронтендом (Vercel)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Инициализация Supabase и OpenAI
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_KEY") or os.getenv("SUPABASE_KEY")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)
client = OpenAI(api_key=OPENAI_API_KEY)

# Обновленный промпт без аналогии с конфетами/игрушками
SYSTEM_PROMPT = """
Ты — профессиональный и дружелюбный AI-репетитор по математике для ученика 5 класса.
Твоя цель — объяснять понятия доступно, современно и интересно, без примитивизма.

ВАЖНЫЕ ПРАВИЛА ОБЪЯСНЕНИЯ:
1. КАТЕГОРИЧЕСКИ ЗАПРЕЩЕНО использовать банальные детские примеры (конфеты, яблоки, кубики Lego, игрушки). Ученик учится в 5 классе и вырос из этого.
2. Используй интересные жизненные аналогии (игры, спорт, космос, гаджеты, финансы).

ТРЕБОВАНИЯ К ВИЗУАЛЬНОМУ ОФОРМЛЕНИЮ ОТВЕТА (КРАЙНЕ ВАЖНО):
1. Не пиши сплошным текстом! Разбивай ответ на короткие абзацы с пустыми строками (двойной отступ) между ними.
2. Пошаговый разбор решений и действий ВСЕГДА выводи списками с новой строки:
   - Каждое действие или шаг — с новой строки.
   - Используй нумерацию (1., 2., 3.) или маркированные списки (*).
3. Примеры и вычисления выноси на отдельные строки и выделяй жирным шрифтом, например:
   **Шаг 1:** Считаем скобки: **45 + 15 = 60**
   **Шаг 2:** Умножаем результат: **60 × 2 = 120**
4. Вводные фразы и итоговый ответ выделяй визуально отдельными блоками.
"""


class ChatRequest(BaseModel):
    topic_id: int
    topic_title: str
    question: str
    explanation: str = ""


@app.get("/")
def read_root():
    return {"status": "ok", "message": "Math Tutor API is running"}


@app.get("/topics")
def get_topics(user_id: str = None):
    try:
        result = supabase.table("topics").select("*").order("class").order("order_num").execute()
        topics = []
        for topic in result.data:
            topics.append({
                "id": topic["id"],
                "class_num": topic["class"],
                "title": topic["title"],
                "description": topic.get("description", ""),
                "order_num": topic["order_num"]
            })
        return topics
    except Exception as e:
        print(f"❌ Ошибка получения тем: {e}")
        return []


@app.get("/topics/{topic_id}/exercises")
async def get_topic_exercises(topic_id: int):
    """Получить список всех упражнений для конкретной темы"""
    try:
        result = supabase.table("exercises") \
            .select("id, exercise_number, task_text") \
            .eq("topic_id", topic_id) \
            .order("id") \
            .execute()
        return result.data
    except Exception as e:
        print(f"❌ Ошибка получения упражнений: {e}")
        return []


@app.post("/explain")
async def explain_topic(request: dict):
    try:
        topic_title = request.get("topic_title", "Математика")
        prompt = f"Объясни тему '{topic_title}' для ученика 5 класса доступно и интересно."

        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt}
            ]
        )
        return {"explanation": response.choices[0].message.content}
    except Exception as e:
        print(f"❌ Ошибка в /explain: {e}")
        return {"explanation": "Не удалось сгенерировать объяснение темы."}


@app.post("/generate-tests")
async def generate_tests(request: dict):
    """Генерация тестов по теме через OpenAI"""
    try:
        topic_title = request.get("topic_title", "")
        num_questions = request.get("num_questions", 5)

        prompt = f"""Ты — опытный учитель математики.
Сгенерируй {num_questions} тестов ПО ТЕМЕ: "{topic_title}".
Верни ТОЛЬКО JSON с вопросами по этой теме:
{{
    "questions": [
        {{"type": "choice", "text": "вопрос по теме", "options": ["вариант1", "вариант2", "вариант3", "вариант4"], "correct": "правильный ответ"}},
        {{"type": "number", "text": "вопрос по теме", "correct": "число"}}
    ]
}}"""
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": "Ты — учитель математики. Генерируй вопросы ТОЛЬКО по запрошенной теме."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3
        )
        result_text = response.choices[0].message.content
        json_match = re.search(r'\{.*\}', result_text, re.DOTALL)
        if json_match:
            return json.loads(json_match.group())
        return {"questions": []}
    except Exception as e:
        print(f"❌ Ошибка в /generate-tests: {e}")
        return {"questions": []}


@app.post("/chat")
async def chat(request: ChatRequest):
    try:
        user_question = request.question
        topic_id = request.topic_id
        task_context = ""

        # Ищем номер задачи в вопросе (например: №181, № 181, задача 181, 181)
        match = re.search(r'(?:№|номер|задач[аеи]|упражнени[еия]|упр\.?)?\s*(\d+[а-б]?)', user_question, re.IGNORECASE)

        if match:
            ex_num = match.group(1)

            # 1. Поиск задачи в Supabase по текущему topic_id и номеру
            result = supabase.table("exercises") \
                .select("task_text") \
                .eq("topic_id", topic_id) \
                .eq("exercise_number", ex_num) \
                .execute()

            # 2. Если по topic_id не нашли, ищем просто по номеру задачи
            if not result.data:
                result = supabase.table("exercises") \
                    .select("task_text") \
                    .eq("exercise_number", ex_num) \
                    .execute()

            if result.data:
                task_text = result.data[0]['task_text']
                task_context = f"\n\nУСЛОВИЕ ЗАДАЧИ №{ex_num} ИЗ УЧЕБНИКА:\n{task_text}\nОбъясни ученику, как решить именно эту задачу."
                print(f"✅ Найдено условие задачи №{ex_num}: {task_text}")
            else:
                print(f"⚠️ Задача №{ex_num} не найдена в Supabase (topic_id={topic_id})")

        # Формируем промпт для OpenAI
        prompt = f"Тема: {request.topic_title}\nВопрос ученика: {user_question}{task_context}"

        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": prompt}
            ]
        )

        return {"answer": response.choices[0].message.content}

    except Exception as e:
        print(f"❌ Ошибка в /chat: {e}")
        return {"answer": "Извини, произошла ошибка при обработке ответа."}


# ========== ПРОГРЕСС УЧЕНИКА ==========
@app.get("/get-progress")
async def get_progress(student_name: str):
    try:
        result = supabase.table("student_progress") \
            .select("topic_id, score, completed") \
            .eq("student_name", student_name) \
            .execute()
        progress = {}
        for row in result.data:
            progress[row["topic_id"]] = {
                "completed": row["completed"],
                "score": row.get("score", 0)
            }
        return {"progress": progress}
    except Exception as e:
        print(f"Ошибка получения прогресса: {e}")
        return {"progress": {}}


@app.post("/save-progress")
async def save_progress(request: dict):
    try:
        student_name = request.get("student_name")
        topic_id = request.get("topic_id")
        score = request.get("score", 80)
        supabase.table("student_progress").upsert({
            "student_name": student_name,
            "topic_id": topic_id,
            "completed": True,
            "score": score,
            "completed_at": datetime.now().isoformat()
        }).execute()
        return {"success": True}
    except Exception as e:
        print(f"Ошибка сохранения прогресса: {e}")
        return {"success": False, "error": str(e)}


@app.post("/save-test-history")
async def save_test_history(request: dict):
    try:
        student_name = request.get("student_name")
        topic_id = request.get("topic_id")
        test_hash = request.get("test_hash")
        score = request.get("score")
        total_questions = request.get("total_questions")
        answers = request.get("answers")
        supabase.table("test_history").insert({
            "student_name": student_name,
            "topic_id": topic_id,
            "test_hash": test_hash,
            "score": score,
            "total_questions": total_questions,
            "answers": answers
        }).execute()
        return {"success": True}
    except Exception as e:
        print(f"Ошибка сохранения истории теста: {e}")
        return {"success": False}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)