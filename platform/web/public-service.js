import { normalizeServiceUrl } from './public-config.js';
import { FirmwareUploadClient } from './firmware-upload.js';

export function isServiceUnavailable(error) {
  return ['service_unreachable', 'service_deadline', 'create_receipt_timeout', 'native_program_timeout'].includes(error?.code);
}

function unreachable(cause) {
  return Object.assign(new Error(`设备服务不可达：${cause.message}`, {cause}), {code: 'service_unreachable'});
}

async function withDeadline(operation, {signal, timeoutMs, label}) {
  const deadline = new AbortController();
  const requestSignal = signal ? AbortSignal.any([signal, deadline.signal]) : deadline.signal;
  requestSignal.throwIfAborted();
  let timer;
  try {
    const timeout = new Promise((_, reject) => {
      timer = setTimeout(() => {
        const error = Object.assign(new Error(`${label}超时，请重新连接设备服务。`), {code: 'service_deadline'});
        reject(error);
        deadline.abort(error);
      }, timeoutMs);
    });
    return await Promise.race([operation(requestSignal), timeout]);
  } finally {
    clearTimeout(timer);
  }
}

// This contract must be explicitly advertised. Cloud startup or an API version
// alone cannot establish that a service applies identity selectors.
export function deviceIdentityCapability(device, runtime = device?.runtime) {
  const value = device?.device_identity;
  return value?.schema_version === 1 && Array.isArray(value.selectors)
    && Array.isArray(value.runtimes) && value.runtimes.includes(runtime) ? value : null;
}

// This client only addresses the explicitly selected service. Firmware URLs are
// downloaded separately without credentials; they are never server fetch targets.
export class PublicDeviceService {
  constructor(url, {token = '', fetchImpl = globalThis.fetch, pageUrl, healthTimeoutMs = 5000, importTimeoutMs = 120000} = {}) {
    this.url = normalizeServiceUrl(url, {pageUrl});
    if (!this.url) throw new Error('请先连接仿真服务。');
    this.token = token;
    this.deviceCatalog = [];
    this.healthTimeoutMs = healthTimeoutMs;
    this.importTimeoutMs = importTimeoutMs;
    this.fetchImpl = (...args) => fetchImpl(...args);
    this.uploads = new FirmwareUploadClient({fetchImpl: (path, options) => this.fetch(path, options), tokenProvider: () => this.token});
  }

  fetch(path, options = {}) {
    if (!/^\/api\/v1(?:\/|\?|$)/.test(path) || /[\\\r\n]/.test(path)) throw new Error('无效的服务请求。');
    const target = new URL(this.url + path);
    const apiBase = new URL(this.url + '/api/v1').pathname;
    if (target.origin !== new URL(this.url).origin || !(target.pathname === apiBase || target.pathname.startsWith(apiBase + '/'))) throw new Error('服务请求不能离开 API 路径。');
    const headers = new Headers(options.headers);
    if (this.token) headers.set('Authorization', `Bearer ${this.token}`);
    return Promise.resolve().then(() => this.fetchImpl(target.href, {
      ...options, headers, credentials: 'omit', redirect: 'error', referrerPolicy: 'no-referrer',
    })).catch(cause => {
      if (options.signal?.aborted || cause?.name === 'AbortError') throw cause;
      throw unreachable(cause);
    });
  }

  async request(path, {body, ...options} = {}) {
    const headers = new Headers(options.headers);
    if (body !== undefined) headers.set('Content-Type', 'application/json');
    const response = await this.fetch(path, {...options, headers, body: body === undefined ? undefined : JSON.stringify(body)});
    let content;
    try { content = await response.json(); }
    catch (cause) {
      if (options.signal?.aborted || cause?.name === 'AbortError') throw cause;
      if (cause instanceof TypeError) throw unreachable(cause);
      // A successful POST can allocate a session before its receipt is lost or
      // truncated. The caller must retain the original idempotency key.
      const error = new Error(`服务返回了无效的 JSON（${response.status}）。`, {cause});
      error.code = 'invalid_service_response';
      error.status = response.status;
      error.requestId = response.headers.get('X-Request-ID');
      error.outcomeUnknown = true;
      throw error;
    }
    if (!response.ok) {
      const error = new Error(content?.error?.message || `服务请求失败（${response.status}）`);
      error.code = content?.error?.code;
      error.status = response.status;
      error.requestId = response.headers.get('X-Request-ID');
      error.outcomeUnknown = response.status >= 500;
      throw error;
    }
    return content;
  }

  async devices({signal, ...options} = {}) {
    this.deviceCatalog = [];
    const result = await withDeadline(requestSignal => this.request('/api/v1/devices', {...options, signal: requestSignal}),
      {signal, timeoutMs: this.healthTimeoutMs, label: '设备服务检查'});
    if (Array.isArray(result.devices)) this.deviceCatalog = structuredClone(result.devices);
    return result;
  }
  units(id, {signal, ...options} = {}) {
    return withDeadline(requestSignal => this.request(`/api/v1/units?device_id=${encodeURIComponent(id)}`,
      {...options, signal: requestSignal}), {signal, timeoutMs: this.healthTimeoutMs, label: '设备 Unit 目录查询'});
  }
  session(id, options) { return this.request(`/api/v1/sessions/${encodeURIComponent(id)}`, options); }
  serial(id, offset = 0, {channel = "console", ...options} = {}) { return this.request(`/api/v1/sessions/${encodeURIComponent(id)}/serial?offset=${offset}&limit=65536&channel=${encodeURIComponent(channel)}`, options); }
  input(id, body, options) { return this.request(`/api/v1/sessions/${encodeURIComponent(id)}/input`, {...options, method: 'POST', body}); }

  async importFirmware(file, deviceId, {signal, onProgress} = {}) {
    const result = await withDeadline(async requestSignal => {
      const {artifact} = await this.uploads.upload({file, deviceId, signal: requestSignal, onProgress});
      return this.uploads.importPackage({deviceId, artifactId: artifact.artifact_id, signal: requestSignal});
    }, {signal, timeoutMs: this.importTimeoutMs, label: '固件上传或导入'}).catch(error => {
      if (error.code === 'network_error' && error.status === 0) throw unreachable(error);
      throw error;
    });
    if (!result.firmware_id || result.device_id !== deviceId) {
      throw new Error(result.issues?.map(item => item.message || item.code).join('；') || '固件未通过该设备的兼容性检查。');
    }
    return result;
  }

  create({deviceId, firmwareId, uiflowStartup, deviceIdentity, network, units = [], idempotencyKey, signal}) {
    if (deviceIdentity !== undefined) {
      const device = this.deviceCatalog.find(row => row?.device_id === deviceId);
      const capability = deviceIdentityCapability(device, uiflowStartup?.mode === 'cloud'
        ? device?.uiflow_startup?.runtime : device?.runtime);
      const selectors = deviceIdentity && typeof deviceIdentity === 'object' ? Object.keys(deviceIdentity) : [];
      if (selectors.length !== 1 || !['key', 'mac'].includes(selectors[0]))
        return Promise.reject(Object.assign(new Error('设备身份必须指定一个 MAC 或持久身份名称。'), {status: 400, code: 'invalid_device_identity'}));
      if (!capability?.selectors.includes(selectors[0]))
        return Promise.reject(Object.assign(new Error('此服务未确认支持指定设备身份；请更新服务并重新连接。'), {status: 409, code: 'unsupported_device_identity'}));
    }
    return this.request('/api/v1/sessions', {method: 'POST', signal,
      body: {device_id: deviceId, ...(firmwareId ? {firmware_id: firmwareId} : {}), ttl_seconds: 600,
        ...(uiflowStartup === undefined ? {} : {uiflow_startup: uiflowStartup}),
        ...(deviceIdentity === undefined ? {} : {device_identity: deviceIdentity}),
        ...(network === undefined ? {} : {network}),
        ...(units.length ? {units} : {}), ...(idempotencyKey === undefined ? {} : {idempotency_key: idempotencyKey})}});
  }

  async evidence(id, options) {
    const response = await this.fetch(`/api/v1/sessions/${encodeURIComponent(id)}/evidence`, options);
    if (!response.ok) throw new Error(`证据导出失败（${response.status}）`);
    return response.blob();
  }

  stop(id, options) { return this.request(`/api/v1/sessions/${encodeURIComponent(id)}?purge=0`, {...options, method: 'DELETE'}); }
}
