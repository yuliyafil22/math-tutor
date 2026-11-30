"""Numerical invariants across many independently seeded variants; no network."""
import sys
import unittest
import random
import ast
import operator
import re
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from test_variants import arithmetic_test, notation_test, comparison_test, ensure_new, numbers, shuffle_test
from lesson_settings import validate_test_questions


class VariantTests(unittest.TestCase):
    def test_many_comparison_variants_have_correct_keys_and_fresh_numbers(self):
        for level in ['medium','hard']:
            previous=[]
            for seed in range(100):
                questions=comparison_test(level,previous[-50:],random.Random(seed))
                validate_test_questions(questions)
                self.assertEqual(sum(q.get('task_kind')=='word_problem' for q in questions),1)
                self.assertEqual(questions[-1]['task_kind'],'word_problem')
                ensure_new(questions,previous[-50:])
                for q in questions:
                    nums=list(map(int,re.findall(r'\d+',q['text'])))
                    text=q['text'];answer=q['correct']
                    if q.get('task_kind')=='word_problem':
                        expected=abs(sum(nums[:2])-sum(nums[2:])) if level=='hard' else abs(nums[0]-nums[1])
                        self.assertEqual(int(answer),expected)
                    elif 'по возрастанию' in text or 'по убыванию' in text:
                        self.assertEqual(answer,', '.join(map(str,sorted(nums,reverse='по убыванию' in text))))
                    elif text.startswith('На сколько'):
                        self.assertEqual(int(answer),abs(nums[0]-nums[1]))
                    elif 'знак поставить' in text:
                        a,b=(sum(nums[:2]),sum(nums[2:])) if 'выражениями' in text else nums
                        self.assertEqual(answer,'>' if a>b else '<' if a<b else '=')
                    else:
                        if text.startswith('Вычисли'): nums=[sum(nums[:2]),sum(nums[2:])]
                        expected=min(nums) if ('меньше' in text or 'наименьшее' in text) else max(nums)
                        self.assertEqual(int(answer),expected)
                previous.extend(q['text'] for q in questions)

    def test_notation_repeated_variants_have_correct_keys(self):
        place_values={'десятков':10,'сотен':100,'тысяч':1000,'десятков тысяч':10000}
        for level in ['medium','hard']:
            history=[]
            for seed in range(100):
                questions=notation_test(level,history[-50:],random.Random(seed))
                validate_test_questions(questions)
                self.assertEqual(sum(q.get('task_kind')=='word_problem' for q in questions),1)
                self.assertEqual(questions[-1]['task_kind'],'word_problem')
                ensure_new(questions,history[-50:])
                for q in questions:
                    text=q['text'];values=list(map(int,re.findall(r'\d+',text)))
                    if q.get('task_kind')=='word_problem' and level=='hard':
                        expected=(values[0]//1000)*1000+values[0]%10
                    elif text.startswith('Сколько цифр'):
                        expected=len(str(values[0]))
                    elif text.startswith('Запиши одним числом'):
                        expected=sum(values)
                    elif text.startswith('Вставь'):
                        expected=values[0]-values[1]
                    else:
                        name=next(name for name in sorted(place_values,key=len,reverse=True) if name in text)
                        power=place_values[name];n=values[0]
                        if text.startswith('Какая цифра'):expected=n//power%10
                        elif text.startswith('Чему равно'):expected=(n//power%10)*power
                        elif text.startswith('Сколько всего'):expected=n//power
                        else:expected=n-(n//power%10)*power
                    self.assertEqual(int(q['correct']),expected,text)
                    if q.get('options'):
                        self.assertEqual(sum(int(o)==expected for o in q['options']),1)
                history.extend(q['text'] for q in questions)

    def test_arithmetic_variants_have_exact_keys_and_one_story(self):
        operations={ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.FloorDiv:operator.floordiv}
        def calculate(node):
            if isinstance(node,ast.Constant) and type(node.value) is int:return node.value
            if isinstance(node,ast.BinOp) and type(node.op) in operations:
                return operations[type(node.op)](calculate(node.left),calculate(node.right))
            raise AssertionError('Unexpected generated expression')
        for level in ['medium','hard']:
            history=[]
            for seed in range(100):
                questions=arithmetic_test(level,history[-50:],random.Random(seed))
                validate_test_questions(questions);ensure_new(questions,history[-50:])
                self.assertEqual(sum(q['task_kind']=='word_problem' for q in questions),1)
                self.assertEqual(questions[-1]['task_kind'],'word_problem')
                for q in questions:
                    if q['task_kind']=='word_problem':
                        values=list(map(int,re.findall(r'\d+',q['text'])))
                        expected=values[0]*values[1]+values[2]-values[3] if level=='hard' else values[0]*values[1]-values[2]
                    else:
                        expression=q['text'].removeprefix('Вычисли: ').removesuffix('.').replace('×','*').replace('−','-').replace('÷','//')
                        expected=calculate(ast.parse(expression,mode='eval').body)
                    self.assertEqual(int(q['correct']),expected)
                    self.assertGreaterEqual(expected,0)
                history.extend(q['text'] for q in questions)

    def test_shuffle_preserves_letter_keys_and_inputs(self):
        questions=[{'type':'choice','text':f'Вопрос {i}','options':['10','20','30','40'],'correct':'B'} for i in range(5)]
        result=shuffle_test(questions,random.Random(17))
        self.assertTrue(all(q['correct']=='20' and '20' in q['options'] for q in result))
        self.assertEqual(questions[0]['correct'],'B')
        self.assertNotEqual([q['text'] for q in result],[q['text'] for q in questions])

    def test_reordered_options_or_reversed_numbers_are_still_repeats(self):
        with self.assertRaises(ValueError):
            ensure_new([{'text':'Что больше: 74 или 47?'}],['Сравни 47 и 74'])

if __name__=='__main__': unittest.main()
