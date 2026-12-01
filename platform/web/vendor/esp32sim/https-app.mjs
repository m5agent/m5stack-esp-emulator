// The documentation fixture consumes the HTTP request after the TLS endpoint
// decrypts it. It serves fixed content without accessing the guest's URL.
const encode = new TextEncoder();
const decode = new TextDecoder('utf-8', {fatal: true});
const maxHeaderBytes = 4096;
const maxBodyBytes = 32 * 1024;
const maxOutputChunk = 16 * 1024;

export function serveHttpsFixture(flow, bytes, endpoint) {
  if (flow.replied || flow.pending.byteLength + bytes.byteLength > maxHeaderBytes) {
    throw new Error('Invalid fixture HTTP request size');
  }
  const pending = new Uint8Array(flow.pending.byteLength + bytes.byteLength);
  pending.set(flow.pending);
  pending.set(bytes, flow.pending.byteLength);
  flow.pending = pending;
  const message = decode.decode(pending);
  const endOfHeaders = message.indexOf('\r\n\r\n');
  if (endOfHeaders === -1) return null;

  const [request, ...headers] = message.slice(0, endOfHeaders).split('\r\n');
  const validRequest = request === 'GET ' + endpoint.path + ' HTTP/1.0'
    || request === 'GET ' + endpoint.path + ' HTTP/1.1';
  const hosts = headers.filter(line => /^host:/i.test(line));
  const validHost = hosts.length === 1 && hosts[0].slice(5).trim().toLowerCase() === endpoint.name;
  if (!validRequest || !validHost || endOfHeaders + 4 !== message.length) {
    throw new Error('Request is outside the documented HTTPS fixture');
  }
  if (!(endpoint.body instanceof Uint8Array) || endpoint.body.length > maxBodyBytes) {
    throw new Error('Invalid fixture HTTP response size');
  }
  const response = encode.encode(
    'HTTP/1.0 200 OK\r\nContent-Type: ' + endpoint.contentType
    + '\r\nContent-Length: ' + endpoint.body.length + '\r\nConnection: close\r\n\r\n',
  );
  const chunks = [response];
  for (let offset = 0; offset < endpoint.body.length; offset += maxOutputChunk) {
    chunks.push(endpoint.body.subarray(offset, offset + maxOutputChunk));
  }
  flow.replied = true;
  flow.pending = new Uint8Array();
  return chunks;
}
