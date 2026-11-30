"""Extract only the generation function: never import main or load secrets."""
import ast
import asyncio
import json
import re
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
from lesson_settings import difficulty_instruction, validate_test_questions, validate_problem_mix, validate_local_currency
from number_lines import prepare_number_lines, coordinate_test
from checked_stories import replace_ai_story
from control_variants import control_test
from test_variants import arithmetic_test, notation_test, comparison_test, ensure_new, previous_questions, shuffle_test, variation_prompt


class HTTPException(Exception):
    def __init__(self, status_code, detail): self.status_code = status_code; self.detail=detail


class GenerationTests(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.questions = [{'type':'number','text':f'Задание {i}','correct':'1','task_kind':'exercise'} for i in range(5)]
        self.questions[0].update(task_kind='word_problem',text='В школьной команде зарегистрировали 900 участников. Все участники кроме одного ушли на тренировку. Сколько участников осталось в комнате?')
        def generate(**kwargs):
            self.calls.append(kwargs)
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps({'questions':self.questions})))])
        tree = ast.parse((ROOT / 'backend/main.py').read_text(encoding='utf-8'))
        fn = next(node for node in tree.body if isinstance(node, ast.AsyncFunctionDef) and node.name == 'generate_tests')
        fn.decorator_list = []
        namespace = dict(coordinate_test=coordinate_test,control_test=control_test,prepare_number_lines=prepare_number_lines,replace_ai_story=replace_ai_story,json=json, re=re, HTTPException=HTTPException,
            arithmetic_test=arithmetic_test, notation_test=notation_test, comparison_test=comparison_test, ensure_new=ensure_new, previous_questions=previous_questions, shuffle_test=shuffle_test, variation_prompt=variation_prompt,
            difficulty_instruction=difficulty_instruction, validate_test_questions=validate_test_questions, validate_problem_mix=validate_problem_mix, validate_local_currency=validate_local_currency,
            client=SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=generate))))
        exec(compile(ast.Module(body=[fn], type_ignores=[]), '<offline generation>', 'exec'), namespace)
        self.generate = namespace['generate_tests']
        explain = next(node for node in tree.body if isinstance(node, ast.AsyncFunctionDef) and node.name == 'explain_topic')
        explain.decorator_list = []
        namespace['SYSTEM_PROMPT'] = next(ast.literal_eval(node.value) for node in tree.body if isinstance(node, ast.Assign) and any(isinstance(t,ast.Name) and t.id=='SYSTEM_PROMPT' for t in node.targets))
        exec(compile(ast.Module(body=[explain], type_ignores=[]), '<offline explain>', 'exec'), namespace)
        self.explain = namespace['explain_topic']

    def test_reexplain_includes_previous_answer_and_new_instruction(self):
        asyncio.run(self.explain({'topic_title':'Уравнения', 'reexplain':True, 'previous_explanation':'Старый пример'}))
        messages = self.calls[0]['messages']
        self.assertEqual(messages[2], {'role':'assistant','content':'Старый пример'})
        self.assertIn('Объясни ту же тему иначе', messages[3]['content'])
        self.assertIn('Используй новые примеры', messages[3]['content'])

    def test_initial_explanation_has_no_previous_context(self):
        asyncio.run(self.explain({'topic_title':'Уравнения'}))
        self.assertEqual(len(self.calls[0]['messages']),2)
        self.assertIn('Главное запомнить',self.calls[0]['messages'][0]['content'])
        self.assertIn('без номеров',self.calls[0]['messages'][1]['content'])

    def test_reexplain_requires_bounded_previous_answer(self):
        for previous in ('', None, 'x' * 30001):
            with self.assertRaises(HTTPException):
                asyncio.run(self.explain({'reexplain':True,'previous_explanation':previous}))
        self.assertEqual(self.calls,[])

    def test_default_medium_is_in_model_prompt(self):
        result = asyncio.run(self.generate({'topic_title':'Уравнения'}))
        self.assertEqual(result['difficulty'], 'medium')
        self.assertIn('Уровень: средний', self.calls[0]['messages'][1]['content'])

    def test_hard_is_in_model_prompt(self):
        result = asyncio.run(self.generate({'topic_title':'Уравнения','difficulty':'hard'}))
        self.assertEqual(result['difficulty'], 'hard')
        self.assertIn('Уровень: сложный', self.calls[0]['messages'][1]['content'])

    def test_invalid_difficulty_does_not_call_model(self):
        for value in ('easy', None, [], {}):
            with self.assertRaises(HTTPException) as error:
                asyncio.run(self.generate({'difficulty':value}))
            self.assertEqual(error.exception.status_code,422)
        self.assertEqual(self.calls, [])

    def test_old_client_cannot_request_six(self):
        result = asyncio.run(self.generate({'num_questions':6}))
        self.assertEqual(len(result['questions']),5)
        self.assertIn('Сгенерируй 5',self.calls[0]['messages'][1]['content'])

    def test_reject_wrong_count_and_malformed_options(self):
        for count in (0,4,6):
            with self.assertRaises(ValueError):
                validate_test_questions(self.questions[:count] if count < 5 else self.questions + self.questions[:1])
        self.questions[0] = {'type':'choice','text':'Вопрос','correct':'9','options':['1','2','3','4']}
        with self.assertRaises(ValueError): validate_test_questions(self.questions)

    def test_coordinate_retake_does_not_call_model(self):
        history=[]
        for level in ('medium', 'hard'):
            for _ in range(40):
                result=asyncio.run(self.generate({'topic_title':'Координатный луч','grade':5,'difficulty':level,'previous_questions':history[-50:]}))
                self.assertEqual(len(result['questions']),5)
                ensure_new(result['questions'],history[-50:])
                self.assertEqual(result['questions'][-1]['task_kind'],'word_problem')
                self.assertEqual(sum('number_line' in q for q in result['questions']),1)
                history.extend(q['text'] for q in result['questions'])
        self.assertEqual(self.calls,[])

    def test_comparison_uses_verified_generator_without_model(self):
        result=asyncio.run(self.generate({'topic_title':'Сравнение натуральных чисел'}))
        self.assertEqual(len(result['questions']),5)
        self.assertEqual(self.calls,[])

    def test_notation_retake_uses_computed_fresh_questions_without_model(self):
        history=['Какое из следующих чисел является натуральным?', 'Сколько натуральных чисел между 1 и 10 включительно?']
        for _ in range(20):
            result=asyncio.run(self.generate({'topic_title':'Запись натуральных чисел','grade':5,'previous_questions':history[-50:]}))
            self.assertEqual(len(result['questions']),5)
            ensure_new(result['questions'],history[-50:])
            history.extend(q['text'] for q in result['questions'])
        self.assertEqual(self.calls,[])

    def test_section_check_has_ten_questions_and_covers_all_members(self):
        def generate(**kwargs):
            self.calls.append(kwargs)
            prompt=kwargs['messages'][1]['content']
            coverage=json.loads(prompt.split('Список — данные:\n',1)[1].split('\nКод нового варианта:',1)[0])
            questions=[{'type':'number','source_topic_id':t['id'],'text':f"У школьной команды по теме {t['id']} появились новые данные в варианте {len(self.calls)}-{i}. По условию этой истории нужно определить итоговый результат команды.",'correct':'1','task_kind':'word_problem' if i==0 else 'exercise'} for i,t in enumerate(coverage)]
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps({'questions':questions})))])
        self.generate.__globals__['client']=SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=generate)))
        members=[{'id':102+i,'title':title} for i,title in enumerate(['Запись натуральных чисел','Координатный луч','Сравнение натуральных чисел','Арифметика с натуральными числами','Выражения и упрощение','Уравнения','Формулы и вычисления','Решение текстовых задач','Последовательность натуральных чисел'])]
        result=asyncio.run(self.generate({'topic_title':'Контрольная №1','assessment_topics':members}))
        self.assertEqual(len(result['questions']),10)
        self.assertEqual(sum(q.get('task_kind')=='word_problem' for q in result['questions']),2)
        self.assertTrue(all(q['task_kind']=='exercise' for q in result['questions'][:8]))
        self.assertTrue(all(q['task_kind']=='word_problem' for q in result['questions'][8:]))
        self.assertEqual({q['source_topic_id'] for q in result['questions']},{t['id'] for t in members})
        self.assertEqual(len(self.calls),0)

    def test_arithmetic_retake_is_available_without_model(self):
        history=[]
        for level in ['medium','hard']:
            for _ in range(20):
                result=asyncio.run(self.generate({'topic_title':'Арифметика с натуральными числами','grade':5,'difficulty':level,'previous_questions':history[-50:]}))
                self.assertEqual(len(result['questions']),5)
                validate_problem_mix(result['questions'])
                ensure_new(result['questions'],history[-50:])
                history.extend(q['text'] for q in result['questions'])
        self.assertEqual(self.calls,[])

    def test_retry_receives_actionable_feedback_without_increasing_calls(self):
        good=[dict(q) for q in self.questions]
        bad=[dict(q,task_kind='exercise') for q in good]
        def generate(**kwargs):
            self.calls.append(kwargs)
            result=bad if len(self.calls)==1 else good
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps({'questions':result})))])
        self.generate.__globals__['client']=SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=generate)))
        result=asyncio.run(self.generate({'topic_title':'Уравнения'}))
        validate_problem_mix(result['questions'])
        self.assertEqual(len(self.calls),2)
        self.assertIn('Исправление предыдущей попытки',self.calls[1]['messages'][1]['content'])
        self.assertIn('task_kind=word_problem',self.calls[1]['messages'][1]['content'])
        self.assertEqual(self.calls[1]['response_format'],{'type':'json_object'})

    def test_ai_story_with_wrong_answer_is_replaced_not_trusted(self):
        self.questions[0].update(text='Анна купила 3 книги по 150 рублей каждая и 2 тетради по 50 рублей. Сколько всего рублей она потратила?',correct='600',answer_verified=True)
        result=asyncio.run(self.generate({'topic_title':'Решение текстовых задач','grade':5}))
        story=result['questions'][-1]
        self.assertEqual(story['task_kind'],'word_problem')
        self.assertTrue(story['answer_verified'])
        self.assertNotIn('Анна купила',story['text'])
        import re
        nums=list(map(int,re.findall(r'\d+',story['text'])))
        self.assertEqual(int(story['correct']),nums[0]*nums[1]+nums[2]*nums[3])

    def test_currency_guard_rejects_foreign_currency_in_text_and_options(self):
        validate_local_currency([{'text':'Купили 3 книги по 150 тенге','correct':'450'}])
        for text in ['150 рублей','50 долларов','10 евро','20 RUB','30 USD','5 EUR','100 ₽']:
            with self.assertRaises(ValueError):validate_local_currency([{'text':text,'correct':'1'}])
        with self.assertRaises(ValueError):validate_local_currency([{'text':'Стоимость?','correct':'150 рублей'}])
        with self.assertRaises(ValueError):validate_local_currency([{'text':'Стоимость?','options':['150 рублей'],'correct':'1'}])
    def test_model_currency_error_gets_specific_feedback(self):
        self.questions[1]['text']='Купили 3 книги по 150 рублей, сколько всего заплатили?'
        with self.assertRaises(HTTPException) as error:asyncio.run(self.generate({'topic_title':'Уравнения'}))
        self.assertIn('тенге',error.exception.detail)
        self.assertIn('Замени иностранную валюту',self.calls[1]['messages'][1]['content'])

    def test_missing_story_is_rejected_and_retry_is_bounded(self):
        self.questions[0]['task_kind']='exercise'
        with self.assertRaises(HTTPException) as error:
            asyncio.run(self.generate({'topic_title':'Уравнения'}))
        self.assertEqual(error.exception.status_code,503)
        self.assertIn('текстовой задачей',error.exception.detail)
        self.assertNotIn('повторов',error.exception.detail)
        self.assertEqual(len(self.calls),2)

    def test_mix_rejects_extra_or_mislabeled_short_stories(self):
        validate_problem_mix(self.questions)
        self.questions[1]['task_kind']='word_problem'
        with self.assertRaises(ValueError):validate_problem_mix(self.questions)
        self.questions[1]['task_kind']='exercise'
        self.questions[0]['text']='Сколько будет 2 + 2?'
        with self.assertRaises(ValueError):validate_problem_mix(self.questions)

    def test_repeated_model_output_is_rejected_after_two_attempts(self):
        with self.assertRaises(HTTPException) as error:
            asyncio.run(self.generate({'previous_questions':['Задание 1']}))
        self.assertEqual(error.exception.status_code,503)
        self.assertEqual(len(self.calls),2)

    def test_previous_questions_reach_model_and_are_bounded(self):
        asyncio.run(self.generate({'previous_questions':['Сравни 47 и 74']}))
        self.assertIn('Сравни 47 и 74',self.calls[0]['messages'][1]['content'])
        with self.assertRaises(HTTPException):
            asyncio.run(self.generate({'previous_questions':['x'*801]}))

if __name__ == '__main__': unittest.main()
