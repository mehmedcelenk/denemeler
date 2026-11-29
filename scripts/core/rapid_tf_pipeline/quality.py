"""Conservative structural and duplicate checks for generated statements."""
import re
from difflib import SequenceMatcher

FORBIDDEN = re.compile(r'\b(?:valorant|minecraft|league of legends|counter[ -]strike|lol|cs(?:2|go)?)\b|yukarıdaki|aşağıdaki|aşağıdakilerden|yukarıda|şekilde|tabloda|hangisi|kaçtır', re.I)


def normalized(text):
    return ' '.join(re.findall(r'\w+', text.lower(), re.UNICODE))


def valid(candidate, existing, numeric):
    if not isinstance(candidate, dict):
        return False
    statement, reason = candidate.get('ifade'), candidate.get('gerekce')
    if not isinstance(statement, str) or not isinstance(reason, str):
        return False
    if not (10 <= len(statement.strip()) <= 180 and 10 <= len(reason.strip()) <= 200):
        return False
    if any(FORBIDDEN.search(x) for x in (statement, reason)):
        return False
    if any('\n' in x or '?' in x or len(re.findall(r'[.!;]', x.rstrip('.!'))) for x in (statement, reason)):
        return False
    if type(candidate.get('dogru')) is not bool or type(candidate.get('zorluk')) is not int or candidate['zorluk'] not in (1, 2, 3):
        return False
    if numeric and re.search(r'\d\s*[+*/=×÷−-]\s*\d', statement):
        return False
    key = normalized(statement)
    return not any(SequenceMatcher(None, key, normalized(x['ifade'])).ratio() >= 0.82 for x in existing)
