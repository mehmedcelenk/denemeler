import test from 'node:test';
import assert from 'node:assert/strict';
import { cycleDockPosition, getDockPosition, isDockCollapsed, setDockCollapsed, toggleDockCollapsed, getNextDockPosition, initDockPosition, normalizeDockPosition, setDockPosition } from '../src/features/appearance/dock-position.ts';
import { StorageKeys, progressKeys } from '../src/shared/storage-keys.ts';

test('dock position normalizes and cycles in order', () => {
  assert.equal(normalizeDockPosition(null), 'bottom');
  assert.equal(normalizeDockPosition('invalid'), 'bottom');
  assert.equal(normalizeDockPosition('right'), 'right');
  assert.deepEqual(['bottom', 'left', 'top', 'right'].map(value => getNextDockPosition(normalizeDockPosition(value))), ['left', 'top', 'right', 'bottom']);
  assert.equal(progressKeys.has(StorageKeys.DOCK_POSITION), false);
});

test('dock preference initializes, updates DOM and survives storage errors', () => {
  const values = new Map<string, string>();
  const storage = { getItem: (key: string) => values.get(key) ?? null, setItem: (key: string, value: string) => { values.set(key, value); } };
  const span = { textContent: '' };
  const button = { dataset: {}, title: '', querySelector: () => span, setAttribute: (_name: string, value: string) => { button.title = value; } };
  const body = { dataset: {} as Record<string, string> };
  const root = { dataset: {} as Record<string, string> };
  let events = 0;
  Object.defineProperty(globalThis, 'localStorage', { configurable: true, value: storage });
  Object.defineProperty(globalThis, 'document', { configurable: true, value: { body, documentElement: root, getElementById: (id: string) => id === 'btnConsoleDockPosition' ? button : null, dispatchEvent: () => { events++; } } });
  try {
    values.set(StorageKeys.DOCK_POSITION, 'invalid');
    assert.equal(initDockPosition(), 'bottom');
    assert.equal(cycleDockPosition(), 'left');
    assert.equal(values.get(StorageKeys.DOCK_POSITION), 'left');
    assert.equal(body.dataset.dockPosition, 'left');
    assert.equal(root.dataset.dockPosition, 'left');
    assert.equal(span.textContent, 'Menü Konumu: Sol');
    assert.equal(button.title, 'Menü Konumu: Sol (Üste al)');
    assert.equal(initDockPosition(), 'left');
    Object.defineProperty(globalThis, 'localStorage', { configurable: true, get: () => { throw new Error('blocked'); } });
    assert.equal(setDockPosition('right'), 'right');
    assert.equal(getDockPosition(), 'right');
    assert.equal(initDockPosition(), 'bottom');
    assert.ok(events >= 5);
  } finally {
    Reflect.deleteProperty(globalThis, 'localStorage');
    Reflect.deleteProperty(globalThis, 'document');
  }
});

test('collapse state updates accessibility, closes menus and notifies layout', () => {
  const attrs: Record<string, string> = {};
  const button = { title: '', setAttribute: (name: string, value: string) => { attrs[name] = value; } };
  const body = { dataset: {} as Record<string, string> };
  const root = { dataset: {} as Record<string, string> };
  let events = 0;
  let closed = 0;
  const openMenu = { classList: { contains: () => true } };
  const trigger = { click: () => { closed++; } };
  Object.defineProperty(globalThis, 'document', { configurable: true, value: {
    body, documentElement: root, dispatchEvent: () => { events++; },
    getElementById: (id: string) => id === 'btnDockCollapse' ? button : id.endsWith('Menu') || id === 'consoleMenuPopup' ? openMenu : trigger,
  } });
  try {
    assert.equal(setDockCollapsed(true), true);
    assert.equal(isDockCollapsed(), true);
    assert.equal(body.dataset.dockCollapsed, 'true');
    assert.equal(root.dataset.dockCollapsed, 'true');
    assert.equal(attrs['aria-expanded'], 'false');
    assert.equal(attrs['aria-label'], 'Menüyü Göster');
    assert.equal(closed, 2);
    assert.equal(toggleDockCollapsed(), false);
    assert.equal(button.title, 'Menüyü Gizle');
    assert.equal(attrs['aria-expanded'], 'true');
    assert.equal(events, 2);
  } finally { Reflect.deleteProperty(globalThis, 'document'); }
});
