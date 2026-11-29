"""Offline behavior checks for the generation journal and independent verifier."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from .runner import run
from .quality import valid


class FakeClient:
    def __init__(self):
        self.calls = []

    def chat_completion(self, messages, model, **kwargs):
        prompt = messages[0]['content']
        self.calls.append((model, prompt))
        if model == 'gemma-4-31b':
            return json.dumps([
                {'ifade': 'Boş küme eleman içermez.', 'dogru': True, 'gerekce': 'Boş kümede eleman yoktur.', 'zorluk': 1},
                {'ifade': 'Boş kümenin sonsuz elemanı vardır.', 'dogru': False, 'gerekce': 'Boş kümede eleman yoktur.', 'zorluk': 1},
                {'ifade': 'Yukarıdaki ifade her zaman doğrudur.', 'dogru': True, 'gerekce': 'Bu ifade her zaman doğrudur.', 'zorluk': 1},
            ]), {}
        truth = 'sonsuz' not in prompt
        return json.dumps({'dogru': truth, 'emin': True, 'gerekce': 'Boş kümenin hiçbir elemanı yoktur.'}), {}


class PipelineTest(unittest.TestCase):
    def test_resume_and_independent_validation(self):
        source = {'key': 'c:one', 'source': 'data/concepts/MAT_concepts.json', 'concept_id': 'one', 'konu': 'Kümeler', 'content': {'term': 'Boş küme'}}
        client = FakeClient()
        with tempfile.TemporaryDirectory() as directory, patch('rapid_tf_pipeline.runner.sources', return_value=[source]):
            output = Path(directory)
            records = run(client, 'MAT', 2, output=output)
            self.assertEqual([r['dogru'] for r in records], [True, False])
            self.assertTrue(all(r['concept_id'] == 'one' for r in records))
            self.assertEqual(len(client.calls), 3)
            self.assertNotIn('Boş kümede eleman yoktur.', client.calls[1][1])
            (output / 'MAT.json').unlink()
            self.assertEqual(run(client, 'MAT', 2, output=output), records)
            self.assertEqual(len(client.calls), 3)
            self.assertEqual(json.loads((output / 'MAT.json').read_text()), records)

    def test_quality_filters(self):
        base = {'ifade': 'Boş küme eleman içermez.', 'gerekce': 'Boş kümenin elemanı yoktur.', 'dogru': True, 'zorluk': 1}
        self.assertTrue(valid(base, [], True))
        for text in ('Yukarıdaki küme eleman içermez.', 'Minecraft içinde küme eleman içermez.', 'İki sayının toplamı 2+2=4 olur.'):
            self.assertFalse(valid(dict(base, ifade=text), [], True))
        self.assertFalse(valid(base, [base], True))

    def test_rejects_disagreement(self):
        class Disagree(FakeClient):
            def chat_completion(self, messages, model, **kwargs):
                if model == 'gemma-4-31b':
                    return json.dumps([{'ifade': 'Boş küme eleman içermez.', 'dogru': False, 'gerekce': 'Boş kümenin elemanı yoktur.', 'zorluk': 1}]), {}
                return json.dumps({'dogru': True, 'emin': True, 'gerekce': 'Boş kümede eleman yoktur.'}), {}
        source = {'key': 'c:one', 'source': 'test', 'concept_id': 'one', 'konu': 'Kümeler', 'content': {}}
        with tempfile.TemporaryDirectory() as directory, patch('rapid_tf_pipeline.runner.sources', return_value=[source]):
            self.assertEqual(run(Disagree(), 'MAT', 2, output=Path(directory)), [])


if __name__ == '__main__':
    unittest.main()
