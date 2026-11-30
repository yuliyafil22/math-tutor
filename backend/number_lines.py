"""Server-owned visual data for natural-number coordinate-ray selection."""
import re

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
