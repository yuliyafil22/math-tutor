"""Independent numeric checks for every supported story template; no services."""
import sys
import unittest
import random
import re
from fractions import Fraction
from math import gcd,lcm,prod
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from checked_stories import TOPIC_KINDS, checked_story, purchase_total, replace_ai_story

class CheckedStoryTests(unittest.TestCase):
    def test_reported_purchase_is_550_not_600(self):
        self.assertEqual(purchase_total(3,150,2,50),550)
    def test_all_28_topics_have_computed_keys(self):
        self.assertEqual(len(TOPIC_KINDS),28)
        for title,kind in TOPIC_KINDS.items():
            previous=[]
            for seed in range(60):
                q=checked_story(title,previous[-10:],random.Random(seed),level='medium' if seed<30 else 'hard');v=list(map(int,re.findall(r'\d+',q['text'])))
                if kind=='place':expected=v[0]-(v[0]//100%10)*100
                elif kind=='coordinate':expected=sum(v)
                elif kind=='compare':expected=abs(v[0]-v[1])
                elif kind=='shopping':expected=v[0]*v[1]+v[2]*v[3]
                elif kind=='expression':expected=v[0]*(v[1]+v[2])
                elif kind=='equation':expected=v[1]-v[0]
                elif kind=='sequence':expected=v[0]+v[1]*(v[2]-1)
                elif kind=='divisors':expected=v[0]//v[1]
                elif kind=='divisibility':expected=(v[0]+v[1])//v[2]
                elif kind=='signs':expected=(-v[0])%v[1]
                elif kind=='power':expected=prod(v)
                elif kind=='factors':
                    n=v[0];expected=0
                    while n%2==0:expected+=1;n//=2
                elif kind=='gcd':expected=gcd(*v)
                elif kind in ('fraction','fraction_coordinate'):expected=Fraction(v[1],v[0])
                elif kind=='property':expected=v[1]*v[2]
                elif kind=='mixed':expected=v[0]//v[1]
                elif kind=='convert':expected=v[0]*v[2]+v[1]
                elif kind=='denominator':expected=lcm(*v)
                elif kind=='compare_fraction':expected=v[0]*abs(Fraction(v[1],v[2])-Fraction(v[3],v[4]))
                elif kind=='add_fraction':expected=v[0]*(Fraction(v[1],v[2])+Fraction(v[3],v[4]))
                elif kind=='add_mixed':expected=v[0]+Fraction(v[1],v[2])+v[3]+Fraction(v[4],v[5])
                elif kind=='sub_mixed':expected=v[0]+Fraction(v[1],v[2])-v[3]-Fraction(v[4],v[5])
                elif kind=='mul_fraction':expected=v[0]*Fraction(v[1],v[2])*Fraction(v[3],v[4])
                elif kind=='div_fraction':expected=Fraction(v[0])/Fraction(v[1],v[2])
                elif kind=='combined':expected=v[0]*(1-Fraction(v[1],v[2]))-v[3]
                else:raise AssertionError(kind)
                self.assertEqual(Fraction(q['correct']),expected,(kind,q['text']))
                self.assertTrue(q['answer_verified']);self.assertGreaterEqual(expected,0)
                self.assertGreaterEqual(len(q['text'].split()),12)
                self.assertNotIn(q['text'],previous[-10:])
                previous.append(q['text'])
    def test_unsupported_topic_fails_closed(self):
        with self.assertRaises(ValueError):checked_story('Unknown',[])
    def test_coverage_is_preserved_and_ai_key_is_discarded(self):
        q={'task_kind':'word_problem','source_topic_id':109,'text':'Wrong story','correct':'600','answer_verified':True}
        result=replace_ai_story([q],'Контрольная',[],[{'id':109,'title':'Решение текстовых задач'}])
        self.assertEqual(result[0]['source_topic_id'],109)
        self.assertNotEqual(result[0]['text'],'Wrong story')
        self.assertEqual(q['correct'],'600','Replacement must not silently mutate source data')

if __name__=='__main__':unittest.main()
