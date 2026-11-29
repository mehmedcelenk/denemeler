import type { OrganizationMemberItem } from '../../data/organization.ts';
import {
  isInstitutionalPlanActive,
  type OrganizationMembership,
  type OrganizationRole,
} from '../../shared/entitlements.ts';
import { escapeHtml } from '../../shared/escape.ts';

export interface OrganizationCardUiState {
  readonly busy: boolean;
  readonly error: string;
  readonly copied: boolean;
  readonly members: readonly OrganizationMemberItem[];
  readonly membersLoading: boolean;
}

const ROLE_LABELS: Readonly<Record<OrganizationRole, string>> = {
  owner: 'Kurucu',
  teacher: 'Öğretmen',
  student: 'Öğrenci',
};

function renderEmptyCard(ui: OrganizationCardUiState): string {
  const errorHtml = ui.error ? `<p class="ps-org-error" role="alert">${escapeHtml(ui.error)}</p>` : '';
  return `
    <div class="ps-section" data-role="profile-org-section">
      <span class="ps-section-label">PLAN</span>
      <div class="ps-identity-row ps-org-inline-row">
        <div class="ps-org-inline-left">
          <span class="ps-identity-name">Öğrenci Planı</span>
          <span class="ps-org-badge">Ücretsiz</span>
        </div>
        <button type="button" class="ps-link-btn" data-action="org-open-upgrade">Kurumlar için →</button>
      </div>
      ${errorHtml}
    </div>
  `;
}

function renderOwnerMembersSection(ui: OrganizationCardUiState): string {
  const nonOwners = ui.members.filter(member => member.role !== 'owner');
  let bodyHtml = '';
  if (ui.membersLoading && nonOwners.length === 0) {
    bodyHtml = `<p class="ps-lead">Üyeler yükleniyor...</p>`;
  } else if (nonOwners.length === 0) {
    bodyHtml = `<p class="ps-lead">Henüz üye yok. Davet linkini paylaşarak öğretmen veya öğrenci ekleyebilirsin.</p>`;
  } else {
    const disabledAttr = ui.busy ? 'disabled' : '';
    const rows = nonOwners.map(member => {
      const nextRole = member.role === 'teacher' ? 'student' : 'teacher';
      const actionLabel = member.role === 'teacher' ? 'Öğrenci Yap' : 'Öğretmen Yap';
      return `
        <li class="ps-org-member-row">
          <div class="ps-org-member-info">
            <span class="ps-org-member-name">${escapeHtml(member.name)}</span>
            <span class="ps-org-member-role">${ROLE_LABELS[member.role]}</span>
          </div>
          <button
            type="button"
            class="ps-link-btn"
            data-action="org-toggle-member-role"
            data-user-id="${escapeHtml(member.userId)}"
            data-next-role="${nextRole}"
            ${disabledAttr}
          >${actionLabel}</button>
        </li>
      `;
    }).join('');
    bodyHtml = `<ul class="ps-org-members-list">${rows}</ul>`;
  }

  return `
    <div class="ps-org-members-box">
      <span class="ps-section-label">ÜYELER (${nonOwners.length})</span>
      ${bodyHtml}
    </div>
  `;
}

function renderActiveCard(organization: OrganizationMembership, ui: OrganizationCardUiState): string {
  const isActivePlan = isInstitutionalPlanActive(organization);
  const planLabel = isActivePlan ? 'Kurumsal Plan' : organization.plan === 'free' ? 'Pasif' : 'Süresi Doldu';
  const roleLabel = ROLE_LABELS[organization.role];
  const disabledAttr = ui.busy ? 'disabled' : '';
  const errorHtml = ui.error ? `<p class="ps-org-error" role="alert">${escapeHtml(ui.error)}</p>` : '';

  const ownerRow = isActivePlan && organization.role === 'owner' && organization.inviteCode
    ? `
      <div class="ps-org-invite-row">
        <span class="ps-org-invite-text">Öğretmen ve öğrencileri kurumuna davet et</span>
        <button type="button" class="ps-edit-name-btn" data-action="org-copy-link">${ui.copied ? 'Link Kopyalandı ✓' : 'Davet Linkini Kopyala'}</button>
      </div>
      ${renderOwnerMembersSection(ui)}
    `
    : '';

  const inactiveNotice = !isActivePlan
    ? `
      <div class="ps-org-inactive-banner">
        <p class="ps-org-inactive-text">Kurumsal paket aktif değil; sınıf yönetimi, Tuval ve Kurs analizi şu an kilitli.</p>
        <button type="button" class="ps-name-save-btn ps-org-upgrade-btn" data-action="org-open-upgrade">Kurumsal Paketi Aktifleştir →</button>
      </div>
    `
    : '';

  const leaveAction = organization.role !== 'owner'
    ? `<button type="button" class="ps-link-btn ps-org-leave-btn" data-action="org-leave" ${disabledAttr}>${ui.busy ? 'Ayrılıyor...' : 'Kurumdan Ayrıl'}</button>`
    : '';

  return `
    <div class="ps-section" data-role="profile-org-section">
      <span class="ps-section-label">PLAN & KURUM</span>
      <div class="ps-org-card">
        <div class="ps-org-head">
          <strong class="ps-org-name">${escapeHtml(organization.name)}</strong>
          <span class="ps-org-badge ${isActivePlan ? 'is-institutional' : ''}">${planLabel}</span>
        </div>
        <div class="ps-org-meta">
          <span class="ps-org-role">Rol: <strong>${roleLabel}</strong></span>
          ${leaveAction}
        </div>
        ${inactiveNotice}
        ${ownerRow}
        ${errorHtml}
      </div>
    </div>
  `;
}

/** Profil ekranındaki Plan & Kurum kartı HTML çıktısını üretir; misafirlerde boş döner. */
export function renderOrganizationCardSection(
  organization: OrganizationMembership | null,
  ui: OrganizationCardUiState,
  authenticated: boolean,
): string {
  if (!authenticated) return '';
  if (!organization) return renderEmptyCard(ui);
  return renderActiveCard(organization, ui);
}
