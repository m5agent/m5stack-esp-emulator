export const EMBED_PROTOCOL_VERSION = 1;
export const MAX_EMBED_CODE_BYTES = 64 * 1024;

export function normalizeEmbedOrigin(value) {
  if (value === null) return null;
  let url;
  try { url = new URL(value); } catch { return null; }
  const loopback = ['127.0.0.1', 'localhost', '[::1]'].includes(url.hostname);
  if (value !== url.origin || (url.protocol !== 'https:' && !(url.protocol === 'http:' && loopback))) return null;
  return url.origin;
}

export function parseEmbedCommand(event, parent, origin) {
  if (!origin || event.source !== parent || event.origin !== origin) return null;
  const data = event.data;
  if (!data || typeof data !== 'object' || Array.isArray(data) || data.version !== EMBED_PROTOCOL_VERSION) return null;
  if (['m5emu:start', 'm5emu:stop'].includes(data.type) && Object.keys(data).length === 2) return data;
  if (data.type === 'm5emu:run-code' && Object.keys(data).length === 3
    && typeof data.code === 'string' && data.code.length <= MAX_EMBED_CODE_BYTES
    && data.code.trim() && !data.code.includes('\0')
    && new TextEncoder().encode(data.code).length <= MAX_EMBED_CODE_BYTES) return data;
  return null;
}

// Runtime stats can arrive every tick. The parent only needs changes to the
// visible lifecycle, code readiness, and preferred viewport height.
export function createEmbedReporter(send) {
  let lastStatus;
  let lastHeight;
  return {
    status(status, message, codeReady, {command} = {}) {
      const detail = String(message || '').slice(0, 512);
      const payload = {status, message: detail, codeReady};
      // A stop acknowledgement completes a specific request in the parent.
      if (command) {
        send('status', {...payload, command});
        return;
      }
      if (lastStatus && lastStatus.status === status && lastStatus.message === detail && lastStatus.codeReady === codeReady) return;
      lastStatus = payload;
      send('status', payload);
    },
    resize(height) {
      if (height === lastHeight) return;
      lastHeight = height;
      send('resize', {height});
    },
  };
}

// The viewer fits the actual model inside this preferred stage. Bound the
// height so portrait devices still leave room for the parent documentation.
export function preferredEmbedHeight(deviceId, width, toolbarHeight) {
  const aspect = /^cardputer(?:-|$)/.test(deviceId) ? 1.65
    : /^stick/.test(deviceId) ? 0.64 : 1.18;
  const stageHeight = Math.min(430, Math.max(205, width / aspect));
  return Math.ceil(stageHeight + toolbarHeight);
}

export function embedLabels(language) {
  const messages = {
    zh_CN: {
      run: '运行', stop: '停止', reset: '重置', serial: '串口', full: '完整工作台 ↗', wifiNtp: '模拟 Wi-Fi + NTP',
      model: '设备预览', loading: '加载固件', booting: '启动中', running: '运行中', stopped: '已停止',
      stopping: '停止中', sleeping: '休眠中', error: '运行失败',
    },
    en: {
      run: 'Run', stop: 'Stop', reset: 'Reset', serial: 'Serial', full: 'Full workbench ↗', wifiNtp: 'Simulated Wi-Fi + NTP',
      model: 'Device preview', loading: 'Loading firmware', booting: 'Booting', running: 'Running', stopped: 'Stopped',
      stopping: 'Stopping', sleeping: 'Sleeping', error: 'Run failed',
    },
    ja: {
      run: '実行', stop: '停止', reset: 'リセット', serial: 'シリアル', full: 'ワークベンチ ↗', wifiNtp: '模擬 Wi-Fi + NTP',
      model: 'デバイス表示', loading: '読み込み中', booting: '起動中', running: '実行中', stopped: '停止済み',
      stopping: '停止中', sleeping: 'スリープ中', error: '実行失敗',
    },
  };
  return Object.hasOwn(messages, language) ? messages[language] : messages.en;
}
