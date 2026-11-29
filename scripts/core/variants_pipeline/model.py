"""Independent template generation and review via EVREN."""
import json
import time

GENERATOR = 'deepseek-v4.1-flash'
REVIEWER = 'qwen3.8-flash-next'


def extract_json(content):
    """Find a complete JSON object even when the model wraps it in prose."""
    if not isinstance(content, str) or not content.strip():
        raise ValueError('Model yanıtı boş')
    decoder = json.JSONDecoder()
    for index, char in enumerate(content):
        if char == '{':
            try:
                result, _ = decoder.raw_decode(content, index)
            except json.JSONDecodeError:
                continue
            if isinstance(result, dict):
                return result
    raise ValueError('Model yanıtında geçerli JSON nesnesi yok')


def request_json(client, model, prompt):
    for attempt in range(2):
        try:
            content, _ = client.chat_completion([{'role': 'user', 'content': prompt}],
                                                model=model,
                                                temperature=0.1, response_format={'type': 'json_object'})
            return extract_json(content)
        except Exception:
            if attempt == 1:
                raise
            time.sleep(1)
    raise RuntimeError('EVREN tekrar denemeleri tükendi')


def generate(client, question):
    prompt = '''Bu çıkmış soru için yalnız JSON döndür. Şablonlanamıyorsa {"atla":"neden"} döndür.
Alanlar: sablon_metin, temali_metin, tema, parametre_araliklari, orijinal_parametreler,
cozum_python, cevap_bicimi (tam_sayi, kesir, kume veya bool), siklar_kurali (en az 3 ifade), kisitlar.
Parametre tanımı: tam sayı için [alt, üst] veya {"tip":"int","aralik":[alt,üst]};
koleksiyon için {"tip":"int_list" veya "int_set","aralik":[alt,üst],"boyut":[en az,en çok]}.
Orijinal koleksiyon parametrelerini JSON sayı dizisi olarak ver. Metinlerde {isim} yer tutucuları kullan.
İki metin aynı matematiksel soruyu sormalı. Genel spor veya oyun türü kullan; marka adı kullanma.
İfadeler sadece Python ifade sözdizimidir: + - * / // % **, | & - ^, karşılaştırma, in,
koşullu ifade, sınırlı liste/küme/üreteç kapsamaları. İzinli çıplak fonksiyon adları:
set, frozenset, len, sorted, range, min, max, sum, comb, factorial, gcd, lcm.
cozum_python ve her kural tek satır saf ifade olmalı: örnek "a+b"; return, atama,
içe aktarma, özellik erişimi, indisleme ve başka fonksiyon kullanma.
Örnek (uydurma): A ve B kümelerinin ortak eleman sayısı için metin "A={A}, B={B}; ortak eleman sayısı?",
parametreler {"A":{"tip":"int_set","aralik":[1,10],"boyut":[2,4]},
"B":{"tip":"int_set","aralik":[1,10],"boyut":[2,4]}}, çözüm "len(A & B)";
çeldiriciler örneğin "len(A | B)", "len(A)+len(B)", "len(A-B)" olabilir.
Özgün parametreler ve çözüm doğru şıkkı tam karşılamalı; tüm izinli değerlerde kısıtlar geçerli olmalı.
Soru: ''' + json.dumps(question, ensure_ascii=False)
    return request_json(client, GENERATOR, prompt)


def review(client, question, template):
    prompt = ('Bağımsız matematik denetçisi olarak özgün soru, iki şablon ve çözüm ifadesinin '
              'tüm izinli parametrelerde aynı anlamı taşıdığını, özgün değerlerin doğru cevabı '
              'verdiğini ve çeldiricilerin anlamlı olduğunu incele. Emin değilsen reddet. '
              'Yalnız {"onay": true veya false, "neden": "..."} JSON döndür.\n' +
              json.dumps({'soru': question, 'sablon': template}, ensure_ascii=False))
    result = request_json(client, REVIEWER, prompt)
    return result.get('onay') is True, str(result.get('neden', ''))
