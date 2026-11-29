"""Read source catalogs without modifying them."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def sources(subject):
    question_path = ROOT / 'data' / 'subjects' / f'{subject}.json'
    concept_path = ROOT / 'data' / 'concepts' / f'{subject}_concepts.json'
    result = []
    if question_path.exists():
        for q in json.loads(question_path.read_text(encoding='utf-8')):
            if q.get('id') is None or not q.get('soru') or not q.get('secenekler') or not q.get('dogru_cevap') or q.get('sekilli'):
                continue
            result.append({'key': f"q:{q['id']}", 'source': f'data/subjects/{subject}.json',
                           'parent_question_id': str(q['id']), 'konu': ' / '.join(filter(None, [q.get('ana_konu'), q.get('alt_konu')])) or 'Genel',
                           'content': {k: q.get(k) for k in ('soru', 'secenekler', 'dogru_cevap')}})
    if concept_path.exists():
        for c in json.loads(concept_path.read_text(encoding='utf-8')):
            if not all(c.get(k) for k in ('id', 'term', 'tanim')):
                continue
            result.append({'key': f"c:{c['id']}:{c.get('ders', '')}", 'source': f'data/concepts/{subject}_concepts.json',
                           'concept_id': str(c['id']), 'konu': c['term'],
                           'content': {'term': c['term'], 'tanim': c['tanim'], 'ders': c.get('ders')}})
    # Interleave question and concept sources so both kinds are represented.
    questions = [x for x in result if 'parent_question_id' in x]
    concepts = [x for x in result if 'concept_id' in x]
    mixed = []
    for i in range(max(len(questions), len(concepts))):
        for group in (concepts, questions):
            if i < len(group):
                mixed.append(group[i])
    return mixed
