import { readString, writeString } from '../../app/storage.ts';
import { StorageKeys } from '../../shared/storage-keys.ts';

export type DockPosition = 'bottom' | 'left' | 'top' | 'right';
export const DOCK_POSITIONS: readonly DockPosition[] = ['bottom', 'left', 'top', 'right'];
let currentDockPosition: DockPosition = 'bottom';
let dockCollapsed = false;

export function isDockCollapsed(): boolean { return dockCollapsed; }
export function setDockCollapsed(collapsed: boolean): boolean {
  dockCollapsed = collapsed;
  if (typeof document !== 'undefined') {
    document.body.dataset.dockCollapsed = String(collapsed);
    document.documentElement.dataset.dockCollapsed = String(collapsed);
    const button = document.getElementById('btnDockCollapse');
    if (button) {
      const label = collapsed ? 'Menüyü Göster' : 'Menüyü Gizle';
      button.setAttribute('aria-expanded', String(!collapsed));
      button.title = label;
      button.setAttribute('aria-label', label);
    }
    if (collapsed) {
      if (document.getElementById('consoleMenuPopup')?.classList.contains('open')) document.getElementById('btnMasterConsole')?.click();
      if (document.getElementById('unifiedDropdownMenu')?.classList.contains('is-open')) document.getElementById('btnUnifiedTrigger')?.click();
    }
    document.dispatchEvent(new Event('booklet:layoutchange'));
  }
  return collapsed;
}
export function toggleDockCollapsed(): boolean { return setDockCollapsed(!dockCollapsed); }

export function normalizeDockPosition(value: string | null | undefined): DockPosition {
  return DOCK_POSITIONS.find(position => position === value) ?? 'bottom';
}
export function getNextDockPosition(current: DockPosition): DockPosition {
  return DOCK_POSITIONS[(DOCK_POSITIONS.indexOf(current) + 1) % DOCK_POSITIONS.length];
}
export function getDockPosition(): DockPosition { return currentDockPosition; }

const labels: Record<DockPosition, [string, string]> = {
  bottom: ['Alt', 'Sola al'], left: ['Sol', 'Üste al'],
  top: ['Üst', 'Sağa al'], right: ['Sağ', 'Alta al'],
};
export function setDockPosition(position: DockPosition | string, persist = true): DockPosition {
  const next = normalizeDockPosition(position);
  currentDockPosition = next;
  if (persist) {
    try { writeString(StorageKeys.DOCK_POSITION, next); } catch { /* Keep the in-memory preference. */ }
  }
  if (typeof document !== 'undefined') {
    document.body.dataset.dockPosition = next;
    document.documentElement.dataset.dockPosition = next;
    const button = document.getElementById('btnConsoleDockPosition');
    if (button) {
      const [label, action] = labels[next];
      button.dataset.dockPosition = next;
      const span = button.querySelector('span');
      if (span) span.textContent = `Menü Konumu: ${label}`;
      const description = `Menü Konumu: ${label} (${action})`;
      button.title = description;
      button.setAttribute('aria-label', description);
    }
    document.dispatchEvent(new Event('booklet:layoutchange'));
  }
  return next;
}
export function initDockPosition(): DockPosition {
  setDockCollapsed(false);
  let saved: string | null = null;
  try { saved = readString(StorageKeys.DOCK_POSITION); } catch { /* Use the default. */ }
  return setDockPosition(normalizeDockPosition(saved), false);
}
export function cycleDockPosition(): DockPosition {
  return setDockPosition(getNextDockPosition(currentDockPosition), true);
}
