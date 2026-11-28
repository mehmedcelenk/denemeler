import { consumeRecoveryTokenFromLocation } from './auth-recovery.ts';
import { hydrateAccountRole } from './account-role.ts';
import { canStudyLocally, enterGuestMode, isStudyGeneration } from './study-session.ts';
import { registerActions } from '../../app/actions.ts';
import { openDisplayNameEditor, closeDisplayNameEditor, saveDisplayName } from './display-name.ts';
import { notifyStateChange, onStateChange, state, store } from '../../app/state.ts';
import type { OpenRoom } from '../../data/classroom.ts';
import { writeString } from '../../app/storage.ts';
import { StorageKeys } from '../../shared/storage-keys.ts';
import { roomService } from '../classroom/room-service.ts';
import {
  hideAuthModal, showAuthModal, toggleAuthMode, setAuthMode, submitAuth, handleSignOut,
  isAuthenticated, getActiveSession, syncCloudProgress, refreshInstitutionStats,
} from './auth-modal.ts';
import {
  closeProfileMenu, DEFAULT_SUBJECTS, hideWelcomePortal, renderWelcomePortal,
  resetTeamInput, setWelcomeBusy, setWelcomeProgram, showWelcomeError,
  showWelcomePortal, updateResumeAction, updateWelcomeActiveRoom, type ProgramMode,
} from './welcome-view.ts';
import {
  closeOnlineRoomModal, initOnlineRoomController, openOnlineRoomModal,
  refreshOpenRooms, submitCreateRoom, submitJoinByName, submitJoinListedRoom,
} from './online-room-controller.ts';
import { initArenaReport, renderArenaReport } from './arena-report.ts';
import { closeProfileScreen, reconcileRequiredSetup, requireResponsibleCourses } from './profile-screen.ts';

let initialized = false;
interface WelcomeSession {
  readonly subject: string;
  readonly questionId?: number;
  readonly programMode?: ProgramMode;
}

export interface WelcomeDependencies {
  readonly closeSubjectDrawer: () => void;
  readonly dismissResumeBanner: () => void;
  readonly getSavedSession: () => WelcomeSession | null;
  readonly createRoom?: (roomName: string, userName?: string) => Promise<void>;
  readonly joinRoom: (target: { roomId?: string; name?: string }, userName?: string) => Promise<void>;
  readonly listOpenRooms?: () => Promise<OpenRoom[]>;
  readonly loadSubject: (subject: string, preferredCourses?: readonly string[]) => Promise<boolean>;
  readonly openSubjectDrawer: () => void;
  readonly setUnifiedMode: (mode: 'all' | 'rematch') => void;
}

let dependencies: WelcomeDependencies;
let transitionPending = false;
let roomHomeScrollY: number | null = null;
function hasSavedSession(): boolean { return dependencies.getSavedSession() !== null; }

async function loadProgramSubject(): Promise<boolean> {
  return dependencies.loadSubject(DEFAULT_SUBJECTS[state.programMode]);
}

async function runWelcomeTransition(action: () => Promise<void>, roomAction = false): Promise<void> {
  if (transitionPending) return;
  transitionPending = true;
  setWelcomeBusy(true);
  showWelcomeError();
  const generation = state.studyGeneration;
  try {
    await action();
    if (!isStudyGeneration(generation)) showWelcomePortal();
  } catch (error) {
    if (!isStudyGeneration(generation)) return;
    console.error('[Welcome]', error);
    const message = roomAction && error instanceof Error
      ? error.message : 'Ders yüklenemedi. Bağlantını kontrol edip yeniden dene.';
    showWelcomeError(message);
    if (roomAction) throw error instanceof Error ? error : new Error(message);
  } finally {
    transitionPending = false;
    setWelcomeBusy(false);
  }
}

async function startMode(mode: 'all' | 'rematch', openDrawer = false, subjectId?: string, preferredCourses?: readonly string[]): Promise<void> {
  if (!canStudyLocally()) {
    showWelcomePortal();
    if (!state.progressReady) showWelcomeError('İlerleme taşınamadı. Tarayıcı depolamasında yer açıp yeniden deneyin.');
    return;
  }
  const requestedProgram = state.programMode;
  if (requireResponsibleCourses(() => void (state.programMode === requestedProgram
    ? startMode(mode, openDrawer, subjectId, preferredCourses) : resumeSavedSession()))) return;
  const generation = state.studyGeneration;
  await runWelcomeTransition(async () => {
    const loaded = subjectId ? await dependencies.loadSubject(subjectId, preferredCourses) : await loadProgramSubject();
    if (!loaded) throw new Error('Ders yüklenemedi. Bağlantını kontrol edip yeniden dene.');
    if (!isStudyGeneration(generation)) return;
    dependencies.setUnifiedMode(mode);
    hideWelcomePortal();
    if (openDrawer) dependencies.openSubjectDrawer();
  });
}

async function connectToRoom(runRpc: (userName: string) => Promise<void>): Promise<void> {
  if (!isAuthenticated()) {
    showAuthModal('signin', 'Odaya katılmak için gerçek hesabınla giriş yap.');
    return;
  }
  const session = getActiveSession();
  const userName = session?.user.username?.trim() || session?.user.displayName?.trim() || 'Katılımcı';
  writeString(StorageKeys.USER_NAME, userName);
  const generation = state.studyGeneration;
  await runWelcomeTransition(async () => {
    if (!await loadProgramSubject()) throw new Error('Ders yüklenemedi. Bağlantını kontrol edip yeniden dene.');
    if (!isStudyGeneration(generation)) return;
    dependencies.setUnifiedMode('all');
    await runRpc(userName);
    if (!isStudyGeneration(generation)) return;
    hideWelcomePortal();
  }, true);
}

function returnHome(): void {
  closeProfileScreen();
  notifyStateChange('welcome:home');
  roomHomeScrollY = roomService.getState().roomId ? window.scrollY : null;
  dependencies.closeSubjectDrawer();
  dependencies.dismissResumeBanner();
  updateResumeAction(hasSavedSession());
  showWelcomeError();
  showWelcomePortal();
}

function returnToRoom(): void {
  if (!canStudyLocally() || !roomService.getState().roomId) return;
  hideWelcomePortal();
  const scrollY = roomHomeScrollY;
  const generation = state.studyGeneration;
  roomHomeScrollY = null;
  if (scrollY !== null) requestAnimationFrame(() => {
    if (isStudyGeneration(generation) && roomService.getState().roomId) window.scrollTo({ top: scrollY, behavior: 'auto' });
  });
}

export interface WelcomeOptions { readonly autoShow?: boolean; }
export { hideWelcomePortal, showWelcomePortal } from './welcome-view.ts';

export async function resumeSavedSession(): Promise<void> {
  if (requireResponsibleCourses(() => void resumeSavedSession())) return;
  closeProfileScreen();
  if (!canStudyLocally()) { showWelcomePortal(); return; }
  const snapshot = dependencies.getSavedSession();
  const subject = !snapshot?.programMode || snapshot.programMode === state.programMode
    ? snapshot?.subject ?? DEFAULT_SUBJECTS[state.programMode] : DEFAULT_SUBJECTS[state.programMode];

  const generation = state.studyGeneration;
  await runWelcomeTransition(async () => {
    if (!await dependencies.loadSubject(subject)) throw new Error('Saved subject could not be loaded.');
    if (!isStudyGeneration(generation)) return;
    dependencies.setUnifiedMode('all');
    dependencies.dismissResumeBanner();
    hideWelcomePortal();
    const scheduleFrame = typeof requestAnimationFrame === 'function' ? requestAnimationFrame : (fn: () => void) => setTimeout(fn, 0);
    scheduleFrame(() => {
      if (!isStudyGeneration(generation)) return;
      if (snapshot?.questionId !== undefined) {
        notifyStateChange('booklet:ensure-question', { qid: snapshot.questionId, scroll: true });
        return;
      }
      document.querySelector<HTMLElement>('.booklet-question')?.scrollIntoView({ behavior: 'smooth', block: 'center' });
    });
  });
}

function bindWelcomeInputs(): void {
  ['authEmailInput', 'authPasswordInput', 'authPasswordConfirmInput', 'authUsernameInput'].forEach(id => {
    document.getElementById(id)?.addEventListener('keydown', event => {
      if (event.key === 'Enter') void submitAuth();
    });
  });
}

export function initWelcome(welcomeDependencies: WelcomeDependencies, options: WelcomeOptions = {}): void {
  if (initialized || typeof document === 'undefined') return;
  initialized = true;
  dependencies = welcomeDependencies;
  initArenaReport();
  onStateChange('study:changed', () => {
    setWelcomeProgram(state.programMode);
    updateResumeAction(hasSavedSession());
    renderArenaReport();
    if (!state.progressReady) showWelcomeError('İlerleme taşınamadı. Tarayıcı depolamasında yer açıp yeniden deneyin.');
  });

  renderWelcomePortal({ programMode: state.programMode, canResume: hasSavedSession() });
  initOnlineRoomController({
    listOpenRooms: () => dependencies.listOpenRooms ? dependencies.listOpenRooms() : Promise.resolve([]),
    onCreateRoom: (name) => connectToRoom((userName) => dependencies.createRoom
      ? dependencies.createRoom(name, userName) : dependencies.joinRoom({ name }, userName)),
    onJoinRoom: (target) => connectToRoom((userName) => dependencies.joinRoom(target, userName)),
  });
  roomService.subscribe(room => {
    updateWelcomeActiveRoom(room.roomId, room.roomName, room.participantCount);
    if (!room.roomId) roomHomeScrollY = null;
  });
  if (!state.progressReady) showWelcomeError('İlerleme taşınamadı. Tarayıcı depolamasında yer açıp yeniden deneyin.');
  bindWelcomeInputs();
  onStateChange('subjects:drawer-opened', () => {
    if (!document.body.classList.contains('welcome-active') || !canStudyLocally()) return;
    hideWelcomePortal();
    if (!state.allData.length) void loadProgramSubject();
  });
  registerActions({
    'welcome-open-online': el => { closeProfileMenu(); openOnlineRoomModal(el); },
    'welcome-open-team': el => { closeProfileMenu(); openOnlineRoomModal(el); },
    'welcome-close-team': () => resetTeamInput(true),
    'online-close-modal': () => closeOnlineRoomModal(),
    'online-refresh-rooms': () => refreshOpenRooms(),
    'online-create-room': () => submitCreateRoom(),
    'online-join-room': () => submitJoinByName(),
    'online-join-listed-room': el => submitJoinListedRoom(el.dataset.roomId || ''),
    'welcome-start-rematch': () => startMode('rematch'),
    'welcome-start-single': () => startMode('all', true),
    'welcome-open-subject': (el) => {
      const subjectId = el?.dataset.subject;
      const ders = el?.dataset.ders;
      if (subjectId) void startMode('all', false, subjectId, ders ? [ders] : undefined);
    },
    'welcome-return-room': () => returnToRoom(),
    'welcome-set-auth-forgot': () => setAuthMode('forgot'),
    'welcome-set-auth-signin': () => setAuthMode('signin'),
    'welcome-set-auth-signup': () => setAuthMode('signup'),
    'welcome-enter-guest': () => enterGuestMode(),
    'welcome-open-auth': () => { closeProfileMenu(); showAuthModal('signin'); },
    'welcome-edit-name': () => openDisplayNameEditor(),
    'welcome-save-name': () => saveDisplayName(),
    'welcome-cancel-name': () => closeDisplayNameEditor(),
    'welcome-cancel-auth': () => hideAuthModal(),
    'welcome-submit-auth': () => void submitAuth(),
    'welcome-toggle-auth-mode': () => toggleAuthMode(),
    'welcome-signout': (_element, event) => {
      event?.stopPropagation();
      closeProfileMenu();
      return runWelcomeTransition(async () => {
        await roomService.leaveRoom();
        await handleSignOut();
        updateResumeAction(hasSavedSession());
      }, true);
    },
    'welcome-home': () => returnHome(),
    'welcome-resume': () => resumeSavedSession(),
    'bottom-nav-questions': () => requireResponsibleCourses(() => void resumeSavedSession())
      ? undefined : (roomService.getState().roomId && state.allData.length > 0 ? returnToRoom() : resumeSavedSession()),
  });

  const generation = state.studyGeneration;
  if (consumeRecoveryTokenFromLocation()) {
    showAuthModal('reset', 'Yeni şifrenizi belirleyin.');
  } else if (!isAuthenticated() || (!roomService.getState().roomId && options.autoShow !== false)) {
    showWelcomePortal();
    if (isAuthenticated()) {
      requireResponsibleCourses();
      void Promise.all([syncCloudProgress().then(reconcileRequiredSetup), hydrateAccountRole().then(reconcileRequiredSetup)]).then(() => {
        if (isStudyGeneration(generation)) { reconcileRequiredSetup(); updateResumeAction(hasSavedSession()); }
      });
    }
  } else {
    requireResponsibleCourses(() => void resumeSavedSession());
    hideWelcomePortal();
    void Promise.all([syncCloudProgress().then(reconcileRequiredSetup), hydrateAccountRole().then(reconcileRequiredSetup)]).finally(() => {
      if (isStudyGeneration(generation) && !document.body.classList.contains('setup-required-active')) void resumeSavedSession();
    });
  }
  void refreshInstitutionStats();
}
