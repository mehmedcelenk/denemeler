"""Keşif sınırını ağ ve veri dosyası yazımı olmadan doğrular."""
import json
import sys
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'scripts' / 'core'))
from concept_pipeline import discover


class DiscoverTests(unittest.TestCase):
    def test_existing_concepts_collects_surface_and_term_without_html(self):
        question = {'soru_xray': '<span class="concept-word" data-note="Kök">kökler</span>',
                    'secenekler_xray': {'A': '<span class="vocab-word concept-word">kökler</span>'}}
        self.assertEqual(discover.existing_concepts(question), ['Kök', 'kökler'])

    def test_validates_each_concept_and_actual_match(self):
        questions = [{'soru': 'Denklem nedir?', 'secenekler': {'A': 'Kök'}}]
        valid = {'term': 'denklem', 'pattern': 'denklem', 'tanim': 'Eşitliktir.\n💡 İpucu: İki tarafı karşılaştır.', 'aliases': []}
        self.assertTrue(discover.valid_concept(valid, questions))
        for changes in ({'pattern': '['}, {'pattern': 'hayalet'}, {'term': 'bir'},
                        {'pattern': 'nedir|bir', 'term': 'örnek', 'aliases': None},
                        {'pattern': 'ne', 'term': 'örnek'}):
            self.assertFalse(discover.valid_concept({**valid, **changes}, questions))

    def test_rejects_unsafe_alternatives_and_requires_hint(self):
        questions = [{'soru': 'Yaş 30 ve % 25; 90° denklem.', 'secenekler': {}}]
        concept = {'term': 'denklem', 'pattern': r'\bdenklem\b',
                   'tanim': 'Eşitliktir.\n💡 İpucu: İki tarafı karşılaştır.', 'aliases': []}
        self.assertTrue(discover.valid_concept(concept, questions))
        for pattern in (r'\bdenklem\b|%\s*\d+', r'\bdenklem\b|\d+\s*°',
                        r'yaş(ı|ları)?', r'\d+', r'\bdenklem\b|\W+'):
            self.assertFalse(discover.valid_concept({**concept, 'pattern': pattern}, questions), pattern)
        self.assertFalse(discover.valid_concept({**concept, 'tanim': 'Eşitliktir.'}, questions))
        self.assertEqual(discover.normalize_definition('Tanım. 💡 Sınav Şifresi: Hatırla'),
                         'Tanım.\n💡 İpucu: Hatırla')
        self.assertFalse(discover.valid_concept({**concept, 'pattern': r'\bdenklem\b'},
                                               [{'soru': '123', 'secenekler': {}}]))

    def test_failed_batch_is_retryable_and_valid_concepts_are_saved(self):
        questions = [{'id': i, 'soru': 'Denklem nedir?', 'secenekler': {'A': 'Kök'},
                      'soru_xray': '<span class="concept-word">Kök</span>'} for i in range(13)]
        path = Path('/virtual/MAT.json')
        valid = {'term': 'denklem', 'pattern': 'denklem', 'tanim': 'Eşitliktir. 💡 Hile: İki tarafı karşılaştır.', 'aliases': []}
        saved = {}
        def fetch(batch):
            chunk = batch[1]
            self.assertEqual(set(chunk[0]), {'id', 'soru', 'secenekler', 'mevcut_kavramlar'})
            if chunk[0]['id'] == 12:
                raise ValueError('yanıt hatası')
            return [valid, {**valid, 'term': 'hayalet', 'pattern': 'hayalet'}]
        def save(path, data):
            saved[path] = json.loads(json.dumps(data))
        with patch.object(discover, 'read_catalogs', return_value={}), \
             patch.object(discover, 'subject_files', return_value=[path]), \
             patch.object(Path, 'read_text', return_value=json.dumps(questions)), \
             patch.object(Path, 'exists', return_value=False), \
             patch.object(discover, 'fetch', side_effect=fetch), \
             patch.object(discover, 'save_json', side_effect=save):
            discover.run('MAT', 2, False)
        self.assertEqual(len(saved[discover.STATE]['completed_batches']), 1)
        self.assertEqual([c['term'] for c in saved[discover.CONCEPTS / 'MAT_concepts.json']], ['denklem'])
        self.assertIn('\n💡 İpucu: ', saved[discover.CONCEPTS / 'MAT_concepts.json'][0]['tanim'])


if __name__ == '__main__':
    unittest.main()
