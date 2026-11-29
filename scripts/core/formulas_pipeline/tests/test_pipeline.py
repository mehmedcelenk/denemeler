import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from formulas_pipeline.runner import run_subject
from formulas_pipeline.validation import validate


class FakeClient:
    def __init__(self):
        self.models = []

    def chat_completion(self, messages, model, **kwargs):
        self.models.append(model)
        prompt = messages[0]['content']
        if 'müfredatı' in prompt:
            return '[{"seviye":"lise","sinif":"9","konu":"Ses"}]', {}
        if 'bağımsız' in prompt:
            return '{"dogru":true,"gerekce":"Uygun"}', {}
        return ('{"kayit":{"konu":"Ses","ad":"Kural","tip":"kural",'
                '"ifade":"Bir kural.","degiskenler":[],"ne_zaman_kullanilir":"Gerektiğinde.",'
                '"nasil_bulunur":"Mantıkla.","ipucu":"","ornek":"Örnek."}}'), {}


class PipelineTests(unittest.TestCase):
    def test_dry_run_uses_distinct_models(self):
        client = FakeClient()
        with patch('formulas_pipeline.runner.read', side_effect=lambda path, default: default), \
             patch('formulas_pipeline.runner.write') as write:
            report = run_subject(client, 'TDE', 1, True, True)
        self.assertEqual(report['kayit_sayisi'], 1)
        self.assertNotEqual(client.models[-1], client.models[-2])
        write.assert_not_called()

    def test_rejections_continue_and_prompt_contains_known_names(self):
        topics = [{'seviye': 'lise', 'sinif': '9', 'konu': name} for name in ('İlk', 'Sonraki')]
        existing = {'konu': 'İlk', 'seviye': 'lise', 'ad': 'Bilinen ad', 'ifade': 'Bir kural.'}
        prompts = []
        def read_fixture(path, default):
            if path.name == 'TDE_formulas.json':
                return [existing.copy()]
            if path.parent.name == '_curriculum_map':
                return topics
            return default

        def fake_request(client, model, prompt):
            prompts.append(prompt)
            if 'bağımsız' in prompt:
                return {'dogru': True, 'gerekce': 'Uygun'}
            if 'Sonraki için' in prompt:
                return {'kayit': None}
            return {'kayit': {}}

        with patch('formulas_pipeline.runner.read', side_effect=read_fixture), \
             patch('formulas_pipeline.runner.request', side_effect=fake_request), \
             patch('formulas_pipeline.runner.write') as write, \
             self.assertLogs('formulas_pipeline.runner', level='WARNING') as logs:
            report = run_subject(None, 'TDE', None, True, False)
        self.assertEqual(len(logs.output), 5)
        self.assertIn('lise|İlk', report['incomplete_topics'])
        self.assertEqual(report['tamamlanan_konular'], 1)
        self.assertTrue(any('Sonraki için' in prompt for prompt in prompts))
        self.assertIn(json.dumps(['Bilinen ad'], ensure_ascii=False), prompts[0])
        state = [args.args[1] for args in write.call_args_list if args.args[0].parent.name == '_state'][-1]
        self.assertNotIn('lise|İlk', state['done'])
        self.assertIn('lise|Sonraki', state['done'])

    def test_invalid_formula_is_rejected(self):
        raw = {'konu': 'Ses', 'ad': 'Hatalı', 'tip': 'formul', 'ifade': r'\badcommand',
               'degiskenler': [], 'ne_zaman_kullanilir': 'Bir durumda.', 'nasil_bulunur': 'Mantıkla.',
               'ipucu': '', 'ornek': 'Örnek.', 'sayisal_kontroller': [{'sol': '2+2', 'sag': '5'}]}
        self.assertIsNone(validate(raw, 'TDE', 'lise', 'Ses'))


if __name__ == '__main__':
    unittest.main()
