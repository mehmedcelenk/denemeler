"""Kanonik alan havuzlarını soru röntgenlerine uygular."""
import html
import json
from .catalog import groups, read_catalogs, save_json
from .domains import CROSS_DOMAIN_READS, domain_for, subject_files
from .html_tools import compile_matchers, refresh, transform


def run(subject, workers, dry_run):
    del workers
    pools = {}
    for group in groups(read_catalogs()):
        # Henüz dedupe çalıştırılmadıysa da tek ve deterministik bir kayıt kullan.
        pools.setdefault(group[0][2], []).append(group[0][1])
    total_questions = total_subjects = total_new = total_updated = 0
    for path in subject_files(subject):
        domain = domain_for(path.stem)
        domains = (domain,) + CROSS_DOMAIN_READS.get(domain, ())
        matchers = compile_matchers([c for d in domains for c in pools.get(d, [])])
        questions = json.loads(path.read_text(encoding='utf-8'))
        changed = new_questions = updated_questions = 0
        for q in questions:
            before_fields = (q.get('soru_xray'), q.get('secenekler_xray'))
            before = json.dumps(before_fields, ensure_ascii=False)
            had_new = had_refresh = False
            stem = q.get('soru') or ''
            original = q.get('soru_xray') or html.escape(stem, quote=False)
            refreshed = refresh(original, matchers)
            result = transform(original, stem, matchers, stem=stem)
            had_refresh |= refreshed != original and result != original
            had_new |= result.count('concept-word') > refreshed.count('concept-word')
            if result != original:
                q['soru_xray'] = result
            options = q.get('secenekler') or {}
            xrays = dict(q.get('secenekler_xray') or {})
            for key, plain in options.items():
                original = xrays.get(key) or html.escape(plain, quote=False)
                refreshed = refresh(original, matchers)
                result = transform(original, plain, matchers, option=True, stem=stem)
                had_refresh |= refreshed != original and result != original
                had_new |= result.count('concept-word') > refreshed.count('concept-word')
                if result != original:
                    xrays[key] = result
            if xrays != (q.get('secenekler_xray') or {}):
                q['secenekler_xray'] = xrays
            after = json.dumps((q.get('soru_xray'), q.get('secenekler_xray')), ensure_ascii=False)
            if before != after:
                changed += 1
                if had_new:
                    new_questions += 1
                if had_refresh:
                    updated_questions += 1
        if changed:
            total_subjects += 1
            total_questions += changed
            total_new += new_questions
            total_updated += updated_questions
            print(f'{path.stem}: {changed} soru')
            if not dry_run:
                save_json(path, questions)
    print(f'Değişecek ders: {total_subjects}, soru: {total_questions}; yeni balonlu soru: {total_new}, balonu güncellenen/temizlenen soru: {total_updated}')
