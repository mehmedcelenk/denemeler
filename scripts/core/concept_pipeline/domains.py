"""Derslerin kanonik alanları ve isteğe bağlı ortak havuzları."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CONCEPTS = ROOT / 'data' / 'concepts'
SUBJECTS = ROOT / 'data' / 'subjects'
DOMAINS = {
    'MAT': ['MAT', 'TYT_MAT', 'AYT_MAT', 'AOO_MAT'],
    'FIZ': ['FIZ', 'TYT_FIZ', 'AYT_FIZ'],
    'KIM': ['KIM', 'TYT_KIM', 'AYT_KIM'],
    'BIO': ['BIO', 'TYT_BIO', 'AYT_BIO'],
    'TDE': ['TDE', 'TYT_TURKCE', 'AYT_EDB', 'AOO_TURKCE'],
    'TAR': ['TAR', 'TYT_TAR', 'AYT_TAR1', 'AYT_TAR2', 'INK'],
    'COG': ['COG', 'TYT_COG', 'AYT_COG1', 'AYT_COG2'],
    'FEL': ['FEL', 'TYT_FEL', 'AYT_FEL'],
    'DIN': ['DIN', 'TYT_DIN', 'AYT_DIN', 'AOO_DIN', 'KLM', 'ILM_CENAZE',
            'ILM_CUMA', 'ILM_DENEME', 'ILM_HAC', 'ILM_HAC_FIKHI', 'ILM_KURBAN',
            'ILM_NAMAZ', 'ILM_ORUC', 'ILM_TEMIZLIK', 'ILM_ZEKAT'],
    **{code: [code] for code in ('AOF_AHLAK', 'AOF_ARAPCA', 'AOF_HADIS',
       'AOF_IBADET', 'AOF_INANC', 'AOF_ITAR', 'SAG', 'AOO_SOS', 'AOO_FEN', 'GIR_TEMEL')},
}
SUBJECT_DOMAIN = {subject: domain for domain, subjects in DOMAINS.items() for subject in subjects}
CROSS_DOMAIN_READS = {'AOO_FEN': ('FIZ', 'KIM', 'BIO'), 'AOO_SOS': ('TAR', 'COG')}


def domain_for(code):
    return SUBJECT_DOMAIN.get(code)


def catalog_domain(path, item):
    subject = item.get('subject') or ''
    if subject in SUBJECT_DOMAIN:
        return SUBJECT_DOMAIN[subject]
    stem = path.name.removesuffix('_concepts.json')
    if stem.rsplit('_', 1)[-1].isdigit():
        stem = stem.rsplit('_', 1)[0]
    return domain_for(stem)


def subject_files(subject):
    if subject != 'ALL':
        if subject not in SUBJECT_DOMAIN:
            raise ValueError(f'Kapsam dışı veya bilinmeyen ders: {subject}')
        path = SUBJECTS / f'{subject}.json'
        if not path.exists():
            raise ValueError(f'Ders dosyası bulunamadı: {path}')
        return [path]
    return [p for p in sorted(SUBJECTS.glob('*.json')) if p.stem in SUBJECT_DOMAIN]
