#models.py

from pydantic import BaseModel
from typing import List, Optional

class Topic(BaseModel):
    id: int
    class_num: int
    title: str
    description: Optional[str]
    order_num: int
    status: str = "locked"
    score: int = 0

class ExplainRequest(BaseModel):
    topic_title: str
    topic_id: Optional[int] = None   # сделали необязательным

class ExplainResponse(BaseModel):
    explanation: str
    examples: List[str]

class GenerateTestsRequest(BaseModel):
    topic_id: int
    topic_title: str
    num_questions: int = 5

class TestQuestion(BaseModel):
    type: str  # "choice" или "number"
    text: str
    options: Optional[List[str]]
    correct: str

class GenerateTestsResponse(BaseModel):
    questions: List[TestQuestion]

class SubmitTestRequest(BaseModel):
    topic_id: int
    answers: List[dict]

class SubmitTestResponse(BaseModel):
    passed: bool
    score: int
    message: str
    next_action: str  # "next_topic" или "repeat_tests"

class ChatRequest(BaseModel):
    topic_id: int
    topic_title: str
    question: str
    explanation: Optional[str]

class ChatResponse(BaseModel):
    answer: str

