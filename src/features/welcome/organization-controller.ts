import { registerActions } from '../../app/actions.ts';
import { showInstitutionalUpgradeNotice } from '../../app/institutional-notice.ts';
import { notifyStateChange, onStateChange, state, store } from '../../app/state.ts';
import { readSessionJson, removeSession, writeSessionJson } from '../../app/storage.ts';
import {
  fetchMyOrganization,
  fetchOrganizationMembers,
  joinOrganizationByCode,
  leaveOrganization,
  setOrganizationMemberRole,
} from '../../data/organization.ts';
import { normalizeInviteCode, validateInviteCode } from '../../shared/entitlements.ts';
import { StorageKeys } from '../../shared/storage-keys.ts';
import { ensureFreshSession } from './cloud-sync.ts';
import { getActiveSession, isStudyGeneration } from './study-session.ts';
import type { OrganizationCardUiState } from './organization-card-view.ts';

let initialized = false;
let hydrateFlight: { generation: number; promise: Promise<void> } | null = null;
let copyResetTimer: ReturnType<typeof setTimeout> | null = null;

let uiState: OrganizationCardUiState = {
  busy: false,
  error: '',
  copied: false,
  members: [],
  membersLoading: false,
};

export function getOrganizationCardState(): OrganizationCardUiState {
  return uiState;
}

function setUiState(patch: Partial<OrganizationCardUiState>, notify = true): void {
  uiState = { ...uiState, ...patch };
  if (notify) notifyStateChange('organization:changed');
}

function resetUiState(notify = true): void {
  if (copyResetTimer) {
    clearTimeout(copyResetTimer);
    copyResetTimer = null;
  }
  uiState = { busy: false, error: '', copied: false, members: [], membersLoading: false };
  if (notify) notifyStateChange('organization:changed');
}

/** Davet kodundan paylaşılabilir kurum katılım URL'si üretir. */
export function buildOrganizationInviteUrl(inviteCode: string, origin: string): string {
  return `${origin.replace(/\/+$/, '')}/?kurum=${encodeURIComponent(normalizeInviteCode(inviteCode))}`;
}

/** URL'deki `?kurum=KOD` davet parametresini geçici oturuma alıp adres çubuğunu temizler. */
export function consumePendingOrgInviteFromUrl(): string | null {
  if (typeof window === 'undefined' || !window.location?.search) return null;
  const url = new URL(window.location.href);
  const raw = url.searchParams.get('kurum');
  if (!raw) return null;
  url.searchParams.delete('kurum');
  const nextUrl = `${url.pathname}${url.search}${url.hash}` || '/';
  window.history?.replaceState?.(null, '', nextUrl);
  const clean = normalizeInviteCode(raw);
  if (validateInviteCode(clean) !== null) return null;
  writeSessionJson(StorageKeys.PENDING_ORG_INVITE, clean);
  return clean;
}

async function loadOwnerMembers(generation: number): Promise<void> {
  if (state.organization?.role !== 'owner') {
    if (uiState.members.length > 0 || uiState.membersLoading) {
      setUiState({ members: [], membersLoading: false });
    }
    return;
  }
  setUiState({ membersLoading: true });
  const fresh = await ensureFreshSession();
  if (!fresh || !isStudyGeneration(generation) || state.organization?.role !== 'owner') return;
  const res = await fetchOrganizationMembers(fresh);
  if (!isStudyGeneration(generation)) return;
  if (res.data) setUiState({ members: res.data, membersLoading: false });
  else setUiState({ membersLoading: false, error: res.error || '' });
}

/** Oturumdaki kullanıcının kurumunu yükler; bekleyen davet linki varsa otomatik katılır. */
export function hydrateOrganization(): Promise<void> {
  const session = getActiveSession();
  if (!session) {
    store.setOrganization(null);
    resetUiState();
    return Promise.resolve();
  }
  const generation = state.studyGeneration;
  if (hydrateFlight?.generation === generation) return hydrateFlight.promise;
  const promise = (async () => {
    const fresh = await ensureFreshSession();
    if (!fresh || !isStudyGeneration(generation)) return;

    const pendingCode = readSessionJson(
      StorageKeys.PENDING_ORG_INVITE,
      (v): v is string => typeof v === 'string' && v.length > 0,
    );
    if (pendingCode) {
      removeSession(StorageKeys.PENDING_ORG_INVITE);
      const joined = await joinOrganizationByCode(fresh, pendingCode);
      if (!isStudyGeneration(generation)) return;
      if (joined.data) {
        store.setOrganization(joined.data);
        notifyStateChange('organization:changed');
        await loadOwnerMembers(generation);
        return;
      }
      if (joined.error) setUiState({ error: joined.error });
    }

    const result = await fetchMyOrganization(fresh);
    if (!isStudyGeneration(generation)) return;
    if (!result.error) {
      store.setOrganization(result.data);
      notifyStateChange('organization:changed');
      await loadOwnerMembers(generation);
    }
  })().finally(() => {
    if (hydrateFlight?.promise === promise) hydrateFlight = null;
  });
  hydrateFlight = { generation, promise };
  return promise;
}

async function handleToggleMemberRole(el: HTMLElement): Promise<void> {
  if (uiState.busy || state.organization?.role !== 'owner') return;
  const userId = el.dataset.userId || '';
  const nextRole: 'teacher' | 'student' | null =
    el.dataset.nextRole === 'teacher' ? 'teacher' : el.dataset.nextRole === 'student' ? 'student' : null;
  if (!userId || !nextRole) return;
  const generation = state.studyGeneration;
  setUiState({ busy: true, error: '' });
  try {
    const session = await ensureFreshSession();
    if (!isStudyGeneration(generation)) return;
    if (!session) {
      setUiState({ busy: false, error: 'Oturumunuz sona erdi. Lütfen yeniden giriş yapın.' });
      return;
    }
    const res = await setOrganizationMemberRole(session, userId, nextRole);
    if (!isStudyGeneration(generation)) return;
    if (res.error) {
      setUiState({ busy: false, error: res.error });
      return;
    }
    const nextMembers = uiState.members.map(m => (m.userId === userId ? { ...m, role: nextRole } : m));
    setUiState({ busy: false, members: nextMembers, error: '' });
  } catch {
    if (isStudyGeneration(generation)) setUiState({ busy: false, error: 'Üye rolü güncellenemedi.' });
  }
}

async function handleLeaveOrganization(): Promise<void> {
  if (uiState.busy || !state.organization || state.organization.role === 'owner') return;
  const generation = state.studyGeneration;
  setUiState({ busy: true, error: '' });
  try {
    const session = await ensureFreshSession();
    if (!isStudyGeneration(generation)) return;
    if (!session) {
      setUiState({ busy: false, error: 'Oturumunuz sona erdi. Lütfen yeniden giriş yapın.' });
      return;
    }
    const result = await leaveOrganization(session);
    if (!isStudyGeneration(generation)) return;
    if (result.error) {
      setUiState({ busy: false, error: result.error });
      return;
    }
    store.setOrganization(null);
    resetUiState();
  } catch {
    if (isStudyGeneration(generation)) setUiState({ busy: false, error: 'Kurumdan ayrılınamadı.' });
  }
}

async function handleCopyInviteLink(): Promise<void> {
  const code = state.organization?.inviteCode;
  if (!code || typeof window === 'undefined' || typeof navigator === 'undefined' || !navigator.clipboard?.writeText) {
    return;
  }
  const url = buildOrganizationInviteUrl(code, window.location.origin);
  try {
    await navigator.clipboard.writeText(url);
    if (copyResetTimer) clearTimeout(copyResetTimer);
    setUiState({ copied: true, error: '' });
    copyResetTimer = setTimeout(() => {
      copyResetTimer = null;
      setUiState({ copied: false });
    }, 1800);
  } catch {
    setUiState({ error: 'Davet linki kopyalanamadı.' });
  }
}

/** Profildeki Kurum kartı aksiyonlarını ve davet linki dinleyicilerini başlatır. */
export function initOrganizationController(): void {
  if (initialized) return;
  initialized = true;

  onStateChange('study:changed', () => {
    resetUiState(false);
    void hydrateOrganization();
  });

  registerActions({
    'org-open-upgrade': (el) => showInstitutionalUpgradeNotice(el?.dataset.source === 'welcome' ? 'welcome' : 'profile'),
    'org-copy-link': () => { void handleCopyInviteLink(); },
    'org-leave': () => { void handleLeaveOrganization(); },
    'org-toggle-member-role': (el) => { void handleToggleMemberRole(el); },
  });

  void hydrateOrganization();
}
