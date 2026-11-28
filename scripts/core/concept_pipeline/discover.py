"""Soru paketlerinden yeni kavramları keşfeder ve ilerlemeyi saklar."""
import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from html.parser import HTMLParser

from .ai import ask
from .catalog import groups, read_catalogs, save_json
from .domains import CONCEPTS, domain_for, subject_files
from .html_tools import NOISE
from .pattern_safety import safe_pattern

STATE = CONCEPTS / 'concept_pipeline_discover_state.json'
BATCH_SIZE = 12


class ConceptParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.depth = 0
        self.parts = []
        self.terms = set()

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if self.depth and tag.lower() not in {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}:
            self.depth += 1
        elif not self.depth and tag.lower() == 'span' and 'concept-word' in (attributes.get('class') or '').split():
            self.depth = 1
            self.parts = []
            if attributes.get('data-note', '').strip():
                self.terms.add(attributes['data-note'].strip())

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag.lower() not in {'area', 'base', 'br', 'col', 'embed', 'hr', 'img', 'input', 'link', 'meta', 'param', 'source', 'track', 'wbr'}:
            self.handle_endtag(tag)

    def handle_endtag(self, tag):
        if self.depth:
            self.depth -= 1
            if not self.depth:
                surface = ''.join(self.parts).strip()
                if surface:
                    self.terms.add(surface)

    def handle_data(self, data):
        if self.depth:
            self.parts.append(data)


def existing_concepts(question):
    parser = ConceptParser()
    values = [question.get('soru_xray', '')]
    options = question.get('secenekler_xray', {})
    values.extend(options.values() if isinstance(options, dict) else options if isinstance(options, list) else [])
    for value in values:
        if isinstance(value, str):
            parser.feed(value)
            parser.close()
    return sorted(parser.terms)


def fetch(batch):
    domain, questions = batch
    prompt = ('Yalnız soru veya şıklarda gerçekten geçen ve mevcut_kavramlar dışında kalan '
              'öğretici alan kavram, kural, olay ve terimlerini belirle. '
              'Tanımı doğal Türkçeyle, sıfır önkoşulla, kısa, öz, net ve kolay 1-2 cümle yaz; '
              'her zaman alt satırda kısa bir \n💡 İpucu: ekle. '
              'JSON olarak {"concepts":[{"term":"...","pattern":"Python regex",'
              '"aliases":["..."],"tanim":"..."}]} döndür. '
              r'Regex yalnız ilgili kavramı yakalasın; kelime sınırları \b...\b kullan. '
              r'Çok kelimeli kavramları (ör. Ankara Savaşı, Akdeniz İklimi) tek başına şehir/ülke veya genel kelimeyle eşleştirme; '
              r'gündelik eşya veya sıradan sözcükleri kavram olarak alma. '
              r'Tek başına sayı, sembol, derece veya yüzde yakalayan %\s*\d+ ve '
              r'\d+\s*° gibi genel desenler üretme. Alan: ' + domain + '\n' +
              json.dumps(questions, ensure_ascii=False))
    result = ask(prompt)
    if not isinstance(result, dict) or not isinstance(result.get('concepts'), list):
        raise ValueError('EVREN concepts listesi döndürmedi')
    return result['concepts']


def normalize_definition(definition):
    return re.sub(r'\s*💡\s*(?:Hile|Şifre|Sınav Şifresi|İpucu)\s*:\s*',
                  '\n💡 İpucu: ', definition, flags=re.I).strip()


def valid_concept(concept, questions):
    if not isinstance(concept, dict):
        return False
    term, pattern, definition = (concept.get(k) for k in ('term', 'pattern', 'tanim'))
    aliases = concept.get('aliases')
    if (not all(isinstance(x, str) and x.strip() for x in (term, pattern, definition))
            or not isinstance(aliases, list) or not all(isinstance(a, str) for a in aliases)
            or len(term.strip()) < 3 or term.strip().lower() in NOISE
            or not re.search(r'\n💡 İpucu: \S', normalize_definition(definition))
            or not safe_pattern(pattern)):
        return False
    try:
        regex = re.compile(pattern, re.I)
        for question in questions:
            options = question['secenekler']
            texts = [question['soru'], *(options.values() if isinstance(options, dict) else options)]
            for text in texts:
                if isinstance(text, str):
                    for match in regex.finditer(text):
                        surface = match.group().strip()
                        if (len(surface) >= 3 and re.search(r'[A-Za-zÇĞİÖŞÜçğıöşü]', surface)
                                and surface.lower() not in NOISE):
                            return True
    except (re.error, OverflowError):
        return False
    return False


def run(subject, workers, dry_run):
    catalogs = read_catalogs()
    known = {}
    for group in groups(catalogs):
        known.setdefault(group[0][2], set()).update(str(r[1].get('term') or '').lower().strip() for r in group)
    state = json.loads(STATE.read_text(encoding='utf-8')) if STATE.exists() else {}
    done = set(state.get('completed_batches', []))
    batches, count, subjects = [], 0, 0
    for path in subject_files(subject):
        questions = json.loads(path.read_text(encoding='utf-8'))
        candidates = [{'id': q.get('id'), 'soru': q.get('soru', ''), 'secenekler': q.get('secenekler', {}),
                       'mevcut_kavramlar': existing_concepts(q)} for q in questions]
        if candidates:
            subjects += 1
            count += len(candidates)
        for offset in range(0, len(candidates), BATCH_SIZE):
            chunk = candidates[offset:offset+BATCH_SIZE]
            digest = hashlib.sha256(json.dumps([path.stem, chunk], ensure_ascii=False, sort_keys=True).encode()).hexdigest()
            if digest not in done:
                batches.append((digest, domain_for(path.stem), chunk))
    print(f'Aday ders: {subjects}, soru: {count}, bekleyen paket: {len(batches)}')
    if dry_run:
        return
    processed = added = rejected = 0
    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {executor.submit(fetch, (domain, chunk)): (digest, domain, chunk)
                   for digest, domain, chunk in batches}
        for future in as_completed(futures):
            digest, domain, chunk = futures[future]
            try:
                concepts = future.result()
            except Exception as exc:
                print(f'Paket başarısız ({digest[:12]}): {exc}')
                continue
            path = CONCEPTS / f'{domain}_concepts.json'
            existing = catalogs.setdefault(path, [])
            for c in concepts:
                if not valid_concept(c, chunk):
                    rejected += 1
                    continue
                term, pattern, definition, aliases = (c[k] for k in ('term', 'pattern', 'tanim', 'aliases'))
                key = term.lower().strip()
                if key in known.setdefault(domain, set()):
                    continue
                cid = domain.lower() + '_' + hashlib.sha256(key.encode()).hexdigest()[:16]
                existing.append({'id': cid, 'base_id': cid, 'term': term.strip(), 'subject': domain,
                                 'ders': domain, 'ders_kodu': None, 'donem': 1, 'unite_no': None,
                                 'sayfa': None, 'tanim': normalize_definition(definition), 'baglam_farki': None,
                                 'pattern': pattern, 'aliases': aliases})
                known[domain].add(key)
                added += 1
            save_json(path, existing)
            done.add(digest)
            save_json(STATE, {'completed_batches': sorted(done)})
            processed += 1
    print(f'İşlenen paket: {processed}, yeni kavram: {added}, elenen hayalet/geçersiz kavram: {rejected}')
