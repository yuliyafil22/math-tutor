"""Server-owned visual data for natural-number coordinate-ray selection."""
import re


def coordinate_test(level, previous, rng=None):
    """Five natural-coordinate questions with computed keys, no AI dependency."""
    import random
    from checked_stories import checked_story
    from test_variants import ensure_new, shuffle_test
    from lesson_settings import validate_problem_mix
    if level not in ('medium', 'hard'):
        raise ValueError('Неизвестная сложность')
    rng = rng or random.SystemRandom()
    upper = 150 if level == 'medium' else 1500
    for _ in range(1000):
        target = rng.randint(1, upper)
        start = rng.randint(1, upper)
        distance = rng.randint(2, upper)
        step = rng.randint(2, 15 if level == 'medium' else 50)
        count = rng.randint(3, 30 if level == 'medium' else 100)
        end = rng.randint(2, upper)
        def question(text, answer):
            return {'type':'number', 'task_kind':'exercise', 'text':text,
                    'correct':str(answer), 'answer_verified':True}
        questions = [
            question(f'На координатном луче отметьте число {target}.', target),
            question(f'На координатном луче точки A и B имеют координаты {start} и {start+distance}. Чему равно расстояние между ними?', distance),
            question(f'На координатном луче соседние деления отличаются на {step}. Какова координата {count}-го деления после нуля?', step*count),
            question(f'Сколько единичных отрезков находится на координатном луче между точками с координатами 0 и {end}?', end),
            checked_story('Координатный луч', previous, rng, level),
        ]
        try:
            ensure_new(questions, previous)
        except ValueError:
            continue
        validate_problem_mix(questions)
        return shuffle_test(prepare_number_lines(questions), rng)
    raise ValueError('Не удалось подобрать новый вариант по координатному лучу')

def prepare_number_lines(questions):
    if not isinstance(questions,list):return questions
    for question in questions:
        if not isinstance(question,dict):continue
        # Never render arbitrary drawing metadata supplied by the model.
        question.pop('number_line',None)
        text=question.get('text','')
        if not isinstance(text,str) or question.get('task_kind')=='word_problem':continue
        if not re.search(r'координатн\w*\s+луч',text,re.I) or not re.search(r'отмет\w*|изобраз\w*|покаж\w*',text,re.I):continue
        match=re.search(r'(?:число|точку\s+с\s+координатой)\s+(\d{1,7})(?![\d/]|[.,]\d)(?!\s*/)',text,re.I)
        if not match:raise ValueError('Для задания на луче нужна натуральная координата')
        target=int(match[1])
        if target>1000000:raise ValueError('Слишком большая координата')
        divisor=next((i for i in (4,3,2,1) if target and target%i==0),1)
        step=target//divisor if target else 1
        ticks=[i*step for i in range(5)]
        options=ticks[1:] if target else ticks[:4]
        question.update(type='choice',options=list(map(str,options)),correct=str(target),correct_format='value',
            number_line={'ticks':ticks},answer_verified=True)
    return questions
