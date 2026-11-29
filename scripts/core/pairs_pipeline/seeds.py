"""Mine question-option and topic evidence for candidate pairs."""
from difflib import SequenceMatcher
from itertools import combinations
from .sources import matches, question_text, tr_lower


def chunks(items, size=50):
    for start in range(0, len(items), size):
        yield items[start:start + size]


def mine_seeds(concepts, questions):
    terms = list(dict.fromkeys(c['term'] for c in concepts if isinstance(c.get('term'), str)))
    seeds = {}
    topics = {term: set() for term in terms}
    for q in questions:
        present = [term for term in terms if matches(term, question_text(q))]
        topic = (q.get('ana_konu'), q.get('alt_konu'))
        if any(topic):
            for term in present:
                topics[term].add(topic)
        options = q.get('secenekler_xray') or q.get('secenekler') or {}
        if not isinstance(options, dict):
            continue
        found = {term: {key for key, value in options.items() if matches(term, str(value))} for term in terms}
        option_terms = [term for term in terms if found[term]]
        for a, b in combinations(option_terms, 2):
            if any(x != y for x in found[a] for y in found[b]):
                seeds[(a, b)] = {'term_a': a, 'term_b': b, 'source': f"question:{q.get('id')}:options"}
    for a, b in combinations(terms, 2):
        if topics[a] & topics[b] and SequenceMatcher(None, tr_lower(a), tr_lower(b)).ratio() >= 0.65:
            seeds.setdefault((a, b), {'term_a': a, 'term_b': b, 'source': 'shared_question_topic'})
    return list(seeds.values())


def relevant_questions(concepts, questions, limit=20):
    terms = [c.get('term') for c in concepts if isinstance(c.get('term'), str)]
    result = []
    for q in questions:
        text = question_text(q)
        if any(matches(term, text) for term in terms):
            result.append({'id': q.get('id'), 'text': text[:800]})
            if len(result) == limit:
                break
    return result
