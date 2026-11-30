import random
import sys
import unittest
from pathlib import Path
from fractions import Fraction

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'backend'))
from checked_stories import TOPIC_KINDS
from control_variants import control_test, exercise


class ControlTests(unittest.TestCase):
    def test_all_sections_retake_with_history_and_verified_keys(self):
        titles = list(TOPIC_KINDS)
        for level in ('medium', 'hard'):
            for start, stop in ((0, 9), (9, 15), (15, 20), (20, 28)):
                members = [dict(id=i+102, title=titles[i]) for i in range(start, stop)]
                history = []
                for seed in range(50):
                    result = control_test(members, level, history[-50:], random.Random(seed))
                    self.assertEqual(len(result), 10)
                    self.assertEqual({q['source_topic_id'] for q in result}, {t['id'] for t in members})
                    self.assertEqual([q['task_kind'] for q in result], ['exercise']*8+['word_problem']*2)
                    self.assertEqual(len({q['text'] for q in result}), 10)
                    for q in result:
                        self.assertTrue(q['answer_verified'])
                        Fraction(q['correct'])
                        self.assertNotIn(q['text'], history[-50:])
                    history.extend(q['text'] for q in result)

    def test_computed_exercise_keys_from_visible_parameters(self):
        import re
        for seed in range(100):
            for title, kind in TOPIC_KINDS.items():
                q = exercise(title, 'hard', random.Random(seed))
                values = list(map(int, re.findall(r'\d+', q['text'])))
                answer = Fraction(q['correct'])
                if kind == 'equation':
                    b, a, total = values
                    self.assertEqual(b*answer+a, total)
                elif kind == 'power':
                    self.assertEqual(answer, values[0]**values[1])
                elif kind == 'mul_fraction':
                    n,d,b,a = values
                    self.assertEqual(answer, Fraction(n,d)*Fraction(b,a))
                elif kind == 'div_fraction':
                    n,d,b,a = values
                    self.assertEqual(answer, Fraction(n,d)/Fraction(b,a))
                elif kind == 'place':
                    self.assertEqual(answer, values[0]//100)
                elif kind == 'signs':
                    a,d = values
                    self.assertTrue(0 < answer <= d)
                    self.assertEqual((a+answer)%d, 0)

    def test_unknown_topic_fails_closed(self):
        with self.assertRaises(ValueError):
            control_test([{'id': 1, 'title': 'Неизвестная тема'}], 'medium', [])


if __name__ == '__main__': unittest.main()
