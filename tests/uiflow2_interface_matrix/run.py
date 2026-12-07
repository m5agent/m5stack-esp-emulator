"""Run a source probe in an isolated Device Service session."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import time
from urllib.error import HTTPError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen
from uuid import uuid4
from zipfile import ZipFile


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url', default='http://127.0.0.1:19743')
    parser.add_argument('--token-file', type=Path, required=True)
    parser.add_argument('--device', required=True)
    parser.add_argument('--firmware', type=Path, required=True)
    parser.add_argument('--runtime', required=True)
    parser.add_argument('--runtime-variant')
    parser.add_argument('--probe', type=Path)
    parser.add_argument('--probe-config', type=Path, help='JSON object supplied as MATRIX_CONFIG')
    parser.add_argument('--assembly', type=Path, help='JSON array of model-admitted Unit attachments')
    parser.add_argument('--input', type=Path, help='JSON input sent after MATRIX_READY')
    parser.add_argument('--probe-timeout', type=float, default=15,
                        help='Seconds to wait for the guest MATRIX_PASS marker')
    parser.add_argument('--settle', type=float, default=8,
                        help='Seconds to observe stock startup before sampling')
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    origin = urlsplit(args.url)
    if (origin.scheme != 'http' or origin.hostname != '127.0.0.1'
            or origin.port in {None, 8787, 8830, 18787, 18853, 8892, 56865}
            or origin.path or origin.query or origin.fragment or origin.username):
        parser.error('Use the agent-owned loopback Device Service origin')
    if args.probe_config and not args.probe:
        parser.error('--probe-config requires --probe')
    if not 0 <= args.settle <= 60:
        parser.error('--settle must be in [0, 60]')
    args.out.mkdir(parents=True, exist_ok=False)
    token = args.token_file.read_text().strip()
    headers = {'Authorization': 'Bearer ' + token}

    def request(path, method='GET', body=None, binary=False):
        request_headers = headers.copy()
        if isinstance(body, dict):
            body = json.dumps(body).encode()
            request_headers['Content-Type'] = 'application/json'
        elif body is not None:
            request_headers.update({'Content-Type': 'application/octet-stream',
                                    'X-Artifact-Name': args.firmware.name})
        try:
            with urlopen(Request(args.url + '/api/v1' + path, body, request_headers,
                                 method=method), timeout=90) as response:
                data = response.read()
        except HTTPError as error:
            detail = error.read().decode(errors='replace')
            raise HTTPError(error.url, error.code, detail, error.headers, None) from None
        return data if binary else json.loads(data)

    def save(name, value):
        (args.out / name).write_text(json.dumps(value, indent=2) + '\n')

    def wait_marker(marker, seconds):
        deadline = time.monotonic() + seconds
        while time.monotonic() < deadline:
            for channel in channels:
                serial = request(session + '/serial?channel=' + channel)['data']
                if marker in serial.splitlines():
                    return
            time.sleep(0.5)
        raise RuntimeError('Missing guest serial marker ' + marker)

    while os.getloadavg()[0] > 12:
        time.sleep(10)
    device = next(row for row in request('/devices')['devices'] if row['device_id'] == args.device)
    save('device.json', device)
    if not device.get('runtimes', {}).get(args.runtime, {}).get('backend_ready'):
        raise SystemExit('NOT RUN: requested backend is unavailable')
    artifact = args.firmware.read_bytes()
    uploaded = request('/artifacts', 'POST', artifact)
    if uploaded['sha256'] != hashlib.sha256(artifact).hexdigest():
        raise RuntimeError('Upload hash mismatch')
    firmware = request('/firmware/import', 'POST', {
        'device_id': args.device, 'artifact_id': uploaded['artifact_id'],
    })
    save('firmware.json', firmware)
    create = dict(device_id=args.device, firmware_id=firmware['firmware_id'],
                  runtime=args.runtime, ttl_seconds=180,
                  idempotency_key=str(uuid4()), owner='uiflow2-interface-matrix')
    if args.runtime_variant:
        create['runtime_variant'] = args.runtime_variant
    if args.assembly:
        create['units'] = json.loads(args.assembly.read_text())
    if args.probe:
        del create['firmware_id']
        create.update(program_mode='uiflow-live',
                      base_firmware_id=firmware['firmware_id'],
                      expected_base_sha256=firmware['sha256'])
    save('create-request.json', create)
    receipt = request('/sessions', 'POST', create)
    session = '/sessions/' + receipt['session_id']
    probe_error = None
    channels = ['console']
    try:
        save('session.json', receipt)
        time.sleep(args.settle)
        try:
            if args.probe:
                deadline = time.monotonic() + 60
                while True:
                    status = request(session)
                    caps = status.get('program_capabilities') or {}
                    if (status['state'] == 'running'
                            and caps.get('reason') != 'bootstrap-probe-pending'):
                        break
                    if (status['state'] in {'failed', 'stopped', 'expired'}
                            or time.monotonic() >= deadline):
                        raise RuntimeError('UIFlow2 program bootstrap did not become ready')
                    time.sleep(0.5)
                channels = [entry['channel'] for entry in status.get('serial_channels', [])] or channels
                source = args.probe.read_text()
                if args.probe_config:
                    config = json.loads(args.probe_config.read_text())
                    if not isinstance(config, dict):
                        raise ValueError('Probe configuration must be an object')
                    source = 'MATRIX_CONFIG = ' + repr(config) + '\n' + source
                save('program.json', request(session + '/program', 'POST', {
                    'source': source, 'expected_execution_id': None,
                    'timeout_seconds': 25,
                }))
                if args.input:
                    wait_marker('MATRIX_READY', 10)
                    save('input.json', request(session + '/input', 'POST',
                                               json.loads(args.input.read_text())))
                wait_marker('MATRIX_PASS', args.probe_timeout)
            elif args.input:
                save('input.json', request(session + '/input', 'POST',
                                           json.loads(args.input.read_text())))
                time.sleep(3)
        except (HTTPError, RuntimeError) as error:
            probe_error = error
            save('probe-error.json', {'detail': str(error)})
        save('serial.json', request(session + '/serial'))
        if 'usb-serial-jtag' in [entry['channel'] for entry in request(session).get('serial_channels', [])]:
            save('serial-usb.json', request(session + '/serial?channel=usb-serial-jtag'))
        try:
            save('qom.json', request(session + '/qom-snapshot', 'POST', {
                'path': '/machine', 'depth': 2, 'max_nodes': 500,
            }))
        except HTTPError as error:
            save('qom-error.json', {'status': error.code, 'detail': error.reason})
        try:
            frame = request(session + '/frame.png', binary=True)
        except HTTPError as error:
            save('frame-error.json', {'status': error.code, 'detail': error.reason})
            if 'display_not_available' not in error.reason:
                raise
        else:
            (args.out / 'frame.png').write_bytes(frame)
    finally:
        try:
            evidence = request(session + '/evidence?include=manifest,serial,frames,logs,qom',
                               binary=True)
            with ZipFile(io.BytesIO(evidence)) as archive:
                if archive.testzip() is not None:
                    raise RuntimeError('Evidence ZIP failed CRC validation')
            (args.out / 'evidence.zip').write_bytes(evidence)
            save('evidence.json', {'sha256': hashlib.sha256(evidence).hexdigest()})
        finally:
            save('stop-request.json', request(session + '?purge=0&retain_flash=0', 'DELETE'))
            for _ in range(20):
                state = request(session)
                if state.get('state') in {'stopped', 'failed', 'expired'}:
                    save('terminal.json', state)
                    break
                time.sleep(0.5)
            else:
                raise RuntimeError('Could not confirm terminal state')
    if probe_error is not None:
        raise probe_error


if __name__ == '__main__':
    main()
