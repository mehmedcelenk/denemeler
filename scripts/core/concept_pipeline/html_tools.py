"""Metin eşitliğini koruyan, mevcut span içlerine girmeyen HTML dönüşümleri."""
import html
import re
from html.parser import HTMLParser

NOISE = {'ve', 'veya', 'ile', 'bir', 'bu', 'o', 'ise', 'de', 'da', 'mi', 'mı', 'mu', 'mü', 'i', 'ii', 'iii', 'iv', 'v'}
TAG = re.compile(r'(<[^>]*>)')
CONCEPT = re.compile(r'<span\b(?=[^>]*\bclass=["\'][^"\']*\bconcept-word\b)[^>]*>[^<]*</span\s*>', re.I | re.S)
JUNCTION = re.compile(r'<span\b(?=[^>]*\bclass=["\'][^"\']*\bxray-junction\b)[^>]*>.*?</span\s*>', re.I | re.S)


def strip_xray_to_plain(value):
    return html.unescape(re.sub(r'<[^>]+>', '', JUNCTION.sub('', value)))


def structural(value):
    text = value.strip()
    return (not text or bool(re.fullmatch(r'(?:[IVX]+(?:\s*(?:,|ve|veya|-)\s*[IVX]+)*)', text, re.I))
            or bool(re.fullmatch(r'[DY](?:\s*[-,]\s*[DY])+', text, re.I))
            or bool(re.fullmatch(r'[-+\d\s.,/xX]+', text))
            or bool(re.fullmatch(r'[A-Za-z0-9_]{1,2}', text))
            or bool(re.fullmatch(r'(?:\([^)]*\)\s*)+', text)))


def compile_matchers(items):
    result = []
    for item in items:
        try:
            general = re.compile(item['pattern'], re.I) if item.get('pattern') else None
            option = re.compile(item['option_only_pattern'], re.I) if item.get('option_only_pattern') else None
            context = re.compile(item['stem_context_pattern'], re.I) if item.get('stem_context_pattern') else None
        except (re.error, TypeError):
            continue
        if general or option:
            result.append((item, general, option, context))
    return sorted(result, key=lambda x: -len(str(x[0].get('term', ''))))


def bubble(surface, item):
    definition = html.escape(str(item.get('tanim') or ''), quote=True)
    note = html.escape(str(item.get('term') or ''), quote=True)
    return f'<span class="vocab-word concept-word" data-tr="{definition}" data-note="{note}" onclick="showVocabBubble(this, event)">{html.escape(surface, quote=False)}</span>'


def refresh(value, matchers):
    def replace(match):
        span = match.group()
        surface = strip_xray_to_plain(span).strip()
        if surface.lower() in NOISE or len(surface) > 40:
            return span[span.find('>') + 1:span.lower().rfind('</span')]
        for item, general, option, _ in matchers:
            if any(rx and rx.fullmatch(surface) for rx in (general, option)):
                attr = 'data-tr="' + html.escape(str(item.get('tanim') or ''), quote=True) + '"'
                if re.search(r'\bdata-tr\s*=\s*(["\']).*?\1', span, re.S | re.I):
                    return re.sub(r'\bdata-tr\s*=\s*(["\']).*?\1', lambda _: attr, span, count=1, flags=re.S | re.I)
                return span.replace('>', ' ' + attr + '>', 1)
        return span
    return CONCEPT.sub(replace, value)


def enrich_text(text, matchers, option, stem):
    plain = html.unescape(text)
    protected = [m.span() for m in re.finditer(r'\$\$[\s\S]+?\$\$|\$[^$\n]+?\$', plain)]
    chosen = []
    for item, general, opt, context in matchers:
        for rx in (general, opt if option and (not context or context.search(stem)) else None):
            if not rx:
                continue
            for match in rx.finditer(plain):
                start, end = match.span()
                surface = match.group()
                if start == end or surface.strip().lower() in NOISE:
                    continue
                if any(start < b and end > a for a, b in protected) or any(start < b and end > a for a, b, _ in chosen):
                    continue
                chosen.append((start, end, bubble(surface, item)))
    if not chosen:
        return text
    parts, last = [], 0
    for start, end, replacement in sorted(chosen):
        parts.extend((html.escape(plain[last:start], quote=False), replacement))
        last = end
    parts.append(html.escape(plain[last:], quote=False))
    return ''.join(parts)


def transform(candidate, plain, matchers, option=False, stem=''):
    if strip_xray_to_plain(candidate) != plain:
        return candidate
    if option and structural(plain):
        return candidate
    updated = refresh(candidate, matchers)
    parts = TAG.split(updated)
    depth = 0
    for i, part in enumerate(parts):
        if part.startswith('<'):
            if re.match(r'<span\b', part, re.I) and not part.endswith('/>'):
                depth += 1
            elif re.match(r'</span\s*>', part, re.I):
                depth = max(0, depth - 1)
        elif depth == 0 and part:
            parts[i] = enrich_text(part, matchers, option, stem)
    result = ''.join(parts)
    return result if strip_xray_to_plain(result) == plain else candidate
