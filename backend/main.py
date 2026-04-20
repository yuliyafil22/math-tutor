from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from openai import OpenAI
import os
import json
import re
from dotenv import load_dotenv
from database import supabase

load_dotenv()

app = FastAPI()

# CORS настройки
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Инициализация клиента OpenAI
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))


@app.get("/")
def read_root():
    return {"status": "ok", "message": "Math Tutor API is running"}


@app.get("/topics")
async def get_topics(user_id: str = None):
    """Получить все темы из Supabase"""
    try:
        result = supabase.table("topics").select("*").order("class_num", "order_num").execute()
        print(f"✅ Найдено тем в БД: {len(result.data)}")
        return result.data
    except Exception as e:
        print(f"❌ Ошибка получения тем: {e}")
        return []


@app.post("/explain")
async def explain_topic(request: dict):
    """Генерация объяснения темы через OpenAI"""
    try:
        topic_title = request.get("topic_title", "")
        prompt = f"""
Ты — терпеливый репетитор математики для 4 класса.
Объясни тему: {topic_title}

Правила:
1. Говори просто, как с ребенком
2. Используй аналогии с конфетами, деньгами, Lego
3. Разбивай сложное на маленькие шаги
4. В конце дай 2-3 примера с решением

Верни ТОЛЬКО JSON без пояснений:
{{"explanation": "текст объяснения", "examples": ["пример 1", "пример 2"]}}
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
            result = json.loads(json_match.group())
            return result
        else:
            return {"explanation": result_text, "examples": []}
    except Exception as e:
        print(f"OpenAI error in /explain: {e}")
        return {"explanation": f"Объяснение темы временно недоступно", "examples": []}


@app.post("/generate-tests")
async def generate_tests(request: dict):
    """Генерация тестов по теме через OpenAI"""
    try:
        topic_title = request.get("topic_title", "")
        num_questions = request.get("num_questions", 5)
        prompt = f"""
Сгенерируй {num_questions} тестов для 4 класса по теме: {topic_title}

Верни ТОЛЬКО JSON в формате:
{{
    "questions": [
        {{"type": "choice", "text": "вопрос", "options": ["A","B","C","D"], "correct": "A"}},
        {{"type": "number", "text": "вопрос", "correct": 42}}
    ]
}}
"""
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.3,
            max_tokens=800
        )
        result_text = response.choices[0].message.content
        json_match = re.search(r'\{.*\}', result_text, re.DOTALL)
        if json_match:
            result = json.loads(json_match.group())
            return result
        else:
            return {
                "questions": [
                    {"type": "choice", "text": "25 + 37 = ?", "options": ["52", "62", "72", "42"], "correct": "62"},
                    {"type": "choice", "text": "123 + 456 = ?", "options": ["579", "569", "589", "599"], "correct": "579"},
                    {"type": "number", "text": "100 - 45 = ?", "correct": 55}
                ]
            }
    except Exception as e:
        print(f"OpenAI error in /generate-tests: {e}")
        return {
            "questions": [
                {"type": "choice", "text": "25 + 37 = ?", "options": ["52", "62", "72", "42"], "correct": "62"},
                {"type": "number", "text": "100 - 45 = ?", "correct": 55}
            ]
        }


@app.post("/submit-test")
async def submit_test(request: dict):
    """Проверка результатов теста"""
    answers = request.get("answers", [])
    correct_count = sum(1 for a in answers if a.get("is_correct", False))
    total = len(answers)
    score = int(correct_count / total * 100) if total > 0 else 0
    if score >= 80:
        return {
            "passed": True,
            "score": score,
            "message": "🎉 Поздравляю! Ты отлично справился!",
            "next_action": "next_topic"
        }
    else:
        return {
            "passed": False,
            "score": score,
            "message": f"📚 Ты набрал {score}%. Давай попробуем еще раз!",
            "next_action": "repeat_tests"
        }


@app.post("/chat")
async def chat_with_ai(request: dict):
    """Диалог с AI по теме"""
    try:
        topic_title = request.get("topic_title", "")
        question = request.get("question", "")
        explanation = request.get("explanation", "")
        prompt = f"""
Ты — терпеливый репетитор математики для 4 класса.
Сейчас ребенок изучает тему: {topic_title}

Вот объяснение по теме (для контекста): {explanation[:500] if explanation else 'Нет'}

Ребенок спрашивает: "{question}"

Ответь дружелюбно, коротко, понятно. Используй аналогии. В конце спроси: "Теперь понятнее? Хочешь спросить еще что-то?"
"""
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.6,
            max_tokens=500
        )
        answer = response.choices[0].message.content
        return {"answer": answer}
    except Exception as e:
        print(f"❌ CHAT ERROR: {str(e)}")
        return {"answer": f"Извини, ошибка: {str(e)[:100]}"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)