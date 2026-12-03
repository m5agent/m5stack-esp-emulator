# Chain Captain UserDemo

Run the [official V0.2 merged firmware](https://github.com/m5stack/M5Chain-Captain-UserDemo/releases/tag/V0.2) on a Device Service with the native Chain Captain profile.

```sh
python3 tests/firmware/chain_captain/run_userdemo.py \
  --base "$DEVICE_SERVICE_URL" --firmware "$USERDEMO_BIN" --out "$EVIDENCE_DIR"
```

The harness opens Chain IoT with A, selects the Encoder with C, and opens its detail with A. Check the before and after frames for Value 0 and 192. UART counters must show the guest enumerating the nodes and reading the encoder. The harness requests its evidence ZIP before stopping with `purge=0`. Set `M5_SERVICE_API_TOKEN` in the process environment for an authenticated service.

[Initial validation](../../../docs/evidence/2026-12-03-chain-captain/summary.json)
