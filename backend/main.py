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
Ты — терпеливый репетитор математики для 4 класса.
Объясни тему: {topic_title}

Говори просто, как с ребенком. Используй аналогии.
В конце дай 2-3 примера.

Верни JSON: {{"explanation": "текст", "examples": ["пример1", "пример2"]}}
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

        prompt = f"""
Ты — опытный учитель математики для 4 класса. Сгенерируй {num_questions} тестов по теме: {topic_title}

ПРАВИЛА СОЗДАНИЯ ТЕСТОВ:
1. Вопросы должны соответствовать уровню 4 класса, но могут быть средней сложности
2. Выражения могут содержать 2 действия (например: 20 / 4 + 5, 3 × 8 - 12)
3. ОБЯЗАТЕЛЬНО соблюдай порядок действий: сначала умножение/деление, потом сложение/вычитание
4. Обязательно ПРОВЕРЬ свой ответ — он должен быть математически верным
5. Каждый вопрос имеет ТОЛЬКО ОДИН правильный ответ (никаких "выбери все")

Примеры правильных вопросов:
- "Сколько будет 20 ÷ 4 + 5?" → ответ: 10 (сначала 20÷4=5, потом 5+5=10)
- "Сколько будет 3 × 8 - 12?" → ответ: 12 (сначала 3×8=24, потом 24-12=12)
- "Сколько будет 18 - 3 × 4?" → ответ: 6 (сначала 3×4=12, потом 18-12=6)

Верни ТОЛЬКО JSON в формате:
{{
    "questions": [
        {{"type": "choice", "text": "Сколько будет 20 ÷ 4 + 5?", "options": ["7", "8", "9", "10"], "correct": "10"}},
        {{"type": "number", "text": "Сколько будет 3 × 8 - 12?", "correct": "12"}}
    ]
}}

Важно: ПЕРЕД тем как отправить ответ, проверь каждое выражение на калькуляторе!
"""
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {"role": "system",
                 "content": "Ты — учитель математики. Все твои ответы должны быть математически верными. Всегда проверяй вычисления перед отправкой."},
                {"role": "user", "content": prompt}
            ],
            temperature=0.2,  # Уменьшим температуру для более точных ответов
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
async def chat_with_ai(request: dict):
    try:
        topic_title = request.get("topic_title", "")
        question = request.get("question", "")
        explanation = request.get("explanation", "")
        prompt = f"""
Ты — терпеливый репетитор математики для 4 класса.
Сейчас ребенок изучает тему: {topic_title}

Контекст: {explanation[:500] if explanation else 'Нет'}

Ребенок спрашивает: "{question}"

Ответь дружелюбно, коротко, понятно. Используй аналогии. Обращайся на "ты".
В конце спроси: "Теперь понятнее?"
"""
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.6,
            max_tokens=500
        )
        return {"answer": response.choices[0].message.content}
    except Exception as e:
        print(f"Chat error: {e}")
        return {"answer": "Извини, ошибка. Попробуй еще раз!"}


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)