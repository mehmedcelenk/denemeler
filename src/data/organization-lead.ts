import type { BillingPeriod, StudentTierId } from '../shared/institutional-pricing.ts';
import type { AuthSession } from './supabase-auth.ts';
import { getSupabaseConfig } from './supabase-client.ts';

export type InstitutionalLeadSource = 'welcome' | 'profile' | 'classroom_manage' | 'canvas' | 'course_analytics';

export async function submitInstitutionalLead(
  orgName: string, contactPhone: string, sourceFeature: InstitutionalLeadSource, session?: AuthSession | null,
  options?: { billingPeriod?: BillingPeriod; studentTier?: StudentTierId },
): Promise<{ ok: boolean; error: string | null }> {
  const name = orgName.trim();
  const phone = contactPhone.trim();
  if (name.length < 2 || name.length > 100) return { ok: false, error: 'Kurum adı 2 ile 100 karakter arasında olmalıdır.' };
  if (phone.length < 7 || phone.length > 40) return { ok: false, error: 'Telefon / WhatsApp numarası 7 ile 40 karakter arasında olmalıdır.' };
  const config = getSupabaseConfig();
  if (!config) return { ok: false, error: 'Talep hizmetine şu anda ulaşılamıyor. Lütfen daha sonra tekrar deneyin.' };
  try {
    const response = await fetch(`${config.url}/rest/v1/rpc/submit_institutional_lead`, {
      method: 'POST',
      headers: { apikey: config.anonKey, Authorization: `Bearer ${session?.accessToken || config.anonKey}`, 'Content-Type': 'application/json' },
      body: JSON.stringify({ p_org_name: name, p_contact: phone, p_source_feature: sourceFeature, p_billing_period: options?.billingPeriod ?? null, p_student_tier: options?.studentTier ?? null }),
    });
    if (!response.ok || await response.json() !== true) throw new Error('Request failed');
    return { ok: true, error: null };
  } catch {
    return { ok: false, error: 'Talebiniz gönderilemedi. Lütfen tekrar deneyin.' };
  }
}
