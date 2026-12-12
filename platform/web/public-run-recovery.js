import {serviceOwnerFingerprint} from './public-service.js';

const STORAGE_KEY = 'm5-workbench-native-create-v1';
const KEY_FORMAT = /^workbench-v1:[1-9][0-9]{0,9}:[0-9a-f]{32}$/;

export function newPendingNativeCreate(service, deviceId) {
  const expires = Math.floor(Date.now() / 1000) + 120;
  return {
    url: service.url, deviceId, owner: serviceOwnerFingerprint(service.token || ''),
    key: `workbench-v1:${expires}:${crypto.randomUUID().replaceAll('-', '')}`,
  };
}

function valid(record) {
  return record && typeof record.url === 'string' && typeof record.deviceId === 'string'
    && /^[a-f0-9]{64}$/.test(record.owner) && KEY_FORMAT.test(record.key);
}

function records(value) {
  return (Array.isArray(value) ? value : [value]).filter(valid);
}

export function readPendingNativeCreates() {
  let fromHistory = [], fromSession = [];
  try {
    fromHistory = records(globalThis.history?.state?.[STORAGE_KEY]);
  } catch {}
  try {
    const saved = JSON.parse(globalThis.sessionStorage?.getItem(STORAGE_KEY) || 'null');
    // A pre-lock record copied through an opener must not stop its original
    // tab's session. A real reload keeps the original history entry.
    const copiedLegacy = globalThis.opener && valid(saved) && !fromHistory.some(row => row.key === saved.key);
    if (!copiedLegacy) fromSession = records(saved);
  } catch {}
  return new Map([...fromHistory, ...fromSession].map(record => [record.url, record]));
}

export function writePendingNativeCreates(pending) {
  const savedRecords = [...pending.values()];
  let saved = false;
  try {
    if (globalThis.sessionStorage) {
      if (savedRecords.length) globalThis.sessionStorage.setItem(STORAGE_KEY, JSON.stringify(savedRecords));
      else globalThis.sessionStorage.removeItem(STORAGE_KEY);
      saved = true;
    }
  } catch {}
  try {
    if (globalThis.history) {
      const next = {...globalThis.history.state};
      if (savedRecords.length) next[STORAGE_KEY] = savedRecords;
      else delete next[STORAGE_KEY];
      globalThis.history.replaceState(next, '');
      return saved ? 'session' : 'history';
    }
  } catch {}
  return saved ? 'session' : null;
}

export function pendingNativeExpired(record, now = Date.now()) {
  return Number.isSafeInteger(record?.leaseDeadline) && record.leaseDeadline > 0 && record.leaseDeadline <= now;
}

// The browser holds this exclusive lock for the life of the owning document.
// sessionStorage is copied to opener tabs, but Web Locks ownership is not.
export function claimPendingNativeCreate(record, locks = globalThis.navigator?.locks) {
  if (!locks?.request) return Promise.reject(new Error('浏览器无法验证原生会话的标签页所有权。'));
  // Lock names can be enumerated by other same-origin documents. Keep the
  // tokenless recovery capability out of that shared namespace.
  const name = `m5-workbench-create:${serviceOwnerFingerprint(record.key)}`;
  return new Promise((resolve, reject) => {
    locks.request(name, {ifAvailable: true}, lock => {
      if (!lock) {resolve(null); return;}
      return new Promise(release => resolve(release));
    }).catch(reject);
  });
}
