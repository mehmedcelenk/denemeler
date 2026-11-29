import { escapeHtml } from '../shared/escape.ts';
import { formatTry, getStudentTier, STUDENT_TIERS, type BillingPeriod, type StudentTierId } from '../shared/institutional-pricing.ts';

export function renderPricing(tierId: StudentTierId): string {
  const tier = getStudentTier(tierId);
  const selector = STUDENT_TIERS.map(item => `<button type="button" class="institutional-tier" data-tier="${item.id}" aria-pressed="${item.id === tierId}"><strong>${escapeHtml(item.label)}</strong><span>${escapeHtml(item.sublabel)}</span></button>`).join('');
  const plans = tier.isCustomQuote ? `
    <article class="institutional-plan institutional-plan-pro institutional-custom">
      <span class="institutional-plan-label">KURUMUNUZA UYGUN</span><h3>150+ Öğrenci · Kuruma Özel Teklif</h3>
      <p>Büyük kurumlar ve çoklu şubeler için ihtiyaçlarınıza uygun çözümü birlikte belirleyelim.</p>
      <button type="button" class="institutional-primary" data-modal-action="select-plan" data-billing-period="education_term">Özel Teklif İste →</button>
    </article>` : `
    <article class="institutional-plan"><h3>Aylık Plan</h3><p>Esnek aylık abonelik</p>
      <p class="institutional-price">${formatTry(tier.monthlyPriceTry ?? 0)} <small>+ KDV / ay</small></p>
      <ul><li>Canlı sınıf yönetimi ve odak takibi</li><li>Akıllı Tahta</li><li>Kuruma özel analiz</li></ul>
      <button type="button" class="institutional-secondary" data-modal-action="select-plan" data-billing-period="monthly">Aylık Plan ile Başla</button>
    </article>
    <article class="institutional-plan institutional-plan-pro"><div class="institutional-plan-top"><span>Önerilen</span><span>%${tier.discountPercent} Tasarruf</span></div>
      <h3>Eğitim Dönemi Planı</h3><p>${tier.termMonths} aylık peşin ödeme</p>
      <p class="institutional-price">${formatTry(tier.termMonthlyPriceTry ?? 0)} <small>+ KDV / ay</small></p>
      <p class="institutional-detail">Toplam ${formatTry(tier.termTotalTry ?? 0)} + KDV · ${formatTry((tier.monthlyPriceTry ?? 0) * tier.termMonths - (tier.termTotalTry ?? 0))} tasarruf</p>
      <ul><li>Aylık Plan'daki tüm araçlar dahil</li></ul>
      <button type="button" class="institutional-primary" data-modal-action="select-plan" data-billing-period="education_term">Dönem Planını Seç →</button>
    </article>`;
  return `<div class="institutional-capacity"><h3>Öğrenci kapasitesi</h3><div class="institutional-tiers" role="group" aria-label="Öğrenci kapasitesi">${selector}</div></div>
    <div class="institutional-plans" aria-live="polite">${plans}</div>
    <p class="institutional-trust">Öğrencileriniz her zaman ücretsiz katılır; tek davet linkiyle tüm sınıflarınızı bağlayın.</p>`;
}

export function selectionSummary(tierId: StudentTierId, period: BillingPeriod): string {
  const tier = getStudentTier(tierId);
  return `Seçiminiz: ${tier.label} · ${tier.isCustomQuote ? 'Kuruma Özel Teklif' : period === 'monthly' ? 'Aylık Plan' : 'Eğitim Dönemi Planı'}`;
}
