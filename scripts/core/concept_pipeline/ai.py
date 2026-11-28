"""EVREN yanıtını ayrıştırma ve model geri dönüşü."""
import json
import re
from evren_client import EvrenClient

STYLE = ('Tanımları doğal Türkçeyle, sıfır önkoşulla kısa, öz, net ve kolay 1-2 cümle yaz; alt satırda kısa bir \n💡 İpucu: ekle. '
         'TYT-AYT ve AOİHL kültür '
         'alanlarında TYT-AYT müfredatının sınav odaklı özünü, diğer alanlarda '
         'standart Türkçe alan literatürünü kullan; dönem kitabına bağlanma.')


def extract_json_object(raw):
    start = raw.find('{')
    if start < 0:
        return None
    try:
        value, _ = json.JSONDecoder().raw_decode(raw[start:])
        return value if isinstance(value, dict) else None
    except json.JSONDecodeError:
        return None


def ask(prompt):
    errors = []
    for model in ('glm-5.3', 'deepseek-v4.1-flash', 'qwen3.8-flash-next'):
        try:
            content, _ = EvrenClient().chat_completion(
                messages=[{'role': 'system', 'content': STYLE}, {'role': 'user', 'content': prompt}],
                model=model, temperature=0.1, max_tokens=4096, thinking=False)
            result = extract_json_object(content)
            if result is not None:
                return result
            errors.append(f'{model}: geçersiz JSON')
        except Exception as exc:
            errors.append(f'{model}: {exc}')
    raise RuntimeError('EVREN yanıtı alınamadı: ' + '; '.join(errors))
