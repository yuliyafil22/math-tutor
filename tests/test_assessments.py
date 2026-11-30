"""Check mapping and malformed assessment configurations without DB access."""
import re
import sys
import unittest
from pathlib import Path
from fastapi import HTTPException
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'backend'))
from assessments import assessment_members
from test_family import Database,CHILD_A

class AssessmentMappingTests(unittest.TestCase):
    def test_migration_covers_each_loaded_topic_once_and_preserves_order(self):
        sql=(Path(__file__).resolve().parents[1]/'migrations/006_section_assessments.sql').read_text(encoding='utf-8-sig')
        groups=[list(map(int,s.split(','))) for s in re.findall(r'array\[([0-9,]+)\]',sql)]
        self.assertEqual(groups,[list(range(102,111)),list(range(111,117)),list(range(117,122)),list(range(122,130))])
        flattened=[i for group in groups for i in group]
        self.assertEqual(flattened,list(range(102,130)))
        self.assertNotRegex(sql.lower(),r'\b(?:delete|truncate|update)\s+(?:from\s+)?public\.')
        self.assertIn('begin;',sql);self.assertIn('commit;',sql)
    def test_missing_or_wrong_class_topic_cannot_be_silently_omitted(self):
        db=Database()
        for members in [[],[{'id':102,'title':'Wrong class','class':4}]]:
            db.rows['topics']=members
            with self.assertRaises(HTTPException) as error:
                assessment_members(db,lambda q:q.execute().data,{'prerequisite_topic_ids':[102]},CHILD_A)
            self.assertEqual(error.exception.status_code,503)
    def test_empty_configuration_is_not_unlocked(self):
        db=Database()
        with self.assertRaises(HTTPException):
            assessment_members(db,lambda q:q.execute().data,{'prerequisite_topic_ids':[]},CHILD_A)

if __name__=='__main__':unittest.main()
