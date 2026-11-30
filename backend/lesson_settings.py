"""Pure lesson settings: no environment or service access."""
def difficulty_instruction(level="medium"):
    if level == "medium":
        return "Уровень: средний. Базовые задания по теме, стандартные числа и один-два шага решения."
    if level == "hard":
        return "Уровень: сложный. Задания по той же теме с несколькими шагами, поиском ошибки и применением в новой ситуации. Не выходи за программу выбранной темы."
    raise ValueError("Допустимая сложность: medium или hard")


def validate_test_questions(questions):
    if not isinstance(questions, list) or len(questions) != 5:
        raise ValueError("Тест должен содержать ровно пять заданий")
    for question in questions:
        if not isinstance(question, dict) or question.get('type') not in ('choice', 'number'):
            raise ValueError("Некорректный тип задания")
        if not isinstance(question.get('text'), str) or not question['text'].strip():
            raise ValueError("Нет текста задания")
        if not isinstance(question.get('correct'), (str, int, float)) or isinstance(question['correct'], bool) or not str(question['correct']).strip():
            raise ValueError("Нет правильного ответа")
        question['correct'] = str(question['correct']).strip()
        if question['type'] == 'choice':
            options = question.get('options')
            if not isinstance(options, list) or len(options) != 4 or not all(isinstance(o,str) and o.strip() for o in options) or len(set(options)) != 4:
                raise ValueError("Нужно четыре различных варианта")
            if question['correct'] not in options and question['correct'].upper() not in ('A','B','C','D'):
                raise ValueError("Ответ не соответствует вариантам")
        else:
            question.pop('options', None)
    return questions


def validate_problem_mix(questions, expected=1):
    """New variants only; legacy saved tests remain readable without this metadata."""
    stories=[]
    for q in questions:
        kind=q.get('task_kind','exercise')
        if kind not in ('exercise','word_problem'):
            raise ValueError('Неизвестный вид задания')
        if kind=='word_problem':
            if len(q['text'].split())<12:
                raise ValueError('Нужно полноценное условие текстовой задачи')
            stories.append(q)
    if len(stories)!=expected:
        raise ValueError('Неверное количество текстовых задач')
    return questions


def validate_local_currency(questions):
    import re
    foreign = re.compile(r'\b(?:рубл\w*|доллар\w*|евро|RUB|USD|EUR)\b|[₽$€]',re.I)
    for q in questions:
        values=[q.get('text',''),*q.get('options',[]),str(q.get('correct',''))]
        if any(foreign.search(value) for value in values):
            raise ValueError('В денежных заданиях используй тенге')
    return questions
