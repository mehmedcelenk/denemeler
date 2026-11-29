"""Strict template validation and deterministic question expansion."""
import random
import re
import string
from .safe_math import calculate
from .parameters import display, normalize_parameters, original_params, sample

BANNED = re.compile(r'valorant|minecraft|league\s*of\s*legends|\blol\b|counter\s*strike|\bcs\b', re.I)


def normalize_labels(template):
    theme, answer = template.get('tema'), template.get('cevap_bicimi')
    original = f'tema={theme!r}, cevap_bicimi={answer!r}'
    if not isinstance(theme, str) or not isinstance(answer, str):
        raise ValueError(f'Tema veya cevap biçimi desteklenmiyor: {original}')
    theme = ' '.join(theme.strip().lower().replace('i\u0307', 'i').replace('_', ' ').split())
    answer_key = ' '.join(answer.strip().lower().replace('i\u0307', 'i').replace('_', ' ').split())
    answers = {'tam sayı': 'tam_sayi', 'tam sayi': 'tam_sayi', 'int': 'tam_sayi',
               'kesir': 'kesir', 'fraction': 'kesir', 'küme': 'kume', 'kume': 'kume',
               'set': 'kume', 'bool': 'bool', 'boolean': 'bool'}
    if (not theme or len(theme) > 80 or not re.fullmatch(r'[^\W\d_]+(?:[ -][^\W\d_]+)*', theme)
            or BANNED.search(theme) or answer_key not in answers):
        raise ValueError(f'Tema veya cevap biçimi desteklenmiyor: {original}')
    template['tema'] = 'duz' if theme in ('düz', 'duz') else theme
    template['cevap_bicimi'] = answers[answer_key]


def validate(template, question):
    ranges = template['parametre_araliklari']
    original = template['orijinal_parametreler']
    if not isinstance(ranges, dict) or not isinstance(original, dict) or not 1 <= len(ranges) <= 6 or set(ranges) != set(original):
        raise ValueError('Parametreler geçersiz')
    ranges, original = normalize_parameters(ranges, original)
    template['parametre_araliklari'], template['orijinal_parametreler'] = ranges, original
    expression = template.get('cozum_python')
    if isinstance(expression, str) and expression.strip().startswith('return '):
        template['cozum_python'] = expression.strip()[7:].strip()
    original = original_params(ranges, original)
    for key in ('sablon_metin', 'temali_metin'):
        text = template[key]
        if not isinstance(text, str) or not text.strip() or BANNED.search(text) or '<' in text or '>' in text:
            raise ValueError('Metin geçersiz')
        parts = list(string.Formatter().parse(text))
        if any(spec or conversion for _, _, spec, conversion in parts):
            raise ValueError('Biçimlendirme talimatı yasak')
        fields = [field for _, field, _, _ in parts if field is not None]
        if set(fields) != set(ranges) or any(field not in ranges for field in fields):
            raise ValueError('Yer tutucular eşleşmiyor')
    normalize_labels(template)
    rules = template['siklar_kurali']
    constraints = template.get('kisitlar', [])
    if not isinstance(rules, list) or not 3 <= len(rules) <= 10 or not isinstance(constraints, list) or len(constraints) > 10:
        raise ValueError('Kural listesi geçersiz')
    if not all(calculate(rule, original) is True for rule in constraints):
        raise ValueError('Orijinal parametreler kısıtları sağlamıyor')
    answer = calculate(template['cozum_python'], original)
    if display(answer) != question['secenekler'][question['dogru_cevap']].strip():
        raise ValueError('Orijinal cevap birebir eşleşmiyor')
    for rule in rules:
        calculate(rule, original)


def expand(template, question, subject, count, seed=20261129):
    ranges = template['parametre_araliklari']
    names = sorted(ranges)
    rng = random.Random(seed + int(question['id']))
    seen, rows = set(), []
    for _ in range(max(1000, count * 200)):
        params = {name: sample(ranges[name], template['orijinal_parametreler'][name], name, rng) for name in names}
        key = tuple(tuple(sorted(value)) if isinstance(value, set) else tuple(value) if isinstance(value, list) else value for value in params.values())
        if key in seen:
            continue
        seen.add(key)
        try:
            if not all(calculate(rule, params) is True for rule in template.get('kisitlar', [])):
                continue
            result = calculate(template['cozum_python'], params)
            wrong = [calculate(rule, params) for rule in template['siklar_kurali']]
            values = list(dict.fromkeys(display(x) for x in wrong if x != result))
            if len(values) < 3:
                continue
            options = [display(result), *values[:3]]
            rng.shuffle(options)
            themed = len(rows) % 2 == 1
            rows.append({'id': f"gen_{question['id']}_{len(rows) + 1}", 'parent_question_id': question['id'],
                         'subject': subject, 'tema': template['tema'].lower() if themed else 'duz',
                         'soru': template['temali_metin' if themed else 'sablon_metin'].format(**{name: display(value) for name, value in params.items()}),
                         'secenekler': dict(zip('ABCD', options)), 'dogru_cevap': 'ABCD'[options.index(display(result))],
                         'varyant_tohumu': seed, 'source': 'evren:' + str(question['id'])})
            if len(rows) == count:
                break
        except (ValueError, TypeError, ZeroDivisionError, OverflowError, TimeoutError):
            continue
    return rows
