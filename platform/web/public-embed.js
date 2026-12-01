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
