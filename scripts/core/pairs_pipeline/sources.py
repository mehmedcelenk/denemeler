"""Read-only source material and Turkish-aware matching."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
BRANDS = re.compile(r'\b(?:valorant|minecraft|league of legends|counter.strike|cs:go|lol)\b', re.I)
GENERIC = {'ankara', 'istanbul', 'izmir', 'türkiye', 'şehir', 'ülke', 'insan', 'zaman', 'yol', 'su'}


def tr_lower(text):
    return text.translate(str.maketrans({'I': 'ı', 'İ': 'i'})).lower()


def load_sources(domain):
    concepts = json.loads((ROOT / 'data' / 'concepts' / f'{domain}_concepts.json').read_text(encoding='utf-8'))
    questions = json.loads((ROOT / 'data' / 'subjects' / f'{domain}.json').read_text(encoding='utf-8'))
    return concepts, questions


def pattern_for(term):
    if not isinstance(term, str) or not 2 <= len(term) <= 70 or term != term.strip():
        return None
    if not re.fullmatch(r'[^\W_]+(?:[ -][^\W_]+)*', term) or tr_lower(term) in GENERIC:
        return None
    return r'(?<!\w)' + re.escape(tr_lower(term)).replace(r'\ ', ' ') + r"(?:['’]?\w{0,5})(?!\w)"


def matches(term, text):
    pattern = pattern_for(term)
    return bool(pattern and isinstance(text, str) and re.search(pattern, tr_lower(text)))


def question_text(question):
    parts = [question.get('soru', '')]
    for key in ('secenekler', 'secenekler_xray'):
        value = question.get(key, {})
        if isinstance(value, dict):
            parts.extend(str(v) for v in value.values())
    return ' '.join(str(part) for part in parts)


def evidence(term, concepts, questions):
    pattern = pattern_for(term)
    if not pattern:
        return None
    matched = [q for q in questions if matches(term, question_text(q)) and 'id' in q]
    if not matched:
        return None
    ids = [c['id'] for c in concepts if isinstance(c.get('id'), str) and any(
        matches(term, c.get(key)) for key in ('term', 'tanim')
    )]
    return pattern, ids, [str(q['id']) for q in matched[:3]]
