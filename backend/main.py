from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from openai import OpenAI
import os
import json
import re
from dotenv import load_dotenv
from typing import List, Optional

load_dotenv()

app = FastAPI()

# CORS настройки (для доступа с фронтенда)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# --- Инициализация клиента OpenAI ---
client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

# ==================== ВРЕМЕННЫЕ ДАННЫЕ (пока нет таблиц в Supabase) ====================
MOCK_TOPICS = [
    {"id": 1, "class_num": 4, "title": "Сложение многозначных чисел столбиком",
     "description": "Научимся складывать большие числа", "order_num": 1},
    {"id": 2, "class_num": 4, "title": "Вычитание многозначных чисел столбиком",
     "description": "Научимся вычитать большие числа", "order_num": 2},
    {"id": 3, "class_num": 4, "title": "Умножение на однозначное число", "description": "Умножаем в столбик",
     "order_num": 3},
    {"id": 4, "class_num": 4, "title": "Деление на однозначное число", "description": "Делим с остатком и без",
     "order_num": 4},
]


# ==================== КОРНЕВОЙ ЭНДПОИНТ ====================
@app.get("/")
def read_root():
    return {"status": "ok", "message": "Math Tutor API is running"}


# ==================== ЭНДПОИНТЫ ====================

@app.get("/topics")
async def get_topics(user_id: str = "test_user"):
    """Получить все темы с прогрессом пользователя"""
    return MOCK_TOPICS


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
            # fallback тесты
            return {
                "questions": [
                    {"type": "choice", "text": "25 + 37 = ?", "options": ["52", "62", "72", "42"], "correct": "62"},
                    {"type": "choice", "text": "123 + 456 = ?", "options": ["579", "569", "589", "599"],
                     "correct": "579"},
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
            "message": "🎉 Поздравляю! Ты отлично справился с темой! Переходи к следующей.",
            "next_action": "next_topic"
        }
    else:
        return {
            "passed": False,
            "score": score,
            "message": f"📚 Ты набрал {score}%. Давай попробуем еще раз! Я сгенерирую новые вопросы.",
            "next_action": "repeat_tests"
        }


@app.post("/chat")
async def chat_with_ai(request: dict):
    """Диалог с AI по теме"""
    try:
        topic_title = request.get("topic_title", "")
        question = request.get("question", "")
        explanation = request.get("explanation", "")

        print(f"📨 CHAT REQUEST - Topic: {topic_title}, Question: {question}")
        print(f"🔑 OpenAI API Key exists: {bool(os.getenv('OPENAI_API_KEY'))}")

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
        print(f"✅ AI response received: {answer[:100]}...")
        return {"answer": answer}

    except Exception as e:
        print(f"❌ CHAT ERROR: {str(e)}")
        return {"answer": f"Извини, ошибка: {str(e)[:100]}"}


# ==================== ЗАПУСК ====================
if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host="0.0.0.0", port=8000)