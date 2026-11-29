"""Ders haritası, aday üretimi ve bağımsız kayıt doğrulaması."""
import json
import logging
from difflib import SequenceMatcher

from .evren import MODELS, request
from .storage import ROOT, read, write
from .validation import normalized, validate

logger = logging.getLogger(__name__)

PILOT = {
    'MAT': 'lise geometri, trigonometri ve olasılık',
    'FIZ': 'lise fizik',
    'TDE': 'sert ünsüzler, ünlü ve ünsüz uyumları',
    'TAR': 'tarih sıralamaları ve ezber teknikleri',
}


def near_duplicate(item, existing):
    for old in existing:
        if old['seviye'] != item['seviye']:
            continue
        name = SequenceMatcher(None, normalized(old['ad']), normalized(item['ad'])).ratio()
        expression = SequenceMatcher(None, normalized(old['ifade']), normalized(item['ifade'])).ratio()
        if name >= 0.9 and expression >= 0.9:
            return True
    return False


def save(path, value, dry):
    if not dry:
        write(path, value)


def run_subject(client, subject, limit, pilot, dry):
    catalog_path = ROOT / f'{subject}_formulas.json'
    map_path = ROOT / '_curriculum_map' / f'{subject}.json'
    state_path = ROOT / '_state' / f'{subject}.json'
    report_path = ROOT / '_coverage' / f'{subject}.json'
    scope = PILOT.get(subject, subject) if pilot else subject
    scope_id = f'pilot:{scope}' if pilot else 'full'
    state = read(state_path, {'scope': scope_id, 'done': [], 'next_index': 0})
    if state.get('scope') != scope_id:
        raise ValueError('Mevcut checkpoint farklı kapsamda; dosyayı koruyarak ayrı çalışma yapın.')
    catalog = read(catalog_path, [])
    curriculum = read(map_path, None)
    if curriculum is None:
        curriculum = request(client, MODELS[0],
            f'{subject} için {scope} kapsamındaki müfredatı sınıf ve konu düzeyinde listele. '
            'Yalnız JSON dizisi döndür: [{"seviye":"lise","sinif":"9", "konu":"..."}]. '
            'seviye sadece ilkokul, ortaokul, lise veya yks olsun; aynı konu bir kez geçsin.')
        if not isinstance(curriculum, list) or not curriculum:
            raise ValueError('Müfredat haritası boş veya geçersiz.')
        if any(not isinstance(t, dict) or t.get('seviye') not in ('ilkokul', 'ortaokul', 'lise', 'yks')
               or not isinstance(t.get('konu'), str) or not t['konu'].strip()
               or not isinstance(t.get('sinif'), str) or not t['sinif'].strip() for t in curriculum):
            raise ValueError('Müfredat haritası alanları geçersiz.')
        save(map_path, curriculum, dry)
    incomplete = state.setdefault('incomplete_topics', {})
    added = 0
    for topic in curriculum:
        key = f"{topic['seviye']}|{topic['konu']}"
        if key in state['done']:
            continue
        if limit is not None and added >= limit:
            break
        rejected = 0
        while limit is None or added < limit:
            index = state['next_index']
            producer = MODELS[index % 2]
            names = [c['ad'] for c in catalog if c['konu'] == topic['konu'] and c['seviye'] == topic['seviye']]
            prompt = (f"{subject}, {topic['seviye']}, {topic['konu']} için henüz listelenmemiş "
                      'tek bir doğru formül, kural veya ezber tekniği üret. '
                      'JSON nesnesi döndür: {"kayit": {...}}; konu tükendiyse {"kayit": null}. '
                      'Alanlar: konu, ad, tip (formul/kural/ezber_teknigi), ifade, '
                      'degiskenler (metin dizisi), ne_zaman_kullanilir, nasil_bulunur, ipucu, ornek. '
                      f"konu tam olarak {topic['konu']} olmalı. Formülde ifade KaTeX LaTeX olsun; "
                      'sayisal_kontroller alanında [{"sol":"2*3", "sag":"6"}] gibi '
                      'formüle bağlı gerçek aritmetik örnekler ver. Marka veya oyun adı kullanma. '
                      'Bu konuda zaten üretilmiş adlar (bunları tekrarlama): ' + json.dumps(names, ensure_ascii=False))
            response = request(client, producer, prompt)
            if not isinstance(response, dict) or 'kayit' not in response:
                raise ValueError('Aday yanıtında kayit alanı gerekli.')
            raw = response['kayit']
            if raw is None:
                state['done'].append(key)
                incomplete.pop(key, None)
                save(state_path, state, dry)
                break
            accepted = False
            item = validate(raw, subject, topic['seviye'], topic['konu'])
            reason = 'yerel şema, LaTeX veya sayısal doğrulama başarısız'
            if item and near_duplicate(item, catalog):
                reason = 'mevcut kayıtla ad ve ifade bakımından tekrar'
            elif item:
                verdict = request(client, MODELS[1 - index % 2],
                    'Bu kaydı bağımsız ve titizlikle denetle: bilimsel doğruluk, örnek, '
                    'seviye, LaTeX ve ezber tekniğinin güvenilirliği. Sayısal örneklerin '
                    'formülle gerçekten ilişkili olduğunu da kontrol et. Yalnız JSON döndür: '
                    '{"dogru":true veya false,"gerekce":"..."}. Kayıt: '
                    + json.dumps(raw, ensure_ascii=False))
                reason = ('bağımsız doğrulayıcı: ' + str(verdict.get('gerekce', 'gerekçe yok'))
                          if isinstance(verdict, dict) else 'bağımsız doğrulayıcı yanıtı geçersiz')
                if isinstance(verdict, dict) and verdict.get('dogru') is True and isinstance(verdict.get('gerekce'), str) and verdict['gerekce'].strip():
                    accepted = True
                    catalog.append(item)
                    added += 1
                    save(catalog_path, catalog, dry)
            state['next_index'] += 1
            save(state_path, state, dry)
            rejected = 0 if accepted else rejected + 1
            if not accepted:
                logger.warning('%s: aday reddedildi (%s/5): %s', key, rejected, reason)
            if rejected >= 5:
                incomplete[key] = 'Art arda beş aday reddedildi; konu tamamlanmadı.'
                save(state_path, state, dry)
                break
        if limit is not None and added >= limit:
            break
    report = {'subject': subject, 'konu_sayisi': len(curriculum), 'kayit_sayisi': len(catalog),
              'bos_konular': [t for t in curriculum if not any(
                  c['seviye'] == t['seviye'] and c['konu'] == t['konu'] for c in catalog)],
              'tamamlanan_konular': len(state['done']),
              'incomplete_topics': dict(incomplete)}
    save(report_path, report, dry)
    return report
