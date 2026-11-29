"""Kayıt şeması, güvenli sayısal örnekler ve KaTeX kontrolleri."""
import ast
import hashlib
import json
import operator
from pathlib import Path
import re
import subprocess
import unicodedata

ROOT = Path(__file__).resolve().parents[3]
FIELDS = ('konu', 'ad', 'ifade', 'ne_zaman_kullanilir', 'nasil_bulunur', 'ornek')
KINDS = {'formul', 'kural', 'ezber_teknigi'}
LEVELS = {'ilkokul', 'ortaokul', 'lise', 'yks'}
BANNED = re.compile(r'(?i)\b(valorant|minecraft|league of legends|counter[ -]strike|lol|cs(?:go|2)?)\b')
OPS = {ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
       ast.Div: operator.truediv, ast.Pow: operator.pow, ast.USub: operator.neg}


def number(expr):
    """Yalnız aritmetik sabitleri değerlendir; üretilen kodu çalıştırma."""
    def visit(node):
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            if abs(node.value) > 1000000:
                raise ValueError('büyük sayı')
            return node.value
        if isinstance(node, ast.UnaryOp) and type(node.op) in OPS:
            return OPS[type(node.op)](visit(node.operand))
        if isinstance(node, ast.BinOp) and type(node.op) in OPS:
            left, right = visit(node.left), visit(node.right)
            if isinstance(node.op, ast.Pow) and abs(right) > 10:
                raise ValueError('büyük üs')
            return OPS[type(node.op)](left, right)
        raise ValueError('geçersiz ifade')
    if not isinstance(expr, str) or len(expr) > 100:
        raise ValueError('geçersiz örnek')
    return visit(ast.parse(expr, mode='eval').body)


def normalized(text):
    text = text.casefold().replace('ı', 'i')
    return re.sub(r'[^a-z0-9]+', '', unicodedata.normalize('NFKD', text).encode('ascii', 'ignore').decode())


def validate(raw, subject, level, topic):
    if not isinstance(raw, dict) or any(not isinstance(raw.get(k), str) or not raw[k].strip() for k in FIELDS):
        return None
    if raw.get('tip') not in KINDS or level not in LEVELS or raw['konu'].strip() != topic:
        return None
    if not isinstance(raw.get('ipucu'), str) or not isinstance(raw.get('degiskenler'), list):
        return None
    if any(not isinstance(x, str) or not x.strip() for x in raw['degiskenler']):
        return None
    if BANNED.search(json.dumps(raw, ensure_ascii=False)):
        return None
    if any(len(raw[k]) > 350 or '\n' in raw[k] for k in FIELDS + ('ipucu',)):
        return None
    if raw['tip'] == 'formul':
        result = subprocess.run(['node', str(Path(__file__).with_name('katex_check.cjs'))],
                                input=json.dumps(raw['ifade']), text=True, capture_output=True, cwd=ROOT)
        if result.returncode:
            return None
        cases = raw.get('sayisal_kontroller')
        if not isinstance(cases, list) or not cases:
            return None
        try:
            if any(not isinstance(c, dict) or abs(number(c['sol']) - number(c['sag'])) > 1e-8 for c in cases):
                return None
        except (ValueError, SyntaxError, KeyError, TypeError, ZeroDivisionError, OverflowError):
            return None
    key = '|'.join((subject, level, normalized(raw['ad']), normalized(raw['ifade'])))
    item = {k: raw[k].strip() for k in FIELDS + ('ipucu',)}
    item.update(id=hashlib.sha256(key.encode()).hexdigest()[:20], subject=subject,
                seviye=level, tip=raw['tip'], degiskenler=[x.strip() for x in raw['degiskenler']],
                kaynak='EVREN-çift-doğrulama')
    return item
