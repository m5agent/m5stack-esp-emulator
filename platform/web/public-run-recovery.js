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

export function readPendingNativeCreate() {
  try {
    const record = JSON.parse(globalThis.sessionStorage?.getItem(STORAGE_KEY) || 'null');
    if (valid(record)) return record;
  } catch {}
  try {
    const record = globalThis.history?.state?.[STORAGE_KEY];
    if (valid(record)) return record;
  } catch {}
  return null;
}

export function writePendingNativeCreate(record) {
  let saved = false;
  try {
    if (record && globalThis.sessionStorage) {
      globalThis.sessionStorage.setItem(STORAGE_KEY, JSON.stringify(record));
      saved = true;
    } else if (!record) globalThis.sessionStorage?.removeItem(STORAGE_KEY);
  } catch {}
  try {
    if (globalThis.history) {
      const next = {...globalThis.history.state};
      if (record) next[STORAGE_KEY] = record;
      else delete next[STORAGE_KEY];
      globalThis.history.replaceState(next, '');
      return saved ? 'session' : 'history';
    }
  } catch {}
  return saved ? 'session' : null;
}
