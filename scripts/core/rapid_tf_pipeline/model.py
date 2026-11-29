"""Sequential EVREN calls and strict JSON extraction."""
import json
import time

GENERATOR = 'gemma-4-31b'
VALIDATOR = 'qwen3.8-flash-next'


def extract(text):
    text = text.strip()
    if text.startswith('```'):
        text = text.split('\n', 1)[1].rsplit('```', 1)[0].strip()
    return json.loads(text)


def call(client, model, prompt):
    for attempt in range(5):
        try:
            content, _ = client.chat_completion([{'role': 'user', 'content': prompt}], model=model, temperature=0.1, thinking=False)
            return extract(content)
        except RuntimeError as exc:
            if not any(token in str(exc) for token in ('429', '503', 'hız sınırı')) or attempt == 4:
                raise
            time.sleep(min(5 * 2 ** attempt, 60))
    raise RuntimeError('EVREN yeniden denemeleri tükendi')


def generate(client, source, subject, numeric):
    prompt = ('AÖL hızlı doğru yanlış kartları üret. Yalnız JSON dizisi döndür: '
              '[{"ifade":"tek bağımsız kısa cümle.","dogru":true,"gerekce":"tek kısa doğru açıklama.","zorluk":1}]. '
              'Bir doğru, bir yanlış üret. Soru ise doğru şıktan doğru, güvenle yanlışlanabilir çeldiriciden yanlış yargı üret; '
              'kavram ise tanımdan doğru ve güvenle yanlışlanabilir yanlış yargı üret. Kaynağa sadık kal, emin değilsen boş dizi ver. '
              'Soruya, görsele veya seçeneklere atıf yapma; marka veya oyun adı kullanma. '
              + ('Hesap gerektirmeyen kavramsal yargı seç. ' if numeric else 'Sözel bilgiye dayalı açık yargı seç. ')
              + f'Ders: {subject}. Kaynak: {json.dumps(source["content"], ensure_ascii=False)}')
    value = call(client, GENERATOR, prompt)
    return value if isinstance(value, list) else []


def verify(client, candidate, subject):
    # Deliberately omit generator label and explanation to avoid anchoring.
    prompt = ('İfadeyi bağımsız değerlendir. Yalnız JSON nesnesi döndür: '
              '{"dogru":true,"emin":true,"gerekce":"tek kısa cümle"}. '
              'Kesin değilse emin false kullan. Açıklama gerçek durumu belirtmeli. '
              f'Ders: {subject}. İfade: {candidate["ifade"]}')
    result = call(client, VALIDATOR, prompt)
    return result if isinstance(result, dict) else {}
