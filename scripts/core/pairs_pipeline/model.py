"""Serial EVREN calls and strict JSON extraction."""
import json
import re
import time

GENERATOR = 'qwen3.8-flash-next'
VALIDATOR = 'gemma-4-31b'


def recover_array(text):
    """Recover complete objects from the valid prefix of a truncated JSON array."""
    text = text.lstrip()
    if not text.startswith('['):
        return []
    decoder = json.JSONDecoder()
    objects = []
    position = 1
    while True:
        while position < len(text) and text[position].isspace():
            position += 1
        if position >= len(text) or text[position] != '{':
            break
        try:
            item, position = decoder.raw_decode(text, position)
        except json.JSONDecodeError:
            break
        objects.append(item)
        while position < len(text) and text[position].isspace():
            position += 1
        if position >= len(text) or text[position] != ',':
            break
        position += 1
    return objects


def ask(client, model, prompt):
    for attempt in range(5):
        try:
            content, _ = client.chat_completion(
                [{'role': 'user', 'content': prompt}], model=model,
                temperature=0.1, max_tokens=4096, thinking=False,
            )
            text = re.sub(r'^```(?:json)?\s*|\s*```$', '', content.strip(), flags=re.I)
            return json.loads(text)
        except json.JSONDecodeError:
            if attempt == 4:
                recovered = recover_array(text)
                if recovered:
                    return recovered
                raise
        except RuntimeError as error:
            if not any(code in str(error) for code in ('429', '503', 'hız sınırı')) or attempt == 4:
                raise
            time.sleep(min(60, 3 * 2 ** attempt))
    raise RuntimeError('EVREN tekrar denemeleri tükendi')


def generate(client, domain, concepts, questions, seeds, limit):
    limit = min(limit, 8)
    context = [{'id': c.get('id'), 'term': c.get('term'), 'tanim': str(c.get('tanim', ''))[:400]} for c in concepts]
    prompt = (f'{domain} dersi için en fazla {limit} anlamlı kavram çifti öner. '
              'Kanıta dayalı adayları sınıflandır veya ele; gerçekten karıştırılan başka çiftler de ekle. '
              'Terimler verilen kaynaklarda bulunmalı. Genel kelime ve marka kullanma. '
              'Yalnız JSON dizisi döndür: relation_type (confused/opposite/companion), '
              'term_a, term_b, fark (en fazla 140 karakter), ipucu (isteğe bağlı). '
              'Kavramlar: ' + json.dumps(context, ensure_ascii=False) +
              '\nAdaylar: ' + json.dumps(seeds, ensure_ascii=False) +
              '\nSorular: ' + json.dumps(questions, ensure_ascii=False))
    result = ask(client, GENERATOR, prompt)
    if not isinstance(result, list):
        raise ValueError('Üretici JSON dizisi döndürmedi')
    return result


def validate(client, domain, pairs):
    prompt = (f'{domain} sınav içeriği editörü olarak her çifti bağımsız değerlendir. '
              'İlişki ve açıklama doğru, çift sınav için anlamlı mı? '
              'Aynı sırada yalnız JSON dizisi döndür: id, score (0-10 tam sayı), '
              'correct (boolean), gerekce (kısa metin). Çiftler: ' + json.dumps(pairs, ensure_ascii=False))
    result = ask(client, VALIDATOR, prompt)
    if not isinstance(result, list):
        raise ValueError('Doğrulayıcı JSON dizisi döndürmedi')
    by_id = {v['id']: v for v in result if isinstance(v, dict) and isinstance(v.get('id'), str)}
    return [by_id.get(pair['id'], {}) for pair in pairs]


def approved(verdict):
    return (verdict.get('correct') is True and type(verdict.get('score')) is int and
            7 <= verdict['score'] <= 10 and isinstance(verdict.get('gerekce'), str) and bool(verdict['gerekce'].strip()))
