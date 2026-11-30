"""Extract the chat handler only; never import main or read environment files."""
import ast
import asyncio
import contextlib
import io
import re
import unittest
from pathlib import Path
from types import SimpleNamespace

class HTTPException(Exception):
    def __init__(self,status_code,detail): self.status_code=status_code

class ChatTests(unittest.TestCase):
    def test_provider_failure_is_not_a_successful_cacheable_answer(self):
        tree=ast.parse((Path(__file__).resolve().parents[1]/'backend/main.py').read_text(encoding='utf-8'))
        node=next(n for n in tree.body if isinstance(n,ast.AsyncFunctionDef) and n.name=='chat')
        node.decorator_list=[]
        def failed(**_): raise RuntimeError('Offline provider failure')
        scope={'re':re,'HTTPException':HTTPException,'ChatRequest':SimpleNamespace,'SYSTEM_PROMPT':'Tutor',
            'client':SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=failed)))}
        exec(compile(ast.Module(body=[node],type_ignores=[]),'<offline chat>','exec'),scope)
        with contextlib.redirect_stdout(io.StringIO()), self.assertRaises(HTTPException) as error:
            asyncio.run(scope['chat'](SimpleNamespace(question='Объясни число',topic_id=102,topic_title='Числа')))
        self.assertEqual(error.exception.status_code,503)

if __name__=='__main__':unittest.main()
