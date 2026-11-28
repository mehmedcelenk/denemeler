"""Keşfedilen regexlerin her alternatifinde anlamlı metin bulunmasını denetler."""
import re
from re import _constants as c, _parser

LETTERS = 'A-Za-zÇĞİÖŞÜçğıöşü'


def _paths(tokens):
    paths = [('', False)]
    for op, value in tokens:
        parts = [('', False)]
        if op is c.LITERAL:
            char = chr(value)
            parts = [(char if re.fullmatch(f'[{LETTERS}]', char) else '', False)]
        elif op is c.AT and value in (c.AT_BOUNDARY, c.AT_UNI_BOUNDARY):
            parts = [('', True)]
        elif op is c.SUBPATTERN:
            parts = _paths(value[-1])
        elif op is c.BRANCH:
            parts = [part for branch in value[1] for part in _paths(branch)]
        elif op in (c.MAX_REPEAT, c.MIN_REPEAT, c.POSSESSIVE_REPEAT):
            parts = _paths(value[2]) if value[0] else [('', False)]
        paths = [(a + b, x or y) for a, x in paths for b, y in parts]
        if len(paths) > 256:
            raise ValueError('Çok fazla regex alternatifi')
    return paths


def safe_pattern(pattern):
    try:
        paths = _paths(_parser.parse(pattern, re.I))
        if any(not letters or (len(letters) <= 5 and not boundary) for letters, boundary in paths):
            return False
        return True
    except (re.error, OverflowError, ValueError, RecursionError):
        return False
