import unittest
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from number_lines import prepare_number_lines
from lesson_settings import validate_test_questions
from test_variants import shuffle_test

class NumberLineTests(unittest.TestCase):
    def test_reported_fifteen_becomes_visual_choice_with_computed_key(self):
        q={'type':'number','text':'На координатном луче отметьте число 15.','correct':'999','task_kind':'exercise'}
        prepare_number_lines([q])
        self.assertEqual(q['type'],'choice');self.assertEqual(q['correct'],'15')
        self.assertEqual(q['number_line']['ticks'],[0,5,10,15,20])
        self.assertEqual(q['options'],['5','10','15','20'])
    def test_scales_are_uniform_and_include_the_correct_coordinate(self):
        for n in [0,1,2,3,4,7,15,17,42,100,999,1000000]:
            q={'text':f'На координатном луче отметь число {n}.','correct':'0'}
            prepare_number_lines([q]);ticks=q['number_line']['ticks']
            self.assertEqual(len(q['options']),4);self.assertIn(str(n),q['options'])
            self.assertTrue(all(ticks[i]-ticks[i-1]==ticks[1] for i in range(1,5)))
    def test_no_partial_decimal_fraction_or_negative_coordinate(self):
        for value in ['1/2','1 / 2','1.5','1,5','-3','1000001']:
            with self.assertRaises(ValueError):prepare_number_lines([{'text':f'На координатном луче отметьте число {value}.'}])
    def test_ordinary_arithmetic_and_stories_are_not_reinterpreted(self):
        questions=[{'text':'На координатном луче точка A имеет координату 15. Чему равно расстояние?','correct':'15'},
                   {'text':'На координатном луче отметь число 15.','task_kind':'word_problem','correct':'15'}]
        prepare_number_lines(questions)
        self.assertTrue(all('number_line' not in q for q in questions))
    def test_visual_question_remains_valid_after_option_shuffle(self):
        q={'type':'number','text':'На координатном луче отметьте число 15.','correct':'0'}
        questions=prepare_number_lines([q])+[{'type':'number','text':f'Вопрос {i}','correct':'1'} for i in range(4)]
        result=shuffle_test(questions)
        ray=next(q for q in result if q.get('number_line'))
        self.assertEqual(ray['correct'],'15');self.assertIn('15',ray['options'])
        self.assertEqual(ray['number_line']['ticks'],[0,5,10,15,20])

if __name__=='__main__':unittest.main()
