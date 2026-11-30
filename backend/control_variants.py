"""Server-owned assessment tasks. No model calls or external services."""
from fractions import Fraction
from math import gcd, lcm
import random
import re

from checked_stories import TOPIC_KINDS, checked_story
from lesson_settings import validate_test_questions, validate_problem_mix
from number_lines import prepare_number_lines
from test_variants import shuffle_test


def exercise(title, level, rng):
    kind = TOPIC_KINDS.get(' '.join(title.lower().split()))
    a, b = rng.randint(11, 99), rng.randint(2, 9)
    if level == 'hard': a *= rng.randint(3, 11)
    d = rng.randint(3, 19)
    n = rng.randint(1, d - 1)
    w = rng.randint(3, 12)
    f = Fraction(n, d)
    if kind == 'place':
        value = rng.randint(1000, 999999)
        text, answer = f'Сколько полных сотен содержится в числе {value}?', value // 100
    elif kind == 'coordinate':
        text, answer = f'На координатном луче отметьте число {a}.', a
    elif kind == 'compare':
        text, answer = f'Запиши большее из чисел {a*b} и {a*b+b}.', a*b+b
    elif kind == 'shopping':
        if 'формул' in title.lower():
            text, answer = f'Вычисли периметр прямоугольника по формуле P = 2(a + b), если a = {a}, b = {b}.', 2*(a+b)
        elif 'текстов' in title.lower():
            return checked_story(title, [], rng, level)
        else:
            text, answer = f'Вычисли: ({a} + {b}) × {b}.', (a+b)*b
    elif kind == 'expression':
        text, answer = f'Найди значение выражения {b}x + {a}x при x = {w}.', (a+b)*w
    elif kind == 'equation':
        text, answer = f'Реши уравнение: {b}x + {a} = {b*w+a}.', w
    elif kind == 'sequence':
        text, answer = f'Продолжи последовательность. Запиши следующее число: {a}, {a+b}, {a+2*b}, …', a+3*b
    elif kind == 'divisors':
        text, answer = f'Найди наименьший делитель числа {a*b}, больший единицы.', next(i for i in range(2, a*b+1) if a*b % i == 0)
    elif kind == 'divisibility':
        text, answer = f'Числа {a*b} и {w*b} делятся на {b}. Вычисли ({a*b} + {w*b}) : {b}.', a+w
    elif kind == 'signs':
        divisor = rng.choice([2, 3, 5, 9, 10])
        text, answer = f'Какое наименьшее натуральное число нужно прибавить к {a}, чтобы сумма делилась на {divisor}?', (-a) % divisor or divisor
    elif kind == 'power':
        b = rng.randint(2, 25 if level == 'medium' else 40)
        exponent = 2 if level == 'medium' else 3
        text, answer = f'Вычисли степень: {b}^{exponent}.', b**exponent
    elif kind == 'factors':
        power = rng.randint(2, 8)
        value = 2**power * 3**b
        text, answer = f'Разложи {value} на простые множители. Сколько множителей 2 содержит разложение?', power
    elif kind == 'gcd':
        text, answer = f'Найди НОД чисел {a*b} и {w*b}.', gcd(a*b, w*b)
    elif kind == 'fraction':
        text, answer = f'Запиши дробью: {n} из {d} равных частей целого.', f
    elif kind == 'property':
        text, answer = f'Запиши дробь {n*b}/{d*b} в несократимом виде.', f
    elif kind == 'mixed':
        text, answer = f'Сколько целых единиц содержит неправильная дробь {w*d+n}/{d}?', w
    elif kind == 'convert':
        text, answer = f'Запиши смешанное число {w} {n}/{d} неправильной дробью.', w+f
    elif kind == 'fraction_coordinate':
        text, answer = f'Единичный отрезок координатного луча разделён на {d} равных частей. Какова координата точки на {n}-м делении от нуля?', f
    elif kind == 'denominator':
        text, answer = f'Найди наименьший общий знаменатель дробей 1/{d} и 1/{b}.', lcm(d, b)
    elif kind == 'compare_fraction':
        text, answer = f'Запиши большую из дробей {n}/{d} и {n+1}/{d}.', Fraction(n+1, d)
    elif kind == 'add_fraction':
        text, answer = f'Вычисли: {n}/{d} + 1/{d}.', Fraction(n+1, d)
    elif kind == 'add_mixed':
        text, answer = f'Вычисли: {w} {n}/{d} + {b} 1/{d}.', w+b+Fraction(n+1, d)
    elif kind == 'sub_mixed':
        text, answer = f'Вычисли: {w+b} {n}/{d} − {b} 1/{d}.', w+Fraction(n-1, d)
    elif kind == 'mul_fraction':
        text, answer = f'Вычисли: {n}/{d} × {b}/{a}.', f*Fraction(b, a)
    elif kind == 'div_fraction':
        text, answer = f'Вычисли: {n}/{d} : {b}/{a}.', f/Fraction(b, a)
    elif kind == 'combined':
        text, answer = f'Вычисли: {a} × {n}/{d} + 0 × {b}.', a*f
    else:
        raise ValueError('Нет проверенного задания по теме')
    return {'type': 'number', 'task_kind': 'exercise', 'text': text,
            'correct': str(answer), 'answer_verified': True}


def control_test(members, level, previous, rng=None):
    if level not in ('medium', 'hard') or not 1 <= len(members) <= 10:
        raise ValueError('Некорректный состав контрольной')
    if len({t['id'] for t in members}) != len(members):
        raise ValueError('Повтор темы контрольной')
    rng = rng or random.SystemRandom()
    topics = list(members)
    rng.shuffle(topics)
    slots = (topics * 10)[:10]
    # A section on solving word problems needs a story slot, never a disguised story.
    special = next((i for i, t in enumerate(slots[:8]) if 'решение текстовых задач' == t['title'].lower()), None)
    if special is not None: slots[special], slots[8] = slots[8], slots[special]
    old = {re.sub(r'\W+', '', s.lower()) for s in previous}
    result = []
    for index, topic in enumerate(slots):
        for _ in range(1000):
            q = (checked_story(topic['title'], previous+[item['text'] for item in result], rng, level)
                 if index >= 8 else exercise(topic['title'], level, rng))
            key = re.sub(r'\W+', '', q['text'].lower())
            if key not in old:
                old.add(key)
                q['source_topic_id'] = topic['id']
                result.append(q)
                break
        else: raise ValueError('Исчерпаны варианты задания')
    result = prepare_number_lines(result)
    # Existing validator handles five questions at a time.
    validate_test_questions(result[:5])
    validate_test_questions(result[5:])
    validate_problem_mix(result, expected=2)
    return _shuffle_control(result, rng)


def _shuffle_control(questions, rng):
    # shuffle_test has a fixed five-question validator; shuffle each half, then all.
    result = shuffle_test(questions[:5], rng) + shuffle_test(questions[5:], rng)
    rng.shuffle(result)
    result.sort(key=lambda q: q['task_kind'] == 'word_problem')
    return result
