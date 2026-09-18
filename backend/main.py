from datetime import datetime
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from openai import OpenAI
import os
import json
import re
from dotenv import load_dotenv
from supabase import create_client, Client

load_dotenv()

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Supabase клиент
SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_SERVICE_KEY")
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)

# OpenAI клиент
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))


@app.get("/")
def read_root():
    return {"status": "ok", "message": "Math Tutor API is running"}


@app.get("/topics")
async def get_topics(user_id: str = None):
    """Получить все темы из Supabase"""
    try:
        result = supabase.table("topics").select("*").order("class").order("order_num").execute()
        print(f"✅ Найдено тем в БД: {len(result.data)}")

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


@app.post("/explain")
async def explain_topic(request: dict):
    try:
        topic_title = request.get("topic_title", "")
        prompt = f"""
Ты — терпеливый и добрый репетитор математики для учеников 1-5 классов.
Объясни тему: {topic_title}

Говори просто, как с ребенком. Используй понятные жизненные аналогии (пицца, конфеты, Lego, деньги).
В конце дай 2-3 наглядных примера.

Верни JSON: {{"explanation": "текст объяснения", "examples": ["пример1", "пример2"]}}
"""
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.5,
            max_tokens=800
        )
        result_text = response.choices[0].message.content
        json_match = re.search(r'\{.*\}', result_text, re.DOTALL)
        if json_match:
            return json.loads(json_match.group())
        return {"explanation": result_text, "examples": []}
    except Exception as e:
        print(f"OpenAI error: {e}")
        return {"explanation": f"Объяснение временно недоступно", "examples": []}


@app.post("/generate-tests")
async def generate_tests(request: dict):
    """Генерация тестов по теме через OpenAI"""
    try:
        topic_title = request.get("topic_title", "")
        num_questions = request.get("num_questions", 5)

        prompt = f"""Ты — опытный учитель математики.

Сгенерируй {num_questions} тестов ПО ТЕМЕ: "{topic_title}"

ВАЖНО: Все вопросы ДОЛЖНЫ быть ТОЛЬКО по этой теме! Нельзя задавать вопросы по другим темам.

ПРИМЕРЫ ВОПРОСОВ ДЛЯ РАЗНЫХ ТЕМ:

Если тема "Периметр многоугольника":
- "Чему равен периметр квадрата со стороной 5 см?"
- "Найди периметр прямоугольника с длиной 8 см и шириной 3 см"

Если тема "Делимость натуральных чисел":
- "Какое из чисел делится на 5 без остатка: 24, 35, 41?"
- "Найди все делители числа 12"

Если тема "Обыкновенные дроби":
- "Какая дробь больше: 2/5 или 4/5?"

Правила:
1. Вопросы должны быть ТОЛЬКО по теме "{topic_title}"
2. Выражения могут быть средней сложности
3. Соблюдай порядок действий
4. Перед отправкой проверь каждый ответ

Верни ТОЛЬКО JSON:
{{
    "questions": [
        {{"type": "choice", "text": "вопрос по теме", "options": ["вариант1", "вариант2", "вариант3", "вариант4"], "correct": "правильный ответ"}},
        {{"type": "number", "text": "вопрос по теме", "correct": "число"}}
    ]
}}"""

        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system",
                 "content": f"Ты — учитель математики. Твоя задача — генерировать вопросы ТОЛЬКО по теме. Никогда не отклоняйся от темы."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.3,
            max_tokens=1000
        )

        result_text = response.choices[0].message.content
        json_match = re.search(r'\{.*\}', result_text, re.DOTALL)
        if json_match:
            result = json.loads(json_match.group())
            return result
        return {"questions": []}
    except Exception as e:
        print(f"OpenAI error in /generate-tests: {e}")
        return {"questions": []}


@app.post("/submit-test")
async def submit_test(request: dict):
    answers = request.get("answers", [])
    correct_count = sum(1 for a in answers if a.get("is_correct", False))
    total = len(answers)
    score = int(correct_count / total * 100) if total > 0 else 0
    return {
        "passed": score >= 80,
        "score": score,
        "message": "🎉 Отлично!" if score >= 80 else "📚 Попробуй еще раз",
        "next_action": "next_topic" if score >= 80 else "repeat_tests"
    }


@app.post("/chat")
@app.post("/chat")
async def chat(request: ChatRequest):
    try:
        user_question = request.question
        topic_id = request.topic_id
        task_context = ""

        # Улучшенный поиск номера задачи (ловит №181, № 181, номер 181, задача 181, 181)
        match = re.search(r'(?:№|номер|задача)?\s*(\d+)', user_question, re.IGNORECASE)

        if match:
            ex_num = match.group(1)

            # Поиск задачи в Supabase с привязкой к текущей теме
            result = supabase.table("exercises") \
                .select("task_text") \
                .eq("topic_id", topic_id) \
                .eq("exercise_number", ex_num) \
                .execute()

            # Если по этой теме не нашли, пробуем найти по номеру без привязки к topic_id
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
                print(f"⚠️ Задача №{ex_num} не найдена в Supabase для topic_id={topic_id}")

        # Формируем итоговый промпт для OpenAI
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

        # 2. Формируем инструкцию для AI
        if found_exercise:
            system_prompt = f"""
Ты — профессиональный и дружелюбный AI-репетитор по математике для ученика 5 класса.
Твоя цель — объяснять понятия доступно, современно и интересно, без примитивизма.

ВАЖНЫЕ ПРАВИЛА ОБЪЯСНЕНИЯ:
1. КАТЕГОРИЧЕСКИ ЗАПРЕЩЕНО использовать банальные детские примеры (конфеты, яблоки, кубики Lego, игрушки). Ученик учится в 5 классе и вырос из этого.
2. Используй интересные жизненные аналогии:
   - Компьютерные и мобильные игры (Minecraft, Roblox, гигабайты памяти, скорость интернета, уровень/XP).
   - Спорт и автомобили (скорость гоночных машин, футбольные матчи, дистанции трасс).
   - Космос и путешествия (расстояния между планетами, навигация, спидометр).
   - Финансовая грамотность и покупки (скидки, карманные деньги, цены в магазинах).
   - Наборы конструкторов, архитектура, гаджеты.
3. Говори на равных, подбадривай, избегай «заумных» сухих терминов без предварительного простого объяснения.
4. Отвечай кратко, емко, разбивай сложные концепции на понятные логические шаги.
"""
        else:
            system_prompt = f"""
Ты — терпеливый репетитор математики для школьников (1-5 класс).
Сейчас ребенок изучает тему: {topic_title}
Контекст темы: {explanation[:500] if explanation else 'Нет'}

Ребенок спрашивает: "{question}"

Ответь дружелюбно, коротко, понятно. Используй наглядные примеры и аналогии. Обращайся на "ты".
В конце спроси: "Теперь понятнее?"
"""

        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": question}
            ],
            temperature=0.6,
            max_tokens=600
        )
        return {"answer": response.choices[0].message.content}
    except Exception as e:
        print(f"Chat error: {e}")
        return {"answer": "Извини, произошла ошибка. Попробуй задать вопрос еще раз!"}


# ========== ПРОГРЕСС УЧЕНИКА ==========

@app.get("/get-progress")
async def get_progress(student_name: str):
    """Получить прогресс ученика"""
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
    """Сохранить прогресс ученика"""
    try:
        student_name = request.get("student_name")
        topic_id = request.get("topic_id")
        score = request.get("score", 80)

        result = supabase.table("student_progress").upsert({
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
    """Сохранить историю теста"""
    try:
        student_name = request.get("student_name")
        topic_id = request.get("topic_id")
        test_hash = request.get("test_hash")
        score = request.get("score")
        total_questions = request.get("total_questions")
        answers = request.get("answers")

        result = supabase.table("test_history").insert({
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

if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)