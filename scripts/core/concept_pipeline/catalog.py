"""Katalog okuma ve deterministik kayıt gruplama."""
import json
from .domains import CONCEPTS, catalog_domain


def read_catalogs():
    result = {}
    for path in sorted(CONCEPTS.glob('*_concepts.json')):
        data = json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(data, list) or any(not isinstance(c, dict) for c in data):
            raise ValueError(f'Geçersiz katalog: {path}')
        result[path] = data
    return result


def groups(catalogs, selected=None):
    # Union-find, aynı base_id ile aynı terimin geçişli bağlantısını da birleştirir.
    rows, parent, keys = [], [], {}
    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for path, items in catalogs.items():
        for item in items:
            domain = catalog_domain(path, item)
            if not domain or (selected and domain not in selected):
                continue
            i = len(rows)
            rows.append((path, item, domain))
            parent.append(i)
            for kind, value in (('term', str(item.get('term') or '').lower().strip()),
                                ('base', str(item.get('base_id') or '').lower().strip())):
                if not value:
                    continue
                key = (domain, kind, value)
                if key in keys:
                    parent[root(i)] = root(keys[key])
                else:
                    keys[key] = i
    result = {}
    for i, row in enumerate(rows):
        result.setdefault(root(i), []).append(row)
    return list(result.values())


def save_json(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
