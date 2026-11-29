export type BillingPeriod = 'monthly' | 'education_term';
export type StudentTierId = 'up_to_15' | 'up_to_50' | 'up_to_150' | 'over_150';

export interface StudentTierConfig {
  id: StudentTierId;
  label: string;
  sublabel: string;
  isCustomQuote: boolean;
  monthlyPriceTry?: number;
  termMonthlyPriceTry?: number;
  termTotalTry?: number;
  termMonths: number;
  discountPercent?: number;
}

export const DEFAULT_STUDENT_TIER_ID: StudentTierId = 'up_to_150';
export const STUDENT_TIERS: readonly StudentTierConfig[] = [
  { id: 'up_to_15', label: '1–15 Öğrenci', sublabel: 'Özel Ders & Butik', isCustomQuote: false, monthlyPriceTry: 490, termMonthlyPriceTry: 360, termTotalTry: 3240, termMonths: 9, discountPercent: 27 },
  { id: 'up_to_50', label: '16–50 Öğrenci', sublabel: 'Sınıf & Etüt', isCustomQuote: false, monthlyPriceTry: 1190, termMonthlyPriceTry: 890, termTotalTry: 8010, termMonths: 9, discountPercent: 25 },
  { id: 'up_to_150', label: '51–150 Öğrenci', sublabel: 'Kurs & Dershane', isCustomQuote: false, monthlyPriceTry: 1990, termMonthlyPriceTry: 1490, termTotalTry: 13410, termMonths: 9, discountPercent: 25 },
  { id: 'over_150', label: '150+ Öğrenci', sublabel: 'Büyük Kurum / Çoklu Şube', isCustomQuote: true, termMonths: 9 },
];

export function formatTry(amount: number): string {
  return `${new Intl.NumberFormat('tr-TR').format(amount)} TL`;
}

export function getStudentTier(id: StudentTierId): StudentTierConfig {
  const tier = STUDENT_TIERS.find(item => item.id === id);
  if (!tier) throw new Error(`Unknown student tier: ${id}`);
  return tier;
}
