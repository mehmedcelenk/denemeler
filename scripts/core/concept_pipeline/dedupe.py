"""Alan içinde kanonik kavramları birleştirir."""
import json
import re
from concurrent.futures import ThreadPoolExecutor
from .ai import ask
from .catalog import groups, read_catalogs, save_json
from .domains import domain_for


def alternatives(values):
    # Regex içindeki | karakterlerini bölmek gruplama ve kaçışları bozabilir.
    unique = list(dict.fromkeys(v.strip() for v in values if isinstance(v, str) and v.strip()))
    if not unique:
        return ''
    return unique[0] if len(unique) == 1 else '|'.join(f'(?:{v})' for v in unique)


def needs_refinement(items):
    definitions = {str(c.get('tanim') or '').strip() for c in items if c.get('tanim')}
    return len(definitions) > 1 or any(re.search(r'\b(?:bu|ders)\s+kitab[ıi]|\b\d+\.\s*(?:ünite|dönem)', d, re.I) for d in definitions)


def merge(group):
    entries = [row[1] for row in group]
    result = dict(entries[0])
    for field in ('pattern', 'option_only_pattern', 'stem_context_pattern'):
        value = alternatives(c.get(field) for c in entries)
        if value:
            re.compile(value, re.I)
            result[field] = value
    result['aliases'] = list(dict.fromkeys(a for c in entries for a in (c.get('aliases') or []) if isinstance(a, str) and a))
    return result


def refine(pair):
    group, result = pair
    response = ask('Bu kavramın tanımlarını tek bir tanımda birleştir. Yalnız JSON {"tanim": "..."} döndür.\n' +
                   json.dumps({'alan': group[0][2], 'term': result.get('term'),
                               'tanimlar': [r[1].get('tanim') for r in group]}, ensure_ascii=False))
    definition = response.get('tanim')
    if not isinstance(definition, str) or not definition.strip():
        raise ValueError('EVREN geçerli tanım döndürmedi')
    result['tanim'] = definition.strip()
    return result


def run(subject, workers, dry_run):
    catalogs = read_catalogs()
    selected = None if subject == 'ALL' else {domain_for(subject)}
    if None in (selected or set()):
        raise ValueError(f'Bilinmeyen ders: {subject}')
    grouped = groups(catalogs, selected)
    duplicates = [g for g in grouped if len(g) > 1]
    review = [g for g in grouped if needs_refinement([r[1] for r in g])]
    print(f'Kavram grubu: {len(grouped)}, birleştirilecek kayıt: {sum(len(g)-1 for g in duplicates)}, EVREN tanım incelemesi: {len(review)}')
    if dry_run:
        return
    merged = {id(g): merge(g) for g in grouped}
    with ThreadPoolExecutor(max_workers=workers) as executor:
        for g, value in zip(review, executor.map(refine, ((g, merged[id(g)]) for g in review))):
            merged[id(g)] = value
    replacements = {id(row[1]): (merged[id(g)] if i == 0 else None) for g in grouped for i, row in enumerate(g)}
    for path, items in catalogs.items():
        output = [replacements.get(id(c), c) for c in items]
        output = [c for c in output if c is not None]
        if output != items:
            save_json(path, output)
