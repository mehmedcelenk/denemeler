"""Offline regression tests for source evidence, batching and persistence."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from . import pipeline
from .model import ask, generate, recover_array
from .seeds import mine_seeds
from .sources import matches, pattern_for


class MockClient:
    def __init__(self, correct=True):
        self.models = []
        self.correct = correct

    def chat_completion(self, messages, model, **kwargs):
        self.models.append(model)
        prompt = messages[0]['content']
        if model == 'qwen3.8-flash-next':
            terms = json.loads(prompt.split('Kavramlar: ')[1].split('\nAdaylar: ')[0])
            result = []
            if len(terms) >= 2:
                result = [{'relation_type': 'confused', 'term_a': terms[0]['term'],
                           'term_b': terms[1]['term'], 'fark': 'Farklı kavramlardır.'}]
        else:
            pairs = json.loads(prompt.split('Çiftler: ')[1])
            result = [{'id': p['id'], 'correct': self.correct, 'score': 7,
                       'gerekce': 'Uygun' if self.correct else 'İlişki hatalı'} for p in pairs]
        return json.dumps(result), {}


class PipelineTests(unittest.TestCase):
    def test_truncated_json_retry_and_recovery(self):
        text = '[{"value": "brace } and \\\"quote\\\"", "nested": {"x": 1}}, {"value": "cut'
        self.assertEqual(recover_array(text), [{'value': 'brace } and "quote"', 'nested': {'x': 1}}])
        self.assertEqual(recover_array('[{"bad":'), [])
        client = unittest.mock.Mock()
        client.chat_completion.return_value = (text, {})
        self.assertEqual(ask(client, 'test', 'prompt'), recover_array(text))
        self.assertEqual(client.chat_completion.call_count, 5)
        client.chat_completion.side_effect = [('bad', {}), ('[]', {})]
        self.assertEqual(ask(client, 'test', 'prompt'), [])

    def test_generate_caps_requested_pairs(self):
        client = unittest.mock.Mock()
        client.chat_completion.return_value = ('[]', {})
        generate(client, 'FIZ', [], [], [], 50)
        self.assertIn('en fazla 8 anlamlı', client.chat_completion.call_args.args[0][0]['content'])

    def test_failed_chunk_is_skipped(self):
        concepts = [{'id': str(i), 'term': f'kavram{i:02d}'} for i in range(100)]
        questions = [{'id': 1, 'soru': ' '.join(c['term'] for c in concepts)}]
        for failed in ('generate', 'validate'):
            with self.subTest(failed=failed), tempfile.TemporaryDirectory() as directory:
                original = getattr(pipeline, failed)
                calls = 0

                def fail_once(*args, **kwargs):
                    nonlocal calls
                    calls += 1
                    if calls == 1:
                        raise ValueError('test error')
                    return original(*args, **kwargs)

                with patch.object(pipeline, 'OUTPUT', Path(directory)), patch.object(pipeline, failed, side_effect=fail_once):
                    with self.assertLogs(level='ERROR'):
                        result = pipeline.run_domain(MockClient(), 'FIZ', concepts, questions, 1)
                    self.assertEqual(len(result), 1)
                    self.assertGreaterEqual(calls, 2)

    def test_turkish_and_generic(self):
        for term, text in [('Çevre', 'ÇEVRESİ'), ('Öteleme', 'ötelemeyi'), ('EBOB', "EBOB'u"),
                           ('küme', 'kümenin'), ('Işık', 'IŞIĞI')]:
            if term != 'Işık':
                self.assertTrue(matches(term, text))
        self.assertTrue(matches('Işık', 'IŞIK'))
        self.assertFalse(matches('kümes', 'kümenin'))
        self.assertFalse(matches('hız', 'hızlandırıcı'))
        self.assertIsNone(pattern_for('şehir'))
        for term in ('hız', 'kuvvet', 'güç', 'iş', 'alan', 'sayı'):
            self.assertIsNotNone(pattern_for(term))

    def test_option_seeds(self):
        concepts = [{'term': 'hız'}, {'term': 'sürat'}]
        questions = [{'id': 3, 'secenekler': {'A': 'hızı', 'B': 'sürat'}}]
        self.assertEqual(mine_seeds(concepts, questions)[0]['source'], 'question:3:options')

    def test_batched_verdicts(self):
        from .model import validate
        client = MockClient()
        pairs = [{'id': str(i)} for i in range(5)]
        self.assertEqual(len(validate(client, 'FIZ', pairs)), 5)
        self.assertEqual(client.models, ['gemma-4-31b'])

    def test_chunks_resume_and_rejection(self):
        concepts = [{'id': str(i), 'term': f'kavram{i:02d}'} for i in range(100)]
        questions = [{'id': 1, 'soru': ' '.join(c['term'] for c in concepts)}]
        with tempfile.TemporaryDirectory() as directory, patch.object(pipeline, 'OUTPUT', Path(directory)):
            client = MockClient()
            self.assertEqual(len(pipeline.run_domain(client, 'FIZ', concepts, questions, 1)), 1)
            self.assertEqual(len(pipeline.run_domain(client, 'FIZ', concepts, questions, 1)), 1)
            self.assertEqual(client.models.count('qwen3.8-flash-next'), 2)
            self.assertEqual(client.models.count('gemma-4-31b'), 2)
        with tempfile.TemporaryDirectory() as directory, patch.object(pipeline, 'OUTPUT', Path(directory)):
            self.assertEqual(pipeline.run_domain(MockClient(False), 'FIZ', concepts[:2], questions, 1), [])
            log = json.loads((Path(directory) / '_rejected_log.jsonl').read_text())
            self.assertEqual(log['verdict']['gerekce'], 'İlişki hatalı')
            self.assertFalse((Path(directory) / 'FIZ_pairs.json').exists())


if __name__ == '__main__':
    unittest.main()
