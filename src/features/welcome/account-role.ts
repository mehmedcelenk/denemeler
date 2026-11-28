import { registerActions } from '../../app/actions.ts';
import { onStateChange, state, store } from '../../app/state.ts';
import { fetchAccountRole, saveAccountRole } from '../../data/account-role.ts';
import { getActiveSession, isStudyGeneration } from './study-session.ts';

let version = 0;
let pending: Promise<void> | null = null;
let pendingGeneration = -1;
let writes = Promise.resolve();
let refresh = () => {};

function update(): void {
  const enabled = state.accountRole === 'teacher';
  const button = document.querySelector('[data-action="toggle-teacher-mode"]');
  button?.setAttribute('aria-pressed', String(enabled));
  const status = button?.querySelector('[data-role="teacher-mode-status"]');
  if (status) status.textContent = enabled ? 'Açık' : 'Kapalı';
  refresh();
}

export function hydrateAccountRole(): Promise<void> {
  const session = getActiveSession();
  if (!session) return Promise.resolve();
  const generation = state.studyGeneration;
  if (pending && pendingGeneration === generation) return pending;
  const currentVersion = version;
  pendingGeneration = generation;
  const task = fetchAccountRole(session).then(role => {
    if (!isStudyGeneration(generation) || version !== currentVersion) return;
    store.setAccountRole(role);
    update();
  }).finally(() => { if (pending === task) pending = null; });
  pending = task;
  return task;
}

export function initAccountRole(render: () => void): void {
  refresh = render;
  registerActions({ 'toggle-teacher-mode': () => {
    const session = getActiveSession();
    if (!session) return;
    version++;
    const role = state.accountRole === 'teacher' ? 'student' : 'teacher';
    store.setAccountRole(role);
    update();
    writes = writes.then(async () => { await saveAccountRole(session, role); });
  } });
  onStateChange('study:changed', () => { update(); void hydrateAccountRole(); });
  update();
  void hydrateAccountRole();
}

export function renderTeacherArena(container: HTMLElement): void {
  container.innerHTML = `<div class="arena-report"><div class="arena-strip is-setup"><div class="arena-strip-head"><span class="arena-strip-title">Hoca Modu</span></div><p class="arena-strip-desc">Sınıfını yönet veya soru kitapçığına geç.</p><button type="button" class="arena-cta-btn" data-action="welcome-open-online">Sınıf / Oda Başlat</button><button type="button" class="arena-cta-btn" data-action="bottom-nav-questions">Soru Kitapçığına Geç</button></div></div>`;
  const subjects = document.getElementById('welcomeArenaSubjects');
  if (subjects) subjects.innerHTML = '';
}
