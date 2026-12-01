// Runs in the dedicated emulator Worker. The NAT relay supplies encrypted
// bytes for an already admitted endpoint. This module never opens a socket.
export async function createTlsWorkerPeer(wasmBytes, Go, serverName) {
  const runtime = new Go();
  const {instance} = await WebAssembly.instantiate(wasmBytes, runtime.importObject);
  const initialized = Promise.withResolvers();
  globalThis.onFixtureTlsReady = initialized.resolve;
  runtime.run(instance).catch(initialized.reject);
  await initialized.promise;
  delete globalThis.onFixtureTlsReady;
  const der = globalThis.fixtureTlsConfigure(serverName);
  if (!(der instanceof Uint8Array)) throw new Error('Unable to initialize the fixture certificate');
  const pem = '-----BEGIN CERTIFICATE-----\n' + btoa(String.fromCharCode(...der))
    + '\n-----END CERTIFICATE-----\n';
  const flows = new Set();

  function close(id) {
    flows.delete(id);
    globalThis.fixtureTlsClose(id);
  }

  function open(id, events) {
    if (flows.has(id)) return false;
    if (!globalThis.fixtureTlsOpen(id, (kind, value) => {
      queueMicrotask(() => {
        if (!flows.has(id)) return;
        try {
          if (kind === 'ciphertext') events.ciphertext(value);
          else if (kind === 'plaintext') events.plaintext(value);
          else if (kind === 'handshake') events.handshake(value);
          else {
            close(id);
            if (kind === 'closed') events.closed();
            else events.failed();
          }
        } catch {
          close(id);
          events.failed();
        }
      });
    })) return false;
    flows.add(id);
    return true;
  }

  return {
    pem,
    open,
    close,
    closeAll() { for (const id of flows) close(id); },
    receive(id, data) { return flows.has(id) && globalThis.fixtureTlsFeed(id, data); },
    reply(id, data) { return flows.has(id) && globalThis.fixtureTlsReply(id, data); },
    finish(id) { return flows.has(id) && globalThis.fixtureTlsFinish(id); },
  };
}
