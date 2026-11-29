/** Independently verified, traceable rapid true/false card. */
export type RapidTfRecord = {
  id: string;
  subject: string;
  konu: string;
  ifade: string;
  dogru: boolean;
  gerekce: string;
  zorluk: 1 | 2 | 3;
  source: string;
} & ({ parent_question_id: string; concept_id?: never } | { concept_id: string; parent_question_id?: never });

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

export function parseRapidTf(value: unknown): RapidTfRecord[] {
  if (!Array.isArray(value)) throw new Error('Kayıtlar bir dizi olmalı.');
  const ids = new Set<string>();
  for (const item of value) {
    if (!isObject(item)) throw new Error('Geçersiz kayıt.');
    for (const key of ['id', 'subject', 'konu', 'ifade', 'gerekce', 'source']) {
      if (typeof item[key] !== 'string' || !item[key].trim()) throw new Error(`Geçersiz ${key}.`);
    }
    const question = typeof item.parent_question_id === 'string' && !!item.parent_question_id.trim();
    const concept = typeof item.concept_id === 'string' && !!item.concept_id.trim();
    if (question === concept || (question && item.concept_id !== undefined) || (concept && item.parent_question_id !== undefined)) {
      throw new Error('Tam olarak bir kaynak kimliği gerekli.');
    }
    if (typeof item.dogru !== 'boolean' || ![1, 2, 3].includes(Number(item.zorluk)) || typeof item.zorluk !== 'number') {
      throw new Error('Geçersiz doğruluk veya zorluk.');
    }
    const id = item.id as string;
    if (ids.has(id)) throw new Error('Tekrarlanan kimlik.');
    ids.add(id);
  }
  return value as RapidTfRecord[];
}
