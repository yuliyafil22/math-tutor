import os
import re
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
SUPABASE_KEY = os.getenv("SUPABASE_KEY")
OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)
client = OpenAI(api_key=OPENAI_API_KEY)

# Обновленный промпт без аналогии с конфетами/игрушками
SYSTEM_PROMPT = """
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
        result = supabase.table("topics").select("*").execute()
        return result.data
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

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)