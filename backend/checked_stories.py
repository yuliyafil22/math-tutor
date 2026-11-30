"""Grade-5 story problems: text and exact key share server-owned parameters."""
from fractions import Fraction
from math import gcd, lcm
import random
import re

TOPIC_KINDS = dict(zip([
 'Запись натуральных чисел','Координатный луч','Сравнение натуральных чисел','Арифметика с натуральными числами','Выражения и упрощение','Уравнения','Формулы и вычисления','Решение текстовых задач','Последовательность натуральных чисел',
 'Делители и кратные. Простые и составные числа','Основные свойства делимости','Признаки делимости на 2, 3, 5, 9, 10','Степень','Разложение числа на простые множители','НОД и НОК',
 'Обыкновенная дробь: чтение и запись','Основное свойство обыкновенной дроби','Правильные и неправильные дроби. Смешанные числа','Перевод дробей: неправильные и смешанные','Обыкновенные дроби на координатном луче',
 'Приведение дробей к общему знаменателю','Сравнение дробей и смешанных чисел','Сложение и вычитание обыкновенных дробей','Сложение смешанных чисел','Вычитание смешанных чисел','Умножение дробей и смешанных чисел','Деление дробей и смешанных чисел','Действия с дробями, нулем и натуральными числами'
], ['place','coordinate','compare','shopping','expression','equation','shopping','shopping','sequence','divisors','divisibility','signs','power','factors','gcd','fraction','property','mixed','convert','fraction_coordinate','denominator','compare_fraction','add_fraction','add_mixed','sub_mixed','mul_fraction','div_fraction','combined']))
TOPIC_KINDS={' '.join(k.lower().split()):v for k,v in TOPIC_KINDS.items()}


def purchase_total(count1, price1, count2, price2):
    return count1*price1+count2*price2


def build_story(kind, rng, level='medium'):
    a,b=(rng.randint(3,25),rng.randint(3,25)) if level=='medium' else (rng.randint(10,60),rng.randint(10,60))
    den=rng.randint(3,20) if level=='medium' else rng.randint(5,40);num=rng.randint(1,den-1)
    w,v=(rng.randint(3,12),rng.randint(1,2)) if level=='medium' else (rng.randint(10,30),rng.randint(3,9))
    if kind=='place':
        n=rng.randint(100,99999);digit=n//100%10
        text=f'В электронном каталоге музея зарегистрирован экспонат с номером {n}. При переносе данных цифра в разряде сотен заменилась нулём, а остальные цифры сохранились. Какой номер получился в каталоге?';answer=n-digit*100
    elif kind=='coordinate':
        text=f'На плане маршрута музей расположен в точке с координатой {a}. От музея турист прошёл вперёд ещё {b} единичных отрезков вдоль координатного луча. Какова координата новой точки?';answer=a+b
    elif kind=='compare':
        text=f'В таблице турнира указаны результаты в баллах: команда «Орбита» — {a*37}, команда «Вектор» — {b*41}. На сколько баллов различаются результаты этих команд?';answer=abs(a*37-b*41)
    elif kind=='shopping':
        p,q=rng.randint(5,60)*10,rng.randint(1,12)*10
        text=f'Для школьной выставки купили {a} наборов бумаги по {p} тенге за набор и {b} маркеров по {q} тенге за маркер. Сколько всего тенге потратили на эту покупку?';answer=purchase_total(a,p,b,q)
    elif kind=='expression':
        text=f'Для выставки собирают {a} одинаковых комплектов. В каждом комплекте будет {b} карточек с рисунками и {num} карточек с текстом. Сколько всего карточек понадобится для всех комплектов?';answer=a*(b+num)
    elif kind=='equation':
        text=f'После добавления {a} новых моделей в коллекции школьного клуба стало {a+b} моделей. До этого часть коллекции уже была собрана учениками. Сколько моделей было в коллекции до пополнения?';answer=b
    elif kind=='sequence':
        step=rng.randint(2,15);day=rng.randint(3,9)
        text=f'В первый день выставку посетили {a} человек. Каждый следующий день число посетителей увеличивалось на {step} человек по сравнению с предыдущим днём. Сколько человек посетили выставку в день с номером {day}?';answer=a+(day-1)*step
    elif kind=='divisors':
        text=f'Для турнира зарегистрировали {a*b} участников. Их распределили по командам, в каждой из которых ровно {b} человек, и ни один участник не остался без команды. Сколько команд получилось?';answer=a
    elif kind=='divisibility':
        text=f'В первой коробке лежат {a*num} карточек, а во второй — {b*num} карточек. Все карточки раскладывают в наборы по {num} карточек без остатка. Сколько наборов получится из обеих коробок?';answer=a+b
    elif kind=='signs':
        divisor=rng.choice([2,3,5,9,10]);n=rng.randint(40,999)
        text=f'Для выставки уже изготовили {n} значков. Их хотят разложить по пакетам, в каждом из которых будет ровно {divisor} значков. Сколько значков нужно как минимум добавить, чтобы разложить все значки без остатка?';answer=(-n)%divisor
    elif kind=='power':
        text=f'В павильоне выставки расположено {a} рядов стендов. В каждом ряду стоит {a} стендов, а на каждом стенде представлено {a} моделей. Сколько всего моделей представлено в павильоне?';answer=a**3
    elif kind=='factors':
        e,f=rng.randint(2,8),rng.randint(1,6);n=2**e*3**f
        text=f'В задании по шифрованию ученику дали число {n}. Он разложил его на простые множители и записал каждый множитель отдельно. Сколько раз в этом разложении встречается множитель 2?';answer=e
    elif kind=='gcd':
        x,y=a*num,b*num
        text=f'Для команд есть {x} красных и {y} синих значков. Нужно сделать как можно больше одинаковых наборов с обоими цветами, используя все значки без остатка. Сколько наборов можно сделать?';answer=gcd(x,y)
    elif kind=='fraction':
        text=f'Для оформления выставки ленту разделили на {den} равных частей. Для одного стенда использовали {num} таких частей, остальные оставили в запасе. Какую долю всей ленты использовали? Ответ запиши дробью.';answer=Fraction(num,den)
    elif kind=='property':
        text=f'Ленту разделили на {den} равных частей и закрасили {num} из них. Затем каждую часть разделили ещё на {a} равных маленьких частей, не меняя закраску. Сколько маленьких частей теперь закрашено?';answer=num*a
    elif kind=='mixed':
        n=w*den+num
        text=f'У команды есть {n} одинаковых деталей. В одну полную коробку помещается ровно {den} деталей, остальные детали можно оставить отдельно. Сколько полных коробок удастся заполнить?';answer=n//den
    elif kind=='convert':
        text=f'Для выставки подготовили {w} полных коробок деталей и ещё {num} деталей отдельно. В каждой полной коробке находится ровно {den} деталей. Сколько всего деталей подготовили для выставки?';answer=w*den+num
    elif kind=='fraction_coordinate':
        text=f'На координатном луче отрезок от нуля до единицы разделили на {den} равных частей. Робот начал движение от нуля и прошёл {num} таких частей вперёд. Какова координата робота? Ответ запиши дробью.';answer=Fraction(num,den)
    elif kind=='denominator':
        text=f'Две ленты одинаковой длины разделили на равные части: первую на {a} частей, вторую на {b} частей. Теперь каждую ленту хотят разделить на одинаковое наименьшее число равных долей, сохранив все прежние границы. Сколько долей будет в каждой ленте?';answer=lcm(a,b)
    elif kind=='compare_fraction':
        d=rng.randint(3,20);m=rng.randint(1,d-1);length=lcm(den,d)*10
        text=f'Длина маршрута равна {length} метрам. Первая команда прошла {num}/{den} маршрута, а вторая команда прошла {m}/{d} маршрута. На сколько метров различаются пройденные командами расстояния?';answer=abs(Fraction(num,den)-Fraction(m,d))*length
    elif kind=='add_fraction':
        n=rng.randint(1,den-2);m=rng.randint(1,den-n-1);length=den*a
        text=f'Длина маршрута равна {length} метрам. До остановки турист прошёл {n}/{den} маршрута, а после остановки ещё {m}/{den} этого же маршрута. Сколько метров он прошёл всего за эти два этапа?';answer=Fraction(n+m,den)*length
    elif kind=='add_mixed':
        text=f'Для оформления сцены приготовили две ленты. Длина первой составляет {w} {num}/{den} метра, а длина второй — {v} {den-num}/{den} метра. Сколько метров составляет общая длина этих лент?';answer=w+v+1
    elif kind=='sub_mixed':
        text=f'Для оформления сцены взяли ленту длиной {w} {num}/{den} метра. От неё отрезали кусок длиной {v} {num}/{den} метра для первого стенда. Сколько метров ленты осталось для других стендов?';answer=w-v
    elif kind=='mul_fraction':
        d=rng.randint(3,12);m=rng.randint(1,d-1);length=den*d*a
        text=f'Длина маршрута равна {length} метрам. В первый день турист прошёл {num}/{den} всего маршрута. Во второй день он прошёл {m}/{d} расстояния, пройденного в первый день. Сколько метров турист прошёл во второй день?';answer=length*Fraction(num,den)*Fraction(m,d)
    elif kind=='div_fraction':
        length=num*a
        text=f'Для оформления стендов есть лента длиной {length} метров. Для каждого стенда требуется отрезок длиной {num}/{den} метра. Всю ленту разделили на такие отрезки без остатка. Сколько стендов можно оформить?';answer=Fraction(length)/Fraction(num,den)
    elif kind=='combined':
        length=den*a;extra=rng.randint(1,(den-num)*a)
        text=f'Длина маршрута равна {length} метрам. До привала турист прошёл {num}/{den} маршрута, а после привала ещё {extra} метров. Сколько метров ему осталось пройти до конца маршрута?';answer=length-Fraction(num,den)*length-extra
    else:raise ValueError('Нет проверенного шаблона для темы')
    return {'type':'number','task_kind':'word_problem','text':text,'correct':str(answer),'answer_verified':True}


def checked_story(topic, previous, rng=None, level='medium'):
    if level not in ('medium','hard'):raise ValueError('Неизвестная сложность')
    kind=TOPIC_KINDS.get(' '.join(topic.lower().split()))
    if not kind:raise ValueError('Нет проверенного шаблона для темы')
    rng=rng or random.SystemRandom();old={re.sub(r'\W+','',t.lower()) for t in previous}
    for _ in range(1000):
        q=build_story(kind,rng,level)
        if re.sub(r'\W+','',q['text'].lower()) not in old:return q
    raise ValueError('Не удалось подобрать новую проверенную задачу')


def replace_ai_story(questions, topic, previous, coverage=None, level='medium'):
    result=[]
    by_id={t['id']:t['title'] for t in coverage or []}
    for q in questions:
        if q.get('task_kind')!='word_problem':result.append(q);continue
        source=q.get('source_topic_id')
        title=by_id.get(source) if coverage else topic
        if not title:raise ValueError('Не найдена тема текстовой задачи')
        checked=checked_story(title,previous+[item['text'] for item in result],level=level)
        if coverage:checked['source_topic_id']=source
        result.append(checked)
    return result
