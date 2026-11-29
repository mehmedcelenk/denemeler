export type OrganizationPlan = 'free' | 'institutional';
export type OrganizationRole = 'owner' | 'teacher' | 'student';
export type InstitutionalFeature = 'classroom_manage' | 'canvas' | 'course_analytics';

export interface OrganizationMembership {
  readonly id: string;
  readonly name: string;
  readonly inviteCode: string;
  readonly plan: OrganizationPlan;
  readonly planExpiresAt: string | null;
  readonly role: OrganizationRole;
  readonly joinedAt: string;
}

const INSTITUTIONAL_FEATURES: ReadonlySet<InstitutionalFeature> = new Set([
  'classroom_manage',
  'canvas',
  'course_analytics',
]);

/** Kurum adındaki fazla boşlukları sadeleştirip geçerliliği denetler. */
export function normalizeOrganizationName(name: string): string {
  return name.trim().replace(/\s+/g, ' ');
}

/** Geçerli kurum adıysa null, değilse kullanıcıya gösterilecek hata mesajını döner. */
export function validateOrganizationName(name: string): string | null {
  const normalized = normalizeOrganizationName(name);
  if (normalized.length < 2 || normalized.length > 80) {
    return 'Kurum adı 2 ile 80 karakter arasında olmalıdır.';
  }
  return null;
}

/** Davet kodunu büyük harfe çevirir ve boşlukları temizler. */
export function normalizeInviteCode(code: string): string {
  return code.trim().replace(/\s+/g, '').toUpperCase();
}

/** Geçerli davet koduysa null, değilse hata mesajını döner. */
export function validateInviteCode(code: string): string | null {
  const normalized = normalizeInviteCode(code);
  if (normalized.length < 4 || normalized.length > 32) {
    return 'Geçerli bir davet kodu girin.';
  }
  return null;
}

/** Kurumun ücretli kurumsal planının şu an aktif olup olmadığını döner. */
export function isInstitutionalPlanActive(
  org: OrganizationMembership | null,
  now: Date = new Date(),
): boolean {
  if (!org || org.plan !== 'institutional') return false;
  if (org.planExpiresAt === null) return true;
  const expiresMs = Date.parse(org.planExpiresAt);
  return Number.isFinite(expiresMs) && expiresMs > now.getTime();
}

/** Tek noktadan kurumsal özellik yetkisi kontrolü sağlar. Öğrenciler ücretli özelliklere erişemez. */
export function canUseInstitutionalFeature(
  org: OrganizationMembership | null,
  feature: InstitutionalFeature,
  now: Date = new Date(),
): boolean {
  if (!INSTITUTIONAL_FEATURES.has(feature)) return false;
  if (!isInstitutionalPlanActive(org, now)) return false;
  if (!org || org.role === 'student') return false;
  return org.role === 'owner' || org.role === 'teacher';
}
