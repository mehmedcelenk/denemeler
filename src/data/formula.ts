export type FormulaLevel = 'ilkokul' | 'ortaokul' | 'lise' | 'yks';
export type FormulaKind = 'formul' | 'kural' | 'ezber_teknigi';

export interface Formula {
  id: string;
  subject: string;
  seviye: FormulaLevel;
  konu: string;
  ad: string;
  tip: FormulaKind;
  ifade: string;
  degiskenler: string[];
  ne_zaman_kullanilir: string;
  nasil_bulunur: string;
  ipucu: string;
  ornek: string;
  kaynak: string;
}

const levels: readonly string[] = ['ilkokul', 'ortaokul', 'lise', 'yks'];
const kinds: readonly string[] = ['formul', 'kural', 'ezber_teknigi'];

export function parseFormula(value: unknown): Formula {
  if (!value || typeof value !== 'object' || Array.isArray(value)) throw new Error('Kayıt nesne olmalı.');
  const item = value as Record<string, unknown>;
  const required = ['id', 'subject', 'seviye', 'konu', 'ad', 'tip', 'ifade', 'ne_zaman_kullanilir', 'nasil_bulunur', 'ornek', 'kaynak'] as const;
  for (const key of required) {
    if (typeof item[key] !== 'string' || !item[key].trim()) throw new Error(`${key} zorunlu metin olmalı.`);
  }
  if (!levels.includes(item.seviye as string)) throw new Error('Geçersiz seviye.');
  if (!kinds.includes(item.tip as string)) throw new Error('Geçersiz tip.');
  if (typeof item.ipucu !== 'string') throw new Error('ipucu metin olmalı.');
  if (!Array.isArray(item.degiskenler) || !item.degiskenler.every(v => typeof v === 'string' && v.trim())) {
    throw new Error('degiskenler metin listesi olmalı.');
  }
  return {
    id: (item.id as string).trim(), subject: (item.subject as string).trim(),
    seviye: item.seviye as FormulaLevel, konu: (item.konu as string).trim(),
    ad: (item.ad as string).trim(), tip: item.tip as FormulaKind,
    ifade: (item.ifade as string).trim(), degiskenler: item.degiskenler.map(v => (v as string).trim()),
    ne_zaman_kullanilir: (item.ne_zaman_kullanilir as string).trim(),
    nasil_bulunur: (item.nasil_bulunur as string).trim(), ipucu: item.ipucu.trim(),
    ornek: (item.ornek as string).trim(), kaynak: (item.kaynak as string).trim(),
  };
}

export function parseFormulas(value: unknown): Formula[] {
  if (!Array.isArray(value)) throw new Error('Katalog dizi olmalı.');
  const ids = new Set<string>();
  return value.map(raw => {
    const item = parseFormula(raw);
    if (ids.has(item.id)) throw new Error(`Tekrarlanan kimlik: ${item.id}`);
    ids.add(item.id);
    return item;
  });
}
