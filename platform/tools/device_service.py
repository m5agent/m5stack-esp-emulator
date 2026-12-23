#!/usr/bin/env python3
"""Leased, on-demand virtual M5Stack device service.

This module is intentionally a local, trusted-workstation service. It owns the
process lifecycle for QEMU/esp-emu-backed ESP32 devices and exposes an HTTP
API through serve.py. Selected devices support same-instance QEMU WiFi/BLE or
HCI-offload profiles; Tab5 is supported with an explicit partial-peripheral
warning.
"""
from __future__ import annotations

import base64
import fcntl
import hashlib
import hmac
import io
import wave
import ipaddress
import json
import math
import os
import re
import shlex
import shutil
import signal
import stat
import subprocess
import socket
import sys
import tempfile
import threading
import time
import uuid
import zipfile
from frame_presentation import FramePresentation, bind_presentation, presentation_from_controller
from collections import Counter
from contextlib import contextmanager, nullcontext
from dataclasses import replace
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Any, BinaryIO
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
TEST_TOOLS = ROOT / "tests/uiflow2"
if str(TEST_TOOLS) not in sys.path:
    sys.path.insert(0, str(TEST_TOOLS))

from ble_runtime_limits import (  # noqa: E402
    BLE_UNIFIED_WRITE_DELAY_SECONDS,
    MAX_BLE_LINGER_SECONDS,
    MAX_BLE_RECONNECT_CYCLES,
    MAX_BLE_RECONNECT_DELAY_SECONDS,
    ble_peer_scan_timeout_seconds,
    reconnect_workload_timeout_seconds,
)
from device_service_create_recovery import (  # noqa: E402
    PROTOCOL as REVIEW_CREATE_PROTOCOL, WORKBENCH_PROTOCOL, WORKBENCH_TICKET, SessionCreateRecovery,
    WorkbenchCreateRecovery, parse_reconcile, review_expiration, workbench_digest, workbench_identity,
    workbench_instance_id, workbench_key,
)
import device_service_esp32sim as esp32sim
import device_service_radio_pair as radio_pair
from device_service_errors import ServiceError  # noqa: E402
from device_service_fs_fixture import (  # noqa: E402
    MAX_FS_FIXTURE_BYTES,
    SECTOR_BYTES,
    inspect_fs_snapshot,
    parse_fs_fixture,
    plan_fs_fixture,
)
from device_service_encoder import rotate_encoder  # noqa: E402
from device_service_tab5_dsi import (  # noqa: E402
    DsiFrame,
    RGB565_LE,
    TAB5_DSI_RUNTIME_SHA256,
    TAB5_GT911_SIZE,
    TAB5_ST7123_DRAG_PART_SHA256,
    TAB5_ST7123_HOLD_PART_SHA256,
    TAB5_ST7123_I2C_PART_SHA256,
    TAB5_ST7123_POWER_PART_SHA256S,
    TAB5_USERDEMO_FLASH_SHA256,
    Tab5DsiReceiver,
    Tab5Gt911Touch,
    Tab5St7123Touch,
    parse_tab5_board_overrides,
    stage_tab5_gt911_part,
    stage_tab5_st7123_i2c_part,
    stage_tab5_st7123_touch_part,
    tab5_dsi_board_devices,
    tab5_dsi_runtime,
)
from device_service_input import (  # noqa: E402
    CLICK_SECONDS,
    KEYBOARD_BOARDS,
    NAVIGATION_KEYS,
    SEMANTIC_INPUT_KINDS,
    action_seconds,
    board_controls,
    keyboard_code,
    normalize_semantic_input,
    send_semantic_input,
)
from device_service_identity import (  # noqa: E402
    DeviceIdentityStore, parse_device_identity, restore_device_identity, validate_identity_runtime,
)
from device_service_execution_parsing import (  # noqa: E402, F401
    parse_nvs_execution,
    parse_storage_execution,
    storage_interface,
)
from device_service_native_hid import (  # noqa: E402
    AIRMOUSE_BLE_NAME,
    STICKS3_NATIVE_HID_PROFILE,
    airmouse_native_hid_args,
    native_hid_evidence,
    require_airmouse_image,
    require_native_hid_backend,
)
from device_service_network import (  # noqa: E402
    STA_STREAM_PORTS,
    parse_dns_cname_records,
    parse_dns_host_records,
    parse_network_policy,
    parse_sta_stream_fixtures,
    parse_udp_fixture,
)
from device_service_network_execution import parse_network_execution  # noqa: E402, F401
from review_sta_config import (  # noqa: E402
    EXTERNAL_DEPENDENCIES as REVIEW_STA_EXTERNAL_DEPENDENCIES,
    ISOLATION as REVIEW_STA_ISOLATION,
    PROFILE as REVIEW_STA_PROFILE,
    board_nic as review_sta_board_nic,
    capability as review_sta_capability,
    parse_review_sta,
)
from review_sta_peer import ReviewStaPeer  # noqa: E402
from review_sta_preset import build_station_nvs  # noqa: E402
from sd_image import create_fat32_mbr_image  # noqa: E402
from review_sta_verdict import (  # noqa: E402
    DRIVER_MARKERS, evaluate as evaluate_review_sta, firmware_has_wifi_stack,
)
from device_service_softap_peer import (  # noqa: E402
    ACL_OPERATION as SOFTAP_ACL_OPERATION,
    NIC as SOFTAP_NIC,
    PORTAL_QOM_PROPERTY as SOFTAP_PORTAL_QOM_PROPERTY,
    PROVISION_ACL_OPERATION,
    PROVISION_SSID,
    PROFILE as CARDPUTER_SOFTAP_PROFILE,
    PROFILE_BOARDS as SOFTAP_PROFILE_BOARDS,
    QOM_PROPERTY as SOFTAP_QOM_PROPERTY,
    STATION_QOM_PROPERTY as SOFTAP_STATION_QOM_PROPERTY,
    STICKS3_PORTAL_PROFILE,
    STICKS3_PROVISION_PROFILE,
    STOPWATCH_PROVISION_PROFILE,
    STOPWATCH_QOM_PROPERTY,
    PortalStationPeer,
    TimerCameraCapturePeer,
    SoftAPPeer,
    require_softap_backend,
)
from device_service_stopwatch_peer import StopWatchProvisionPeer  # noqa: E402
from device_service_s3_watch_peer import (
    PROFILE as S3_WATCH_PROFILE,
    QOM_PROPERTY as S3_WATCH_QOM_PROPERTY,
    FIRMWARE_SHA256 as S3_WATCH_FIRMWARE_SHA256,
    S3WatchPeer,
    controller_state as s3_watch_controller_state,
    controller_checks as s3_watch_controller_checks,
    parse_config as parse_s3_watch_config,
    require_backend as require_s3_watch_backend,
)
from device_service_sta_time_peer import (  # noqa: E402
    ACL_OPERATION as STA_TIME_ACL_OPERATION,
    DEVICE as STA_TIME_DEVICE,
    PROFILE as STA_TIME_PROFILE,
    SSID as STA_TIME_SSID,
    StationTimePeer,
)

from device_service_qemu_wifi import (  # noqa: E402, F401
    STICKS3_MONITOR_MAC,
    STICKS3_MONITOR_NIC,
    STICKS3_MONITOR_PROFILE,
    STICKS3_RAW_RX_PROPERTY,
    STICKS3_RAW_TX_PROPERTY,
    STICKS3_RAW_TX_WINDOW_PROPERTY,
    apply_qemu_wifi_environment,
    apply_sticks3_monitor_environment,
    configure_sticks3_monitor_radio,
    parse_qemu_wifi_security,
    parse_sticks3_raw_mpdu,
    parse_sticks3_wifi_monitor,
    require_sticks3_raw_backend,
)
from device_service_parsing import (  # noqa: E402
    _is_sha256,
    parse_capture_pcap,
    parse_int,
    parse_size as parse_size,
)
from device_service_runtime import (  # noqa: E402
    PRIVATE_RUNTIME_ENV as PRIVATE_RUNTIME_ENV,
    qemu_runtime_memory,
    redacted_runtime_env,
    runtime_psram_mismatch,
    session_runtime,
)
from device_service_specs import (  # noqa: E402, F401
    ATOMS3R_UNIFIED_PROFILE,
    CARDPUTER_ADV_UNIFIED_PROFILE,
    CORE2_BLE_PROFILE,
    CORE2_HCI_GATT_PROFILE,
    CORE2_NATIVE_HCI_PROFILE,
    CORE2_NATIVE_VHCI_PROFILE,
    CORE2_UNIFIED_PROFILE,
    CORE2_WIFI_PROFILE,
    CORES3_UNIFIED_PROFILE,
    DEVICE_CATALOG,
    EXCLUDED_DEVICES,
    MATRIX,
    NANOC6_HCI_BLE_PROFILE,
    NESSO_UNIFIED_PROFILE,
    NETWORK_PROFILES,
    NETWORK_STATUSES,
    PAPERCOLOR_UNIFIED_PROFILE,
    PAPERMONO_UNIFIED_PROFILE,
    PROFILES,
    SERVICE_MEMORY_OVERRIDES,
    STACKCHAN_UNIFIED_PROFILE,
    STAMPLC_UNIFIED_PROFILE,
    STICKS3_UNIFIED_PROFILE,
    STICKS3_WIFI_PROFILE,
    STOPWATCH_UNIFIED_PROFILE,
    UNIFIED_PROFILES,
    DeviceSpec,
    backend_qemu_path,
    backend_rom_dir,
    core2_radio_qemu_path,
    load_device_specs,
)
from esp_flash import default_env, flash_with_esp_emu, flash_with_qemu, padded_image  # noqa: E402
from evidence_store import (  # noqa: E402
    DEFAULT_EVIDENCE_RETENTION_SECONDS,
    MAX_EVIDENCE_BYTES,
    EvidenceStore,
    EvidenceStoreError,
)
from nvs_image import provision_uiflow_factory_station  # noqa: E402
from uiflow_source import UIFlowSourceError, build_uiflow_source_image  # noqa: E402
from uiflow_cloud_startup import (  # noqa: E402
    validate_cloud_network, cloud_nvs_image, cloud_startup_capability,
    parse_uiflow_startup, prepare_cloud_reference, verified_cloud_reference,
)
from uiflow_cloud_status import read_uiflow_cloud_status  # noqa: E402
from program_revisions import MAX_REVISIONS, ProgramRevisionStore, RevisionError  # noqa: E402
from preview_retention import PreviewRetention, RetentionRoots, add_session_roots  # noqa: E402
from program_packages import (  # noqa: E402
    MAX_FILE_BYTES as MAX_PROGRAM_FILE_BYTES,
    MAX_PACKAGE_BYTES, MAX_PACKAGE_FILES, MAX_PACKAGES,
    ProgramPackageStore, ProgramPackageError, _snapshot as program_package_snapshot,
)
from mpy_bytecode import MPYBytecodeError, validate_bytecode  # noqa: E402
from uiflow_package_runtime import deploy_package, validate_mpy  # noqa: E402
from uiflow_main_loader import main_loader_verified, probe_main_loader  # noqa: E402
from frame_cache import CaptureResult, FrameCache, FrameGenerationChanged  # noqa: E402
from observation_store import ObservationStore  # noqa: E402
from peripheral_inventory import read_device_components  # noqa: E402
from uiflow_runtime import (  # noqa: E402
    ExecutionStateScanner, LIVE_PROGRAM_DEVICES, LIVE_READY_MARKER, QEMU_LIVE_PROGRAM_DEVICES,
    UIFlowRuntimeError, live_bootstrap_files, run_mpy, run_source, synchronize_raw_repl,
)
from firmware_analysis import (  # noqa: E402
    PARTITION_TABLE_OFFSET,
    PARTITION_TABLE_SIZE,
    analyze_esp_image,
    analyze_firmware,
    bootloader_offset_error,
    detect_secure_boot_v2_signature,
    expected_chip_id,
    find_app_descriptor,
    find_flash_bootloader,
    parse_partition_table,
)
from firmware_filesystems import inventory_sd_filesystems  # noqa: E402
from esp32_freertos_task_details import annotate_task_metadata  # noqa: E402
from device_service_audio import (  # noqa: E402
    CARDPUTER_AUDIO_DEVICES, MICROPHONE_RATE, PCM_MAX_READ_BYTES,
    native_microphone_feature as _native_microphone_feature,
    TAB5_AUDIO_EVIDENCE_BYTES, TAB5_AUDIO_MAX_LEASE_SECONDS, TAB5_AUDIO_SOURCE,
    TAB5_ESP32SIM_AUDIO_SOURCE, TAB5_ESP32SIM_I2S0_AUDIO_SOURCE, TAB5_PCM_FRAME_BYTES,
    TAB5_WAV_HEADER_BYTES, TAB5_WAV_PLACEHOLDER,
    TAB5_AUDIO_WINDOW_EVIDENCE_BYTES, TAB5_MICROPHONE_CHANNELS, TAB5_MICROPHONE_RATE,
    TAB5_MICROPHONE_SECONDS, TAB5_MICROPHONE_SOURCE, read_tab5_microphone_artifact,
    UNIT_AUDIO_MAX_CAPTURE_BYTES, UNIT_AUDIO_MAX_TRACKS, UNIT_AUDIO_SOURCE,
    finalize_tab5_stereo_wav, pcm_metrics, read_tab5_speaker_cursor, read_tab5_speaker_pcm,
    read_wave_artifact, tab5_stereo_pcm_metrics,
)
from esp32_uart_coredump import ESP32C6_CHIP_ID, ESP32S3_CHIP_ID, ESP32_CHIP_ID  # noqa: E402
from device_service_crash import (  # noqa: E402
    crash_console_observations, crash_function_symbols, decode_flash_task_contexts, identify_crash_elf,
    merge_stream_observations, output_tail, qmp_cpu_pc_sample,
)
from firmware_manifest import (  # noqa: E402
    ManifestError,
    canonical_json_sha256,
    import_package,
    load_device_profile,
    manifest_identity_payload,
    normalize_capability_declarations,
    validate_capabilities,
    validate_manifest_structure,
)
from legacy_device_config import (  # noqa: E402
    LegacyDeviceConfigError,
    apply_legacy_wifi_config,
)
from network_egress import (  # noqa: E402
    EgressEndpoint,
    EgressError,
    EgressGateway,
    endpoint_contains_address,
    requires_external_gateway,
    requires_external_ipv6,
)
from network_egress import (
    capability as egress_capability,
)
from network_policy import (  # noqa: E402
    NetworkPolicy,
    NetworkPolicyError,
    SANDBOX_RUNNER,
    build_sandbox_command,
    namespace_capability,
    qemu_user_netdev,
)
from device_service_namespace_recovery import (  # noqa: E402
    GATEWAY_HANDOFF_LOCK,
    GatewayColdRecoveryReceipt,
    claim_drained_gateway_handoff,
    namespace_runtime_scope,
    namespace_supervisor_identity,
    stop_namespace_supervisor,
)
from device_service_wifi_evidence import (  # noqa: E402
    captured_provision_station_dora, native_sta_data_plane,
)
from pcap_summary import PcapError, summarize_pcap  # noqa: E402
from pcap_tcp_fixture import POST_PORT as PCAP_POST_PORT, TCP_PORT as PCAP_TCP_PORT  # noqa: E402
from qemu_accel import core2_accel_args  # noqa: E402
from runtime_acl import (  # noqa: E402
    RuntimeACL,
    RuntimeACLError,
)
from run_profile_ui_test import (  # noqa: E402
    QMP,
    QMPCommandError,
    pointer_events,
    read_ppm,
    send_input,
    wait_qmp,
    write_rgb_png,
)
from run_tab5_ui_test import (  # noqa: E402
    admit_image as admit_tab5_image,
    capture_framebuffer,
    free_tcp_port,
    inject_touch,
    logical_to_raw_touch,
    orient_rgb565,
    rgb565_to_rgb,
)
from run_tab5_ui_test import (
    wait_for_path as wait_for_fs_path,
)
from run_tab5_ui_test import (
    wait_for_port as wait_for_tcp_port,
)
from run_tab5_ui_test import (
    write_png as write_tab5_png,
)
from storage_policy import StoragePolicy, directory_size_bytes  # noqa: E402
from unit_runtime import (  # noqa: E402
    NATIVE_CONTROL_DEFAULTS, NATIVE_INSTRUMENT_DEFAULTS, NATIVE_REGISTER_DEFAULTS, NATIVE_SENSOR_DEFAULTS,
    NATIVE_SERVOS8_HEX_FIELDS, UnitError, UnitRegistry,
    native_register_fixture,
)
from unit_adc_fixture import (  # noqa: E402
    CARDPUTER_FIXTURE,
    FIXTURE as UNIT_ADC_FIXTURE,
    apply_s3_adc_calibration,
    load_fixture as load_adc_fixture,
    verify_firmware as verify_adc_firmware,
)
from worker_auth import WorkerAuthError, WorkerAuthVerifier  # noqa: E402
from worker_directory import (  # noqa: E402
    WorkerDirectory,
    WorkerDirectoryError,
)
from worker_queue import WorkerJobQueue, WorkerQueueError  # noqa: E402
from worker_registry import WorkerRegistry, WorkerRegistryError  # noqa: E402
from xtensa_elf_symbols import (  # noqa: E402
    EM_RISCV,
    EM_XTENSA,
    ElfSymbolError,
    core2_native_hci_device_args,
    core2_native_vhci_addresses,
)

# These stock v2.5.5 builds reach headless startup but lack M5Things.
# Use the firmware's network-only boot option on these exact padded images.
_UIFLOW_NETWORK_ONLY_STOCK = {
    "atom-echo": "56923c50a25e7298cd33231afec41fd42965afbd4084584422006f03a2e441c7",
    "atomu": "c4497020ccd26cd51471a4f7725d72c060971013fa3feb45fcfcd91bb745d6fc",
}

DEFAULT_STATE_DIR = ROOT / "platform/.cache/service"
SERVICE_STATE_LOCK = ".device-service.lock"
RESERVED_SERVICE_STATE = (
    SERVICE_STATE_LOCK,
    "workbench-instance-id", "device-identities.json", "session-idempotency.json",
    "workbench-create-tickets.json", "workbench-session-create.json", "review-session-create.json",
    "workers.json", "jobs.json",
    "observations.sqlite", "preview-state.sqlite",
    "artifacts", "firmware", "program-revisions", "program-packages",
    "sessions", "evidence", "firmware-imports", "references", "flash-cache",
)
DEFAULT_MAX_SESSIONS = 12
DEFAULT_MAX_PER_DEVICE = 8
TAB5_ESP32SIM_I2S0_FLASH_SHA256S = frozenset({
    "2db431bf3ebd65d0cdbf015c008e23aad475aa5c14aeae73514c8e97b67f153f",  # speaker-1-corrected
    "89d1f4fd16cb0420e019d75fcc815a750605969a583752ba48d2e5646f322aa4",  # mic-1 playback
})
TAB5_I2C_DEVICES = (
    "1:0x32,fill=0",
    "1:0x41,fill=0,reg=0xFE=0x54,reg=0xFF=0x49,"
    "reg=0x02=0x19,reg=0x03=0x00,reg=0x04=0xB0",
    "1:0x43,fill=0,reg=0x01=0xA2",
    "1:0x44,fill=0,reg=0x01=0xA2,reg=0x0F=0x00",
    "1:0x68,fill=0,reg=0x00=0x24",
)
QMP_COMMAND_TIMEOUT = 2
QMP_START_TIMEOUT = 60
SESSION_STOP_WAIT_SECONDS = 1.0
# QAPI QKeyCode from the pinned Espressif QEMU base, qapi/ui.json:
# https://github.com/espressif/qemu/blob/40edccac415693c5130f91c01d84176ae6008566/qapi/ui.json
# send_key_event otherwise leaves unknown qcodes to a late QMP rejection.
QEMU_INPUT_QCODES = frozenset("""
unmapped shift shift_r alt alt_r ctrl ctrl_r menu esc 1 2 3 4 5 6 7 8 9 0
minus equal backspace tab q w e r t y u i o p bracket_left bracket_right ret
a s d f g h j k l semicolon apostrophe grave_accent backslash z x c v b n m
comma dot slash asterisk spc caps_lock f1 f2 f3 f4 f5 f6 f7 f8 f9 f10 num_lock
scroll_lock kp_divide kp_multiply kp_subtract kp_add kp_enter kp_decimal sysrq
kp_0 kp_1 kp_2 kp_3 kp_4 kp_5 kp_6 kp_7 kp_8 kp_9 less f11 f12 print home pgup
pgdn end left up down right insert delete stop again props undo front copy open
paste find cut lf help meta_l meta_r compose pause ro hiragana henkan yen
muhenkan katakanahiragana kp_comma kp_equals power sleep wake audionext
audioprev audiostop audioplay audiomute volumeup volumedown mediaselect mail
calculator computer ac_home ac_back ac_forward ac_refresh ac_bookmarks lang1
lang2 f13 f14 f15 f16 f17 f18 f19 f20 f21 f22 f23 f24
""".split())
MAX_ARTIFACT_BYTES = 96 * 1024 * 1024
MAX_ARTIFACT_CHUNK_BYTES = 8 * 1024 * 1024
MAX_SERIAL_READ = 256 * 1024
SESSION_IDEMPOTENCY_SCHEMA_VERSION = 1
MAX_SESSION_IDEMPOTENCY_ENTRIES = 4096
ACTIVE_STATES = {"provisioning", "flashing", "booting", "running"}
OCCUPIED_STATES = ACTIVE_STATES | {"stopping"}
CARDPUTER_ADV_CAP_CC1101_ENV = "M5SW_CARDPUTER_ADV_CAP_CC1101"
SPI_SD_READ_STATS_PROPERTY = "spi-sd-read-stats"
SPI_SD_READ_STATS_DEVICES = {"cardputer", "cardputer-adv"}
SPI_SD_READ_STATS_COUNTERS = ("reset_generation", "accepted_cmd17", "accepted_cmd18", "completed_blocks")
STICKS3_USB_SERIAL_JTAG_CAPTURE_ENV = "M5SW_USB_SERIAL_JTAG_CAPTURE"
ATOMS3_GC9107_ENV = "M5SW_ATOMS3_GC9107"
USB_SERIAL_JTAG_LOG_NAME = "usb-serial-jtag.log"
USB_CDC_LOG_NAME = "usb-cdc.log"
UART0_SERIAL_LOG_NAME = "uart0.log"
ALLOWED_RUNTIME_ENV = {
    CARDPUTER_ADV_CAP_CC1101_ENV,
    STICKS3_USB_SERIAL_JTAG_CAPTURE_ENV,
    ATOMS3_GC9107_ENV,
    "M5SW_CORE2_PMIC",
    "M5SW_ESPNOW_LOOPBACK",
    "M5SW_ESPNOW_PEER_CHANNEL",
    "M5SW_ESPNOW_PEER_FABRIC",
    "M5SW_ESPNOW_PEER_LOCAL_PORT",
    "M5SW_ESPNOW_PEER_LMK",
    "M5SW_ESPNOW_PEER_PUBLIC_MAC",
    "M5SW_ESPNOW_PEER_PMK",
    "M5SW_ESPNOW_PEER_REMOTE_PORT",
    "M5SW_ESPNOW_PEER_TRACE",
    "M5SW_ESPNOW_PEER_TX_RATE",
    "M5SW_ESPNOW_PEER_TX_PN_START",
    "M5SW_I2S_DMA_IRQ",
    "M5SW_I2S_PCM_FILE",
    "M5SW_I2S_RX_PCM_FILE",
    "M5SW_I2S_TRACE",
    "M5SW_RMT_RX_FILE",
    "M5SW_RMT_TX_FILE",
    "M5SW_RMT_TRACE",
    "M5SW_INPUT_TRACE",
    "M5SW_FT_TRACE",
    "M5SW_I2C_TRACE",
    "M5SW_CAMERA_TRACE",
    "M5SW_GDMA_TRACE",
    "M5SW_GPSPI_TRACE",
    "M5SW_SPI_XFER_TRACE",
    "M5SW_LCD_TRACE",
}
BOOLEAN_RUNTIME_TRACES = frozenset({
    ATOMS3_GC9107_ENV,
    STICKS3_USB_SERIAL_JTAG_CAPTURE_ENV,
    "M5SW_CAMERA_TRACE",
    "M5SW_ESPNOW_LOOPBACK",
    "M5SW_ESPNOW_PEER_FABRIC",
    "M5SW_ESPNOW_PEER_TRACE",
    "M5SW_GDMA_TRACE",
    "M5SW_GPSPI_TRACE",
    "M5SW_FT_TRACE",
    "M5SW_INPUT_TRACE",
    "M5SW_I2C_TRACE",
    "M5SW_LCD_TRACE",
    "M5SW_RMT_TRACE",
    "M5SW_SPI_XFER_TRACE",
})
CORE2_PMIC_VARIANTS = {"axp192", "axp2101"}
ESPNOW_PEER_TX_RATES = frozenset({
    1,
    2,
    6,
    9,
    11,
    12,
    18,
    24,
    36,
    48,
    54,
})
PLAIN_QEMU_AUDIO_DEVICES = frozenset({
    "cores3",
    "cardputer",
    "cardputer-adv",
    "stopwatch",
    "sticks3",
    "core2",
})
NETWORK_LANE = ROOT / "platform/tools/network_lane.py"
BLE_PROBE = ROOT / "platform/tools/ble_probe.py"
UNIFIED_HTTP_GUESTFWD = (
    ROOT / "platform/tools/unified_http_guestfwd.py"
)
NATIVE_VHCI_GDB_SCRIPT = (
    ROOT / "tests/uiflow2/core2_radio_probe/native_vhci_bridge.gdb"
)
DEFAULT_NETWORK_EMULATOR = (
    ROOT
    / ".work/esp-emu-versions/0.50.0"
    / "esp-emu-0.50.0-aarch64-apple-darwin/esp-emu"
)
GENERIC_WIFI_PROFILE = "generic-observe"
SOFTAP_PROFILE_BOARDS = {**SOFTAP_PROFILE_BOARDS, S3_WATCH_PROFILE: frozenset({"sticks3"})}
UNIX_WIFI_PEER_OPERATIONS = {
    **dict.fromkeys(SOFTAP_PROFILE_BOARDS, SOFTAP_ACL_OPERATION),
    STICKS3_PROVISION_PROFILE: PROVISION_ACL_OPERATION,
    STOPWATCH_PROVISION_PROFILE: PROVISION_ACL_OPERATION,
    STA_TIME_PROFILE: STA_TIME_ACL_OPERATION,
    REVIEW_STA_PROFILE: "network.sta.review",
}
UNIX_WIFI_PEER_PROFILES = frozenset(UNIX_WIFI_PEER_OPERATIONS)
ESP32SIM_LEGACY_NETWORK_PROFILES = frozenset({
    STICKS3_PROVISION_PROFILE, STOPWATCH_PROVISION_PROFILE,
    PAPERCOLOR_UNIFIED_PROFILE, CARDPUTER_SOFTAP_PROFILE,
})
ESP32SIM_CAPTURE_PROFILES = ESP32SIM_LEGACY_NETWORK_PROFILES | {REVIEW_STA_PROFILE}
UNIFIED_HTTP_PORTS = {
    GENERIC_WIFI_PROFILE: 18192,
    CORE2_WIFI_PROFILE: 18192,
    STICKS3_WIFI_PROFILE: 18080,
    NANOC6_HCI_BLE_PROFILE: 18090,
    NESSO_UNIFIED_PROFILE: 18091,
    STICKS3_UNIFIED_PROFILE: 18080,
    CORES3_UNIFIED_PROFILE: 18081,
    CARDPUTER_ADV_UNIFIED_PROFILE: 18082,
    STOPWATCH_UNIFIED_PROFILE: 18083,
    ATOMS3R_UNIFIED_PROFILE: 18084,
    PAPERCOLOR_UNIFIED_PROFILE: 18085,
    PAPERMONO_UNIFIED_PROFILE: 18086,
    STACKCHAN_UNIFIED_PROFILE: 18087,
    STAMPLC_UNIFIED_PROFILE: 18088,
    CORE2_UNIFIED_PROFILE: 18089,
    CORE2_NATIVE_VHCI_PROFILE: 18089,
    CORE2_NATIVE_HCI_PROFILE: 18089,
}
QEMU_WIFI_RUNTIME = "qemu-wifi"
QEMU_BLE_RUNTIME = "qemu-ble"
QEMU_UNIFIED_RUNTIME = "qemu-unified"
QEMU_RADIO_RUNTIMES = frozenset(
    {QEMU_WIFI_RUNTIME, QEMU_BLE_RUNTIME, QEMU_UNIFIED_RUNTIME}
)
QEMU_QMP_RUNTIMES = frozenset({"qemu", *QEMU_RADIO_RUNTIMES})
# History includes the runtimes that session_runtime rejects for new leases.
SESSION_RUNTIMES = frozenset({"qemu", "network", esp32sim.RUNTIME, *QEMU_RADIO_RUNTIMES})
STOPWATCH_SAVED_NVS_FIXTURE = {
    "partition_label": "nvs",
    "image_artifact_id": "6e1f5296e41a7f2a3ed94e2898d030e10d259cb6d9e2f0fbef90d6f6c87974fd",
}
SINGLE_GUEST_PROFILES = frozenset(
    {*UNIFIED_PROFILES, NESSO_UNIFIED_PROFILE}
)


def controlled_http_requests_match(requests: list[dict]) -> bool:
    return bool(requests) and all(
        item.get("path") == "/unified"
        and item.get("host") == "qemu.test"
        for item in requests
    )


CORE2_HCI_GATT_MARKERS = (
    "CORE2_HCI_BLE_READY",
    "CORE2_HCI_BLE_RX",
    "CORE2_HCI_BLE_ACK_SENT",
)
CORE2_HCI_PROBE_MARKERS = (
    "BLE_BUMBLE_FOUND",
    "BLE_BUMBLE_CONNECTED",
    "BLE_BUMBLE_GATT_DISCOVERED",
    "BLE_BUMBLE_SUBSCRIBED",
    "BLE_BUMBLE_WRITE",
    "BLE_BUMBLE_NOTIFICATION_OK",
    "BLE_BUMBLE_PASS",
)
NANOC6_HCI_BLE_MARKERS = (
    "NANOC6_HCI_BOARD 140",
    "NANOC6_HCI_RGB 1 00FF00",
    "NANOC6_HCI_BLUE 1",
    "NANOC6_HCI_IR 0x56 0xA3",
    "NANOC6_HCI_WIFI_SCAN",
    "NANOC6_HCI_WIFI_CONNECTED 10.0.2.15",
    "NANOC6_HCI_HTTP_PASS",
    "NANOC6_HCI_BUTTON_PRESS",
    "NANOC6_HCI_BUTTON_RELEASE",
    "NANOC6_HCI_BLE_RX",
    "NANOC6_HCI_BLE_ACK_SENT",
    "NANOC6_HCI_READY",
)
NANOC6_BLE_IDENTITY = ("M5-NANOC6-HCI", "M5_NANOC6_HCI")
NESSO_UNIFIED_MARKERS = (
    "UNIFIED_NESSO_BOARD 23",
    "UNIFIED_NESSO_DISPLAY 135 240",
    "UNIFIED_NESSO_POWER 100 4300 1",
    "UNIFIED_NESSO_IMU 0.25 -0.50 0.75 10.0 -20.0 30.0",
    "UNIFIED_NESSO_LORA M5LORA",
    "UNIFIED_NESSO_IR 0x56 0xA3",
    "UNIFIED_NESSO_BUZZER 3500",
    "UNIFIED_NESSO_WIFI_SCAN",
    "UNIFIED_NESSO_WIFI_CONNECTED 10.0.2.15",
    "UNIFIED_NESSO_HTTP_PASS",
    "UNIFIED_NESSO_TOUCH",
    "UNIFIED_NESSO_BUTTON 1",
    "UNIFIED_NESSO_BLE_RX",
    "UNIFIED_NESSO_BLE_ACK_SENT",
    "UNIFIED_NESSO_READY",
)
NESSO_BLE_IDENTITY = ("M5-NESSO-UNIFIED", "M5_NESSO_UNIFIED")
STICKS3_UNIFIED_MARKERS = (
    "UNIFIED_STICKS3_WIFI_CONNECTED",
    "UNIFIED_STICKS3_HTTP_PASS",
    "UNIFIED_STICKS3_BLE_RX",
    "UNIFIED_STICKS3_BLE_ACK_SENT",
)
CORES3_UNIFIED_MARKERS = (
    "UNIFIED_CORES3_WIFI_CONNECTED",
    "UNIFIED_CORES3_HTTP_PASS",
    "UNIFIED_CORES3_BLE_RX",
    "UNIFIED_CORES3_BLE_ACK_SENT",
)
CARDPUTER_ADV_UNIFIED_MARKERS = (
    "UNIFIED_CARDPUTER_WIFI_CONNECTED",
    "UNIFIED_CARDPUTER_HTTP_PASS",
    "UNIFIED_CARDPUTER_BLE_RX",
    "UNIFIED_CARDPUTER_BLE_ACK_SENT",
)
STOPWATCH_UNIFIED_MARKERS = (
    "UNIFIED_STOPWATCH_WIFI_CONNECTED",
    "UNIFIED_STOPWATCH_HTTP_PASS",
    "UNIFIED_STOPWATCH_BLE_RX",
    "UNIFIED_STOPWATCH_BLE_ACK_SENT",
)
ATOMS3R_UNIFIED_MARKERS = (
    "UNIFIED_ATOMS3R_WIFI_CONNECTED",
    "UNIFIED_ATOMS3R_HTTP_PASS",
    "UNIFIED_ATOMS3R_BLE_RX",
    "UNIFIED_ATOMS3R_BLE_ACK_SENT",
)
PAPERCOLOR_UNIFIED_MARKERS = (
    "UNIFIED_PAPERCOLOR_WIFI_CONNECTED",
    "UNIFIED_PAPERCOLOR_HTTP_PASS",
    "UNIFIED_PAPERCOLOR_BLE_RX",
    "UNIFIED_PAPERCOLOR_BLE_ACK_SENT",
)
PAPERMONO_UNIFIED_MARKERS = (
    "UNIFIED_PAPERMONO_WIFI_CONNECTED",
    "UNIFIED_PAPERMONO_HTTP_PASS",
    "UNIFIED_PAPERMONO_BLE_RX",
    "UNIFIED_PAPERMONO_BLE_ACK_SENT",
)
STACKCHAN_UNIFIED_MARKERS = (
    "UNIFIED_STACKCHAN_WIFI_CONNECTED",
    "UNIFIED_STACKCHAN_HTTP_PASS",
    "UNIFIED_STACKCHAN_BLE_RX",
    "UNIFIED_STACKCHAN_BLE_ACK_SENT",
)
STAMPLC_UNIFIED_MARKERS = (
    "UNIFIED_STAMPLC_WIFI_CONNECTED",
    "UNIFIED_STAMPLC_HTTP_PASS",
    "UNIFIED_STAMPLC_BLE_RX",
    "UNIFIED_STAMPLC_BLE_ACK_SENT",
)
CORE2_UNIFIED_MARKERS = (
    "UNIFIED_CORE2_WIFI_CONNECTED",
    "UNIFIED_CORE2_HTTP_PASS",
    "UNIFIED_CORE2_PUBLIC_DNS",
    "UNIFIED_CORE2_PUBLIC_HTTP_PASS",
    "UNIFIED_CORE2_BLE_RX",
    "UNIFIED_CORE2_BLE_ACK_SENT",
)
UNIFIED_MARKERS = {
    STICKS3_UNIFIED_PROFILE: STICKS3_UNIFIED_MARKERS,
    CORES3_UNIFIED_PROFILE: CORES3_UNIFIED_MARKERS,
    CARDPUTER_ADV_UNIFIED_PROFILE: CARDPUTER_ADV_UNIFIED_MARKERS,
    STOPWATCH_UNIFIED_PROFILE: STOPWATCH_UNIFIED_MARKERS,
    ATOMS3R_UNIFIED_PROFILE: ATOMS3R_UNIFIED_MARKERS,
    PAPERCOLOR_UNIFIED_PROFILE: PAPERCOLOR_UNIFIED_MARKERS,
    PAPERMONO_UNIFIED_PROFILE: PAPERMONO_UNIFIED_MARKERS,
    STACKCHAN_UNIFIED_PROFILE: STACKCHAN_UNIFIED_MARKERS,
    STAMPLC_UNIFIED_PROFILE: STAMPLC_UNIFIED_MARKERS,
    CORE2_UNIFIED_PROFILE: CORE2_UNIFIED_MARKERS,
    CORE2_NATIVE_VHCI_PROFILE: CORE2_UNIFIED_MARKERS,
    CORE2_NATIVE_HCI_PROFILE: CORE2_UNIFIED_MARKERS,
}
UNIFIED_READY_MARKERS = {
    NANOC6_HCI_BLE_PROFILE: "NANOC6_HCI_READY",
    NESSO_UNIFIED_PROFILE: "UNIFIED_NESSO_READY",
    STICKS3_UNIFIED_PROFILE: "UNIFIED_STICKS3_READY",
    CORES3_UNIFIED_PROFILE: "UNIFIED_CORES3_READY",
    CARDPUTER_ADV_UNIFIED_PROFILE: "UNIFIED_CARDPUTER_READY",
    STOPWATCH_UNIFIED_PROFILE: "UNIFIED_STOPWATCH_READY",
    ATOMS3R_UNIFIED_PROFILE: "UNIFIED_ATOMS3R_READY",
    PAPERCOLOR_UNIFIED_PROFILE: "UNIFIED_PAPERCOLOR_READY",
    PAPERMONO_UNIFIED_PROFILE: "UNIFIED_PAPERMONO_READY",
    STACKCHAN_UNIFIED_PROFILE: "UNIFIED_STACKCHAN_READY",
    STAMPLC_UNIFIED_PROFILE: "UNIFIED_STAMPLC_READY",
    CORE2_UNIFIED_PROFILE: "UNIFIED_CORE2_READY",
    CORE2_NATIVE_VHCI_PROFILE: "UNIFIED_CORE2_READY",
    CORE2_NATIVE_HCI_PROFILE: "UNIFIED_CORE2_READY",
}
UNIFIED_HTTP_BODIES = {
    GENERIC_WIFI_PROFILE: b"M5_NATIVE_STA_BODY_V1\n",
    CORE2_WIFI_PROFILE: b"M5_NATIVE_STA_BODY_V1\n",
    STICKS3_WIFI_PROFILE: b"STICKS3_WIFI_OK\n",
    NANOC6_HCI_BLE_PROFILE: b"UNIFIED_NANOC6_OK\n",
    NESSO_UNIFIED_PROFILE: b"UNIFIED_NESSO_OK\n",
    STICKS3_UNIFIED_PROFILE: b"UNIFIED_STICKS3_OK\n",
    CORES3_UNIFIED_PROFILE: b"UNIFIED_CORES3_OK\n",
    CARDPUTER_ADV_UNIFIED_PROFILE: b"UNIFIED_CARDPUTER_OK\n",
    STOPWATCH_UNIFIED_PROFILE: b"UNIFIED_STOPWATCH_OK\n",
    ATOMS3R_UNIFIED_PROFILE: b"UNIFIED_ATOMS3R_OK\n",
    PAPERCOLOR_UNIFIED_PROFILE: b"UNIFIED_PAPERCOLOR_OK\n",
    PAPERMONO_UNIFIED_PROFILE: b"UNIFIED_PAPERMONO_OK\n",
    STACKCHAN_UNIFIED_PROFILE: b"UNIFIED_STACKCHAN_OK\n",
    STAMPLC_UNIFIED_PROFILE: b"UNIFIED_STAMPLC_OK\n",
    CORE2_UNIFIED_PROFILE: b"UNIFIED_CORE2_OK\n",
    CORE2_NATIVE_VHCI_PROFILE: b"UNIFIED_CORE2_OK\n",
    CORE2_NATIVE_HCI_PROFILE: b"UNIFIED_CORE2_OK\n",
}
UNIFIED_BLE_IDENTITIES = {
    "nanoc6": NANOC6_BLE_IDENTITY,
    "nesso-n1": NESSO_BLE_IDENTITY,
    "sticks3": ("M5-STICKS3-UNIFIED", "M5_STICKS3_UNIFIED"),
    "cores3": ("M5-CORES3-UNIFIED", "M5_CORES3_UNIFIED"),
    "cardputer-adv": ("M5-CPTR-ADV-UNIFIED", "M5_CPTR_ADV"),
    "stopwatch": ("M5-STOPWATCH-UNIFIED", "M5_STOPWATCH_U"),
    "atoms3r": ("M5-ATOMS3R-UNIFIED", "M5_ATOMS3R_U"),
    "papercolor": ("M5-PAPERCOLOR-UNIFIED", "M5_PAPERCOLOR_U"),
    "papermono": ("M5-PAPERMONO-UNIFIED", "M5_PAPERMONO_U"),
    "stackchan": ("M5-STACKCHAN-UNIFIED", "M5_STACKCHAN_U"),
    "stamplc": ("M5-STAMPLC-UNIFIED", "M5_STAMPLC_U"),
    "core2": ("M5-CORE2-UNIFIED", "M5_CORE2_UNIFIED"),
}
STACKCHAN_UNIFIED_QOM = (
    ("/machine/aw9523", "input-bits", 61439),
    ("/machine/ina226", "bus-voltage-mv", 4000),
    ("/machine/ina226", "current-ma", 250),
    ("/machine/ina226", "shunt-ohms", 0.08),
    ("/machine/pcf8563", "unix-time", 1792630923),
    ("/machine/ltr553", "light-level", 640),
    ("/machine/ltr553", "proximity-level", 321),
    ("/machine/axp2101", "vbat-mv", 4000),
    ("/machine/axp2101", "vin-mv", 5000),
    ("/machine/axp2101", "charging", True),
    ("/machine/bmm150", "mag-x", 30),
    ("/machine/bmm150", "mag-y", -20),
    ("/machine/bmm150", "mag-z", 45),
    ("/machine/bmi270", "accel-x", 0.25),
    ("/machine/bmi270", "accel-y", -0.5),
    ("/machine/bmi270", "accel-z", 0.75),
    ("/machine/bmi270", "gyro-x", 10),
    ("/machine/bmi270", "gyro-y", -20),
    ("/machine/bmi270", "gyro-z", 30),
)
STAMPLC_UNIFIED_QOM = (
    ("/machine/lm75-48", "temperature-c", 37.5),
    ("/machine/ina226-40", "bus-voltage-mv", 4000),
    ("/machine/ina226-40", "current-ma", 250),
    ("/machine/ina226-40", "shunt-ohms", 0.08),
    ("/machine/aw9523-59", "input-bits", 61680),
    ("/machine/rx8130-32", "unix-time", 1792630923),
)
CORE2_UNIFIED_QOM = (
    ("/machine/axp2101", "vbat-mv", 4000),
    ("/machine/axp2101", "vin-mv", 5000),
    ("/machine/axp2101", "charging", True),
    ("/machine/ina3221-40", "bus1-mv", 4800),
    ("/machine/ina3221-40", "current1-ma", 240),
    ("/machine/ina3221-40", "shunt-ohms", 0.01),
    ("/machine/pcf8563", "unix-time", 1792630923),
    ("/machine/mpu6886", "accel-x", 0.25),
    ("/machine/mpu6886", "accel-y", -0.5),
    ("/machine/mpu6886", "accel-z", 0.75),
    ("/machine/mpu6886", "gyro-x", 10),
    ("/machine/mpu6886", "gyro-y", -20),
    ("/machine/mpu6886", "gyro-z", 30),
)


def iso_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def redacted_network_config(config: dict | None) -> dict:
    safe = dict(config or {})
    for key in ("password", "wifi_password", "firmware_ap_password", "psk"):
        if key in safe and safe[key] is not None:
            safe[key] = "<redacted>"
    for key in STA_STREAM_PORTS:
        fixture = safe.get(key)
        if isinstance(fixture, dict) and "request_hex" in fixture:
            request = bytes.fromhex(fixture["request_hex"])
            response = bytes.fromhex(fixture["response_hex"])
            safe[key] = {"request_bytes": len(request), "request_sha256": hashlib.sha256(request).hexdigest(),
                         "response_bytes": len(response), "response_sha256": hashlib.sha256(response).hexdigest()}
    return safe


def qemu_station_mac(session_id: str) -> str:
    digest = hashlib.sha256(
        f"m5stack-qemu-wifi:{session_id}".encode()
    ).digest()
    return ":".join(
        f"{value:02x}"
        for value in (0x02, digest[0], digest[1], digest[2], digest[3], digest[4])
    )


def set_s3_efuse_mac(efuse: bytearray, mac: str) -> None:
    raw = bytes.fromhex(mac.replace(":", ""))
    if len(raw) != 6 or len(efuse) < 30:
        raise ValueError("ESP32-S3 eFuse MAC fixture is invalid")
    efuse[24:30] = raw[::-1]


def set_c6_efuse_mac(efuse: bytearray, mac: str) -> None:
    raw = bytes.fromhex(mac.replace(":", ""))
    if len(raw) != 6 or len(efuse) < 32:
        raise ValueError("ESP32-C6 eFuse MAC fixture is invalid")
    # C6 BLK1 MAC reads bits 40,32,...,0; MAC_EXT reads bits 56,48.
    # The guest inserts ff:fe between the two halves for IEEE 802.15.4.
    # These are controller backing bytes, not a guest API return override.
    efuse[24:32] = raw[::-1] + b"\xfe\xff"


def set_esp32_efuse_mac(efuse: bytearray, mac: str) -> None:
    raw = bytes.fromhex(mac.replace(":", ""))
    if len(raw) != 6 or len(efuse) < 11:
        raise ValueError("ESP32 eFuse MAC fixture is invalid")
    # ESP_EFUSE_MAC_FACTORY reads BLK0 bits 72,64,...,32; the CRC byte
    # occupies bits 80..87. Match esp_rom_efuse_mac_address_crc8(raw, 6).
    crc = 0
    for value in raw:
        crc ^= value
        for _ in range(8):
            crc = (crc >> 1) ^ (0x8C if crc & 1 else 0)
    efuse[4:10] = raw[::-1]
    efuse[10] = crc


def prepare_qemu_efuse_identity(efuse: bytearray, spec: DeviceSpec, session_id: str,
                                identity: dict | None = None) -> dict:
    """Provision only an eFuse drive that this board actually attaches."""
    if spec.efuse_driver == "none":
        return {"status": "unprovisioned", "driver": None,
                "reason": "efuse_drive_not_attached"}
    writers = {
        ("qemu-esp32s3", "nvram.esp32s3.efuse"): set_s3_efuse_mac,
        ("qemu-esp32lx6", "nvram.esp32.efuse"): set_esp32_efuse_mac,
        ("qemu-esp32c6", "nvram.esp32c6.efuse"): set_c6_efuse_mac,
    }
    writer = writers.get((spec.backend, spec.efuse_driver))
    if writer is None:
        return {"status": "unprovisioned", "driver": spec.efuse_driver,
                "reason": "identity_fixture_not_supported"}
    resolved = identity or {"source": "session-fixture", "mac": qemu_station_mac(session_id)}
    writer(efuse, resolved["mac"])
    return {"status": "provisioned", **resolved, "driver": spec.efuse_driver}


def set_qemu_efuse_package(efuse: bytearray, backend: str, package: int) -> None:
    """Encode the exact SoC package field without modifying adjacent eFuses."""
    if type(package) is not int or not 0 <= package <= 7:
        raise ValueError("QEMU eFuse package must be an integer from 0 to 7")
    if backend == "qemu-esp32s3":
        offset, shift = 36, 21
    elif backend == "qemu-esp32lx6":
        offset, shift = 12, 9
    else:
        raise ValueError(f"No package eFuse encoding for backend {backend}")
    if len(efuse) < offset + 4:
        raise ValueError("QEMU eFuse fixture is too short for its package field")
    word = int.from_bytes(efuse[offset : offset + 4], "little")
    mask = 7 << shift
    efuse[offset : offset + 4] = (
        (word & ~mask) | (package << shift)
    ).to_bytes(4, "little")


def require_allowlist_http_fixture(
    profile: str,
    policy: NetworkPolicy,
    *,
    http_fixture: bool = True,
    dns_host_records: dict[str, str] | None = None,
    cname_records: dict[str, str] | None = None,
) -> None:
    if policy.egress != "allowlist" or (
        http_fixture and profile in UNIFIED_HTTP_PORTS
    ):
        return
    default_hosts = set(policy.allowed_hosts).difference(dns_host_records or (), cname_records or ())
    controlled_names = default_hosts or policy.allowed_domains
    if controlled_names and policy.dns == "controlled":
        slirp_host = ipaddress.ip_address("10.0.2.2")
        if not any(
            endpoint_contains_address(endpoint, slirp_host)
            for endpoint in policy.allowed_endpoints
        ):
            raise ServiceError(
                "allowlist_not_supported",
                "dns=controlled Host/domain allowlists resolve to "
                "10.0.2.2 and require a controlled HTTP profile or an "
                "exact 10.0.2.2 endpoint",
                400,
            )
        return
    if policy.allowed_endpoints:
        return
    raise ServiceError(
        "allowlist_not_supported",
        "network.policy.egress=allowlist requires allowed_endpoints or a "
        "profile with a controlled HTTP fixture",
        400,
    )


def implicit_allowlist_endpoints(
    profile: str,
) -> tuple[EgressEndpoint, ...]:
    port = UNIFIED_HTTP_PORTS.get(profile)
    if port is None:
        return ()
    return (EgressEndpoint(protocol="tcp", address="10.0.2.2", port=port),)


def require_network_capabilities(policy: NetworkPolicy) -> None:
    if policy.isolation != "namespace":
        return
    if namespace_capability()["status"] != "PASS":
        raise ServiceError(
            "network_isolation_unavailable",
            "network namespace isolation is unavailable on this runtime",
            503,
        )
    if policy.egress != "allowlist":
        return
    capability = egress_capability(
        require_gateway=requires_external_gateway(
            policy.allowed_endpoints
        ),
        require_ipv6=requires_external_ipv6(policy.allowed_endpoints),
    )
    if capability["status"] != "PASS":
        raise ServiceError(
            "egress_policy_unavailable",
            "; ".join(capability["errors"]),
            503,
        )


def qemu_pcap_options(path: Path, *, netdev: str = "wifi0") -> list[str]:
    return [
        "-object",
        (
            f"filter-dump,id=netdump,netdev={netdev},"
            f"file={path},maxlen=262144"
        ),
    ]


def atomic_write_json(path: Path, payload: Any) -> None:
    """Write JSON without exposing a partially-written session record."""

    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
    temporary.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    )
    os.replace(temporary, path)


def inspect_process(pid: int) -> dict[str, Any]:
    """Return a PID identity snapshot suitable for safe re-attach."""

    if not isinstance(pid, int) or isinstance(pid, bool) or pid <= 0:
        return {"exists": False, "start_token": None, "command": None}
    try:
        os.kill(pid, 0)
    except (ProcessLookupError, PermissionError):
        return {"exists": False, "start_token": None, "command": None}

    def probe(field: str) -> str | None:
        try:
            result = subprocess.run(
                [
                    "ps",
                    "-ww",
                    "-p",
                    str(pid),
                    "-o",
                    f"{field}=",
                ],
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                timeout=2,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired):
            return None
        value = result.stdout.strip()
        return value if result.returncode == 0 and value else None

    start_token = probe("lstart")
    command = probe("command")
    return {
        "exists": bool(start_token and command),
        "start_token": start_token,
        "command": command,
    }


class UnifiedHttpFixture:
    """Controlled HTTP endpoint used by a unified board probe."""

    def __init__(
        self,
        log_path: Path,
        body: bytes = b"UNIFIED_STICKS3_OK\n",
        port: int = 18080,
        *,
        seed_requests: list[dict[str, Any]] | None = None,
        generation: int = 1,
    ):
        self.requests: list[dict[str, Any]] = [
            dict(item) for item in (seed_requests or [])
        ]
        self.log_path = log_path
        self.generation = max(1, int(generation))
        self._lock = threading.RLock()
        owner = self

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self) -> None:
                record = {
                    "path": self.path,
                    "host": self.headers.get("Host", ""),
                    "received_at": iso_now(),
                    "fixture_generation": owner.generation,
                }
                with owner._lock:
                    owner.requests.append(record)
                    owner._persist_locked()
                self.send_response(200)
                self.send_header("Content-Type", "text/plain")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, _format: str, *_args: object) -> None:
                return

        self.server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
        self.thread = threading.Thread(
            target=self.server.serve_forever,
            name="m5-unified-http",
            daemon=True,
        )
        self.thread.start()

    def _persist_locked(self) -> None:
        atomic_write_json(self.log_path, self.requests)

    def request_snapshot(self) -> list[dict[str, Any]]:
        with self._lock:
            return [dict(item) for item in self.requests]

    def close(self) -> None:
        with self._lock:
            self._persist_locked()
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)


def resolve_nvs_partition(
    firmware_path: Path,
    *,
    flash_size: int,
    partition_label: str,
) -> dict:
    data = firmware_path.read_bytes()
    table = parse_partition_table(data, image_size=flash_size)
    if not table["valid"]:
        raise ServiceError(
            "invalid_firmware_partition_table",
            "cannot apply NVS fixture: "
            + "; ".join(table.get("errors", ["invalid partition table"])),
            409,
        )
    matches = [
        partition
        for partition in table["partitions"]
        if partition["type"] == 1
        and partition["subtype"] == 2
        and partition["label"] == partition_label
    ]
    if not matches:
        raise ServiceError(
            "nvs_partition_not_found",
            f"firmware has no NVS partition labelled {partition_label!r}",
            409,
        )
    return dict(matches[0])


def native_vhci_gdb_path() -> Path:
    raw_path = os.environ.get("M5_XTENSA_GDB")
    if raw_path:
        path = Path(raw_path)
    else:
        candidates = sorted(
            (
                Path.home()
                / ".espressif/tools/xtensa-esp-elf-gdb"
            ).glob("*/xtensa-esp-elf-gdb/bin/xtensa-esp32-elf-gdb")
        )
        path = candidates[-1] if candidates else Path()
    if (
        not path
        or not path.is_file()
        or not os.access(path, os.X_OK)
        or not NATIVE_VHCI_GDB_SCRIPT.is_file()
    ):
        raise ServiceError(
            "native_bt_backend_unavailable",
            "native Core2 VHCI requires an executable xtensa GDB and bridge",
            503,
        )
    return path


def parse_qemu_wifi_execution(
    spec: DeviceSpec,
    value: Any,
) -> dict:
    if spec.id == "core2":
        default_profile = CORE2_WIFI_PROFILE
        supported_profile = CORE2_WIFI_PROFILE
        nic = "misc.esp32_wifi"
    elif spec.id == "sticks3":
        default_profile = STICKS3_WIFI_PROFILE
        supported_profile = STICKS3_WIFI_PROFILE
        nic = "misc.esp32s3.wifi"
    elif spec.backend in {"qemu-esp32s3", "qemu-esp32lx6"}:
        default_profile = GENERIC_WIFI_PROFILE
        supported_profile = GENERIC_WIFI_PROFILE
        nic = (
            "misc.esp32s3.wifi"
            if spec.backend == "qemu-esp32s3"
            else "misc.esp32_wifi"
        )
    else:
        raise ServiceError(
            "qemu_wifi_not_supported",
            (
                "qemu-wifi is supported for Core2, StickS3 and generic "
                "ESP32 / ESP32-S3 observe profiles"
            ),
            409,
        )
    if value is None:
        value = {}
    if not isinstance(value, dict):
        raise ServiceError("invalid_network", "network must be an object", 400)
    profile = value.get("profile", default_profile)
    streams = parse_sta_stream_fixtures(value)
    if streams and (profile != GENERIC_WIFI_PROFILE or spec.id not in {"cardputer", "cardputer-adv"}):
        raise ServiceError("invalid_network", "local STA stream fixtures require Cardputer/ADV generic-observe", 400)
    if profile == REVIEW_STA_PROFILE:
        review_nic = review_sta_board_nic(spec)
        if review_nic is None:
            raise ServiceError("unsupported_network_profile", f"review-sta is not admitted for {spec.id}", 409)
        return parse_review_sta(value, nic=review_nic)
    if profile == STA_TIME_PROFILE:
        if spec.id != STA_TIME_DEVICE:
            raise ServiceError("unsupported_network_profile", "local time fixture requires Cardputer ADV", 400)
        if (set(value) - {"profile", "capture_pcap", "withhold_ntp"}
                or value.get("capture_pcap", True) is not True
                or type(value.get("withhold_ntp", False)) is not bool):
            raise ServiceError(
                "invalid_network", "local time fixture accepts profile, capture_pcap=true and withhold_ntp", 400,
            )
        return {
            "profile": profile, "net_mode": "unix-socketpair", "nic": SOFTAP_NIC,
            "capture_pcap": True, "http_fixture": False, "wifi_ssid": STA_TIME_SSID,
            "wifi_auth": "open", "withhold_ntp": value.get("withhold_ntp", False),
        }
    if profile == STOPWATCH_PROVISION_PROFILE and (
        spec.id != "stopwatch" or spec.backend != "qemu-esp32s3"
        or getattr(spec, "machine", None) != "m5stopwatch"
        or getattr(spec, "service_kind", None) != "qemu"
    ):
        raise ServiceError("unsupported_network_profile", "StopWatch provisioning requires its exact native board", 400)
    if profile == S3_WATCH_PROFILE:
        if (spec.id != "sticks3" or spec.machine != "m5sticks3"
                or spec.backend != "qemu-esp32s3" or spec.service_kind != "qemu"):
            raise ServiceError("unsupported_network_profile", "S3-watch WPA2 peer requires the exact StickS3 model", 400)
        return parse_s3_watch_config(value)
    if isinstance(profile, str) and spec.id in SOFTAP_PROFILE_BOARDS.get(profile, ()):
        if set(value) - {"profile", "capture_pcap"} or value.get("capture_pcap", True) is not True:
            raise ServiceError(
                "invalid_network",
                "open SoftAP fixture accepts only profile and capture_pcap=true",
                400,
            )
        config = {
            "profile": profile, "net_mode": "unix-socketpair",
            "nic": SOFTAP_NIC, "capture_pcap": True, "http_fixture": False,
        }
        if profile in {STICKS3_PROVISION_PROFILE, STOPWATCH_PROVISION_PROFILE}:
            config.update(wifi_ssid=PROVISION_SSID, wifi_auth="open")
        return config
    if profile != supported_profile:
        raise ServiceError(
            "unsupported_network_profile",
            f"unsupported qemu-wifi profile: {profile!r}",
            400,
        )
    http_fixture = value.get("http_fixture", profile not in {GENERIC_WIFI_PROFILE, CORE2_WIFI_PROFILE})
    if not isinstance(http_fixture, bool):
        raise ServiceError(
            "invalid_network",
            "network.http_fixture must be a boolean",
            400,
        )
    net_mode = value.get("net_mode", "user")
    if net_mode != "user":
        raise ServiceError(
            "invalid_network",
            "qemu-wifi currently supports only net_mode=user",
            400,
        )
    expected_markers = value.get("expected_markers", [])
    if (
        not isinstance(expected_markers, list)
        or len(expected_markers) > 16
        or any(
            not isinstance(marker, str) or not 1 <= len(marker) <= 200
            for marker in expected_markers
        )
    ):
        raise ServiceError(
            "invalid_network",
            "network.expected_markers must contain at most 16 short strings",
            400,
        )
    attempts = value.get("attempts", 5)
    if not isinstance(attempts, int) or not 1 <= attempts <= 10:
        raise ServiceError(
            "invalid_network",
            "network.attempts must be an integer from 1 to 10",
            400,
        )
    udp_fixture = parse_udp_fixture(value.get("udp_fixture"))
    endpoints = implicit_allowlist_endpoints(profile) if http_fixture else ()
    if udp_fixture:
        endpoints += (EgressEndpoint(protocol="udp", address="10.0.2.2", port=int(udp_fixture["port"])),)
    endpoints += tuple(EgressEndpoint(protocol="tcp", address="10.0.2.2", port=STA_STREAM_PORTS[key]) for key in streams)
    policy = parse_network_policy(value.get("policy"), implicit_endpoints=endpoints)
    generic_http_fixture = profile == GENERIC_WIFI_PROFILE and http_fixture
    core2_http_fixture = profile == CORE2_WIFI_PROFILE and http_fixture
    if (udp_fixture or generic_http_fixture or core2_http_fixture) and (
        policy.isolation != "namespace" or policy.egress not in {"lab-only", "allowlist"}
    ):
        raise ServiceError(
            "invalid_network",
            "native UDP and contained HTTP fixtures require a lab-only or allowlist namespace",
            400,
        )
    if core2_http_fixture and (
        policy.allowed_domains or any(endpoint not in endpoints for endpoint in policy.allowed_endpoints)
        or value.get("cname_records") or value.get("hostfwd")
        or value.get("wifi_auth", "open") != "open" or value.get("wifi_password")
    ):
        raise ServiceError(
            "invalid_network",
            "Core2 HTTP fixture requires Open Wi-Fi and only local fixture endpoints",
            400,
        )
    if streams and (
        policy.isolation != "namespace" or policy.egress != "allowlist"
        or policy.allowed_domains or any(endpoint not in endpoints for endpoint in policy.allowed_endpoints)
        or value.get("cname_records") or value.get("hostfwd")
        or value.get("capture_pcap", True) is not True
    ):
        raise ServiceError("invalid_network", "local STA stream fixtures require a captured namespace with only local fixture endpoints", 400)
    cname_records = parse_dns_cname_records(
        value.get("cname_records"),
        policy,
    )
    dns_host_records = parse_dns_host_records(value.get("dns_host_records"), policy, cname_records)
    require_allowlist_http_fixture(
        profile,
        policy,
        http_fixture=http_fixture,
        dns_host_records=dns_host_records,
        cname_records=cname_records,
    )
    require_network_capabilities(policy)
    capture_pcap = parse_capture_pcap(
        value.get("capture_pcap"),
        default=policy.capture_pcap,
    )
    if spec.id == "core2":
        core2_radio_qemu_path()
    security = parse_qemu_wifi_security(value)
    return {
        "profile": profile,
        "net_mode": net_mode,
        "nic": nic,
        **security,
        "expected_markers": expected_markers,
        "attempts": attempts,
        "capture_pcap": capture_pcap,
        "http_fixture": http_fixture,
        **({"generic_http_fixture": True} if generic_http_fixture else {}),
        **({"core2_http_fixture": True} if core2_http_fixture else {}),
        **({"udp_fixture": udp_fixture} if udp_fixture is not None else {}),
        **streams,
        "policy": policy.evidence(),
        "cname_records": cname_records,
        **({"dns_host_records": dns_host_records} if dns_host_records else {}),
    }


def parse_qemu_ble_execution(
    spec: DeviceSpec,
    value: Any,
    *,
    runtime: str = QEMU_BLE_RUNTIME,
) -> dict:
    if value is None:
        value = {}
    if not isinstance(value, dict):
        raise ServiceError("invalid_network", "network must be an object", 400)
    if spec.id == "core2":
        supported_profiles = {
            CORE2_BLE_PROFILE,
            CORE2_HCI_GATT_PROFILE,
            CORE2_UNIFIED_PROFILE,
            CORE2_NATIVE_VHCI_PROFILE,
            CORE2_NATIVE_HCI_PROFILE,
        }
        default_profile = CORE2_BLE_PROFILE
    elif spec.id == "sticks3":
        supported_profiles = {STICKS3_UNIFIED_PROFILE, STICKS3_NATIVE_HID_PROFILE}
        default_profile = STICKS3_UNIFIED_PROFILE
    elif spec.id == "cores3":
        supported_profiles = {CORES3_UNIFIED_PROFILE}
        default_profile = CORES3_UNIFIED_PROFILE
    elif spec.id == "cardputer-adv":
        supported_profiles = {CARDPUTER_ADV_UNIFIED_PROFILE}
        default_profile = CARDPUTER_ADV_UNIFIED_PROFILE
    elif spec.id == "stopwatch":
        supported_profiles = {STOPWATCH_UNIFIED_PROFILE}
        default_profile = STOPWATCH_UNIFIED_PROFILE
    elif spec.id == "atoms3r":
        supported_profiles = {ATOMS3R_UNIFIED_PROFILE}
        default_profile = ATOMS3R_UNIFIED_PROFILE
    elif spec.id == "papercolor":
        supported_profiles = {PAPERCOLOR_UNIFIED_PROFILE}
        default_profile = PAPERCOLOR_UNIFIED_PROFILE
    elif spec.id == "papermono":
        supported_profiles = {PAPERMONO_UNIFIED_PROFILE}
        default_profile = PAPERMONO_UNIFIED_PROFILE
    elif spec.id == "stackchan":
        supported_profiles = {STACKCHAN_UNIFIED_PROFILE}
        default_profile = STACKCHAN_UNIFIED_PROFILE
    elif spec.id == "stamplc":
        supported_profiles = {STAMPLC_UNIFIED_PROFILE}
        default_profile = STAMPLC_UNIFIED_PROFILE
    elif spec.id == "nanoc6":
        supported_profiles = {NANOC6_HCI_BLE_PROFILE}
        default_profile = NANOC6_HCI_BLE_PROFILE
    elif spec.id == "nesso-n1":
        supported_profiles = {NESSO_UNIFIED_PROFILE}
        default_profile = NESSO_UNIFIED_PROFILE
    else:
        raise ServiceError(
            (
                "qemu_unified_not_supported"
                if runtime == QEMU_UNIFIED_RUNTIME
                else "qemu_ble_not_supported"
            ),
            f"{runtime} is not supported for this device",
            409,
        )
    profile = value.get("profile", default_profile)
    if runtime == QEMU_UNIFIED_RUNTIME and profile not in SINGLE_GUEST_PROFILES:
        raise ServiceError(
            "qemu_unified_profile_required",
            f"{profile!r} is a radio-specific profile; "
            "runtime=qemu-unified requires a single-guest unified profile",
            400,
        )
    if profile not in supported_profiles:
        raise ServiceError(
            "unsupported_network_profile",
            f"unsupported {runtime} profile: {profile!r}",
            400,
        )
    if profile == STICKS3_NATIVE_HID_PROFILE:
        extras = set(value) - {"profile", "attempts"}
        if extras:
            raise ServiceError(
                "invalid_network",
                "sticks3-native-hid accepts only profile and attempts; "
                "it uses a loopback HID peer and no IP network",
                400,
            )
        attempts = value.get("attempts", 1)
        if type(attempts) is not int or not 1 <= attempts <= 10:
            raise ServiceError("invalid_network", "network.attempts must be an integer from 1 to 10", 400)
        return {
            "profile": profile,
            "ble_name": AIRMOUSE_BLE_NAME,
            "attempts": attempts,
            "http_fixture": False,
            "capture_pcap": False,
        }
    http_fixture = value.get("http_fixture", True)
    if not isinstance(http_fixture, bool):
        raise ServiceError(
            "invalid_network",
            "network.http_fixture must be a boolean",
            400,
        )
    expected_markers = value.get("expected_markers", [])
    if (
        not isinstance(expected_markers, list)
        or len(expected_markers) > 16
        or any(
            not isinstance(marker, str) or not 1 <= len(marker) <= 200
            for marker in expected_markers
        )
    ):
        raise ServiceError(
            "invalid_network",
            "network.expected_markers must contain at most 16 short strings",
            400,
        )
    if profile == CORE2_HCI_GATT_PROFILE and not expected_markers:
        expected_markers = list(CORE2_HCI_GATT_MARKERS)
    elif profile == NANOC6_HCI_BLE_PROFILE and not expected_markers:
        expected_markers = list(NANOC6_HCI_BLE_MARKERS)
    elif profile == NESSO_UNIFIED_PROFILE and not expected_markers:
        expected_markers = list(NESSO_UNIFIED_MARKERS)
    elif profile in UNIFIED_MARKERS and not expected_markers:
        expected_markers = list(UNIFIED_MARKERS[profile])
    elf_artifact_id = value.get("elf_artifact_id")
    if elf_artifact_id is not None and (
        not isinstance(elf_artifact_id, str)
        or not _is_sha256(elf_artifact_id)
    ):
        raise ServiceError(
            "invalid_network",
            "network.elf_artifact_id is invalid",
            400,
        )
    if profile in {
        CORE2_NATIVE_VHCI_PROFILE,
        CORE2_NATIVE_HCI_PROFILE,
    }:
        if not elf_artifact_id:
            raise ServiceError(
                "elf_required",
                f"{profile} requires network.elf_artifact_id",
                400,
            )
    if profile == CORE2_NATIVE_VHCI_PROFILE:
        native_vhci_gdb_path()
    attempts = value.get("attempts", 5)
    if not isinstance(attempts, int) or not 1 <= attempts <= 10:
        raise ServiceError(
            "invalid_network",
            "network.attempts must be an integer from 1 to 10",
            400,
        )
    policy = parse_network_policy(
        value.get("policy"),
        implicit_endpoints=(
            implicit_allowlist_endpoints(profile)
            if http_fixture
            else ()
        ),
    )
    cname_records = parse_dns_cname_records(
        value.get("cname_records"),
        policy,
    )
    dns_host_records = parse_dns_host_records(value.get("dns_host_records"), policy, cname_records)
    require_allowlist_http_fixture(
        profile,
        policy,
        http_fixture=http_fixture,
        dns_host_records=dns_host_records,
        cname_records=cname_records,
    )
    require_network_capabilities(policy)
    capture_pcap = parse_capture_pcap(
        value.get("capture_pcap"),
        default=policy.capture_pcap,
    )
    ble_linger_seconds = value.get(
        "ble_linger_seconds",
        20 if profile in UNIFIED_PROFILES else 15,
    )
    if (
        isinstance(ble_linger_seconds, bool)
        or not isinstance(ble_linger_seconds, (int, float))
        or not 0 <= ble_linger_seconds <= MAX_BLE_LINGER_SECONDS
    ):
        raise ServiceError(
            "invalid_network",
            "network.ble_linger_seconds must be from 0 to "
            f"{MAX_BLE_LINGER_SECONDS}",
            400,
        )
    reconnect_cycles = value.get("ble_reconnect_cycles", 1)
    if (
        isinstance(reconnect_cycles, bool)
        or not isinstance(reconnect_cycles, int)
        or not 1 <= reconnect_cycles <= MAX_BLE_RECONNECT_CYCLES
    ):
        raise ServiceError(
            "invalid_network",
            "network.ble_reconnect_cycles must be an integer from 1 to "
            f"{MAX_BLE_RECONNECT_CYCLES}",
            400,
        )
    reconnect_delay = value.get("ble_reconnect_delay_seconds", 2)
    if (
        isinstance(reconnect_delay, bool)
        or not isinstance(reconnect_delay, (int, float))
        or not 0 <= reconnect_delay <= MAX_BLE_RECONNECT_DELAY_SECONDS
    ):
        raise ServiceError(
            "invalid_network",
            "network.ble_reconnect_delay_seconds must be from 0 to "
            f"{MAX_BLE_RECONNECT_DELAY_SECONDS}",
            400,
        )
    post_pass_continuity = value.get("ble_post_pass_continuity", False)
    if not isinstance(post_pass_continuity, bool):
        raise ServiceError(
            "invalid_network",
            "network.ble_post_pass_continuity must be a boolean",
            400,
        )
    ble_peer_role=value.get("ble_peer_role","central")
    if not isinstance(ble_peer_role,str) or ble_peer_role not in {"central","peripheral"}:
        raise ServiceError("invalid_network","network.ble_peer_role must be central or peripheral",400)
    if ble_peer_role=="peripheral" and spec.id not in {"cores3","cardputer-adv"}:
        raise ServiceError("invalid_network","peripheral BLE peer is admitted only for CoreS3 and Cardputer-ADV",400)
    if ble_peer_role=="peripheral" and (reconnect_cycles!=1 or post_pass_continuity):
        raise ServiceError("invalid_network","peripheral BLE peer supports one exchange and no post-pass continuity",400)
    if post_pass_continuity and (
        profile
        not in {
            CORE2_HCI_GATT_PROFILE,
            NANOC6_HCI_BLE_PROFILE,
            NESSO_UNIFIED_PROFILE,
            *UNIFIED_PROFILES,
        }
        or policy.isolation != "trusted-host"
    ):
        raise ServiceError(
            "invalid_network",
            "network.ble_post_pass_continuity requires a BLE profile "
            "with trusted-host isolation",
            400,
        )
    if spec.id == "core2":
        core2_radio_qemu_path()
    security = (
        parse_qemu_wifi_security(value)
        if spec.backend == "qemu-esp32s3"
        else {}
    )
    if (
        profile in {
            CORE2_NATIVE_VHCI_PROFILE,
            CORE2_NATIVE_HCI_PROFILE,
        }
        and policy.isolation == "namespace"
    ):
        raise ServiceError(
            "native_bt_isolation_unavailable",
            "native Core2 BLE currently requires trusted-host isolation",
            409,
        )
    return {
        "profile": profile,
        **security,
        "expected_markers": expected_markers,
        "attempts": attempts,
        "capture_pcap": capture_pcap,
        "http_fixture": http_fixture,
        "ble_linger_seconds": float(ble_linger_seconds),
        "ble_reconnect_cycles": reconnect_cycles,
        "ble_reconnect_delay_seconds": float(reconnect_delay),
        "ble_post_pass_continuity": post_pass_continuity,
        "ble_peer_role":ble_peer_role,
        "policy": policy.evidence(),
        "cname_records": cname_records,
        **({"dns_host_records": dns_host_records} if dns_host_records else {}),
        "elf_artifact_id": elf_artifact_id,
        "nic": (
            "misc.esp32_wifi"
            if spec.id == "core2"
            else "misc.esp32c6.wifi"
            if spec.id in {"nanoc6", "nesso-n1"}
            else "misc.esp32s3.wifi"
        ),
        "ble_name": (
            UNIFIED_BLE_IDENTITIES["core2"][0]
            if profile in {
                CORE2_UNIFIED_PROFILE,
                CORE2_NATIVE_VHCI_PROFILE,
                CORE2_NATIVE_HCI_PROFILE,
            }
            else "M5-CORE2-HCI"
            if spec.id == "core2"
            else NANOC6_BLE_IDENTITY[0]
            if spec.id == "nanoc6"
            else NESSO_BLE_IDENTITY[0]
            if spec.id == "nesso-n1"
            else UNIFIED_BLE_IDENTITIES[spec.id][0]
        ),
    }


def _normalize_management_binding(value: dict) -> dict:
    if not isinstance(value, dict) or set(value) != {"preview_id", "owner_epoch", "expected_reference_sha256"}:
        raise ServiceError("invalid_preview_binding", "a complete internal Preview binding is required", 400)
    if any(not isinstance(value[key], str) or not 1 <= len(value[key]) <= 128
           or any(ord(char) < 32 for char in value[key]) for key in ("preview_id", "owner_epoch")):
        raise ServiceError("invalid_preview_binding", "invalid internal Preview identity", 400)
    if not isinstance(value["expected_reference_sha256"], str) or re.fullmatch(r"[0-9a-f]{64}", value["expected_reference_sha256"]) is None:
        raise ServiceError("invalid_preview_binding", "a lowercase reference SHA256 pin is required", 400)
    return dict(value)


def _require_live_package_entrypoint(revision: dict, loader_capabilities: dict | None = None) -> None:
    # Check before allocating an execution or interrupting its predecessor.
    # Immutable storage admission does not imply a loader in the guest firmware.
    entrypoint = revision.get("entrypoint", "main.py")
    if entrypoint != "main.py" and not (entrypoint == "main.mpy" and main_loader_verified(loader_capabilities)):
        raise ServiceError(
            "program_mpy_entrypoint_unsupported",
            "main.mpy requires this session's verified bytecode run-as-main loader; wait for its bootstrap probe or use a compatible base",
            409,
        )


def _validate_checkpoint_bytecode(files: dict[str, bytes]) -> None:
    """Reject known-invalid/native containers without touching the guest.

    This is host format admission only. Deployment still compares bytecode
    version and small-int requirements with the actual guest capabilities.
    """
    for path, data in files.items():
        if not path.lower().endswith(".mpy"):
            continue
        if len(data) < 4 or data[0] != ord("M"):
            raise ServiceError("program_mpy_invalid", "invalid .mpy header", 409)
        if data[2] != 0:
            raise ServiceError(
                "program_mpy_native_unsupported", "only bytecode-only .mpy dependencies are admitted", 409,
            )
        try:
            validate_bytecode(data)
        except MPYBytecodeError as error:
            raise ServiceError(
                "program_mpy_invalid", "invalid or unsupported bytecode-only .mpy container", 409,
            ) from error


class SessionCancelled(ServiceError):
    """A lifecycle transaction was superseded by an explicit stop request."""

    def __init__(self):
        super().__init__("session_stopping", "session stop was requested", 409)


class ArtifactStore:
    """Content-addressed binary artifacts used by firmware manifests."""

    def __init__(self, root: Path):
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()

    def _meta(self, artifact_id: str) -> Path:
        return self.root / f"{artifact_id}.json"

    def _data(self, artifact_id: str) -> Path:
        return self.root / f"{artifact_id}.bin"

    def create(
        self,
        data: bytes,
        *,
        name: str = "",
        content_type: str = "application/octet-stream",
    ) -> dict:
        if not data:
            raise ServiceError("empty_artifact", "artifact must not be empty", 400)
        if len(data) > MAX_ARTIFACT_BYTES:
            raise ServiceError(
                "artifact_too_large",
                f"artifact exceeds {MAX_ARTIFACT_BYTES} bytes",
                413,
            )
        artifact_id = hashlib.sha256(data).hexdigest()
        with self._lock:
            if not self._data(artifact_id).exists():
                temp = self.root / f".{artifact_id}.{uuid.uuid4().hex}.tmp"
                temp.write_bytes(data)
                temp.replace(self._data(artifact_id))
            record = {
                "artifact_id": artifact_id,
                "sha256": artifact_id,
                "size": len(data),
                "name": name or f"artifact-{artifact_id[:12]}.bin",
                "content_type": content_type,
                "created_at": iso_now(),
            }
            self._meta(artifact_id).write_text(
                json.dumps(record, ensure_ascii=False, indent=2) + "\n"
            )
        return record

    def _upload_dir(self) -> Path:
        return self.root / ".uploads"

    def _upload_meta(self, upload_id: str) -> Path:
        return self._upload_dir() / f"{upload_id}.json"

    def _upload_part(self, upload_id: str) -> Path:
        return self._upload_dir() / f"{upload_id}.part"

    def _load_upload(self, upload_id: str) -> dict:
        if (
            not isinstance(upload_id, str)
            or len(upload_id) != 32
            or any(char not in "0123456789abcdef" for char in upload_id)
        ):
            raise ServiceError("unknown_upload", "invalid upload id", 404)
        meta = self._upload_meta(upload_id)
        if not meta.is_file():
            raise ServiceError(
                "unknown_upload", f"unknown upload: {upload_id}", 404
            )
        try:
            return json.loads(meta.read_text())
        except (OSError, json.JSONDecodeError) as error:
            raise ServiceError(
                "invalid_upload_state",
                f"upload metadata is unreadable: {upload_id}",
                409,
            ) from error

    def _save_upload(self, record: dict) -> None:
        upload_dir = self._upload_dir()
        upload_dir.mkdir(parents=True, exist_ok=True)
        target = self._upload_meta(record["upload_id"])
        temp = upload_dir / f".{target.name}.{uuid.uuid4().hex}.tmp"
        try:
            with temp.open("w") as sink:
                sink.write(
                    json.dumps(record, ensure_ascii=False, indent=2) + "\n"
                )
                sink.flush()
                os.fsync(sink.fileno())
            temp.replace(target)
        finally:
            temp.unlink(missing_ok=True)

    def prune_uploads(self, *, now: float, grace_seconds: float) -> dict:
        """Remove abandoned staging data while preserving recent resumable state."""
        upload_dir = self._upload_dir()
        if not upload_dir.is_dir():
            return {"files_removed": 0, "bytes_removed": 0}
        cutoff = float(now) - max(0.0, float(grace_seconds))
        removed: list[Path] = []
        with self._lock:
            metadata = {
                path.stem: path
                for path in upload_dir.glob("*.json")
                if path.is_file()
            }
            parts = {
                path.stem: path
                for path in upload_dir.glob("*.part")
                if path.is_file()
            }
            referenced_parts: set[str] = set()
            for upload_id, meta in metadata.items():
                try:
                    age_is_old = meta.stat().st_mtime < cutoff
                except OSError:
                    continue
                if not age_is_old:
                    continue
                part = parts.get(upload_id)
                if part is not None:
                    referenced_parts.add(upload_id)
                    removed.append(part)
                removed.append(meta)
            for upload_id, part in parts.items():
                if upload_id in referenced_parts:
                    continue
                try:
                    if part.stat().st_mtime < cutoff:
                        removed.append(part)
                except OSError:
                    continue
            for temp in upload_dir.glob(".*.tmp"):
                try:
                    if temp.is_file() and temp.stat().st_mtime < cutoff:
                        removed.append(temp)
                except OSError:
                    continue
            bytes_removed = 0
            unique_removed = {path for path in removed if path.exists()}
            removed_count = 0
            for path in unique_removed:
                try:
                    size = path.stat().st_size
                    path.unlink(missing_ok=True)
                    removed_count += 1
                    bytes_removed += size
                except OSError:
                    continue
        return {
            "files_removed": removed_count,
            "bytes_removed": bytes_removed,
        }

    def begin_upload(
        self,
        *,
        expected_size: int,
        expected_sha256: str,
        name: str = "",
        content_type: str = "application/octet-stream",
    ) -> dict:
        if (
            not isinstance(expected_size, int)
            or isinstance(expected_size, bool)
            or expected_size <= 0
        ):
            raise ServiceError(
                "invalid_upload", "expected_size must be positive", 400
            )
        if expected_size > MAX_ARTIFACT_BYTES:
            raise ServiceError(
                "artifact_too_large",
                f"artifact exceeds {MAX_ARTIFACT_BYTES} bytes",
                413,
            )
        if not _is_sha256(expected_sha256):
            raise ServiceError(
                "invalid_upload", "expected_sha256 must be a SHA256", 400
            )
        upload_id = uuid.uuid4().hex
        record = {
            "upload_id": upload_id,
            "status": "uploading",
            "expected_size": expected_size,
            "expected_sha256": expected_sha256.lower(),
            "received_bytes": 0,
            "chunks": 0,
            "name": name or f"artifact-{upload_id[:12]}.bin",
            "content_type": content_type or "application/octet-stream",
            "created_at": iso_now(),
            "updated_at": iso_now(),
            "artifact_id": None,
        }
        with self._lock:
            self._upload_dir().mkdir(parents=True, exist_ok=True)
            self._upload_part(upload_id).write_bytes(b"")
            self._save_upload(record)
        return record

    def append_upload_chunk(
        self,
        upload_id: str,
        *,
        offset: int,
        data: bytes,
        sha256: str,
    ) -> dict:
        if not data:
            raise ServiceError("empty_chunk", "chunk must not be empty", 400)
        if len(data) > MAX_ARTIFACT_CHUNK_BYTES:
            raise ServiceError(
                "chunk_too_large",
                f"chunk exceeds {MAX_ARTIFACT_CHUNK_BYTES} bytes",
                413,
            )
        if not isinstance(offset, int) or isinstance(offset, bool) or offset < 0:
            raise ServiceError("invalid_offset", "offset must be non-negative", 400)
        if not _is_sha256(sha256):
            raise ServiceError(
                "invalid_chunk", "chunk SHA256 header is required", 400
            )
        actual_sha256 = hashlib.sha256(data).hexdigest()
        if not hmac.compare_digest(actual_sha256, sha256.lower()):
            raise ServiceError(
                "chunk_hash_mismatch", "chunk SHA256 does not match body", 409
            )
        with self._lock:
            record = self._load_upload(upload_id)
            if record.get("status") != "uploading":
                raise ServiceError(
                    "upload_closed", "upload is not accepting chunks", 409
                )
            received = int(record.get("received_bytes", 0))
            expected_size = int(record["expected_size"])
            if offset != received:
                raise ServiceError(
                    "invalid_chunk_offset",
                    f"expected offset {received}, got {offset}",
                    409,
                )
            if received + len(data) > expected_size:
                raise ServiceError(
                    "chunk_exceeds_artifact",
                    "chunk would exceed expected_size",
                    413,
                )
            part = self._upload_part(upload_id)
            if not part.is_file():
                raise ServiceError(
                    "upload_data_missing",
                    "upload staging file is missing",
                    409,
                )
            if part.stat().st_size != received:
                raise ServiceError(
                    "upload_data_mismatch",
                    (
                        f"upload staging file has {part.stat().st_size} bytes, "
                        f"metadata records {received}"
                    ),
                    409,
                )
            try:
                with part.open("r+b") as sink:
                    sink.seek(received)
                    written = sink.write(data)
                    if written != len(data):
                        raise OSError(
                            f"short chunk write: {written} of {len(data)} bytes"
                        )
                    sink.flush()
                    os.fsync(sink.fileno())
                record["received_bytes"] = received + len(data)
                record["chunks"] = int(record.get("chunks", 0)) + 1
                record["updated_at"] = iso_now()
                self._save_upload(record)
            except Exception as error:
                try:
                    with part.open("r+b") as sink:
                        sink.truncate(received)
                        sink.flush()
                        os.fsync(sink.fileno())
                except OSError as rollback_error:
                    raise ServiceError(
                        "upload_rollback_failed",
                        "failed to restore the last committed upload offset",
                        500,
                    ) from rollback_error
                if isinstance(error, ServiceError):
                    raise
                raise ServiceError(
                    "upload_write_failed",
                    "artifact chunk could not be committed",
                    500,
                ) from error
            return {
                **record,
                "next_offset": record["received_bytes"],
            }

    def complete_upload(self, upload_id: str) -> dict:
        with self._lock:
            record = self._load_upload(upload_id)
            if record.get("status") == "completed":
                return self.get(str(record["artifact_id"]))
            if record.get("status") != "uploading":
                raise ServiceError(
                    "upload_closed", "upload cannot be completed", 409
                )
            part = self._upload_part(upload_id)
            if not part.is_file():
                raise ServiceError(
                    "upload_data_missing", "upload staging file is missing", 409
                )
            received = int(record.get("received_bytes", 0))
            if received != int(record["expected_size"]):
                raise ServiceError(
                    "incomplete_upload",
                    (
                        f"received {received} of "
                        f"{record['expected_size']} bytes"
                    ),
                    409,
                )
            digest = hashlib.sha256()
            with part.open("rb") as source:
                for chunk in iter(lambda: source.read(1024 * 1024), b""):
                    digest.update(chunk)
            artifact_id = digest.hexdigest()
            if not hmac.compare_digest(
                artifact_id, str(record["expected_sha256"])
            ):
                raise ServiceError(
                    "artifact_hash_mismatch",
                    "completed artifact SHA256 does not match expected_sha256",
                    409,
                )
            data_path = self._data(artifact_id)
            if data_path.exists():
                part.unlink(missing_ok=True)
            else:
                part.replace(data_path)
            artifact = {
                "artifact_id": artifact_id,
                "sha256": artifact_id,
                "size": received,
                "name": record["name"],
                "content_type": record["content_type"],
                "created_at": iso_now(),
            }
            self._meta(artifact_id).write_text(
                json.dumps(artifact, ensure_ascii=False, indent=2) + "\n"
            )
            record["status"] = "completed"
            record["artifact_id"] = artifact_id
            record["updated_at"] = iso_now()
            self._save_upload(record)
            return artifact

    def get_upload(self, upload_id: str) -> dict:
        with self._lock:
            return self._load_upload(upload_id)

    def abort_upload(self, upload_id: str) -> dict:
        with self._lock:
            record = self._load_upload(upload_id)
            if record.get("status") == "completed":
                raise ServiceError(
                    "upload_closed", "completed upload cannot be aborted", 409
                )
            self._upload_part(upload_id).unlink(missing_ok=True)
            self._upload_meta(upload_id).unlink(missing_ok=True)
            return {
                "upload_id": upload_id,
                "aborted": True,
                "received_bytes": record.get("received_bytes", 0),
            }

    def read(self, artifact_id: str) -> bytes:
        if not isinstance(artifact_id, str) or not _is_sha256(artifact_id):
            raise ServiceError("unknown_artifact", "invalid artifact id", 404)
        with self._lock:
            path = self._data(artifact_id)
            if not path.is_file():
                raise ServiceError(
                    "unknown_artifact", f"unknown artifact: {artifact_id}", 404
                )
            return path.read_bytes()

    def path(self, artifact_id: str) -> Path:
        self.get(artifact_id)
        with self._lock:
            path = self._data(artifact_id)
            if not path.is_file():
                raise ServiceError(
                    "unknown_artifact", f"artifact data is missing: {artifact_id}", 404
                )
            return path

    def get(self, artifact_id: str) -> dict:
        if not isinstance(artifact_id, str) or not _is_sha256(artifact_id):
            raise ServiceError("unknown_artifact", "invalid artifact id", 404)
        with self._lock:
            meta = self._meta(artifact_id)
            if not meta.is_file():
                raise ServiceError(
                    "unknown_artifact", f"unknown artifact: {artifact_id}", 404
                )
            return json.loads(meta.read_text())

    def list(self) -> list[dict]:
        with self._lock:
            records = [
                json.loads(path.read_text())
                for path in self.root.glob("*.json")
            ]
        return sorted(
            records,
            key=lambda item: item.get("created_at", ""),
            reverse=True,
        )

    def delete(self, artifact_id: str) -> dict:
        record = self.get(artifact_id)
        with self._lock:
            self._data(artifact_id).unlink(missing_ok=True)
            self._meta(artifact_id).unlink(missing_ok=True)
        return {"artifact_id": artifact_id, "deleted": True, "record": record}


def validate_firmware_flash_capacity(spec: DeviceSpec, bootloader: dict, partition_table: dict) -> None:
    # Raw and partial images can have no standard partition table. A valid
    # layout, however, is an authoritative requirement even when the uploaded
    # file is sparse and its byte length would fit the device.
    chip_id = expected_chip_id(spec.soc)
    if chip_id is None or not partition_table["valid"]:
        return
    partition_end = max(
        partition["offset"] + partition["size"]
        for partition in partition_table["partitions"]
    )
    bootloader_flash_size = bootloader.get("flash_size") if bootloader["valid"] else None
    matched_bootloader_size = bootloader_flash_size if bootloader.get("chip_id") == chip_id else None
    required_flash_size = max(partition_end, matched_bootloader_size or 0)
    if required_flash_size > spec.flash_size:
        raise ServiceError(
            "firmware_flash_contract_mismatch",
            (
                f"firmware requires 0x{required_flash_size:x} bytes of SPI flash, "
                f"but {spec.id} provides 0x{spec.flash_size:x} bytes"
            ),
            409,
            device_flash_size=spec.flash_size,
            required_flash_size=required_flash_size,
            bootloader_flash_size=matched_bootloader_size,
            partition_end=partition_end,
        )
    if bootloader_flash_size is not None and partition_end > bootloader_flash_size:
        raise ServiceError(
            "bootloader_flash_size_too_small",
            (
                f"bootloader declares 0x{bootloader_flash_size:x} bytes "
                f"of SPI flash, but the partition table requires "
                f"0x{partition_end:x} bytes; rebuild the bootloader for "
                f"the {spec.flash_size}-byte device flash"
            ),
            409,
        )


class FirmwareStore:
    """Build complete/flash-sized images from uploaded or segmented artifacts."""

    def __init__(self, root: Path, artifacts: ArtifactStore, specs: dict[str, DeviceSpec]):
        self.root = root
        self.root.mkdir(parents=True, exist_ok=True)
        self.artifacts = artifacts
        self.specs = specs
        self._lock = threading.RLock()
        self._usage_path = self.root / ".cache-usage.json"
        self._pin_path = self.root / ".cache-pins.json"

    def _meta(self, firmware_id: str) -> Path:
        return self.root / f"{firmware_id}.json"

    def _data(self, firmware_id: str) -> Path:
        return self.root / f"{firmware_id}.bin"

    @staticmethod
    def _read_uiflow_base_file(path: Path, limit: int) -> bytes:
        """Read one bounded regular-file snapshot without following symlinks."""
        try:
            descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK | getattr(os, "O_NOFOLLOW", 0))
            try:
                info = os.fstat(descriptor)
                if not stat.S_ISREG(info.st_mode) or not 0 < info.st_size <= limit:
                    raise ServiceError("uiflow_base_integrity_error", "base storage must contain a bounded regular file", 409)
                with os.fdopen(descriptor, "rb") as stream:
                    descriptor = None
                    data = stream.read(limit + 1)
                if len(data) != info.st_size:
                    raise ServiceError("uiflow_base_integrity_error", "base storage changed while being read", 409)
                return data
            finally:
                if descriptor is not None:
                    os.close(descriptor)
        except OSError as error:
            raise ServiceError("uiflow_base_unreadable", "base storage is unavailable or is not a regular file", 409) from error

    @staticmethod
    def _uiflow_family_markers(app_bytes: bytes) -> list[str]:
        """Return admitted UIFlow2 build fingerprints without assuming one casing."""
        markers = ("_uiflow_run_main", "UIFLOW2", "UiFlow2", "uiflow2.m5stack.com")
        return [marker for marker in markers if marker.encode("ascii") in app_bytes]

    @classmethod
    def _has_uiflow_applications(cls, data: bytes, partitions: list[dict]) -> bool:
        apps = [part for part in partitions if part["type"] == 0
                and data[part["offset"]:part["offset"] + 32] != b"\xff" * 32]
        for part in apps:
            start, end = part["offset"], part["offset"] + part["size"]
            descriptor = find_app_descriptor(data, start, end)
            if (not descriptor or descriptor.get("project_name") != "micropython"
                    or not re.match(r"[Vv]2\.", descriptor.get("version", ""))):
                return False
            markers = cls._uiflow_family_markers(data[start:end])
            if "_uiflow_run_main" not in markers or len(markers) < 2:
                return False
        return bool(apps)

    def _explicit_uiflow_base(self, spec: DeviceSpec, payload: dict) -> tuple[bytes, dict, dict]:
        """Re-admit an immutable manifest image for this source composition.

        The pin covers flash-sized stored bytes, which can differ from the
        original upload after normalization/padding. Neither caller family
        labels nor a mountable LittleFS alone establish UIFlow compatibility.
        """
        base_id = payload["base_firmware_id"]
        if not isinstance(base_id, str) or not _is_sha256(base_id):
            raise ServiceError("invalid_uiflow_request", "base_firmware_id must be a stored firmware ID", 400)
        expected = payload.get("expected_base_sha256")
        if expected is None:
            raise ServiceError("uiflow_base_binding_required", "an explicit base requires expected_base_sha256 of the normalized stored image", 400)
        if not isinstance(expected, str) or not _is_sha256(expected):
            raise ServiceError("invalid_uiflow_base", "expected_base_sha256 must be a lowercase SHA256", 400)
        with self._lock:
            if not self._meta(base_id).exists() and not self._meta(base_id).is_symlink():
                raise ServiceError("unknown_firmware", "base firmware is not stored", 404)
            try:
                record = json.loads(self._read_uiflow_base_file(self._meta(base_id), 8 * 1024 * 1024))
            except (ValueError, UnicodeError) as error:
                raise ServiceError("uiflow_base_integrity_error", "base metadata is invalid", 409) from error
            base = self._read_uiflow_base_file(self._data(base_id), spec.flash_size)
        actual_sha = hashlib.sha256(base).hexdigest()
        if actual_sha != expected:
            raise ServiceError("uiflow_base_hash_mismatch", "expected_base_sha256 must match the normalized stored image bytes", 409)
        if not isinstance(record, dict) or any(record.get(key) != base_id for key in ("firmware_id", "sha256")) or actual_sha != base_id:
            raise ServiceError("uiflow_base_integrity_error", "stored base identity differs from its bytes", 409)
        if record.get("device_id") != spec.id:
            raise ServiceError("firmware_device_mismatch", "base firmware belongs to another device", 409)
        if record.get("flash_size") != spec.flash_size or record.get("size") != len(base) or len(base) != spec.flash_size:
            raise ServiceError("flash_size_mismatch", "base firmware must match the target normalized flash size", 409)
        source = record.get("source")
        if record.get("kind") == "manifest" and isinstance(source, dict) and source.get("kind") == "manifest":
            manifest = record.get("manifest")
            recorded_manifest_ids = (record.get("manifest_id"), source.get("manifest_id"))
            recorded_artifact_id = source.get("artifact_id")
        else:
            raise ServiceError("uiflow_base_not_admitted", "explicit bases require the existing firmware-manifest intake", 409)
        try:
            structure_errors = validate_manifest_structure(manifest)
        except (TypeError, ValueError) as error:
            raise ServiceError("invalid_firmware_manifest", "stored base manifest is invalid", 409) from error
        if structure_errors:
            raise ServiceError("invalid_firmware_manifest", "stored base manifest is invalid", 409)
        manifest_id = canonical_json_sha256(manifest_identity_payload(manifest))
        if manifest.get("manifest_id") != manifest_id or any(value != manifest_id for value in recorded_manifest_ids):
            raise ServiceError("firmware_manifest_id_mismatch", "stored base manifest identity differs", 409)
        target, artifact = manifest["target"], manifest["artifact"]
        if target.get("psram_size") is not None and (type(target["psram_size"]) is not int or target["psram_size"] < 0):
            raise ServiceError("invalid_firmware_manifest", "base PSRAM requirement must be an integer or null", 409)
        artifact_id = artifact.get("artifact_id", artifact.get("sha256"))
        artifact_size = artifact["size"]
        if (
            artifact.get("kind") != "merged-flash" or recorded_artifact_id != artifact_id
            or artifact_id != artifact.get("sha256") or not 0 < artifact_size <= len(base)
            or hashlib.sha256(base[:artifact_size]).hexdigest() != artifact["sha256"]
            or any(byte != 0xff for byte in base[artifact_size:])
        ):
            raise ServiceError("uiflow_base_integrity_error", "base manifest artifact differs from normalized stored bytes", 409)
        if manifest.get("device_id") not in (None, spec.id) or target["flash_size"] != spec.flash_size or target.get("chip_id") != expected_chip_id(spec.soc):
            raise ServiceError("uiflow_base_not_admitted", "base manifest target differs from the device", 409)
        profile = load_device_profile(spec.id)
        compatibility = validate_capabilities(manifest, profile) if profile is not None else None
        if compatibility is None or compatibility["status"] != "PASS" or manifest.get("validation", {}).get("status") != "PASS" or manifest.get("validation", {}).get("errors"):
            raise ServiceError("unsupported_firmware_capability", "base manifest requirements are not admitted by the target profile", 409,
                               issues=(compatibility or {}).get("errors", []) + manifest.get("validation", {}).get("errors", []))
        table = parse_partition_table(base, image_size=spec.flash_size)
        if not table["valid"] or table["warnings"] or any(part["flags"] != 0 for part in table["partitions"]):
            raise ServiceError("uiflow_base_not_admitted", "base requires an unflagged valid partition table", 409)
        declared_table = target.get("partition_table") or {}
        if not isinstance(declared_table, dict) or declared_table.get("offset") != table["offset"] or declared_table.get("partitions") != table["partitions"]:
            raise ServiceError("uiflow_base_integrity_error", "base manifest partition layout differs from actual bytes", 409)
        boot_image = find_flash_bootloader(base, expected_chip_id(spec.soc))
        bootloader_absent = not boot_image["valid"] and spec.id == "core2"
        if (not boot_image["valid"] and not bootloader_absent) or bootloader_offset_error(boot_image):
            raise ServiceError("uiflow_base_not_admitted", "base bootloader image is invalid", 409)
        images = [] if bootloader_absent else [(boot_image, table["offset"])]
        families = []
        for part in table["partitions"]:
            if part["type"] != 0 or not any(byte != 0xff for byte in base[part["offset"]:part["offset"] + 32]):
                continue
            end = part["offset"] + part["size"]
            image = analyze_esp_image(base, part["offset"])
            images.append((image, end))
            descriptor = find_app_descriptor(base, part["offset"], min(image.get("image_end", end), end))
            app_bytes = base[part["offset"]:min(image.get("image_end", end), end)]
            family_markers = self._uiflow_family_markers(app_bytes)
            if (
                not descriptor
                or descriptor.get("project_name") != "micropython"
                or not re.match(r"[Vv]2\.", descriptor.get("version", ""))
                or "_uiflow_run_main" not in family_markers
                or not any(marker != "_uiflow_run_main" for marker in family_markers)
            ):
                raise ServiceError("uiflow_base_not_admitted", "base application lacks the supported UIFlow2 compatibility fingerprint", 409)
            if target.get("application") != descriptor:
                raise ServiceError("uiflow_base_integrity_error", "base application descriptor differs from the manifest", 409)
            families.append({"offset": part["offset"], "project_name": descriptor["project_name"],
                             "version": descriptor["version"], "family_markers": family_markers})
        if not families or any(not image["valid"] or image.get("chip_id") != expected_chip_id(spec.soc) or image.get("image_end", end + 1) > end for image, end in images):
            raise ServiceError("uiflow_base_not_admitted", "base boot/application image is invalid or targets another chip", 409)
        signatures = [detect_secure_boot_v2_signature(base, image, region_end=end) for image, end in images]
        if any(item["status"] != "not-found" or item.get("candidate_count") for item in signatures):
            raise ServiceError("uiflow_base_not_admitted", "signed or invalid secure-boot images cannot be used for UIFlow source composition", 409)
        provenance = {
            "kind": "stored-manifest", "manifest_id": manifest_id,
            "stored_sha256": actual_sha, "stored_size": len(base),
            "pin_scope": "normalized-stored-flash-image",
            "artifact_id": artifact_id, "artifact_sha256": artifact["sha256"], "artifact_size": artifact_size,
            "artifact_source_sha256": artifact.get("source_sha256"),
            "compatibility": compatibility,
            "family": {"classification": "STATIC_COMPATIBILITY_FINGERPRINT_NOT_AUTHENTICATION", "applications": families,
                       "markers": family_markers,
                       "bootloader_region": "absent-known-core2-app-only-image" if bootloader_absent else "present",
                       "runtime": "NOT RUN"},
        }
        return base, manifest, provenance

    def create(self, payload: dict) -> dict:
        device_id = payload.get("device_id")
        if not isinstance(device_id, str) or device_id not in self.specs:
            raise ServiceError("unknown_device", "device_id is required", 400)
        spec = self.specs[device_id]
        if not spec.supported and device_id not in esp32sim.BOARDS:
            raise ServiceError(
                "unsupported_device",
                spec.reason or "device is not enabled for this service",
                409,
            )
        kind = payload.get("kind", "merged")
        image = bytearray(b"\xff" * spec.flash_size)
        intervals: list[tuple[int, int]] = []

        if kind == "uiflow":
            allowed = {"kind", "device_id", "files", "expected_base_sha256", "base_firmware_id"}
            if set(payload) - allowed:
                raise ServiceError("invalid_uiflow_request", "unknown UIFlow source fields", 400)
            if device_id not in LIVE_PROGRAM_DEVICES:
                raise ServiceError(
                    "unsupported_uiflow_device",
                    "UIFlow source intake requires an admitted UIFlow2 device",
                    409,
                )
            base_manifest = base_provenance = None
            explicit_base = "base_firmware_id" in payload
            if explicit_base:
                base, base_manifest, base_provenance = self._explicit_uiflow_base(spec, payload)
            elif not spec.reference_path or not spec.reference_path.is_file():
                raise ServiceError("reference_firmware_missing", "cached UIFlow2 reference is required", 409)
            try:
                if not explicit_base:
                    base = spec.reference_path.read_bytes()
                composed, source_metadata = build_uiflow_source_image(
                    base, spec.flash_size, payload.get("files"),
                    expected_base_sha256=payload.get("expected_base_sha256"),
                )
            except UIFlowSourceError as error:
                raise ServiceError(error.code, error.message, error.status) from error
            except OSError as error:
                raise ServiceError("reference_firmware_unreadable", "cannot read cached UIFlow2 reference", 503) from error
            source_bytes = json.dumps(
                payload["files"], ensure_ascii=False, sort_keys=True, separators=(",", ":"),
            ).encode("utf-8")
            if hashlib.sha256(source_bytes).hexdigest() != source_metadata["source_sha256"]:
                raise ServiceError("uiflow_source_integrity_error", "source binding differs", 500)
            image[:] = composed
            intervals.append((0, len(composed)))
            if explicit_base:
                source_metadata = {**source_metadata, "base_firmware_id": payload["base_firmware_id"],
                                   "base_provenance": base_provenance}
            # Delay artifact publication until the firmware's CAS provenance
            # is checked under the store lock. Rejected aliases publish nothing.
            source = {"kind": "uiflow", "artifact_id": source_metadata["source_sha256"], "metadata": source_metadata}
        elif kind == "merged":
            artifact_id = payload.get("artifact_id")
            data = self.artifacts.read(artifact_id)
            if len(data) > spec.flash_size:
                raise ServiceError(
                    "firmware_too_large",
                    f"firmware is {len(data)} bytes; device flash is {spec.flash_size}",
                    413,
                )
            image[: len(data)] = data
            intervals.append((0, len(data)))
            source = {"kind": "merged", "artifact_id": artifact_id}
        elif kind == "segmented":
            segments = payload.get("segments")
            if not isinstance(segments, list) or not segments:
                raise ServiceError(
                    "invalid_segments", "segments must be a non-empty list", 400
                )
            source_segments = []
            for index, segment in enumerate(segments):
                if not isinstance(segment, dict):
                    raise ServiceError(
                        "invalid_segments",
                        f"segments[{index}] must be an object",
                        400,
                    )
                offset = parse_int(segment.get("offset"), f"segments[{index}].offset")
                artifact_id = segment.get("artifact_id")
                data = self.artifacts.read(artifact_id)
                end = offset + len(data)
                if offset < 0 or end > spec.flash_size:
                    raise ServiceError(
                        "segment_out_of_range",
                        f"segment {index} range 0x{offset:x}-0x{end:x} "
                        f"exceeds flash size 0x{spec.flash_size:x}",
                        400,
                    )
                if not data:
                    raise ServiceError(
                        "empty_artifact",
                        f"segment {index} artifact is empty",
                        400,
                    )
                for start, existing_end in intervals:
                    if offset < existing_end and start < end:
                        raise ServiceError(
                            "overlapping_segments",
                            f"segment {index} overlaps another segment",
                            400,
                        )
                image[offset:end] = data
                intervals.append((offset, end))
                source_segments.append({"offset": offset, "artifact_id": artifact_id})
            source = {"kind": "segmented", "segments": source_segments}
        elif kind == "manifest":
            manifest = payload.get("manifest")
            structure_errors = validate_manifest_structure(manifest)
            if structure_errors:
                raise ServiceError(
                    "invalid_firmware_manifest",
                    "; ".join(structure_errors),
                    400,
                )
            manifest_device = manifest.get("device_id")
            if manifest_device not in {None, device_id}:
                raise ServiceError(
                    "firmware_device_mismatch",
                    (
                        f"manifest targets {manifest_device!r}, "
                        f"not {device_id!r}"
                    ),
                    409,
                )
            manifest_id = manifest.get("manifest_id")
            if manifest_id:
                expected_manifest_id = canonical_json_sha256(
                    manifest_identity_payload(manifest)
                )
                if manifest_id != expected_manifest_id:
                    raise ServiceError(
                        "firmware_manifest_id_mismatch",
                        "manifest_id does not match canonical manifest content",
                        409,
                    )
            artifact_record = manifest["artifact"]
            if artifact_record.get("kind") != "merged-flash":
                raise ServiceError(
                    "unsupported_manifest_artifact",
                    (
                        "Device Service manifest creation currently "
                        "requires a normalized merged-flash artifact"
                    ),
                    400,
                )
            artifact_id = artifact_record.get("artifact_id")
            if not artifact_id:
                artifact_id = artifact_record.get("sha256")
            data = self.artifacts.read(artifact_id)
            data_sha256 = hashlib.sha256(data).hexdigest()
            if data_sha256 != artifact_record.get("sha256"):
                raise ServiceError(
                    "firmware_sha256_mismatch",
                    "manifest artifact hash does not match uploaded artifact",
                    409,
                )
            if len(data) != artifact_record.get("size"):
                raise ServiceError(
                    "firmware_size_mismatch",
                    "manifest artifact size does not match uploaded artifact",
                    409,
                )
            if manifest["target"]["flash_size"] != spec.flash_size:
                raise ServiceError(
                    "flash_size_mismatch",
                    (
                        f"manifest flash size {manifest['target']['flash_size']} "
                        f"does not match device flash {spec.flash_size}"
                    ),
                    409,
                )
            if len(data) > spec.flash_size:
                raise ServiceError(
                    "firmware_too_large",
                    f"firmware is {len(data)} bytes; device flash is {spec.flash_size}",
                    413,
                )
            profile = load_device_profile(device_id)
            if profile is None:
                raise ServiceError(
                    "unknown_device",
                    f"no compatibility profile for {device_id}",
                    400,
                )
            compatibility = validate_capabilities(manifest, profile)
            manifest_errors = list(
                manifest.get("validation", {}).get("errors", [])
            )
            if (
                compatibility["status"] != "PASS"
                or manifest.get("validation", {}).get("status") != "PASS"
            ):
                raise ServiceError(
                    "unsupported_firmware_capability",
                    "firmware requires capabilities unavailable in the target profile",
                    409,
                    issues=manifest_errors + compatibility["errors"],
                )
            image[: len(data)] = data
            intervals.append((0, len(data)))
            source = {
                "kind": "manifest",
                "manifest_id": manifest.get("manifest_id"),
                "artifact_id": artifact_id,
                "compatibility": compatibility,
            }
        else:
            raise ServiceError(
                "unsupported_firmware_kind",
                "kind must be 'merged', 'segmented', 'manifest' or 'uiflow'",
                400,
            )

        if not intervals:
            raise ServiceError("empty_firmware", "firmware has no data", 400)
        image_bytes = bytes(image)
        partition_table = parse_partition_table(image_bytes, enforce_size=False)
        bootloader = find_flash_bootloader(image_bytes, expected_chip_id(spec.soc))
        offset_error = bootloader_offset_error(bootloader)
        if partition_table["valid"] and offset_error:
            raise ServiceError("bootloader_offset_mismatch", offset_error, 422)
        validate_firmware_flash_capacity(spec, bootloader, partition_table)
        firmware_id = hashlib.sha256(image_bytes).hexdigest()
        if kind == "uiflow" and base_manifest is not None and firmware_id == payload["base_firmware_id"]:
            raise ServiceError("uiflow_source_context_conflict", "source composition must not replace its base manifest context", 409)
        record = {
            "firmware_id": firmware_id,
            "sha256": firmware_id,
            "device_id": device_id,
            "flash_size": spec.flash_size,
            "size": len(image_bytes),
            "kind": kind,
            "source": source,
            **({"base_manifest": base_manifest} if kind == "uiflow" and base_manifest is not None else {}),
            **(
                {
                    "manifest": manifest,
                    "manifest_id": manifest.get("manifest_id"),
                }
                if kind == "manifest"
                else {}
            ),
            "header_magic": image_bytes[0],
            "created_at": iso_now(),
        }
        with self._lock:
            meta_path = self._meta(firmware_id)
            if kind == "merged":
                scoped_id = canonical_json_sha256({
                    "kind": "merged-device-binding", "device_id": device_id, "sha256": record["sha256"],
                })
                scoped_path = self._meta(scoped_id)
                if scoped_path.is_file() or meta_path.is_file() and self.get(firmware_id)["device_id"] != device_id:
                    firmware_id, meta_path = scoped_id, scoped_path
                    record["firmware_id"] = firmware_id
            if meta_path.exists() or meta_path.is_symlink():
                try:
                    existing = json.loads(self._read_uiflow_base_file(meta_path, 8 * 1024 * 1024))
                except (ServiceError, ValueError, UnicodeError) as error:
                    raise ServiceError("uiflow_source_context_conflict", "existing firmware provenance cannot be safely compared", 409) from error
                if not isinstance(existing, dict):
                    raise ServiceError("uiflow_source_context_conflict", "existing firmware provenance cannot be safely compared", 409)
                if "base_manifest" in existing or "base_manifest" in record:
                    context_keys = ("kind", "device_id", "source", "base_manifest")
                    old_context = {key: existing[key] for key in context_keys if key in existing}
                    new_context = {key: record[key] for key in context_keys if key in record}
                    # Public re-import regenerates only this non-semantic
                    # timestamp. Keep every other manifest/source field exact.
                    for context in (old_context, new_context):
                        if isinstance(context.get("base_manifest"), dict):
                            context["base_manifest"] = context["base_manifest"].copy()
                            context["base_manifest"].pop("created_at", None)
                    if old_context != new_context:
                        raise ServiceError("uiflow_source_context_conflict", "firmware bytes already have a different source or base-manifest context", 409)
            if kind == "uiflow":
                self.artifacts.create(
                    source_bytes, name=f"{device_id}-uiflow-source.json", content_type="application/json",
                )
            data_path = self._data(firmware_id)
            if not data_path.exists():
                temp = self.root / f".{firmware_id}.{uuid.uuid4().hex}.tmp"
                temp.write_bytes(image_bytes)
                temp.replace(data_path)
            meta_path.write_text(
                json.dumps(record, ensure_ascii=False, indent=2) + "\n"
            )
        return record

    def get(self, firmware_id: str) -> dict:
        if not _is_sha256(firmware_id):
            raise ServiceError("unknown_firmware", "invalid firmware id", 404)
        with self._lock:
            meta = self._meta(firmware_id)
            if not meta.is_file():
                raise ServiceError(
                    "unknown_firmware", f"unknown firmware: {firmware_id}", 404
                )
            return json.loads(meta.read_text())

    def touch(self, firmware_id: str) -> dict:
        """Record a cache use without changing the immutable firmware record."""
        if not _is_sha256(firmware_id):
            raise ServiceError("unknown_firmware", "invalid firmware id", 404)
        self.get(firmware_id)
        with self._lock:
            usage = {}
            try:
                usage = json.loads(self._usage_path.read_text())
            except (OSError, ValueError):
                usage = {}
            usage[firmware_id] = iso_now()
            temporary = self._usage_path.with_name(
                f".{self._usage_path.name}.{uuid.uuid4().hex}.tmp")
            try:
                temporary.write_text(json.dumps(usage, sort_keys=True) + "\n")
                temporary.replace(self._usage_path)
            except OSError:
                temporary.unlink(missing_ok=True)
                raise ServiceError("program_revision_storage_error",
                                   "firmware cache usage could not be recorded", 503)
            return {"firmware_id": firmware_id, "last_used_at": usage[firmware_id]}

    def cache_used_at(self, firmware_id: str) -> str | None:
        with self._lock:
            try:
                usage = json.loads(self._usage_path.read_text())
            except (OSError, ValueError):
                return None
            value = usage.get(firmware_id)
            return value if isinstance(value, str) else None

    def _read_pins(self) -> dict:
        try:
            value = json.loads(self._pin_path.read_text())
        except (OSError, ValueError):
            return {}
        return value if isinstance(value, dict) else {}

    def _write_pins(self, pins: dict) -> None:
        temporary = self._pin_path.with_name(
            f".{self._pin_path.name}.{uuid.uuid4().hex}.tmp")
        try:
            temporary.write_text(json.dumps(pins, sort_keys=True) + "\n")
            temporary.replace(self._pin_path)
        except OSError:
            temporary.unlink(missing_ok=True)
            raise ServiceError("program_revision_storage_error",
                               "firmware cache pin could not be recorded", 503)

    def pin(self, firmware_id: str, ttl_seconds: int = 86400) -> dict:
        """Protect a base from cache eviction for a bounded sweep."""
        if type(ttl_seconds) is not int or not 1 <= ttl_seconds <= 7 * 86400:
            raise ServiceError("invalid_firmware_pin",
                               "ttl_seconds must be between 1 and 604800", 400)
        self.get(firmware_id)
        with self._lock:
            pins = {key: value for key, value in self._read_pins().items()
                    if isinstance(value, (int, float)) and value > time.time()}
            pins[firmware_id] = time.time() + ttl_seconds
            self._write_pins(pins)
            return {"firmware_id": firmware_id, "expires_at": pins[firmware_id]}

    def unpin(self, firmware_id: str) -> dict:
        self.get(firmware_id)
        with self._lock:
            pins = self._read_pins()
            removed = pins.pop(firmware_id, None) is not None
            self._write_pins(pins)
            return {"firmware_id": firmware_id, "unpinned": removed}

    def is_pinned(self, firmware_id: str) -> bool:
        with self._lock:
            expiry = self._read_pins().get(firmware_id)
            return isinstance(expiry, (int, float)) and expiry > time.time()

    def path(self, firmware_id: str) -> Path:
        self.get(firmware_id)
        path = self._data(firmware_id)
        if not path.is_file():
            raise ServiceError("unknown_firmware", "firmware data missing", 404)
        return path

    def analyze(self, firmware_id: str) -> dict:
        record = self.get(firmware_id)
        spec = self.specs[record["device_id"]]
        result = analyze_firmware(
            self.path(firmware_id),
            expected_chip_id_value=expected_chip_id(spec.soc),
        )
        analysis = {
            "firmware_id": firmware_id,
            "device_id": record["device_id"],
            "device_chip": spec.soc,
            **(
                {
                    "manifest_id": record.get("manifest_id"),
                    "manifest": record.get("manifest"),
                    "compatibility": record.get("source", {}).get(
                        "compatibility"
                    ),
                }
                if record.get("kind") == "manifest"
                else {}
            ),
            **result,
        }
        analysis_path = self.root / f"{firmware_id}.analysis.json"
        analysis_path.write_text(
            json.dumps(analysis, ensure_ascii=False, indent=2) + "\n"
        )
        return analysis

    def get_analysis(self, firmware_id: str) -> dict:
        self.get(firmware_id)
        analysis_path = self.root / f"{firmware_id}.analysis.json"
        if not analysis_path.is_file():
            return self.analyze(firmware_id)
        return json.loads(analysis_path.read_text())

    def list(self) -> list[dict]:
        with self._lock:
            records = [
                json.loads(path.read_text())
                for path in self.root.glob("*.json")
                if not path.name.startswith(".")
                and not path.name.endswith(".analysis.json")
            ]
        return sorted(
            records,
            key=lambda item: item.get("created_at", ""),
            reverse=True,
        )

    def delete(self, firmware_id: str) -> dict:
        record = self.get(firmware_id)
        with self._lock:
            self._data(firmware_id).unlink(missing_ok=True)
            self._meta(firmware_id).unlink(missing_ok=True)
            (self.root / f"{firmware_id}.analysis.json").unlink(
                missing_ok=True
            )
            for path in (self._usage_path, self._pin_path):
                try:
                    values = json.loads(path.read_text())
                except (OSError, ValueError):
                    continue
                if isinstance(values, dict) and firmware_id in values:
                    values.pop(firmware_id, None)
                    try:
                        path.write_text(json.dumps(values, sort_keys=True) + "\n")
                    except OSError:
                        pass
        return {"firmware_id": firmware_id, "deleted": True, "record": record}


def default_session_ready_timeout(
    network_config: dict[str, Any] | None,
) -> float:
    profile = (network_config or {}).get("profile")
    if profile in {
        CORE2_UNIFIED_PROFILE,
        CORE2_NATIVE_VHCI_PROFILE,
        CORE2_NATIVE_HCI_PROFILE,
    }:
        return 180.0
    if profile in {
        CORE2_HCI_GATT_PROFILE,
        NANOC6_HCI_BLE_PROFILE,
        NESSO_UNIFIED_PROFILE,
        *UNIFIED_PROFILES,
    }:
        return 90.0
    return 30.0


def effective_session_ready_timeout(
    network_config: dict[str, Any] | None,
    requested_timeout: float | None = None,
) -> float:
    """Keep application readiness and BLE reconnect workload budgets aligned."""
    timeout = float(
        default_session_ready_timeout(network_config)
        if requested_timeout is None
        else requested_timeout
    )
    config = network_config or {}
    if config.get("profile") not in {
        CORE2_HCI_GATT_PROFILE,
        CORE2_NATIVE_VHCI_PROFILE,
        NANOC6_HCI_BLE_PROFILE,
        NESSO_UNIFIED_PROFILE,
        *UNIFIED_PROFILES,
    }:
        return timeout
    cycles = int(config.get("ble_reconnect_cycles", 1))
    delay = float(config.get("ble_reconnect_delay_seconds", 2))
    return max(
        timeout,
        reconnect_workload_timeout_seconds(cycles, delay),
    )


def _timestamp_age_seconds(value: Any, *, now: float | None = None) -> float | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        timestamp = datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()
    except ValueError:
        return None
    return max(0.0, (now or time.time()) - timestamp)


def rgb_metrics(pixels: bytes) -> tuple[int, int]:
    nonblack = 0
    colors = set()
    for offset in range(0, len(pixels) - 2, 3):
        rgb = pixels[offset:offset + 3]
        if any(rgb):
            nonblack += 1
            if len(colors) < 512:
                colors.add(rgb)
    return nonblack, len(colors)


def default_flash_preparer(
    spec: DeviceSpec, image: Path, firmware_sha: str, out_dir: Path
) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    env = default_env()
    env.update(spec.env)
    if spec.service_kind == "tab5":
        return flash_with_esp_emu(
            chip="esp32p4",
            image=image,
            flash_size=spec.flash_size,
            out_dir=out_dir,
            env=env,
            timeout=900,
            emulator=spec.emulator,
            rom=spec.rom,
            efuse=spec.efuse,
            extra_args=["--psram-size", "32M"],
            no_stub=True,
            chunk_size=1 << 20,
            chunk_ranges=[(0, 0x500000), (0x610000, 0x7F0000)],
            restart_per_chunk=True,
        )
    matrix_backend = json.loads(MATRIX.read_text())["backends"][spec.backend]
    if "esp_emu_chip" in matrix_backend:
        return flash_with_esp_emu(
            chip=matrix_backend["esp_emu_chip"],
            image=image,
            flash_size=spec.flash_size,
            out_dir=out_dir,
            env=env,
            timeout=600,
            emulator=spec.flash_emulator,
        )
    return flash_with_qemu(
        chip=matrix_backend["qemu_esptool_chip"],
        machine=spec.machine,
        image=image,
        flash_size=spec.flash_size,
        out_dir=out_dir,
        env=env,
        qemu=spec.qemu,
        rom_dir=spec.rom_dir,
        timeout=900,
        memory=spec.memory,
    )


class DeviceSession:
    def __init__(
        self,
        service: "DeviceService",
        *,
        session_id: str,
        spec: DeviceSpec,
        firmware_id: str,
        firmware_path: Path,
        firmware_sha: str,
        firmware_source: str,
        source_artifacts: list[str],
        ttl_seconds: int,
        ready_marker: str | None,
        ready_timeout: float,
        ready_conditions: dict | None,
        runtime_env: dict[str, str] | None = None,
        units: list[dict] | None = None,
        unit_contract: dict | None = None,
        runtime: str = "qemu",
        network_config: dict | None = None,
        storage_config: dict | None = None,
        storage_info: dict | None = None,
        filesystem_config: dict | None = None,
        filesystem_info: dict | None = None,
        nvs_config: dict | None = None,
        nvs_info: dict | None = None,
        network_result: dict | None = None,
        events: list[dict] | None = None,
        created_at: str | None = None,
        completed_at: str | None = None,
        expires_at: float | None = None,
        workbench_lease_deadline_ms: int | None = None,
        initial_state: str = "provisioning",
        error: str | None = None,
        stop_reason: str | None = None,
        flash_info: dict | None = None,
        restored: bool = False,
        interrupted: bool = False,
        worker_id: str | None = None,
        worker_generation: int | None = None,
        worker_lease_active: bool = False,
        process_start_token: str | None = None,
        reattached_process: bool = False,
        companions: dict | None = None,
        persist: bool = True,
        firmware_provenance: dict | None = None,
        program_transport: str | None = None,
        program_bootstrap: bool = False,
        uiflow_startup: dict | None = None,
        management_binding: dict | None = None,
        efuse_identity: dict | None = None,
        device_identity: dict | None = None,
        session_owner_digest: str | None = None,
    ):
        self.service = service
        self.id = session_id
        self._session_owner_digest = session_owner_digest
        self.spec = spec
        self.firmware_id = firmware_id
        self.firmware_path = firmware_path
        self.firmware_sha = firmware_sha
        self.firmware_source = firmware_source
        self.source_artifacts = source_artifacts
        self.firmware_provenance = (
            json.loads(json.dumps(firmware_provenance)) if firmware_provenance else None
        )
        self.runtime_env = dict(runtime_env or {})
        self.units = json.loads(json.dumps(units or []))
        self.unit_contract = (
            json.loads(json.dumps(unit_contract)) if unit_contract is not None
            else UnitRegistry().freeze([unit["unit_id"] for unit in self.units])
            if self.units and not restored else None
        )
        self.runtime = runtime
        self.device_identity = restore_device_identity(device_identity)
        if isinstance(efuse_identity, dict):
            self.efuse_identity = dict(efuse_identity)
        elif restored:
            self.efuse_identity = {"status": "unknown", "reason": "not_recorded"}
        elif runtime in {"network", esp32sim.RUNTIME} or spec.backend not in {
            "qemu-esp32s3", "qemu-esp32lx6", "qemu-esp32c6"
        }:
            self.efuse_identity = {
                "status": "unprovisioned", "driver": None,
                "reason": "runtime_has_no_service_identity_fixture",
            }
        else:
            self.efuse_identity = {"status": "unknown", "reason": "not_yet_initialized"}
        self.program_transport = program_transport
        self.uiflow_startup = dict(uiflow_startup) if isinstance(uiflow_startup, dict) else None
        # Only service-owned bootstraps are safe to probe before the first Run.
        # Never interrupt an arbitrary manually prepared application's startup.
        self.program_bootstrap = program_bootstrap is True and program_transport == "uart-repl"
        self._program_capabilities = {"status": "unknown", "mpy_entrypoint": False,
                                      "reason": "bootstrap-probe-pending" if self.program_bootstrap and not restored else "not-probed"}
        self.management_binding = _normalize_management_binding(management_binding) if management_binding is not None else None
        self._management_handle = object() if self.management_binding is not None else None
        self._console = None
        self._program_lock = threading.Lock()
        self._program = None
        self._runtime_acl_denials = set()
        self.network_config = dict(network_config or {})
        self.storage_config = dict(storage_config or {})
        self.storage_info = (
            dict(storage_info) if isinstance(storage_info, dict) else None
        )
        self._sd_attachment_generation = 0
        self._sd_read_media_inode: tuple[int, int] | None = None
        self.filesystem_config = dict(filesystem_config or {})
        self.filesystem_info = dict(filesystem_info) if isinstance(filesystem_info, dict) else None
        self.nvs_config = dict(nvs_config or {})
        self.nvs_info = (
            dict(nvs_info) if isinstance(nvs_info, dict) else None
        )
        self.network_result = (
            dict(network_result) if isinstance(network_result, dict) else None
        )
        self.ttl_seconds = ttl_seconds
        self.ready_marker = ready_marker
        self.ready_timeout = ready_timeout
        self.ready_conditions = ready_conditions or {}
        self.created_at = created_at or iso_now()
        self.completed_at = completed_at
        self.expires_at = (
            expires_at if expires_at is not None else time.time() + ttl_seconds
        )
        self.workbench_lease_deadline_ms = workbench_lease_deadline_ms
        if workbench_lease_deadline_ms is not None:
            self.expires_at = min(self.expires_at, workbench_lease_deadline_ms / 1000)
        self.state = initial_state
        self.error = error
        self.stop_reason = stop_reason
        self.pid: int | None = None
        self.process_start_token = process_start_token
        self._reattached_process = bool(reattached_process)
        self._namespace_recovery_pending = False
        self.flash_info = flash_info
        self.virtual_flash: Path | None = None
        self.qmp_path = Path("/tmp") / f"m5-service-{session_id}.sock"
        self.dir = service.state_dir / "sessions" / session_id
        self.dir.mkdir(parents=True, exist_ok=True)
        self.serial0 = self.dir / "serial.log"
        self._serial_epoch_path = self.dir / "serial-epoch.json"
        self._serial_epoch = 0
        if restored:
            try:
                epoch = json.loads(self._serial_epoch_path.read_text())
            except (OSError, ValueError):
                epoch = 0
            if type(epoch) is int and 0 <= epoch < 2**53:
                self._serial_epoch = epoch
        self.serial1 = self.dir / "serial1.log"
        self.console_path = Path("/tmp") / f"m5-console-{session_id}.sock"
        self.program_path = self.dir / "program.json"
        self._program_restore_error = None
        if restored and program_transport and self.program_path.is_file():
            try:
                program = json.loads(self.program_path.read_text())
                if not isinstance(program, dict) or any(
                    not isinstance(program.get(field), str)
                    or len(program[field]) != size
                    or any(char not in "0123456789abcdef" for char in program[field])
                    for field, size in (("execution_id", 32), ("revision_id", 64))
                ) or program.get("state") not in (
                    "submitting", "running", "completed", "failed", "unknown",
                    "interrupt-requested", "interrupted", "cancelled",
                ) or type(program.get("serial_offset")) is not int or program["serial_offset"] < 0:
                    raise ValueError("invalid program identity")
                if program["state"] in {"running", "submitting", "unknown", "interrupt-requested"}:
                    program.update(state="unknown", output_gap_possible=True,
                                   error={"code": "program_output_gap"})
                self._program = program
            except (OSError, UnicodeError, ValueError):
                self._program_restore_error = "program history could not be verified"
        self.last_frame_path = self.dir / "last-frame.png"
        self.last_frame_meta_path = self.dir / "last-frame.json"
        self.device_state_path = self.dir / "device-state.json"
        self.unit_state_path = self.dir / "unit-state.json"
        self.unit_config_path = self.dir / "units-runtime.json"
        self.unit_adc_calibration_path = self.dir / "unit-adc-calibration.json"
        self.session_record_path = self.dir / "session.json"
        self.events_path = self.dir / "events.json"
        self.stdout_path = self.dir / "qemu.stdout"
        self.stderr_path = self.dir / "qemu.stderr"
        self.hci_probe_log = self.dir / "ble-probe.log"
        self.native_vhci_log = self.dir / "native-vhci-gdb.log"
        self.http_fixture_log = self.dir / "http-fixture.json"
        self.dns_fixture_log = self.dir / "dns-fixture.json"
        self.udp_fixture_log = self.dir / "udp-fixture.json"
        self.sta_stream_logs = {key: self.dir / (key.replace("_", "-") + ".json") for key in STA_STREAM_PORTS}
        self.softap_fixture_receipt = self.dir / "softap-fixture.json"
        self.sta_time_fixture_receipt = self.dir / "sta-time-fixture.json"
        self.review_sta_receipt = self.dir / "review-sta-fixture.json"
        self.network_isolation_path = self.dir / "network-isolation.json"
        self.network_sandbox_config_path = self.dir / "network-sandbox.json"
        self.network_gateway_recovery_path = self.dir / "gateway-recovery.json"
        self.network_gateway_handoff_path = self.dir / GATEWAY_HANDOFF_LOCK
        self.network_pcap = self.dir / "network.pcap"
        self.network_pcap_summary = self.dir / "network.pcap.json"
        self._cloud_observation = None
        self._cloud_observation_signature = None
        self._cloud_observation_next_check = 0.0
        self.sd_card_image = self.dir / "sd-card.img"
        self.storage_summary_path = self.dir / "storage.json"
        self.nvs_summary_path = self.dir / "nvs.json"
        self.speaker_pcm = self.dir / "speaker.pcm"
        self.unit_audio_pcm = self.dir / "unit-audio.pcm"
        self.unit_audio_fixture = self.dir / "unit-audio-fixture.json"
        self.microphone_source_pcm = self.dir / "microphone-source.pcm"
        self.audio_fixture_path = self.dir / "audio-fixture.json"
        self.rmt_source = self.dir / "nec-source.rmt"
        self.rmt_capture = self.dir / "nec-capture.rmt"
        self.hci_port: int | None = None
        self.gdb_port: int | None = None
        self._hci_probe: subprocess.Popen | None = None
        self._external_hci_probe_pid: int | None = None
        self._external_hci_probe_start_token: str | None = None
        self._external_hci_probe_command_sha256: str | None = None
        self._native_vhci_gdb: subprocess.Popen | None = None
        self._http_fixture: UnifiedHttpFixture | None = None
        self._unix_wifi_peer: SoftAPPeer | None = None
        self._companions: dict[str, dict[str, Any]] = {
            str(kind): dict(value)
            for kind, value in (companions or {}).items()
            if isinstance(kind, str) and isinstance(value, dict)
        }
        self._proc: subprocess.Popen | None = None
        self._qmp: QMP | None = None
        self._lock = threading.RLock()
        # Never wait for this lock while holding _lock or the service lock.
        # It owns resource creation, publication and teardown, including waits.
        self._lifecycle_lock = threading.RLock()
        self._lifecycle_depth = 0
        self._stop_request_lock = threading.Lock()
        self._stop_event = threading.Event()
        self._stop_complete = threading.Event()
        self._stop_purge = False
        self._stop_retain_flash: bool | None = None
        self._stop_intent_version = 0
        self._purged_snapshot: dict | None = None
        self._provision_error: str | None = None
        self._last_frame_persisted_at = 0.0
        self._preview_frames = FrameCache()
        self._frame_epoch = 0
        self.unified_frame_changed: bool | None = None
        self.events: list[dict] = [dict(event) for event in (events or [])]
        self.restored = restored
        self.interrupted = interrupted
        self.worker_id = worker_id or service.worker.worker_id
        self.worker_generation = (
            int(worker_generation)
            if worker_generation is not None
            else service.worker.generation
        )
        self._worker_lease_active = bool(worker_lease_active)
        if events is None:
            self._record_event(
                "created", device_id=spec.id, firmware_id=firmware_id
            )
        if persist:
            self._persist_session()

    def _record_event(self, event: str, **details) -> None:
        self.events.append(
            {
                "at": iso_now(),
                "event": event,
                **details,
            }
        )
        self._persist_events()

    def runtime_acl_summary(self) -> dict:
        service = getattr(self, "service", None)
        spec = getattr(self, "spec", None)
        policy = getattr(service, "runtime_acl", None)
        if policy is None:
            policy = RuntimeACL.unconfigured()
        return policy.summary(str(getattr(spec, "id", "unbound")))

    def _runtime_permission_allowed(self, operation: str) -> bool:
        service = getattr(self, "service", None)
        spec = getattr(self, "spec", None)
        policy = getattr(service, "runtime_acl", None)
        if policy is None or spec is None or not getattr(spec, "id", None):
            return True
        try:
            policy.check(spec.id, operation)
        except RuntimeACLError:
            return False
        return True

    def visible_events(self) -> list[dict]:
        if DeviceSession._runtime_permission_allowed(self, "program.read"):
            return [dict(event) for event in self.events]
        return [
            dict(event)
            for event in self.events
            if not str(event.get("event", "")).startswith("program_")
        ]

    def _require_runtime_permission(
        self,
        operation: str,
        *,
        path: str | None = None,
        entrypoint: str | None = None,
    ) -> str | None:
        service = getattr(self, "service", None)
        spec = getattr(self, "spec", None)
        policy = getattr(service, "runtime_acl", None)
        if policy is None or spec is None or not getattr(spec, "id", None):
            policy = RuntimeACL.unconfigured()
            device_id = "unbound"
        else:
            device_id = spec.id
        try:
            return policy.check(
                device_id,
                operation,
                path=path,
                entrypoint=entrypoint,
            )
        except RuntimeACLError as error:
            self._raise_runtime_acl_error(error)

    def _require_runtime_operation(self, operation: str) -> str | None:
        service = getattr(self, "service", None)
        spec = getattr(self, "spec", None)
        policy = getattr(service, "runtime_acl", None)
        if policy is None or spec is None or not getattr(spec, "id", None):
            return None
        try:
            return policy.allow_operation(spec.id, operation)
        except RuntimeACLError as error:
            self._raise_runtime_acl_error(error)

    def _raise_runtime_acl_error(self, error: RuntimeACLError) -> None:
        denial_key = (
            error.operation,
            error.reason,
            error.path,
            error.entrypoint,
            error.policy_id,
        )
        denials = getattr(self, "_runtime_acl_denials", None)
        if denials is None:
            denials = set()
            self._runtime_acl_denials = denials
        if denial_key not in denials:
            denials.add(denial_key)
            self._record_event(
                "runtime_acl_denied",
                operation=error.operation,
                path=error.path,
                entrypoint=error.entrypoint,
                reason=error.reason,
                policy_id=error.policy_id,
            )
        raise ServiceError(
            error.code,
            str(error),
            error.status,
            operation=error.operation,
            reason=error.reason,
            policy_id=error.policy_id,
            path=error.path,
            entrypoint=error.entrypoint,
        ) from error

    def _persist_events(self) -> None:
        atomic_write_json(self.events_path, self.events)

    def _release_worker_lease(
        self,
        *,
        state: str | None = None,
        error: str | None = None,
    ) -> str | None:
        if not self._worker_lease_active:
            return None
        network_status = (self.network_result or {}).get("status")
        result = {
            "device_id": self.spec.id,
            "state": state or self.state,
            "runtime": self.runtime,
            "firmware_sha256": self.firmware_sha,
            "network_status": network_status,
            "network_pcap_available": self.network_pcap.is_file(),
            "evidence_available": self.last_frame_path.is_file()
            or self.serial0.is_file(),
            "error": error or self.error,
        }
        try:
            self.service.worker.release_lease(self.id, result=result)
        except Exception as release_error:
            message = str(release_error)
            self._record_event(
                "worker_lease_release_failed",
                error=message,
            )
            return message
        self._worker_lease_active = False
        self._record_event(
            "worker_lease_released",
            worker_id=self.worker_id,
            generation=self.worker_generation,
            result_state=result["state"],
        )
        return None

    def matches_session_owner(self, owner: str) -> bool:
        digest = self._session_owner_digest
        if digest is None:
            return owner == ""
        return bool(owner and isinstance(digest, str) and re.fullmatch(r"[0-9a-f]{64}", digest)
                    and hmac.compare_digest(digest, workbench_digest(owner)))

    def _session_record(self) -> dict:
        return {
            "schema_version": 1,
            "session_id": self.id,
            **({"session_owner_digest": self._session_owner_digest}
               if self._session_owner_digest is not None else {}),
            "device_id": self.spec.id,
            "state": self.state,
            "pid": self.pid,
            "process_start_token": self.process_start_token,
            "reattached_process": self._reattached_process,
            "firmware_id": self.firmware_id,
            "firmware_sha256": self.firmware_sha,
            "firmware_source": self.firmware_source,
            "source_artifacts": list(self.source_artifacts),
            "runtime_acl": DeviceSession.runtime_acl_summary(self),
            **({"program_transport": self.program_transport} if self.program_transport else {}),
            **({"program_bootstrap": self.program_bootstrap,
                "program_capabilities": self.program_capabilities()} if self.program_transport else {}),
            **({"management_binding": dict(self.management_binding)} if self.management_binding is not None else {}),
            **({"uiflow_startup": dict(self.uiflow_startup)} if self.uiflow_startup else {}),
            **({"firmware_provenance": self.firmware_provenance} if self.firmware_provenance else {}),
            "runtime_env": redacted_runtime_env(self.runtime_env),
            "units": self.units,
            "unit_contract": self.unit_contract,
            "runtime": self.runtime,
            "efuse_identity": dict(self.efuse_identity),
            **({"device_identity": dict(self.device_identity)} if self.device_identity else {}),
            "network": redacted_network_config(self.network_config),
            "network_result": self.network_result,
            "storage_config": dict(self.storage_config),
            "storage": self.storage_info,
            "filesystem_config": dict(self.filesystem_config),
            "filesystem": self.filesystem_info,
            "nvs_config": dict(self.nvs_config),
            "nvs": self.nvs_info,
            "flash": self.flash_info,
            "ttl_seconds": self.ttl_seconds,
            **({"workbench_lease_deadline_ms": self.workbench_lease_deadline_ms}
               if self.workbench_lease_deadline_ms is not None else {}),
            "ready_marker": self.ready_marker,
            "ready_timeout_seconds": self.ready_timeout,
            "ready_conditions": self.ready_conditions,
            "created_at": self.created_at,
            "expires_at": datetime.fromtimestamp(
                self.expires_at, timezone.utc
            ).isoformat(),
            "completed_at": self.completed_at,
            "error": self.error,
            "stop_reason": self.stop_reason,
            "restored": self.restored,
            "interrupted": self.interrupted,
            "worker_id": self.worker_id,
            "worker_generation": self.worker_generation,
            "worker_lease_active": self._worker_lease_active,
            "companions": {
                kind: dict(value)
                for kind, value in self._companions.items()
            },
        }

    def _persist_session(self) -> None:
        atomic_write_json(self.session_record_path, self._session_record())
        if getattr(self, "_observation_registered", False):
            observe = getattr(self.service, "_observe_session", None)
            if observe is not None:
                observe(self)

    def _process_identity_matches(self) -> bool:
        if self.pid is None or not self.process_start_token:
            return False
        identity = inspect_process(self.pid)
        return bool(
            identity["exists"]
            and identity["start_token"] == self.process_start_token
            and str(self.qmp_path) in str(identity["command"] or "")
        )

    def _requires_http_fixture(self) -> bool:
        profile = self.network_config.get("profile")
        return (
            self.network_config.get("http_fixture", True)
            and (
                profile in UNIFIED_PROFILES
                or profile == STICKS3_WIFI_PROFILE
                or (profile == GENERIC_WIFI_PROFILE and self.network_config.get("generic_http_fixture") is True)
                or (profile == CORE2_WIFI_PROFILE and self.network_config.get("core2_http_fixture") is True)
            )
        )

    def _requires_hci_probe(self) -> bool:
        profile = self.network_config.get("profile")
        return (
            self.runtime in {QEMU_BLE_RUNTIME, QEMU_UNIFIED_RUNTIME}
            and profile
            in {
                CORE2_HCI_GATT_PROFILE,
                NANOC6_HCI_BLE_PROFILE,
                NESSO_UNIFIED_PROFILE,
                STICKS3_NATIVE_HID_PROFILE,
                *UNIFIED_PROFILES,
            }
        )

    def _companion_process_matches(
        self,
        pid: int,
        start_token: str,
        command_sha256: str,
    ) -> bool:
        identity = inspect_process(pid)
        command = identity.get("command")
        return bool(
            identity["exists"]
            and identity["start_token"] == start_token
            and isinstance(command, str)
            and hashlib.sha256(command.encode()).hexdigest()
            == command_sha256
        )

    def _companion_snapshot(self) -> dict[str, dict[str, Any]]:
        safe_fields = (
            "state",
            "pid",
            "port",
            "generation",
            "ownership_verified",
            "adopted",
            "recovery_action",
            "continuity_trigger",
        )
        return {
            "http_fixture": {
                "required": self._requires_http_fixture(),
                **{
                    key: value
                    for key, value in self._companions.get(
                        "http", {}
                    ).items()
                    if key in safe_fields
                },
            },
            "ble_probe": {
                "required": self._requires_hci_probe(),
                **{
                    key: value
                    for key, value in self._companions.get(
                        "ble", {}
                    ).items()
                    if key in safe_fields
                },
            },
        }

    def _recovery_scope(self) -> str | None:
        if not self._reattached_process:
            return None
        if self._requires_http_fixture() or self._requires_hci_probe():
            return "qemu-control-plane+companions"
        return "qemu-control-plane"

    def _read_http_fixture_requests(self) -> list[dict[str, Any]]:
        if not self.http_fixture_log.is_file():
            return []
        try:
            loaded = json.loads(self.http_fixture_log.read_text())
        except json.JSONDecodeError as error:
            raise ServiceError(
                "companion_recovery_failed",
                f"HTTP fixture evidence is malformed: {error}",
                409,
            ) from error
        if not isinstance(loaded, list) or any(
            not isinstance(item, dict) for item in loaded
        ):
            raise ServiceError(
                "companion_recovery_failed",
                "HTTP fixture evidence is not a request object list",
                409,
            )
        return [dict(item) for item in loaded]

    def _update_companion(self, companion_name: str, **fields: Any) -> None:
        self._companions.setdefault(companion_name, {}).update(fields)

    def _close_http_fixture(self) -> None:
        fixture = self._http_fixture
        if fixture is None:
            state = self._companions.get("http")
            if (
                isinstance(state, dict)
                and state.get("kind") == "qemu-guestfwd-command"
                and state.get("state") in {"running", "recovered", "adopted"}
            ):
                self._update_companion(
                    "http",
                    state="terminated",
                    ownership_verified=False,
                    adopted=False,
                    terminated_at=iso_now(),
                )
            return
        try:
            fixture.close()
        except OSError:
            pass
        self._http_fixture = None
        self._update_companion(
            "http",
            state="terminated",
            ownership_verified=False,
            adopted=False,
            terminated_at=iso_now(),
        )

    def _recover_ble_probe(self) -> dict[str, Any]:
        state = self._companions.get("ble")
        if not isinstance(state, dict):
            raise ServiceError(
                "companion_recovery_failed",
                "BLE companion ownership metadata is missing",
                409,
            )
        pid = state.get("pid")
        start_token = state.get("start_token")
        command_sha256 = state.get("command_sha256")
        port = state.get("port")
        if (
            not isinstance(pid, int)
            or isinstance(pid, bool)
            or pid <= 0
            or not isinstance(start_token, str)
            or not start_token
            or not isinstance(command_sha256, str)
            or not _is_sha256(command_sha256)
            or not isinstance(port, int)
            or isinstance(port, bool)
            or not 1 <= port <= 65535
        ):
            raise ServiceError(
                "companion_recovery_failed",
                "BLE companion ownership metadata is invalid",
                409,
            )
        if self._companion_process_matches(
            pid,
            start_token,
            command_sha256,
        ):
            probe_log = (
                self.hci_probe_log.read_text(errors="replace")
                if self.hci_probe_log.is_file()
                else ""
            )
            self.hci_port = port
            self._external_hci_probe_pid = pid
            self._external_hci_probe_start_token = start_token
            self._external_hci_probe_command_sha256 = command_sha256
            self._update_companion(
                "ble",
                state="adopted",
                ownership_verified=True,
                adopted=True,
                recovery_action="adopt",
                adopted_at=iso_now(),
                previous_pid=pid,
                pid=pid,
                port=port,
            )
            self._record_event(
                "hci_probe_adopted",
                pid=pid,
                port=port,
                prior_peer_pass=self._ble_probe_completion_marker() in probe_log,
            )
            self._persist_session()
            return dict(self._companions["ble"])
        probe_log = (
            self.hci_probe_log.read_text(errors="replace")
            if self.hci_probe_log.is_file()
            else ""
        )
        if self._ble_probe_completion_marker() in probe_log:
            self._update_companion(
                "ble",
                state="completed",
                ownership_verified=False,
                adopted=False,
                recovery_action="retain-completed-evidence",
                recovered_at=iso_now(),
            )
            self._record_event(
                "hci_probe_completed_before_restart",
                pid=pid,
                port=port,
            )
            self._persist_session()
            return dict(self._companions["ble"])
        raise ServiceError(
            "companion_recovery_failed",
            "BLE companion PID/start-time/command ownership "
            "does not match and no completion evidence exists",
            409,
        )

    def _recover_http_fixture(self) -> dict[str, Any]:
        state = self._companions.get("http")
        if not isinstance(state, dict):
            raise ServiceError(
                "companion_recovery_failed",
                "HTTP fixture recovery metadata is missing",
                409,
            )
        expected_port = UNIFIED_HTTP_PORTS.get(
            self.network_config.get("profile")
        )
        persisted_port = state.get("port")
        if (
            not isinstance(persisted_port, int)
            or isinstance(persisted_port, bool)
            or expected_port is None
            or persisted_port != expected_port
        ):
            raise ServiceError(
                "companion_recovery_failed",
                "HTTP fixture port metadata does not match the profile",
                409,
            )
        if state.get("kind") == "qemu-guestfwd-command":
            self._update_companion(
                "http",
                state="adopted",
                ownership_verified=True,
                adopted=True,
                recovery_action="qemu-process-owned",
                recovered_at=iso_now(),
            )
            self._persist_session()
            return dict(self._companions["http"])
        self._launch_http_fixture(recover=True)
        assert "http" in self._companions
        return dict(self._companions["http"])

    def _recover_companions(self) -> dict[str, dict[str, Any]]:
        if self.network_config.get("profile") in UNIX_WIFI_PEER_PROFILES:
            raise ServiceError(
                "companion_recovery_unsupported",
                "the previous service owned the Wi-Fi fixture socketpair",
                409,
            )
        http_required = self._requires_http_fixture()
        ble_required = self._requires_hci_probe()
        if not http_required and not ble_required:
            return self._companion_snapshot()
        policy = NetworkPolicy.from_mapping(
            self.network_config.get("policy")
        )
        if policy.isolation != "trusted-host":
            raise ServiceError(
                "companion_recovery_unsupported",
                "namespace-managed companion ownership cannot be "
                "recovered by the restarted Device Service",
                409,
            )
        if ble_required:
            self._recover_ble_probe()
        if http_required:
            try:
                self._recover_http_fixture()
            except ServiceError as error:
                self._update_companion(
                    "http",
                    state="recovery-failed",
                    ownership_verified=False,
                    adopted=False,
                    recovery_action="fail-closed",
                    error=error.message,
                )
                self._persist_session()
                raise
        return self._companion_snapshot()

    def reattach(self) -> dict:
        with self._lifecycle_operation():
            try:
                return self._reattach_runtime()
            except Exception as error:
                self._request_failure(error)
                raise

    def _reattach_runtime(self) -> dict:
        if self.runtime not in QEMU_QMP_RUNTIMES:
            raise ServiceError(
                "reattach_unsupported",
                "runtime has no re-attachable QMP control plane",
                409,
            )
        if self.state not in ACTIVE_STATES:
            raise ServiceError(
                "reattach_not_active",
                "session is not in an active state",
                409,
            )
        if not self._process_identity_matches():
            raise ServiceError(
                "reattach_identity_mismatch",
                "PID/start-time/QMP ownership does not match the session",
                409,
            )
        qmp: QMP | None = None
        qemu_live = False
        try:
            qmp = wait_qmp(self.qmp_path, timeout=5)
            qmp.sock.settimeout(QMP_COMMAND_TIMEOUT)
            status_result = qmp.cmd("query-status")
            status = (status_result.get("return") or {}).get("status")
            if status not in ("running", "suspended"):
                raise ServiceError(
                    "reattach_not_running",
                    f"QEMU status is {status!r}, expected running or suspended",
                    409,
                )
            qemu_live = True
            if self.program_transport == "uart-repl":
                from guest_console import GuestConsole

                self._console = GuestConsole(self.console_path, self.serial0)
                self._console.connect(timeout=5, cancelled=self._stop_event.is_set)
                with self._lock:
                    if self._program and self._program["state"] in {"running", "submitting", "unknown"}:
                        self._program.update(state="unknown", output_gap_possible=True,
                                             error={"code": "program_output_gap"})
                        self._persist_program()
                self._record_event("program_console_reattached", output_gap_possible=True)
            companion_recovery = self._recover_companions()
            if self._worker_lease_active:
                self.service.worker.reserve_lease(
                    self.id,
                    owner="service-restart-reattach",
                )
        except ServiceError:
            if qmp is not None:
                qmp.close()
            self._close_http_fixture()
            if qemu_live:
                self._reattached_process = True
                self._terminate_process()
            raise
        except (OSError, RuntimeError, WorkerRegistryError) as error:
            if qmp is not None:
                qmp.close()
            self._close_http_fixture()
            if qemu_live:
                self._reattached_process = True
                self._terminate_process()
            raise ServiceError(
                "reattach_unavailable",
                f"QMP/worker/companion planes could not be re-attached: {error}",
                409,
            ) from error
        self._qmp = qmp
        self._proc = None
        self._reattached_process = True
        self.restored = True
        self.interrupted = False
        self.completed_at = None
        self.error = None
        self.worker_generation = self.service.worker.generation
        self._record_event(
            "reattached",
            pid=self.pid,
            previous_state=self.state,
            qmp_status=status,
            recovery_scope=self._recovery_scope(),
            companions=self._companion_snapshot(),
        )
        self._persist_session()
        return {
            "pid": self.pid,
            "qmp_status": status,
            "worker_generation": self.worker_generation,
            "recovery_scope": self._recovery_scope(),
            "companion_recovery": companion_recovery,
        }

    def mark_interrupted(self, previous_state: str, reason: str) -> None:
        self.state = "failed"
        self.error = (
            "service restarted before the session completed; "
            f"previous state was {previous_state}: {reason}"
        )
        self.completed_at = self.completed_at or iso_now()
        self.interrupted = True
        self._reattached_process = False
        self._worker_lease_active = False
        for kind, companion in self._companions.items():
            if companion.get("state") not in {"completed", "terminated"}:
                companion.update(
                    {
                        "state": "recovery-failed",
                        "ownership_verified": False,
                        "adopted": False,
                    }
                )
        self._record_event(
            "interrupted",
            previous_state=previous_state,
            reason=reason,
        )
        self._persist_session()

    def _cloud_status_snapshot(self) -> dict:
        """Observe the real guest capture; never change transport or readiness."""
        now = time.monotonic()
        try:
            capture = self.network_pcap.stat()
            signature = (capture.st_ino, capture.st_size, capture.st_mtime_ns)
        except OSError:
            signature = None
        cached = self._cloud_observation
        if cached is None or (signature != self._cloud_observation_signature
                              and (now >= self._cloud_observation_next_check
                                   or self.state not in ACTIVE_STATES)):
            cached = read_uiflow_cloud_status(self.network_pcap)
            if not self.network_config.get("capture_pcap", False):
                cached["state"] = "unavailable"
                cached["observation"].update(status="unavailable", reason="capture_disabled")
            cached["observed_at"] = iso_now()
            self._cloud_observation = cached
            self._cloud_observation_signature = signature
            self._cloud_observation_next_check = now + 1.0
        # Snapshot consumers must not mutate another request's observation.
        return json.loads(json.dumps(cached))

    def supports_device_state(self) -> bool:
        if self.runtime in QEMU_QMP_RUNTIMES and self.spec.state_probes:
            return True
        power = (self.flash_info or {}).get("tab5", {}).get("power_model")
        return power == "esp-emu-tab5-standby-latch"

    def session_state(self) -> dict:
        return self.snapshot()

    def owner_session_view(self, snapshot, owner):
        return snapshot

    def snapshot(self) -> dict:
        if self._stop_event.is_set() and not self._stop_complete.is_set():
            return self._pending_stop_snapshot()
        with self._lock:
            if (
                self._proc is not None
                and self._proc.poll() is not None
                and self.state in ACTIVE_STATES
            ):
                self._handle_process_exit(self._proc.returncode)
            elif (
                self._reattached_process
                and self.state in ACTIVE_STATES
                and not self._process_identity_matches()
            ):
                self._handle_process_exit(
                    None,
                    reason="re-attached QEMU process disappeared or changed identity",
                )
            serial_size = self.serial0.stat().st_size if self.serial0.exists() else 0
            frame_meta = {}
            if self.last_frame_meta_path.is_file():
                try:
                    frame_meta = json.loads(self.last_frame_meta_path.read_text())
                except json.JSONDecodeError:
                    frame_meta = {}
            state_meta = {}
            if self.device_state_path.is_file():
                try:
                    state_meta = json.loads(self.device_state_path.read_text())
                except json.JSONDecodeError:
                    state_meta = {}
            if (
                self.runtime == QEMU_WIFI_RUNTIME
                and self.network_config
                and self.state in ACTIVE_STATES
                and (self.network_result or {}).get("status") != "PASS"
            ):
                self.network_result = (
                    self.network_evidence() if self.network_config.get("profile") in UNIX_WIFI_PEER_PROFILES
                    else self._build_network_evidence()
                )
            return {
                "session_id": self.id,
                "device_id": self.spec.id,
                "state": self.state,
                "pid": self.pid,
                "firmware_id": self.firmware_id,
                "firmware_sha256": self.firmware_sha,
                "firmware_source": self.firmware_source,
                "artifact_sha256": (
                    self.source_artifacts[0] if self.source_artifacts else None
                ),
                "source_artifacts": list(self.source_artifacts),
                "runtime_acl": DeviceSession.runtime_acl_summary(self),
                **({"program_transport": self.program_transport,
                    **({"program": self._program}
                       if DeviceSession._runtime_permission_allowed(self, "program.read")
                       else {}),
                    "program_capabilities": self.program_capabilities()} if self.program_transport else {}),
                **({"management_binding": dict(self.management_binding)} if self.management_binding is not None else {}),
                **({"uiflow_startup": dict(self.uiflow_startup)} if self.uiflow_startup else {}),
                **({"uiflow_cloud_status": self._cloud_status_snapshot()} if self.uiflow_startup else {}),
                **({"firmware_provenance": self.firmware_provenance} if self.firmware_provenance else {}),
                "runtime_env": redacted_runtime_env(self.runtime_env),
                "runtime": self.runtime,
                "efuse_identity": dict(self.efuse_identity),
                **({"device_identity": dict(self.device_identity)} if self.device_identity else {}),
                "runtime_memory": (
                    qemu_runtime_memory(
                        self.spec.memory,
                        (
                            self.network_config.get("profile")
                            if isinstance(self.network_config, dict)
                            else None
                        ),
                        self.spec.id,
                    )
                    if self.runtime != "network"
                    else None
                ),
                **({"cloud_egress": dict(self.network_config["cloud_egress"])}
                   if "cloud_egress" in self.network_config
                   else {"cloud_egress": {"state": "disabled"}}),
                "network": self.network_result
                or (
                    {
                        "status": "RUNNING",
                        "profile": self.network_config.get("profile"),
                        "hostfwd": list(
                            self.network_config.get("hostfwd", [])
                        ),
                        "firmware_ap_password_configured": (
                            self.network_config.get("firmware_ap_password")
                            is not None
                        ),
                    }
                    if self.network_config
                    else None
                ),
                "storage": self._storage_snapshot(),
                "units": self.units,
                "nvs": self.nvs_info,
                "flash": self.flash_info,
                "flash_retained": bool(
                    self.virtual_flash is not None
                    and self.virtual_flash.is_file()
                ),
                "serial_bytes": serial_size,
                "serial_epoch": self._serial_epoch,
                "serial_channels": self.serial_channels(),
                "created_at": self.created_at,
                "expires_at": datetime.fromtimestamp(
                    self.expires_at, timezone.utc
                ).isoformat(),
                **({"workbench_lease_deadline_ms": self.workbench_lease_deadline_ms,
                    "workbench_lease_remaining_ms": max(0, self.workbench_lease_deadline_ms - int(time.time() * 1000))}
                   if self.workbench_lease_deadline_ms is not None else {}),
                "error": self.error,
                "stop_reason": self.stop_reason,
                "display": self.spec.display,
                "display_available": (
                    self.runtime in QEMU_QMP_RUNTIMES
                    and self.spec.has_display
                ),
                "last_frame_available": self.last_frame_path.is_file(),
                "last_frame_captured_at": frame_meta.get("captured_at"),
                "device_state_supported": self.supports_device_state(),
                "last_device_state_available": self.device_state_path.is_file(),
                "last_device_state_at": state_meta.get("captured_at"),
                "completed_at": self.completed_at,
                "event_count": len(self.events),
                "restored": self.restored,
                "interrupted": self.interrupted,
                "reattached_process": self._reattached_process,
                "recovery_scope": self._recovery_scope(),
                "companions": self._companion_snapshot(),
                "worker": {
                    "worker_id": self.worker_id,
                    "generation": self.worker_generation,
                    "lease_active": self._worker_lease_active,
                },
            }

    def _observe_guest_poweroff(self) -> bool:
        """Observe controller shutdown, then use the normal fenced teardown.

        -no-shutdown keeps QMP and the final display alive until evidence is
        saved. A zero exit code or a guest UART string is not a poweroff oracle.
        """
        with self._lock:
            if (self.state not in {"booting", "running"}
                    or self.runtime not in QEMU_QMP_RUNTIMES
                    or self._qmp is None or self._proc is None
                    or self._proc.poll() is not None
                    or self._stop_event.is_set()):
                return False
            try:
                status = self._qmp_call("query-status").get("return", {})
            except ServiceError:
                return False
            event = getattr(self._qmp, "last_shutdown_event", None)
            if status.get("status") != "shutdown" or not isinstance(event, dict):
                return False
            if event.get("guest") is True and event.get("reason") == "guest-shutdown":
                self.stop_reason = "guest_poweroff"
                self._record_event("guest_poweroff", qmp_reason=event["reason"])
            else:
                self._request_failure(ServiceError(
                    "runtime_shutdown", f"QEMU shutdown: {event.get('reason', 'unknown')}", 409,
                ))
            self._persist_session()
        # Do not hold _lock while acquiring the lifecycle lock: startup may
        # still be waiting for a marker that a powered-off guest cannot emit.
        self.stop()
        return True

    def _handle_process_exit(
        self,
        returncode: int | None,
        *,
        reason: str | None = None,
    ) -> None:
        # The transaction owner handles startup/reset failures. A snapshot or
        # janitor must not remove resources while that owner can still publish.
        with self._lock:
            if self._lifecycle_depth or self._stop_event.is_set():
                return
            if self.network_gateway_recovery_path.is_file():
                # The regular stop transaction retains Flash and the lease if
                # the dead outer supervisor left an unconfirmed inner runner.
                self.interrupted = True
                self.state = "stopping"
                self._request_failure(RuntimeError(reason or f"named gateway supervisor exited with code {returncode}"))
                self._persist_session()
                return
            self._terminate_runtime()
            self.state = "failed"
            self.error = (
                self.error
                or reason
                or f"process exited with code {returncode}"
            )
            self.completed_at = self.completed_at or iso_now()
            self._record_event("process_exited", returncode=returncode)
            self._reattached_process = False
            self._close_http_fixture()
            self._terminate_hci_probe()
            if (self.runtime in QEMU_RADIO_RUNTIMES
                    or self.network_config.get("profile") in ESP32SIM_CAPTURE_PROFILES):
                self._finalize_network_capture()
            if not self.service.storage_policy.retain_session_flash:
                self._release_virtual_flash()
            release_error = self._release_worker_lease(
                state="failed",
                error=self.error,
            )
            if release_error:
                self._provision_error = self.error
                self.state = "stopping"
                self.completed_at = None
                self._stop_event.set()
            self._persist_session()

    def start(self) -> None:
        thread = threading.Thread(
            target=self._provision,
            name=f"m5-session-{self.id}",
            daemon=True,
        )
        thread.start()

    def _check_cancelled(self) -> None:
        if self._stop_event.is_set() or self.state in {"stopped", "failed"}:
            raise SessionCancelled()

    def _request_failure(self, error: Exception) -> None:
        with self._stop_request_lock:
            if not self._stop_event.is_set():
                self._provision_error = str(error)
                self.error = str(error)
                self._stop_event.set()

    @contextmanager
    def _lifecycle_operation(self):
        try:
            with self._lifecycle_lock:
                with self._lock:
                    self._check_cancelled()
                    self._lifecycle_depth += 1
                try:
                    yield
                finally:
                    self._lifecycle_depth -= 1
        finally:
            # This is outside the lifecycle lock. It covers reset and reattach
            # as well as provisioning; no caller has to retry a pending stop.
            if not self._lifecycle_depth and self._stop_event.is_set() and not self._stop_complete.is_set():
                try:
                    self.stop()
                except Exception:
                    # stop persisted the cleanup failure; the janitor retries
                    # without freeing capacity or claiming a terminal result.
                    pass

    def _pending_stop_snapshot(self) -> dict:
        # QMP startup may hold _lock for its entire handshake. Cancellation
        # acknowledgement must not wait for it or pretend teardown finished.
        return {
            "session_id": self.id,
            "device_id": self.spec.id,
            "state": "stopping",
            "stop_pending": True,
            "runtime": self.runtime,
            "firmware_id": self.firmware_id,
            "firmware_sha256": self.firmware_sha,
            "error": self.error,
            "stop_reason": self.stop_reason,
            "units": self.units,
            "display": self.spec.display,
            "created_at": self.created_at,
            "completed_at": None,
            "expires_at": datetime.fromtimestamp(self.expires_at, timezone.utc).isoformat(),
            "worker": {
                "worker_id": self.worker_id,
                "generation": self.worker_generation,
                "lease_active": self._worker_lease_active,
            },
        }

    def _set_state(self, state: str) -> None:
        with self._lock:
            with self._stop_request_lock:
                self._check_cancelled()
                previous = self.state
                self.state = state
            self._record_event("state", **{"from": previous, "to": state})
            self._persist_session()

    @staticmethod
    def _read_json_list(path: Path) -> list[dict[str, Any]]:
        if not path.is_file():
            return []
        try:
            value = json.loads(path.read_text())
        except (OSError, json.JSONDecodeError):
            return []
        if not isinstance(value, list):
            return []
        return [item for item in value if isinstance(item, dict)]

    def _network_isolation_evidence(self) -> dict[str, Any]:
        if not self.network_isolation_path.is_file():
            return {
                "status": "NOT_RUN",
                "reason": "network isolation evidence is unavailable",
            }
        try:
            evidence = json.loads(self.network_isolation_path.read_text())
        except (OSError, json.JSONDecodeError) as error:
            return {
                "status": "FAIL",
                "reason": str(error),
            }
        if not isinstance(evidence, dict):
            return {
                "status": "FAIL",
                "reason": "network isolation evidence is not an object",
            }
        if evidence.get("gateway") is not None and evidence.get("launch_id") is not None:
            evidence["inner_cleanup_completed"] = evidence.get("cleanup_completed") is True
            try:
                receipt = self._gateway_receipt(evidence.get("launch_id"))
                evidence["gateway_cleanup_completed"] = self._gateway_receipt_complete(receipt)
            except ServiceError:
                evidence["gateway_cleanup_completed"] = False
            evidence["cleanup_completed"] = (
                evidence["inner_cleanup_completed"] and evidence["gateway_cleanup_completed"]
            )
        evidence["status"] = (
            "PASS"
            if evidence.get("cleanup_completed") is True
            else "ACTIVE"
        )
        return evidence

    def _build_network_evidence(self) -> dict:
        native_fixture = self.runtime == esp32sim.RUNTIME and (
            self.network_config.get("profile") in ESP32SIM_LEGACY_NETWORK_PROFILES
        )
        if self.runtime not in QEMU_RADIO_RUNTIMES and not native_fixture:
            raise ServiceError(
                "network_evidence_not_supported",
                "network evidence is available only for qemu radio sessions",
                409,
            )
        serial = (
            self.serial0.read_text(errors="replace")
            if self.serial0.is_file()
            else ""
        )
        profile = self.network_config.get("profile")
        if profile == STICKS3_NATIVE_HID_PROFILE:
            probe_log = (
                self.hci_probe_log.read_text(errors="replace")
                if self.hci_probe_log.is_file()
                else ""
            )
            return native_hid_evidence(probe_log) | {"session_id": self.id}
        if profile == NANOC6_HCI_BLE_PROFILE:
            probe_log = (
                self.hci_probe_log.read_text(errors="replace")
                if self.hci_probe_log.is_file()
                else ""
            )
            serial_markers = [
                str(marker)
                for marker in self.network_config.get(
                    "expected_markers",
                    NANOC6_HCI_BLE_MARKERS,
                )
            ]
            checks = {
                f"serial:{marker}": marker in serial
                for marker in serial_markers
            }
            checks.update(
                {
                    f"peer:{marker}": marker in probe_log
                    for marker in CORE2_HCI_PROBE_MARKERS
                }
            )

            def rmt_check(script: str, *arguments: str) -> dict:
                if not self.rmt_capture.is_file():
                    return {
                        "status": "NOT_RUN",
                        "reason": "RMT capture file is missing",
                    }
                env = os.environ.copy()
                env["PYTHONPATH"] = os.pathsep.join(
                    filter(
                        None,
                        [
                            str(ROOT / ".work/py"),
                            env.get("PYTHONPATH", ""),
                        ],
                    )
                )
                result = subprocess.run(
                    [
                        sys.executable,
                        str(TEST_TOOLS / script),
                        str(self.rmt_capture),
                        *arguments,
                    ],
                    cwd=ROOT,
                    env=env,
                    text=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    check=False,
                )
                return {
                    "status": "PASS" if result.returncode == 0 else "FAIL",
                    "detail": result.stdout.strip(),
                }

            ws2812 = rmt_check(
                "check_rmt_ws2812.py",
                "--led",
                "0,255,0",
            )
            nec = rmt_check(
                "check_rmt_nec.py",
                "--address",
                "0x56",
                "--command",
                "0xa3",
            )
            checks["rmt:ws2812_green"] = ws2812["status"] == "PASS"
            checks["rmt:nec"] = nec["status"] == "PASS"
            http_requests: list[dict] = []
            if self._http_fixture is not None:
                http_requests = self._http_fixture.request_snapshot()
            elif self.http_fixture_log.is_file():
                try:
                    loaded = json.loads(self.http_fixture_log.read_text())
                    if isinstance(loaded, list):
                        http_requests = [
                            item for item in loaded if isinstance(item, dict)
                        ]
                except json.JSONDecodeError:
                    http_requests = []
            checks["http:controlled_request"] = (
                controlled_http_requests_match(http_requests)
            )
            if all(checks.values()):
                status = "PASS"
            elif serial.strip() or probe_log.strip():
                status = "PARTIAL"
            else:
                status = "RUNNING" if self.state in ACTIVE_STATES else "FAIL"
            rmt_bytes = (
                self.rmt_capture.read_bytes()
                if self.rmt_capture.is_file()
                else b""
            )
            ble_name, ble_payload = NANOC6_BLE_IDENTITY
            return {
                "schema_version": 1,
                "kind": "m5stack-nanoc6-board-hci-ble-qemu-proof",
                "scope": "simulation-only-not-hardware-validation",
                "status": status,
                "session_id": self.id,
                "device_id": self.spec.id,
                "profile": profile,
                "runtime": {
                    "name": "qemu",
                    "guest_process_count": 1,
                    "console": "USB-Serial-JTAG",
                    "hci_transport": "UART1 H4",
                    "ble_controller": "Bumble",
                    "ble_peer": "external Bumble peer",
                    "wifi_nic": self.network_config.get("nic"),
                    "wifi": "PASS via QEMU ESP32-C6 MAC/DMA and SLiRP",
                    "http_fixture": "controlled local endpoint",
                },
                "checks": checks,
                "expected_markers": serial_markers,
                "http_requests": http_requests,
                "serial_bytes": len(serial.encode()),
                "serial_sha256": hashlib.sha256(serial.encode()).hexdigest(),
                "peer_log_bytes": len(probe_log.encode()),
                "peer_log_sha256": hashlib.sha256(
                    probe_log.encode()
                ).hexdigest(),
                "rmt": {
                    "bytes": len(rmt_bytes),
                    "sha256": (
                        hashlib.sha256(rmt_bytes).hexdigest()
                        if rmt_bytes
                        else None
                    ),
                    "ws2812": ws2812,
                    "nec": nec,
                },
                "gatt": {
                    "name": ble_name,
                    "service": "6e400001-b5a3-f393-e0a9-e50e24dcca9e",
                    "subscribe": "6e400003-b5a3-f393-e0a9-e50e24dcca9e",
                    "write": "6e400002-b5a3-f393-e0a9-e50e24dcca9e",
                    "payload": ble_payload,
                    "notification": "ACK:" + ble_payload,
                },
                "not_claimed": [
                    "real-hardware behavior",
                    "native ESP32-C6 Bluetooth controller/radio model",
                    "RF privacy, security, range or performance",
                    "untrusted-firmware sandboxing",
                ],
            }
        if profile == NESSO_UNIFIED_PROFILE:
            probe_log = (
                self.hci_probe_log.read_text(errors="replace")
                if self.hci_probe_log.is_file()
                else ""
            )
            serial_markers = [
                str(marker)
                for marker in self.network_config.get(
                    "expected_markers",
                    NESSO_UNIFIED_MARKERS,
                )
            ]
            checks = {
                f"serial:{marker}": marker in serial
                for marker in serial_markers
            }
            checks.update(
                {
                    f"peer:{marker}": marker in probe_log
                    for marker in CORE2_HCI_PROBE_MARKERS
                }
            )

            def data_check(
                script: str,
                path: Path,
                *arguments: str,
            ) -> dict:
                if not path.is_file():
                    return {
                        "status": "NOT_RUN",
                        "reason": f"{path.name} is missing",
                    }
                env = os.environ.copy()
                env["PYTHONPATH"] = os.pathsep.join(
                    filter(
                        None,
                        [
                            str(ROOT / ".work/py"),
                            env.get("PYTHONPATH", ""),
                        ],
                    )
                )
                result = subprocess.run(
                    [
                        sys.executable,
                        str(TEST_TOOLS / script),
                        str(path),
                        *arguments,
                    ],
                    cwd=ROOT,
                    env=env,
                    text=True,
                    stdout=subprocess.PIPE,
                    stderr=subprocess.STDOUT,
                    check=False,
                )
                return {
                    "status": "PASS" if result.returncode == 0 else "FAIL",
                    "detail": result.stdout.strip(),
                }

            nec = data_check(
                "check_rmt_nec.py",
                self.rmt_capture,
                "--address",
                "0x56",
                "--command",
                "0xa3",
            )
            pcm = data_check(
                "check_pcm.py",
                self.speaker_pcm,
                "--min-nonzero",
                "1000",
                "--min-peak-to-peak",
                "1000",
            )
            checks["rmt:nec"] = nec["status"] == "PASS"
            checks["pcm:buzzer"] = pcm["status"] == "PASS"
            http_requests: list[dict] = []
            if self._http_fixture is not None:
                http_requests = self._http_fixture.request_snapshot()
            elif self.http_fixture_log.is_file():
                try:
                    loaded = json.loads(self.http_fixture_log.read_text())
                    if isinstance(loaded, list):
                        http_requests = [
                            item for item in loaded if isinstance(item, dict)
                        ]
                except json.JSONDecodeError:
                    http_requests = []
            checks["http:controlled_request"] = (
                controlled_http_requests_match(http_requests)
            )
            try:
                frame = self.frame_metrics()
                checks["frame:nonblank"] = frame["nonblack_pixels"] > 100
            except ServiceError as error:
                frame = {"error": error.message}
                checks["frame:nonblank"] = False
            if self.unified_frame_changed is not None:
                checks["frame:touch_redraw"] = self.unified_frame_changed
            if all(checks.values()):
                status = "PASS"
            elif serial.strip() or probe_log.strip():
                status = "PARTIAL"
            else:
                status = "RUNNING" if self.state in ACTIVE_STATES else "FAIL"
            rmt_bytes = (
                self.rmt_capture.read_bytes()
                if self.rmt_capture.is_file()
                else b""
            )
            pcm_bytes = (
                self.speaker_pcm.read_bytes()
                if self.speaker_pcm.is_file()
                else b""
            )
            ble_name, ble_payload = NESSO_BLE_IDENTITY
            return {
                "schema_version": 1,
                "kind": "m5stack-nesso-board-hci-ble-qemu-proof",
                "scope": "simulation-only-not-hardware-validation",
                "status": status,
                "session_id": self.id,
                "device_id": self.spec.id,
                "profile": profile,
                "runtime": {
                    "name": "qemu",
                    "guest_process_count": 1,
                    "console": "USB-Serial-JTAG",
                    "hci_transport": "UART1 H4",
                    "ble_controller": "Bumble",
                    "ble_peer": "external Bumble peer",
                    "display": "135x240",
                    "wifi_nic": self.network_config.get("nic"),
                    "wifi": "PASS via QEMU ESP32-C6 MAC/DMA and SLiRP",
                    "http_fixture": "controlled local endpoint",
                },
                "checks": checks,
                "expected_markers": serial_markers,
                "http_requests": http_requests,
                "serial_bytes": len(serial.encode()),
                "serial_sha256": hashlib.sha256(serial.encode()).hexdigest(),
                "peer_log_bytes": len(probe_log.encode()),
                "peer_log_sha256": hashlib.sha256(
                    probe_log.encode()
                ).hexdigest(),
                "frame": {
                    key: value for key, value in frame.items() if key not in {"png", "captured_monotonic"}
                },
                "rmt": {
                    "bytes": len(rmt_bytes),
                    "sha256": (
                        hashlib.sha256(rmt_bytes).hexdigest()
                        if rmt_bytes
                        else None
                    ),
                    "nec": nec,
                },
                "pcm": {
                    "bytes": len(pcm_bytes),
                    "sha256": (
                        hashlib.sha256(pcm_bytes).hexdigest()
                        if pcm_bytes
                        else None
                    ),
                    "check": pcm,
                },
                "gatt": {
                    "name": ble_name,
                    "service": "6e400001-b5a3-f393-e0a9-e50e24dcca9e",
                    "subscribe": "6e400003-b5a3-f393-e0a9-e50e24dcca9e",
                    "write": "6e400002-b5a3-f393-e0a9-e50e24dcca9e",
                    "payload": ble_payload,
                    "notification": "ACK:" + ble_payload,
                },
                "not_claimed": [
                    "real-hardware behavior",
                    "native ESP32-C6 Bluetooth controller/radio model",
                    "RF privacy, security, range or performance",
                    "untrusted-firmware sandboxing",
                ],
            }
        if profile in UNIFIED_PROFILES:
            default_markers = UNIFIED_MARKERS[profile]
            ble_name, ble_payload = UNIFIED_BLE_IDENTITIES[self.spec.id]
            probe_log = (
                self.hci_probe_log.read_text(errors="replace")
                if self.hci_probe_log.is_file()
                else ""
            )
            native_bridge_log = (
                self.native_vhci_log.read_text(errors="replace")
                if self.native_vhci_log.is_file()
                else ""
            )
            serial_markers = [
                str(marker)
                for marker in self.network_config.get(
                    "expected_markers",
                    default_markers,
                )
            ]
            http_requests: list[dict] = []
            if self._http_fixture is not None:
                http_requests = self._http_fixture.request_snapshot()
            elif self.http_fixture_log.is_file():
                try:
                    loaded = json.loads(self.http_fixture_log.read_text())
                    if isinstance(loaded, list):
                        http_requests = [
                            item for item in loaded if isinstance(item, dict)
                        ]
                except json.JSONDecodeError:
                    http_requests = []
            checks = {
                f"serial:{marker}": marker in serial
                for marker in serial_markers
            }
            ble_peer_role = self.network_config.get("ble_peer_role", "central")
            peer_markers = (
                "BLE_PERIPHERAL_CONNECTED", "BLE_PERIPHERAL_SUBSCRIBED",
                "BLE_PERIPHERAL_WRITE", "BLE_PERIPHERAL_NOTIFICATION_SENT",
                "BLE_PERIPHERAL_PASS",
            ) if ble_peer_role == "peripheral" else CORE2_HCI_PROBE_MARKERS
            checks.update(
                {
                    f"peer:{marker}": marker in probe_log
                    for marker in peer_markers
                }
            )
            checks["http:controlled_request"] = (
                controlled_http_requests_match(http_requests)
            )
            if native_fixture:
                wifi = self._review_sta_verdict(window_closed=self.state not in ACTIVE_STATES)
                checks["wifi:fixture_data_plane"] = wifi["status"] == "PASS"
                checks["http:controlled_request"] = checks["wifi:fixture_data_plane"]
            if profile == CORE2_NATIVE_VHCI_PROFILE:
                checks.update(
                    {
                        "bridge:ready": (
                            "NATIVE_VHCI_BRIDGE_READY" in native_bridge_log
                        ),
                        "bridge:h2c": "NATIVE_VHCI_H2C" in native_bridge_log,
                        "bridge:c2h": "NATIVE_VHCI_C2H" in native_bridge_log,
                        "bridge:acl_h2c": (
                            "NATIVE_VHCI_H2C 0201" in native_bridge_log
                        ),
                        "bridge:acl_c2h": (
                            "NATIVE_VHCI_C2H 0201" in native_bridge_log
                        ),
                    }
                )
            if all(checks.values()):
                status = "PASS"
            elif serial.strip() or probe_log.strip():
                status = "PARTIAL"
            else:
                status = "RUNNING" if self.state in ACTIVE_STATES else "FAIL"
            return {
                "schema_version": 1,
                "kind": f"m5stack-{self.spec.id}-unified-{self.runtime if native_fixture else 'qemu'}-proof",
                "scope": "simulation-only-not-hardware-validation",
                "status": status,
                "session_id": self.id,
                "device_id": self.spec.id,
                "profile": profile,
                "runtime": {
                    "name": esp32sim.RUNTIME if native_fixture else "qemu",
                    "guest_process_count": 1,
                    **({"memory": qemu_runtime_memory(self.spec.memory, profile, self.spec.id)}
                       if not native_fixture else {}),
                    "wifi_nic": self.network_config.get("nic"),
                    "hci_transport": (
                        "ESP32 native HCI device + HLI to Bumble"
                        if profile == CORE2_NATIVE_HCI_PROFILE
                        else "ESP32 VHCI via GDB bridge to Bumble"
                        if profile == CORE2_NATIVE_VHCI_PROFILE
                        else "UART2 H4"
                        if profile == STACKCHAN_UNIFIED_PROFILE
                        else "UART1 H4"
                    ),
                    "ble_controller": "Bumble",
                    "ble_peer": "external Bumble peer",
                    "ble_peer_role": ble_peer_role,
                    "http_fixture": "controlled local endpoint",
                },
                "checks": checks,
                "expected_markers": serial_markers,
                "http_requests": http_requests,
                **({"wifi": wifi} if native_fixture else {}),
                "serial_bytes": len(serial.encode()),
                "serial_sha256": hashlib.sha256(serial.encode()).hexdigest(),
                "peer_log_bytes": len(probe_log.encode()),
                "peer_log_sha256": hashlib.sha256(
                    probe_log.encode()
                ).hexdigest(),
                "bridge_log_bytes": len(native_bridge_log.encode()),
                "bridge_log_sha256": (
                    hashlib.sha256(native_bridge_log.encode()).hexdigest()
                    if profile == CORE2_NATIVE_VHCI_PROFILE
                    else None
                ),
                "gatt": {
                    "name": ble_name,
                    "service": "6e400001-b5a3-f393-e0a9-e50e24dcca9e",
                    "subscribe": "6e400003-b5a3-f393-e0a9-e50e24dcca9e",
                    "write": "6e400002-b5a3-f393-e0a9-e50e24dcca9e",
                    "payload": ble_payload,
                    "notification": "ACK:" + ble_payload,
                },
                "not_claimed": [
                    "real-hardware behavior",
                    (
                        "bit-exact Espressif BT baseband/controller"
                        if profile in {
                            CORE2_NATIVE_VHCI_PROFILE,
                            CORE2_NATIVE_HCI_PROFILE,
                        }
                        else "native ESP32 WiFi PHY or Bluetooth controller model"
                        if self.spec.id == "core2"
                        else "native ESP32-S3 WiFi PHY or Bluetooth controller model"
                    ),
                    "RF security, range or performance",
                    "untrusted-firmware sandboxing",
                ],
            }
        if profile == CORE2_HCI_GATT_PROFILE:
            probe_log = (
                self.hci_probe_log.read_text(errors="replace")
                if self.hci_probe_log.is_file()
                else ""
            )
            serial_markers = [
                str(marker)
                for marker in self.network_config.get(
                    "expected_markers",
                    CORE2_HCI_GATT_MARKERS,
                )
            ]
            checks = {
                f"serial:{index + 1}": marker in serial
                for index, marker in enumerate(serial_markers)
            }
            checks.update(
                {
                    f"peer:{marker}": marker in probe_log
                    for marker in CORE2_HCI_PROBE_MARKERS
                }
            )
            if all(checks.values()):
                status = "PASS"
            elif serial.strip() or probe_log.strip():
                status = "PARTIAL"
            else:
                status = "RUNNING" if self.state in ACTIVE_STATES else "FAIL"
            return {
                "schema_version": 1,
                "kind": "m5stack-qemu-ble-hci-gatt-proof",
                "scope": "simulation-only-not-hardware-validation",
                "status": status,
                "session_id": self.id,
                "profile": profile,
                "runtime": {
                    "name": "qemu",
                    "hci_transport": "UART1 H4",
                    "controller": "Bumble",
                    "peer": "external Bumble peer",
                },
                "checks": checks,
                "expected_markers": serial_markers,
                "serial_bytes": len(serial.encode()),
                "serial_sha256": hashlib.sha256(serial.encode()).hexdigest(),
                "peer_log_bytes": len(probe_log.encode()),
                "peer_log_sha256": hashlib.sha256(
                    probe_log.encode()
                ).hexdigest(),
                "gatt": {
                    "service": "6e400001-b5a3-f393-e0a9-e50e24dcca9e",
                    "subscribe": "6e400003-b5a3-f393-e0a9-e50e24dcca9e",
                    "write": "6e400002-b5a3-f393-e0a9-e50e24dcca9e",
                    "payload": "M5_CORE2_HCI",
                    "notification": "ACK:M5_CORE2_HCI",
                },
                "not_claimed": [
                    "real-hardware behavior",
                    "native ESP32 Bluetooth radio/controller model",
                    "RF range, timing, coexistence or performance",
                    "BLE pairing, security or production throughput",
                    "malware sandboxing",
                ],
            }
        markers = [
            str(marker)
            for marker in self.network_config.get("expected_markers", [])
        ]
        checks = {
            f"marker:{index + 1}": marker in serial
            for index, marker in enumerate(markers)
        }
        cname_records = self.network_config.get("cname_records", {})
        if isinstance(cname_records, dict) and cname_records:
            dns_requests = self._read_json_list(self.dns_fixture_log)
            chain_matches = []
            for alias, terminal in cname_records.items():
                matching = next(
                    (
                        row
                        for row in dns_requests
                        if row.get("name") == alias
                        and row.get("qtype") == "1"
                    ),
                    None,
                )
                chain_matches.append(
                    isinstance(matching, dict)
                    and matching.get("decision") == "allow"
                    and matching.get("cname_terminal") == terminal
                    and bool(matching.get("cname_chain"))
                )
            checks["dns:cname_chain"] = bool(chain_matches) and all(
                chain_matches
            )
        policy_config = self.network_config.get("policy")
        if (
            profile == STICKS3_WIFI_PROFILE
            and isinstance(policy_config, dict)
            and policy_config.get("dns") == "controlled"
        ):
            http_requests = self._read_json_list(self.http_fixture_log)
            allowed_hosts = {
                str(host)
                for host in policy_config.get("allowed_hosts", [])
            }
            checks["http:controlled_request"] = any(
                row.get("decision") == "allow"
                and row.get("status") == "200"
                and str(row.get("host", "")).rsplit(":", 1)[0]
                in allowed_hosts
                for row in http_requests
            )
        if markers and all(checks.values()):
            status = "PASS"
        elif serial.strip():
            status = "PARTIAL"
        else:
            status = "RUNNING" if self.state in ACTIVE_STATES else "FAIL"
        return {
            "schema_version": 1,
            "kind": (
                "m5stack-qemu-wifi-proof"
                if self.runtime == QEMU_WIFI_RUNTIME
                else "m5stack-qemu-ble-proof"
            ),
            "scope": "simulation-only-not-hardware-validation",
            "status": status,
            "session_id": self.id,
            "profile": self.network_config.get("profile"),
            "runtime": {
                "name": esp32sim.RUNTIME if native_fixture else "qemu",
                "nic": self.network_config.get("nic"),
                "net_mode": self.network_config.get("net_mode"),
            },
            "checks": checks,
            "expected_markers": markers,
            "serial_bytes": len(serial.encode()),
            "serial_sha256": hashlib.sha256(serial.encode()).hexdigest(),
            "not_claimed": [
                "real-hardware behavior",
                "BLE" if native_fixture or self.runtime == QEMU_WIFI_RUNTIME else "WiFi",
                "external BLE peer/GATT"
                if self.runtime in {QEMU_BLE_RUNTIME, QEMU_UNIFIED_RUNTIME}
                else "external peer coverage",
                "malware sandboxing",
            ],
        }

    def _finalize_network_capture(self) -> dict | None:
        if not self.network_config.get("capture_pcap", False):
            return None
        if not self.network_pcap.is_file():
            return None
        fixture_ports = {
            port for key, port in (("http_post_fixture", PCAP_POST_PORT), ("tcp_fixture", PCAP_TCP_PORT))
            if self.network_config.get(key)
        }
        try:
            if fixture_ports:
                summary = summarize_pcap(self.network_pcap, fixture_tcp_ports=fixture_ports)
            else:
                summary = summarize_pcap(self.network_pcap)
        except (OSError, PcapError) as error:
            failure = {
                "schema_version": 1,
                "kind": "m5stack-pcap-summary",
                "status": "FAIL",
                "reason": str(error),
                "capture": {
                    "bytes": self.network_pcap.stat().st_size,
                    "sha256": hashlib.sha256(
                        self.network_pcap.read_bytes()
                    ).hexdigest(),
                },
            }
            atomic_write_json(self.network_pcap_summary, failure)
            self._record_event(
                "network_capture_summary_failed",
                error=str(error),
            )
            return failure
        summary = {
            "status": "PASS",
            **summary,
        }
        if self.network_config.get("profile") in {STICKS3_PROVISION_PROFILE, STOPWATCH_PROVISION_PROFILE}:
            peer = self._softap_receipt()
            start_offset = peer.get("capture_start_offset")
            if peer.get("station_reconnect") is True and type(start_offset) is int:
                try:
                    phase_capture = summarize_pcap(self.network_pcap, record_start_offset=start_offset)
                except (OSError, PcapError):
                    pass
                else:
                    if phase_capture["input"] == summary["input"]:
                        summary["station_reconnect"] = phase_capture
        atomic_write_json(self.network_pcap_summary, summary)
        self._record_event(
            "network_capture_summarized",
            packets=summary.get("packets", 0),
            capture_sha256=summary.get("input", {}).get("sha256"),
        )
        return summary

    def _network_capture_evidence(self) -> dict:
        if not self.network_config.get("capture_pcap", False):
            return {
                "status": "NOT_RUN",
                "reason": "network.capture_pcap is disabled",
            }
        if self.network_pcap_summary.is_file():
            try:
                return json.loads(self.network_pcap_summary.read_text())
            except (OSError, json.JSONDecodeError):
                pass
        if self.network_pcap.is_file():
            return {
                "status": "CAPTURING",
                "bytes": self.network_pcap.stat().st_size,
            }
        return {
            "status": "NOT_RUN",
            "reason": "capture file has not been created",
        }

    # ---- review-sta (#238) -------------------------------------------------

    def _start_review_sta_window(self) -> None:
        """Run setup_inputs on the same guest, then close the observation window."""
        self._review_sta_window = {"state": "open", "started_at": time.time(),
                                   "deadline": time.time() + self.network_config["timeout_seconds"],
                                   "setup": []}
        threading.Thread(target=self._run_review_sta_window, name=f"review-sta-{self.id}", daemon=True).start()

    def _run_review_sta_window(self) -> None:
        window = self._review_sta_window
        peer = self._unix_wifi_peer
        try:
            for index, step in enumerate(self.network_config.get("setup_inputs", [])):
                if self._stop_event.is_set():
                    return
                result = {"index": index, "kind": step["kind"]}
                if step.get("until") == "joined" and self._review_sta_verdict(window_closed=False)["station_joined"]:
                    # A conditional (probe) step: the station already leased an
                    # address, so further navigation input is unnecessary.
                    result.update(status="SKIPPED", reason="station_joined", until="joined")
                    window["setup"].append(result)
                    continue
                if step.get("until"):
                    result["until"] = step["until"]
                step = {k: v for k, v in step.items() if k != "until"}
                if self.runtime == esp32sim.RUNTIME:
                    result["serial_offset_before"] = self._review_setup_serial_offset()
                try:
                    if step["kind"] == "wait":
                        marker = step.get("serial_marker")
                        if marker:
                            self.wait_for_marker(marker, step["seconds"])
                            result["serial_marker"] = "observed"
                        else:
                            self._stop_event.wait(step["seconds"])
                    else:
                        receipt = self._inject_review_setup(step)
                        result.update(input=receipt.get("input"), action=receipt.get("action"))
                    result["status"] = "PASS"
                except SessionCancelled:
                    raise
                except ServiceError as error:
                    result.update(status="FAIL", code=error.code, error=error.message)
                except Exception as error:  # one bad step must not end the window silently
                    result.update(status="FAIL", code="setup_input_error", error=str(error)[:200])
                if self.runtime == esp32sim.RUNTIME:
                    result["serial_offset_after"] = self._review_setup_serial_offset()
                    if self.board.size is not None:
                        try:
                            frame = self.frame_metrics(analyze=False)
                            result["frame_sha256"] = hashlib.sha256(frame["png"]).hexdigest()
                        except ServiceError as error:
                            result["frame_status"] = error.code
                window["setup"].append(result)
                if isinstance(peer, ReviewStaPeer):
                    peer.event("setup_input", step=index,
                               **{("input_kind" if k == "kind" else k): v
                                  for k, v in result.items() if k != "index"})
                if result["status"] != "PASS":
                    break
            while not self._stop_event.is_set() and time.time() < window["deadline"]:
                verdict = self._review_sta_verdict(window_closed=False)
                # Stop early only when a later event is not expected to change
                # the result: every assertion passed, or the controller
                # rejected WPA2 and no lease followed within a 15 s grace for
                # guest retries. Other failures keep the window open so the
                # full event chain is retained.
                if verdict["status"] == "PASS":
                    break
                if "wifi_auth_failed" in verdict["failure_codes"] and verdict["ipv4"] is None:
                    window.setdefault("auth_failed_at", time.time())
                    if time.time() - window["auth_failed_at"] >= 15:
                        break
                self._stop_event.wait(0.5)
        except SessionCancelled:
            return
        finally:
            window["state"] = "closed"
            window["closed_at"] = time.time()
            if not self._stop_event.is_set():
                try:
                    self.network_result = self.network_evidence()
                    self._record_event("review_sta_window_closed", status=self.network_result.get("status"),
                                       failure_codes=self.network_result.get("failure_codes", []))
                except Exception as error:  # evidence must not crash the session thread
                    self._record_event("review_sta_window_error", error=str(error))

    def _inject_review_setup(self, step: dict) -> dict:
        return self.inject(step)

    def _review_setup_serial_offset(self) -> int:
        try:
            return self.serial0.stat().st_size
        except FileNotFoundError:
            return 0

    def _review_sta_firmware_stack(self) -> bool | None:
        cached = getattr(self, "_review_sta_stack", "unset")
        if cached != "unset":
            return cached
        try:
            image = Path(self.firmware_path).read_bytes()
        except (OSError, TypeError):
            value = None
        else:
            value = firmware_has_wifi_stack(image)
        self._review_sta_stack = value
        return value

    def _review_sta_verdict(self, *, window_closed: bool) -> dict:
        peer = self._read_wifi_peer_receipt(self.review_sta_receipt)
        try:
            stderr_text = self.stderr_path.read_text(errors="replace")[-262144:]
        except OSError:
            stderr_text = ""
        try:
            # The AP model logs each management request; beacons are filtered.
            stdout_text = "\n".join(line for line in self.stdout_path.read_text(errors="replace").splitlines()
                                    if "Received" in line)
        except OSError:
            stdout_text = ""
        return evaluate_review_sta(
            self.network_config, peer, stderr_text=stderr_text, stdout_text=stdout_text,
            capture=self._network_capture_evidence(), window_closed=window_closed,
            firmware_wifi_stack=self._review_sta_firmware_stack(),
            wifi_initialized=self._review_sta_driver_initialized(),
            esp32sim_ap=self.runtime == esp32sim.RUNTIME,
        )

    def _review_sta_driver_initialized(self) -> bool | None:
        """True once the S3 NIC saw the guest program its DMA rings.

        The first marker lands early in a long stderr file, so the whole file
        is scanned (and the positive result cached). Classic ESP32 has no
        equivalent trace; it reports None and keeps the PARTIAL semantics.
        """
        if self.network_config.get("nic") != "misc.esp32s3.wifi":
            return None
        if getattr(self, "_review_sta_driver_seen", False):
            return True
        try:
            with open(self.stderr_path, "r", errors="replace") as handle:
                for line in handle:
                    if any(marker in line for marker in DRIVER_MARKERS):
                        self._review_sta_driver_seen = True
                        return True
        except OSError:
            return None
        return False

    def _review_sta_evidence(self, evidence: dict) -> None:
        window = getattr(self, "_review_sta_window", None) or {"state": "pending", "setup": []}
        closed = window["state"] == "closed" or self.state not in ACTIVE_STATES
        verdict = self._review_sta_verdict(window_closed=closed)
        peer = self._read_wifi_peer_receipt(self.review_sta_receipt)
        capture = evidence.get("packet_capture") or {}
        evidence.update(verdict)
        # The pinned reviewer recognizes this evidence schema identifier.
        # The `runtime` field identifies the process that ran the guest.
        evidence["kind"] = "m5stack-qemu-review-sta"
        evidence["profile"] = REVIEW_STA_PROFILE
        evidence["isolation"] = {
            "mode": REVIEW_STA_ISOLATION, "transport": "unix-socketpair", "host_ip_backends": 0,
            "host_egress": "deny", "dropped_egress_frames": peer.get("dropped_egress_frames", 0),
            "cleanup_completed": peer.get("released") is True,
        }
        evidence["window"] = {"state": window["state"], "timeout_seconds": self.network_config["timeout_seconds"],
                              "setup": window["setup"]}
        evidence["pcap_sha256"] = (capture.get("input") or {}).get("sha256")
        evidence["fixture_log_sha256"] = peer.get("fixture_log_sha256")
        evidence["security"] = self.network_config["wifi_auth"]
        evidence["ssid"] = self.network_config["wifi_ssid"]
        evidence["preset"] = {"requested": self.network_config.get("preset") or {},
                              "applied": self.network_config.get("preset_applied") or {}}

    def _softap_receipt(self) -> dict:
        return self._read_wifi_peer_receipt(self.softap_fixture_receipt)

    @staticmethod
    def _read_wifi_peer_receipt(path: Path) -> dict:
        try:
            peer = json.loads(path.read_text())
        except (OSError, json.JSONDecodeError):
            return {"status": "NOT_RUN"}
        return peer if isinstance(peer, dict) else {"status": "NOT_RUN"}

    def _s3_watch_controller_receipt(self, peer: dict) -> dict:
        path = self.dir / "s3-watch-controller.json"
        binding = {"session_id": self.id, "firmware_sha256": self.firmware_sha,
                   "worker_generation": self.worker_generation, "peer_generation": peer.get("generation")}
        if self.state not in {"running", "booting"}:
            cached = self._read_wifi_peer_receipt(path)
            return cached if all(cached.get(k) == v for k, v in binding.items()) else {"status": "NOT_RUN"}
        try:
            with self._lock:
                if not self._process_identity_matches():
                    return {"status": "UNAVAILABLE"}
                identity = (self.pid, self.process_start_token)
                parents = ["/machine"]
                paths = []
                for parent in parents:
                    fields = self._qmp_call("qom-list", path=parent).get("return", [])
                    if parent == "/machine":
                        parents.extend(parent + "/" + field["name"] for field in fields
                                       if field.get("name") in {"unattached", "soc", "peripheral", "peripheral-anon"}
                                       and str(field.get("type", "")).startswith("child<"))
                    paths.extend(parent + "/" + field["name"] for field in fields
                                 if field.get("type") == "child<misc.esp32s3.wifi>")
                if len(paths) != 1:
                    return {"status": "UNAVAILABLE"}
                value = self._qmp_call("qom-get", path=paths[0], property="wpa2-softap-state").get("return")
                state = s3_watch_controller_state(value)
                if identity != (self.pid, self.process_start_token) or not self._process_identity_matches():
                    return {"status": "UNAVAILABLE"}
                receipt = {**binding, "status": "OBSERVED", "state": state,
                           "process_generation": hashlib.sha256(repr(identity).encode()).hexdigest()}
                atomic_write_json(path, receipt)
                return receipt
        except (ServiceError, OSError, RuntimeError, ValueError, TypeError, KeyError):
            return {"status": "UNAVAILABLE"}

    def network_evidence(self) -> dict:
        evidence = self._build_network_evidence()
        if self.network_config.get("policy"):
            evidence["policy"] = self.network_config["policy"]
            evidence["isolation"] = self._network_isolation_evidence()
            evidence["dns_requests"] = self._read_json_list(
                self.dns_fixture_log
            )
            evidence["http_fixture_requests"] = self._read_json_list(
                self.http_fixture_log
            )
        if self.network_config.get("udp_fixture"):
            try:
                udp_receipt = json.loads(self.udp_fixture_log.read_text())
            except (OSError, json.JSONDecodeError):
                udp_receipt = None
            if isinstance(udp_receipt, dict):
                evidence["udp_fixture"] = udp_receipt
        for key in STA_STREAM_PORTS:
            if self.network_config.get(key):
                receipt = self._read_wifi_peer_receipt(self.sta_stream_logs[key])
                evidence[key] = (receipt if receipt.get("status") == "ready"
                                 else {"schema_version": 1, "status": "unavailable", "port": STA_STREAM_PORTS[key]})
        evidence["packet_capture"] = self._network_capture_evidence()
        if self.runtime == QEMU_WIFI_RUNTIME or self.network_config.get("profile") in {
            STICKS3_PROVISION_PROFILE, STOPWATCH_PROVISION_PROFILE, CARDPUTER_SOFTAP_PROFILE,
        }:
            evidence["native_data_plane"] = native_sta_data_plane(evidence["packet_capture"])
        if self.network_config.get("profile") == REVIEW_STA_PROFILE:
            self._review_sta_evidence(evidence)
        elif self.network_config.get("profile") == "esp32sim-softap" and self.spec.id == "timercamera":
            evidence["softap_fixture"] = self._softap_receipt()
        elif self.network_config.get("profile") in SOFTAP_PROFILE_BOARDS:
            stopwatch = self.network_config["profile"] == STOPWATCH_PROVISION_PROFILE
            provisioning = self.network_config["profile"] in {STICKS3_PROVISION_PROFILE, STOPWATCH_PROVISION_PROFILE}
            peer = self._softap_receipt()
            evidence["softap_fixture"] = peer
            evidence["kind"] = (
                "m5stack-esp32sim-open-softap-proof" if self.runtime == esp32sim.RUNTIME and not provisioning else
                f"m5stack-esp32sim-{self.spec.id}-provisioning" if self.runtime == esp32sim.RUNTIME else
                "m5stack-qemu-stopwatch-provisioning" if stopwatch else
                "m5stack-qemu-s3-watch-wpa2-proof" if self.network_config["profile"] == S3_WATCH_PROFILE else
                "m5stack-qemu-sticks3-provisioning" if provisioning else "m5stack-qemu-open-softap-proof"
            )
            evidence["isolation"] = {
                "mode": "unix-socketpair",
                "host_ip_backends": 0,
                "cleanup_completed": peer.get("released") is True,
            }
            data_plane = evidence["native_data_plane"]
            evidence["checks"] = {
                "peer_dhcp": peer.get("dhcp") is True,
                "peer_arp": peer.get("arp") is True,
                "peer_http_body": peer.get("http") is True,
                "captured_dora": data_plane["dhcpv4"]["completed_dora_transactions"] > 0,
                "captured_http": data_plane["tcp"]["bidirectional_payload_flows"] > 0,
            }
            if self.network_config["profile"] == S3_WATCH_PROFILE:
                controller = self._s3_watch_controller_receipt(peer)
                evidence["wpa2_controller"] = controller
                evidence["checks"].update(s3_watch_controller_checks(controller))
            if provisioning:
                capture = evidence["packet_capture"]
                reconnect = peer.get("station_reconnect") is True
                if reconnect:
                    phase_capture = capture.get("station_reconnect")
                    capture = (
                        phase_capture if isinstance(phase_capture, dict)
                        and phase_capture.get("record_start_offset") == peer.get("capture_start_offset")
                        and phase_capture.get("input") == capture.get("input") else {}
                    )
                station_checks = {
                    "guest_station_lease": peer.get("station_dhcp") is True and peer.get("station_arp") is True,
                    "captured_station_dora": captured_provision_station_dora(capture, peer.get("station_dhcp_xid")),
                }
                if reconnect or peer.get("station_on_start") is True:
                    evidence["checks"] = station_checks
                else:
                    evidence["checks"].update(
                        **station_checks,
                        peer_save_form=peer.get("submit_http" if stopwatch else "save_http") is True,
                        both_dhcp_flows=data_plane["dhcpv4"]["completed_dora_transactions"] >= 2,
                        both_portal_requests=data_plane["tcp"]["bidirectional_payload_flows"] >= 2,
                    )
                if stopwatch and not reconnect:
                    evidence["checks"]["portal_done"] = peer.get("done_http") is True
                    evidence["checks"]["portal_exit"] = peer.get("exit_http") is True
                    evidence["checks"]["station_after_exit_response"] = peer.get("station_dhcp_after_exit_response") is True
            evidence["status"] = (
                "PASS" if peer.get("status") == "PASS" and all(evidence["checks"].values()) else "PARTIAL"
            )
        elif self.network_config.get("profile") == STA_TIME_PROFILE:
            peer = self._read_wifi_peer_receipt(self.sta_time_fixture_receipt)
            evidence["sta_time_fixture"] = peer
            evidence["kind"] = "m5stack-qemu-station-time-fixture"
            evidence["isolation"] = {
                "mode": "unix-socketpair", "host_ip_backends": 0,
                "cleanup_completed": peer.get("released") is True,
            }
            evidence["checks"] = {
                "peer_dhcp": peer.get("dhcp") is True,
                "peer_dns": peer.get("dns_a_replies", 0) > 0,
                "peer_ntp_response": peer.get("ntp_replies", 0) > 0,
                "captured_dora": evidence["native_data_plane"]["dhcpv4"]["completed_dora_transactions"] > 0,
            }
            evidence["status"] = "PARTIAL"
        previous = self.network_result or {}
        self.network_result = evidence
        if (
            previous.get("status") != evidence.get("status")
            or previous.get("checks") != evidence.get("checks")
            or previous.get("native_data_plane") != evidence.get("native_data_plane")
            or previous.get("udp_fixture") != evidence.get("udp_fixture")
            or any(previous.get(key) != evidence.get(key) for key in STA_STREAM_PORTS)
            or previous.get("softap_fixture") != evidence.get("softap_fixture")
            or previous.get("sta_time_fixture") != evidence.get("sta_time_fixture")
            or previous.get("events") != evidence.get("events")
        ):
            self._persist_session()
        return evidence

    def _storage_snapshot(self) -> dict | None:
        if self.filesystem_info is None:
            return self.storage_info
        return {**(self.storage_info or {}), "filesystem": self.filesystem_info}

    def _apply_filesystem_fixture(self) -> None:
        plan = self.filesystem_config
        if not plan:
            return
        self._check_cancelled()
        flash = self.virtual_flash
        if flash is None or not flash.is_file():
            raise RuntimeError("session flash is unavailable for filesystem fixture")
        base = _padded(flash.read_bytes(), self.spec.flash_size)
        if hashlib.sha256(base).hexdigest() != plan["base_flash_sha256"]:
            raise ServiceError(
                "filesystem_fixture_flash_mismatch",
                "prepared flash differs from the validated filesystem fixture base",
                409,
            )
        start, size = int(plan["offset"]), int(plan["size"])
        end = start + size
        if size <= 0 or start < PARTITION_TABLE_OFFSET + 4096 or end > len(base):
            raise ServiceError("filesystem_fixture_flash_mismatch", "planned filesystem partition would exceed admitted flash bounds", 409)
        if hashlib.sha256(base[start:end]).hexdigest() != plan["base_partition_sha256"]:
            raise ServiceError(
                "filesystem_fixture_flash_mismatch",
                "prepared filesystem partition differs from the validated base",
                409,
            )
        fixture = self.service.artifacts.read(plan["image_artifact_id"])
        if len(fixture) != size or hashlib.sha256(fixture).hexdigest() != plan["fixture_sha256"]:
            raise ServiceError("filesystem_fixture_mismatch", "filesystem fixture bytes changed before session apply", 409)
        self._check_cancelled()
        effective = base[:start] + fixture + base[end:]
        temporary = flash.with_name(f".{flash.name}.{uuid.uuid4().hex}.tmp")
        try:
            temporary.write_bytes(effective)
            temporary.chmod(flash.stat().st_mode & 0o777)
            self._check_cancelled()
            os.replace(temporary, flash)
        finally:
            temporary.unlink(missing_ok=True)
        effective_sha256 = hashlib.sha256(effective).hexdigest()
        self.filesystem_info = {
            **plan,
            "source_firmware_sha256": self.firmware_sha,
            "effective_flash_sha256": effective_sha256,
            "session_isolated_overlay": True,
            "status": "PREPARED",
        }
        self.flash_info = {
            **(self.flash_info or {}),
            "effective_flash_sha256": effective_sha256,
            "filesystem_partition": {
                "label": plan["partition_label"],
                "offset": start,
                "size": size,
                "fixture_sha256": plan["fixture_sha256"],
            },
        }
        self._record_event("filesystem_fixture_prepared", **self.filesystem_info)

    def _apply_nvs_fixture(self) -> None:
        if not self.nvs_config:
            return
        if self.virtual_flash is None or not self.virtual_flash.is_file():
            raise RuntimeError("session flash is unavailable for NVS fixture")
        artifact_id = str(self.nvs_config["image_artifact_id"])
        source = self.service.artifacts.path(artifact_id)
        source_data = source.read_bytes()
        source_sha256 = hashlib.sha256(source_data).hexdigest()
        if source_sha256 != artifact_id:
            raise RuntimeError("NVS fixture checksum changed before session apply")
        offset = int(self.nvs_config["offset"])
        size = int(self.nvs_config["size"])
        if len(source_data) != size:
            raise RuntimeError("NVS fixture size does not match partition")
        with self.virtual_flash.open("r+b") as flash:
            flash.seek(offset)
            flash.write(source_data)
        effective_sha256 = hashlib.sha256(
            self.virtual_flash.read_bytes()
        ).hexdigest()
        self.nvs_info = {
            "partition_label": self.nvs_config["partition_label"],
            "offset": offset,
            "size": size,
            "artifact_id": artifact_id,
            "sha256": source_sha256,
            "bytes": len(source_data),
            "session_isolated_overlay": True,
            "source_artifact_modified": False,
            "base_flash_sha256": self.firmware_sha,
            "effective_flash_sha256": effective_sha256,
        }
        self.flash_info = {
            **(self.flash_info or {}),
            "base_flash_sha256": self.firmware_sha,
            "effective_flash_sha256": effective_sha256,
            "nvs_partition": {
                "label": self.nvs_config["partition_label"],
                "offset": offset,
                "size": size,
                "fixture_sha256": source_sha256,
            },
        }
        atomic_write_json(self.nvs_summary_path, self.nvs_info)
        self._record_event("nvs_fixture_applied", **self.nvs_info)

    def _prepare_sd_image(self) -> None:
        """Copy the immutable SD input once; resets reuse the writable session copy."""
        if self.storage_config:
            artifact_id = self.storage_config["sd_image_artifact_id"]
            source = self.service.artifacts.path(artifact_id)
            shutil.copyfile(source, self.sd_card_image)
            self._check_cancelled()
            storage_sha = hashlib.sha256(
                self.sd_card_image.read_bytes()
            ).hexdigest()
            if storage_sha != artifact_id:
                raise RuntimeError(
                    "session-isolated SD image checksum changed"
                )
            image_info = self.sd_card_image.stat()
            if (self.runtime in {"qemu", esp32sim.RUNTIME} and self.spec.id in SPI_SD_READ_STATS_DEVICES
                    and self.storage_config.get("interface") == "spi"):
                self._sd_read_media_inode = (image_info.st_dev, image_info.st_ino)
            self.storage_info = {
                "interface": self.storage_config.get("interface", "sdmmc"),
                "format": "raw",
                "artifact_id": artifact_id,
                "sha256": storage_sha,
                "bytes": image_info.st_size,
                "session_isolated_copy": True,
                "writable": True,
                **({"initially_ejected": True} if self.storage_config.get("sd_initially_ejected") else {}),
            }
            atomic_write_json(
                self.storage_summary_path,
                self.storage_info,
            )
            self._record_event("storage_prepared", **self.storage_info)

    def _provision(self) -> None:
        try:
            with self._lifecycle_operation():
                try:
                    self._provision_runtime()
                except SessionCancelled:
                    pass
                except Exception as error:
                    self._request_failure(error)
        except SessionCancelled:
            # Stop before this thread starts is cancellation, not a failure.
            pass

    def _terminate_runtime(self) -> None:
        if self._namespace_recovery_pending:
            self._stop_recovered_namespace()
        self._terminate_process()

    def _gateway_receipt(self, launch_id: str | None, pid: int | None = None,
                         start_token: str | None = None) -> dict:
        try:
            receipt = json.loads(self.network_gateway_recovery_path.read_text())
        except (OSError, ValueError) as error:
            raise ServiceError("session_cleanup_pending", "named gateway receipt is unavailable", 503) from error
        if (not isinstance(launch_id, str) or re.fullmatch(r"[0-9a-f]{32}", launch_id) is None
                or not isinstance(receipt, dict) or type(receipt.get("schema_version")) is not int
                or receipt["schema_version"] not in (1, 2, 3)
                or receipt.get("launch_id") != launch_id
                or type(receipt.get("supervisor_pid")) is not int or receipt["supervisor_pid"] < 1
                or not isinstance(receipt.get("supervisor_start_token"), str)
                or not receipt["supervisor_start_token"].startswith("linux:")
                or pid not in (None, receipt["supervisor_pid"])
                or start_token not in (None, receipt["supervisor_start_token"])):
            raise ServiceError("session_cleanup_pending", "named gateway does not match the recorded launch", 503)
        return receipt

    @staticmethod
    def _gateway_receipt_complete(receipt: dict) -> bool:
        cleanup = receipt.get("gateway_cleanup")
        return (receipt.get("inner_exited") is True and receipt.get("inner_cleanup_completed") is True
                and receipt.get("gateway_cleanup_completed") is True
                and isinstance(cleanup, dict) and all(cleanup.get(field) is True for field in (
                    "namespace_removed", "host_link_removed", "nat_table_removed",
                )))

    def _stop_recovered_gateway(self, launch_id: str | None) -> None:
        before = self._gateway_receipt(launch_id, self.pid, self.process_start_token)
        authority = self.service.gateway_cold_recovery
        previous_scope = before.get("worker_scope")
        if authority is not None and before["schema_version"] == 3 and isinstance(previous_scope, dict):
            successor_boot_id = namespace_runtime_scope()["boot_id"]
            if previous_scope.get("boot_id") != successor_boot_id:
                self._retire_cold_gateway(before, authority, successor_boot_id)
                return
        pid, start_token = before["supervisor_pid"], before["supervisor_start_token"]
        stop_namespace_supervisor(
            pid, start_token=start_token, config_path=self.network_sandbox_config_path,
            sandbox_path=SANDBOX_RUNNER,
        )
        after = self._gateway_receipt(launch_id, pid, start_token)
        if not self._gateway_receipt_complete(after):
            self._cleanup_orphaned_gateway(after)

    def _retire_cold_gateway(self, journal: dict, authority: GatewayColdRecoveryReceipt,
                             successor_boot_id: str) -> None:
        journal_sha = authority.match(
            worker_id=self.service.worker.worker_id, session_worker_id=self.worker_id,
            session_id=self.id, successor_boot_id=successor_boot_id, journal=journal,
        )
        if journal_sha is None:
            raise ServiceError("session_cleanup_pending", "trusted gateway cold recovery receipt does not match this launch", 503)
        # Keep both old journals intact. Only the startup authority can make
        # this decision, even when a prior process wrote the evidence below.
        path = self.dir / "network-gateway-cold-recovery.json"
        try:
            atomic_write_json(path, {
                "schema_version": 1,
                "status": "prior_vm_terminated",
                "launch_id": journal["launch_id"],
                "gateway_receipt_sha256": journal_sha,
                "controller_receipt_sha256": authority.sha256,
                "previous_boot_id": authority.previous_boot_id,
                "successor_boot_id": successor_boot_id,
            })
        except OSError as error:
            raise ServiceError("session_cleanup_pending", "cannot record gateway cold recovery", 503) from error
        self._record_event("namespace_gateway_cold_recovered", controller_receipt_sha256=authority.sha256)

    def _cleanup_orphaned_gateway(self, receipt: dict) -> None:
        """Finish release after the outer supervisor is positively gone."""
        def pending(message: str) -> ServiceError:
            return ServiceError("session_cleanup_pending", message, 503)

        version = receipt["schema_version"]
        if version not in (2, 3):
            raise pending("older gateway receipt cannot confirm ownership after supervisor loss")
        if receipt.get("worker_scope") != namespace_runtime_scope():
            raise pending("named gateway belongs to a different kernel or worker namespace")
        try:
            gateway = EgressGateway.from_ownership(receipt.get("ownership"))
        except EgressError as error:
            raise pending("named gateway kernel ownership is unavailable") from error
        ownership = gateway.ownership()
        if any(ownership[field] is None for field in ("namespace", "host_link", "nat_table")):
            raise pending("named gateway did not confirm full kernel ownership")
        gateway_names = gateway.metadata()

        def inner_receipt() -> dict | None:
            try:
                result = json.loads(self.network_isolation_path.read_text())
            except FileNotFoundError as error:
                if version == 3:
                    return None
                raise pending("inner gateway launch evidence is unavailable") from error
            except (OSError, ValueError) as error:
                raise pending("inner gateway launch evidence is unavailable") from error
            if (not isinstance(result, dict) or result.get("launch_id") != receipt["launch_id"]
                    or result.get("private_network_namespace") is not True or result.get("external_route") is not True
                    or not isinstance(result.get("gateway"), dict)
                    or any(result["gateway"].get(field) != gateway_names[field]
                           for field in ("namespace", "host_interface", "guest_interface", "nat_table"))):
                raise pending("inner gateway does not match the recorded launch")
            return result

        def valid_inner(pid, token) -> bool:
            return (type(pid) is int and pid > 0 and pid != receipt["supervisor_pid"]
                    and isinstance(token, str) and token.startswith(f"linux:{receipt['worker_scope']['boot_id']}:"))

        committed = receipt.get("handoff_committed")
        handoff_inner = (receipt.get("handoff_inner_pid"), receipt.get("handoff_inner_start_token"))
        if version == 3 and (type(committed) is not bool or (committed and not valid_inner(*handoff_inner))):
            raise pending("gateway handoff commit does not match the recorded launch")
        inner = inner_receipt()
        if inner is None:
            # The outer is gone. Holding the original lock proves a forked
            # inner, including one stalled before exec, has drained.
            with claim_drained_gateway_handoff(self.network_gateway_handoff_path, receipt.get("handoff_guard")):
                inner = inner_receipt()
                if inner is None:
                    self._finish_orphaned_gateway(gateway, receipt, before_inner_evidence=True)
                    return
        pid, token = inner.get("supervisor_pid"), inner.get("supervisor_start_token")
        if not valid_inner(pid, token) or (version == 3 and (not committed or handoff_inner != (pid, token))):
            raise pending("inner gateway supervisor identity is unavailable")
        stop_namespace_supervisor(
            pid, start_token=token, config_path=self.network_sandbox_config_path,
            sandbox_path=SANDBOX_RUNNER, inner_namespace=gateway.namespace_identity,
        )
        terminal = inner_receipt()
        if (terminal is None or (terminal.get("supervisor_pid"), terminal.get("supervisor_start_token")) != (pid, token)
                or terminal.get("cleanup_completed") is not True or terminal.get("qemu_process_reaped") is not True
                or terminal.get("ble_process_reaped") is not True):
            raise pending("inner gateway process cleanup has not been confirmed")
        self._finish_orphaned_gateway(gateway, receipt)

    def _finish_orphaned_gateway(self, gateway: EgressGateway, receipt: dict, *, before_inner_evidence=False) -> None:
        if not gateway.verified_namespace_empty():
            raise ServiceError("session_cleanup_pending", "gateway namespace process cleanup has not been confirmed", 503)
        cleanup = gateway.cleanup()
        result = {**receipt, "inner_exited": True, "inner_cleanup_completed": True,
                  "gateway_cleanup_completed": all(cleanup.values()), "gateway_cleanup": cleanup,
                  "cleanup_owner": "device-service", "handoff_drained_before_inner_evidence": before_inner_evidence}
        try:
            atomic_write_json(self.network_gateway_recovery_path, result)
        except OSError as error:
            raise ServiceError("session_cleanup_pending", "could not preserve the verified gateway cleanup result", 503) from error
        if not self._gateway_receipt_complete(result):
            raise ServiceError("session_cleanup_pending", "named gateway kernel resource cleanup has not been confirmed", 503)
        self._record_event("orphaned_gateway_cleaned")

    def _stop_recovered_namespace(self) -> None:
        def pending(message: str) -> ServiceError:
            return ServiceError("session_cleanup_pending", message, 503)

        try:
            config = json.loads(self.network_sandbox_config_path.read_text())
        except (OSError, ValueError) as error:
            raise pending("namespace launch evidence is unavailable") from error
        if not isinstance(config, dict):
            raise pending("namespace launch config is invalid")
        launch_id = config.get("launch_id")
        if self.network_gateway_recovery_path.exists():
            self._stop_recovered_gateway(launch_id)
        else:
            self._stop_recovered_local_namespace(launch_id)
        self._namespace_recovery_pending = False
        self.pid = None
        self.process_start_token = None
        self._record_event("namespace_recovery_cleaned")

    def _stop_recovered_local_namespace(self, launch_id: str | None) -> None:
        def pending(message: str) -> ServiceError:
            return ServiceError("session_cleanup_pending", message, 503)

        try:
            before = json.loads(self.network_isolation_path.read_text())
        except (OSError, ValueError) as error:
            raise pending("namespace launch evidence is unavailable") from error
        if (not isinstance(before, dict)
                or before.get("private_network_namespace") is not True
                or before.get("external_route") is not False or before.get("gateway") is not None):
            raise pending("local namespace ownership has not been confirmed")
        if launch_id is None:
            # The legacy format can prove a cleanup transition only while the
            # previously recorded supervisor can still be identified.
            pid, start_token = self.pid, self.process_start_token
            if before.get("cleanup_completed") is not False:
                raise pending("legacy namespace cleanup has no launch-bound receipt")
        else:
            pid, start_token = before.get("supervisor_pid"), before.get("supervisor_start_token")
            if (not isinstance(launch_id, str) or re.fullmatch(r"[0-9a-f]{32}", launch_id) is None
                    or before.get("launch_id") != launch_id
                    or self.pid not in (None, pid) or self.process_start_token not in (None, start_token)):
                raise pending("namespace supervisor does not match the recorded launch")
        if type(pid) is not int or pid < 1 or not start_token:
            raise pending("namespace supervisor identity is unavailable")
        stop_namespace_supervisor(
            pid, start_token=start_token, config_path=self.network_sandbox_config_path,
            sandbox_path=SANDBOX_RUNNER, legacy_start_token=lambda value: inspect_process(value)["start_token"],
        )
        try:
            after = json.loads(self.network_isolation_path.read_text())
        except (OSError, ValueError) as error:
            raise pending("namespace cleanup receipt is unavailable") from error
        if (not isinstance(after, dict) or after.get("launch_id") != launch_id
                or after.get("cleanup_completed") is not True or after.get("qemu_process_reaped") is not True
                or (launch_id is not None and (after.get("supervisor_pid"), after.get("supervisor_start_token")) != (pid, start_token))):
            raise pending("namespace cleanup has not been confirmed")

    def _provision_runtime(self) -> None:
        self._set_state("flashing")
        prepared = self.service.prepare_flash(
            self.spec,
            self.firmware_path,
            self.firmware_sha,
            runtime=self.runtime,
        )
        self._check_cancelled()
        self.virtual_flash = self.dir / "virtual-flash.bin"
        shutil.copyfile(prepared["path"], self.virtual_flash)
        self._check_cancelled()
        self.flash_info = {
            **prepared["info"],
            "session_isolated_copy": True,
        }
        self._record_event("flash_prepared", **self.flash_info)
        self._prepare_sd_image()
        if self.runtime not in QEMU_RADIO_RUNTIMES:
            self._apply_filesystem_fixture()
            self._apply_nvs_fixture()
        self._persist_session()
        self._set_state("booting")
        if self.runtime in QEMU_RADIO_RUNTIMES:
            self._provision_qemu_radio(prepared["path"])
        else:
            self._launch()
            if self.ready_conditions:
                self.wait_ready(
                    {
                        "timeout_seconds": self.ready_timeout,
                        **self.ready_conditions,
                    }
                )
            elif self.ready_marker:
                self.wait_for_marker(self.ready_marker, self.ready_timeout)
        if self.program_bootstrap:
            self._probe_program_loader()
        self._set_state("running")
        if self.network_config.get("profile") == REVIEW_STA_PROFILE:
            self._start_review_sta_window()

    def _provision_qemu_radio(self, clean_flash: Path) -> None:
        attempts = int(self.network_config.get("attempts", 5))
        last_error: ServiceError | None = None
        for attempt in range(1, attempts + 1):
            self._check_cancelled()
            if attempt > 1:
                if self.virtual_flash is None:
                    self.virtual_flash = self.dir / "virtual-flash.bin"
                shutil.copyfile(clean_flash, self.virtual_flash)
                self._check_cancelled()
            self._apply_filesystem_fixture()
            self._apply_legacy_wifi_config()
            self._apply_nvs_fixture()
            self._check_cancelled()
            try:
                self._launch()
                if self.ready_conditions:
                    self.wait_ready(
                        {
                            "timeout_seconds": self.ready_timeout,
                            **self.ready_conditions,
                        }
                    )
                elif self.ready_marker:
                    self.wait_for_marker(
                        self.ready_marker,
                        self.ready_timeout,
                    )
                if self._requires_hci_probe():
                    self._wait_hci_probe_result(self.ready_timeout)
                self.network_result = self.network_evidence()
                self._record_event(
                    "qemu_radio_attempt",
                    attempt=attempt,
                    status="PASS",
                    **({"stage": "subscription"} if self.network_config.get("profile") == STICKS3_NATIVE_HID_PROFILE else {}),
                )
                return
            except SessionCancelled:
                raise
            except ServiceError as error:
                self._check_cancelled()
                last_error = error
                self._record_event(
                    "qemu_radio_attempt",
                    attempt=attempt,
                    status="FAIL",
                    error=error.message,
                )
                self._terminate_process()
                if error.code not in {
                    "ready_timeout",
                    "session_exited",
                    "qmp_timeout",
                    "ble_peer_failed",
                }:
                    raise
                if attempt == attempts:
                    raise
                for path in (
                    self.serial0,
                    self.hci_probe_log,
                    self.native_vhci_log,
                    self.stdout_path,
                    self.stderr_path,
                    self.network_pcap,
                    self.network_pcap_summary,
                ):
                    if path.is_file():
                        path.replace(
                            path.with_name(
                                f"{path.stem}-attempt-{attempt}{path.suffix}"
                            )
                        )
        if last_error is not None:
            raise last_error

    def _apply_legacy_wifi_config(self) -> None:
        if (
            self.runtime != QEMU_WIFI_RUNTIME
            or self.spec.id != "core2"
            or self.virtual_flash is None
        ):
            return
        try:
            info = apply_legacy_wifi_config(
                self.virtual_flash,
                flash_size=self.spec.flash_size,
                ssid=str(self.network_config.get("wifi_ssid", "myssid")),
                password=str(self.network_config.get("wifi_password", "")),
            )
        except LegacyDeviceConfigError as error:
            raise ServiceError(
                "legacy_wifi_config_invalid",
                str(error),
                409,
            ) from error
        if info is None:
            return
        effective_sha256 = hashlib.sha256(
            self.virtual_flash.read_bytes()
        ).hexdigest()
        self.flash_info = {
            **(self.flash_info or {}),
            "base_flash_sha256": self.firmware_sha,
            "effective_flash_sha256": effective_sha256,
            "legacy_wifi_config": info,
        }
        self._record_event("legacy_wifi_config_applied", **info)

    def _ble_probe_completion_marker(self) -> str:
        if self.network_config.get("profile") == STICKS3_NATIVE_HID_PROFILE:
            return "BLE_HID_PASS"
        if self.network_config.get("ble_peer_role") == "peripheral":
            return "BLE_PERIPHERAL_PASS"
        return "BLE_BUMBLE_PASS"

    def _wait_hci_probe_result(self, timeout: float) -> None:
        # Reconnect workloads can legitimately exceed the legacy 30-second
        # single-cycle budget. The session's ready timeout bounds the wait.
        deadline = time.time() + max(1.0, timeout)
        while time.time() < deadline:
            self._check_cancelled()
            text = (
                self.hci_probe_log.read_text(errors="replace")
                if self.hci_probe_log.is_file()
                else ""
            )
            hid = self.network_config.get("profile") == STICKS3_NATIVE_HID_PROFILE
            if any(marker in text for marker in (
                "BLE_HID_FAIL", "BLE_BUMBLE_FAIL", "BLE_BUMBLE_ERROR", "BLE_PERIPHERAL_FAIL",
            )):
                raise ServiceError(
                    "ble_peer_failed",
                    "external BLE peer did not complete the GATT exchange",
                    409,
                )
            ready_marker = "BLE_HID_SUBSCRIBED" if hid else self._ble_probe_completion_marker()
            if ready_marker in text:
                self._record_event("ble_hid_subscribed" if hid else "ble_peer_pass")
                return
            if not self._hci_probe_running():
                raise ServiceError(
                    "ble_peer_failed",
                    "external BLE peer exited before GATT completion",
                    409,
                )
            self._stop_event.wait(0.1)
        raise ServiceError(
            "ble_peer_failed",
            "timed out waiting for external BLE peer completion",
            408,
        )

    def _hci_probe_running(self) -> bool:
        if self._hci_probe is not None:
            return self._hci_probe.poll() is None
        if self._external_hci_probe_pid is None:
            return False
        return self._companion_process_matches(
            self._external_hci_probe_pid,
            str(self._external_hci_probe_start_token or ""),
            str(self._external_hci_probe_command_sha256 or ""),
        )

    def _hci_probe_command(self) -> tuple[list[str], dict[str, str]]:
        if not BLE_PROBE.is_file():
            raise RuntimeError(f"BLE probe is missing: {BLE_PROBE}")
        profile = self.network_config.get("profile")
        unified = profile in UNIFIED_PROFILES
        nanoc6_hci = profile == NANOC6_HCI_BLE_PROFILE
        c6_hci = nanoc6_hci or profile == NESSO_UNIFIED_PROFILE
        extended_exchange = unified or c6_hci
        if unified:
            name_prefix, payload = UNIFIED_BLE_IDENTITIES[self.spec.id]
        elif nanoc6_hci:
            name_prefix, payload = NANOC6_BLE_IDENTITY
        elif profile == NESSO_UNIFIED_PROFILE:
            name_prefix, payload = NESSO_BLE_IDENTITY
        else:
            name_prefix = "M5-CORE2-HCI"
            payload = "M5_CORE2_HCI"
        self.hci_port = free_tcp_port()
        env = os.environ.copy()
        env["PYTHONPATH"] = os.pathsep.join(
            filter(
                None,
                [
                    str(os.environ.get("M5_PYTHON_DEPS") or ROOT / ".work/py"),
                    env.get("PYTHONPATH", ""),
                ],
            )
        )
        if profile == STICKS3_NATIVE_HID_PROFILE:
            env["BLE_HCI_TRACE"] = "1"
            return [
                sys.executable, str(BLE_PROBE),
                "--protocol", "hid",
                "--port", str(self.hci_port),
                "--name-prefix", AIRMOUSE_BLE_NAME,
                "--hid-pairing", "always",
                "--hid-min-reports", "2",
                "--timeout", str(self.ready_timeout),
                "--gatt-request-timeout", "30",
                "--notification-timeout", "60",
            ], env
        if c6_hci or profile in {
            CORE2_NATIVE_VHCI_PROFILE,
            CORE2_NATIVE_HCI_PROFILE,
        }:
            env["BLE_HCI_TRACE"] = "1"
        command = [
            sys.executable,
            str(BLE_PROBE),
            "--role",
            self.network_config.get("ble_peer_role","central"),
            "--port",
            str(self.hci_port),
            "--name-prefix",
            name_prefix,
            "--payload",
            payload,
            "--subscribe",
            "--expect-notification-prefix",
            "ACK:",
            "--gatt-request-timeout",
            "45" if extended_exchange else "10",
            "--notification-timeout",
            "45" if extended_exchange else "10",
            "--timeout",
            (
                str(int(ble_peer_scan_timeout_seconds(self.ready_timeout)))
                if extended_exchange
                else "25"
            ),
            "--write-delay",
            (
                str(int(BLE_UNIFIED_WRITE_DELAY_SECONDS))
                if extended_exchange
                else "1"
            ),
            "--linger",
            str(
                self.network_config.get(
                    "ble_linger_seconds",
                    20 if unified else 15,
                )
            ),
            "--reconnect-cycles",
            str(self.network_config.get("ble_reconnect_cycles", 1)),
            "--reconnect-delay",
            str(
                self.network_config.get(
                    "ble_reconnect_delay_seconds",
                    2,
                )
            ),
        ]
        if self.network_config.get("ble_post_pass_continuity"):
            command.extend(
                [
                    "--post-pass-trigger",
                    str(self.dir / "ble-continuity.trigger"),
                    "--post-pass-trigger-timeout",
                    str(self.ready_timeout),
                ]
            )
        return command, env

    def _launch_hci_probe(self) -> None:
        self._check_cancelled()
        command, env = self._hci_probe_command()
        output = self.hci_probe_log.open("wb")
        try:
            self._check_cancelled()
            self._hci_probe = subprocess.Popen(
                command,
                cwd=ROOT,
                env=env,
                stdout=output,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
            self._check_cancelled()
        finally:
            output.close()
        deadline = time.time() + 10
        while time.time() < deadline:
            self._check_cancelled()
            if (
                self.hci_probe_log.is_file()
                and "BLE_PROBE_READY"
                in self.hci_probe_log.read_text(errors="replace")
            ):
                assert self._hci_probe is not None
                identity = inspect_process(self._hci_probe.pid)
                command = identity.get("command")
                start_token = identity.get("start_token")
                if (
                    not identity["exists"]
                    or not isinstance(command, str)
                    or not isinstance(start_token, str)
                ):
                    raise ServiceError(
                        "ble_peer_failed",
                        "external BLE peer ownership could not be inspected",
                        503,
                    )
                command_sha256 = hashlib.sha256(
                    command.encode()
                ).hexdigest()
                self._update_companion(
                    "ble",
                    kind="ble-probe",
                    state="running",
                    pid=self._hci_probe.pid,
                    start_token=start_token,
                    command_sha256=command_sha256,
                    port=self.hci_port,
                    ownership_verified=True,
                    adopted=False,
                    recovery_action="adopt-on-restart",
                    continuity_trigger=(
                        "ble-continuity.trigger"
                        if self.network_config.get(
                            "ble_post_pass_continuity"
                        )
                        else None
                    ),
                    started_at=iso_now(),
                )
                self._record_event(
                    "hci_probe_started",
                    pid=self._hci_probe.pid,
                )
                self._persist_session()
                return
            if self._hci_probe.poll() is not None:
                raise ServiceError(
                    "ble_peer_failed",
                    "external BLE peer exited during startup",
                    503,
                )
            self._stop_event.wait(0.05)
        raise ServiceError(
            "ble_peer_failed",
            "external BLE peer did not become ready",
            504,
        )

    def _launch_native_vhci_gdb(self) -> None:
        self._check_cancelled()
        if self.hci_port is None or self.gdb_port is None:
            raise RuntimeError("native VHCI ports are not allocated")
        elf_artifact_id = self.network_config.get("elf_artifact_id")
        if not elf_artifact_id:
            raise RuntimeError("native VHCI ELF artifact is missing")
        command = [
            str(native_vhci_gdb_path()),
            "-q",
            "-batch",
            "-x",
            str(NATIVE_VHCI_GDB_SCRIPT),
        ]
        env = os.environ.copy()
        env["PYTHONPATH"] = os.pathsep.join(
            filter(
                None,
                [
                    str(ROOT / ".work/py"),
                    env.get("PYTHONPATH", ""),
                ],
            )
        )
        env["M5_NATIVE_BT_HCI_PORT"] = str(self.hci_port)
        env["M5_NATIVE_GDB_PORT"] = str(self.gdb_port)
        elf_path = self.service.artifacts.path(str(elf_artifact_id))
        env["M5_NATIVE_BT_ELF"] = str(elf_path)
        try:
            symbols = core2_native_vhci_addresses(elf_path)
        except ElfSymbolError as error:
            raise ServiceError(
                "native_bt_elf_invalid",
                f"native VHCI ELF symbols are unavailable: {error}",
                409,
            ) from error
        env.update(
            {
                name: f"0x{value:08x}"
                for name, value in symbols.items()
            }
        )
        self._record_event(
            "native_vhci_symbols",
            **symbols,
        )
        output = self.native_vhci_log.open("wb")
        try:
            self._check_cancelled()
            self._native_vhci_gdb = subprocess.Popen(
                command,
                cwd=ROOT,
                env=env,
                stdout=output,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
            self._check_cancelled()
        finally:
            output.close()
        deadline = time.time() + 10
        while time.time() < deadline:
            self._check_cancelled()
            if (
                self.native_vhci_log.is_file()
                and "NATIVE_VHCI_BRIDGE_READY"
                in self.native_vhci_log.read_text(errors="replace")
            ):
                self._record_event(
                    "native_vhci_bridge_started",
                    pid=self._native_vhci_gdb.pid,
                )
                return
            if self._native_vhci_gdb.poll() is not None:
                raise ServiceError(
                    "native_bt_backend_unavailable",
                    "native VHCI GDB bridge exited during startup",
                    503,
                )
            self._stop_event.wait(0.05)
        raise ServiceError(
            "native_bt_backend_unavailable",
            "native VHCI GDB bridge did not become ready",
            504,
        )

    def _launch_http_fixture(self, *, recover: bool = False) -> None:
        self._check_cancelled()
        profile = self.network_config.get("profile")
        body = UNIFIED_HTTP_BODIES.get(profile)
        port = UNIFIED_HTTP_PORTS.get(profile)
        if body is None or port is None:
            raise ServiceError(
                "http_fixture_failed",
                f"no controlled HTTP port for profile {profile}",
                500,
            )
        previous = self._companions.get("http", {})
        previous_generation = previous.get("generation", 0)
        if recover:
            if (
                not isinstance(previous_generation, int)
                or isinstance(previous_generation, bool)
                or previous_generation < 1
            ):
                raise ServiceError(
                    "companion_recovery_failed",
                    "HTTP fixture generation metadata is invalid",
                    409,
                )
            seed_requests = self._read_http_fixture_requests()
            generation = previous_generation + 1
        else:
            seed_requests = []
            generation = 1
        try:
            self._check_cancelled()
            self._http_fixture = UnifiedHttpFixture(
                self.http_fixture_log,
                body=body,
                port=port,
                seed_requests=seed_requests,
                generation=generation,
            )
            self._check_cancelled()
        except OSError as error:
            raise ServiceError(
                "http_fixture_failed",
                f"controlled HTTP fixture could not start: {error}",
                503,
            ) from error
        self._update_companion(
            "http",
            kind="in-process-http-fixture",
            state="recovered" if recover else "running",
            pid=os.getpid(),
            port=port,
            generation=generation,
            ownership_verified=True,
            adopted=False,
            recovery_action="recreate" if recover else "keep-running",
            recovered_at=iso_now() if recover else None,
            started_at=iso_now(),
        )
        self._record_event(
            "http_fixture_recovered" if recover else "http_fixture_started",
            port=port,
            generation=generation,
        )
        self._persist_session()

    def _configure_guestfwd_http_fixture(self) -> str:
        profile = self.network_config.get("profile")
        body = UNIFIED_HTTP_BODIES.get(profile)
        port = UNIFIED_HTTP_PORTS.get(profile)
        if body is None or port is None:
            raise ServiceError(
                "http_fixture_failed",
                f"no controlled HTTP port for profile {profile}",
                500,
            )
        self.http_fixture_log.unlink(missing_ok=True)
        command = [
            sys.executable,
            str(UNIFIED_HTTP_GUESTFWD),
            "--log",
            str(self.http_fixture_log),
            "--body-hex",
            body.hex(),
        ]
        self._update_companion(
            "http",
            kind="qemu-guestfwd-command",
            state="running",
            pid=None,
            port=port,
            generation=1,
            ownership_verified=True,
            adopted=False,
            recovery_action="qemu-process-owned",
            started_at=iso_now(),
        )
        self._record_event(
            "http_guestfwd_configured",
            port=port,
            generation=1,
        )
        self._persist_session()
        return shlex.join(command)

    def _prepare_stackchan_peripheral_inputs(self) -> None:
        commands = (
            (
                ROOT / "tests/uiflow2/make_pcm_tone.py",
                str(self.microphone_source_pcm),
                "--frequency",
                "440",
                "--sample-rate",
                "16000",
                "--seconds",
                "1",
                "--amplitude",
                "12000",
            ),
            (
                ROOT / "tests/uiflow2/make_rmt_nec.py",
                str(self.rmt_source),
                "--address",
                "0x56",
                "--command",
                "0xa3",
            ),
        )
        for arguments in commands:
            result = subprocess.run(
                [sys.executable, *(str(item) for item in arguments)],
                cwd=ROOT,
                text=True,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                check=False,
            )
            if result.returncode != 0:
                raise RuntimeError(
                    "StackChan fixture generation failed: "
                    + result.stdout.strip()
                )
        self._record_event("stackchan_peripheral_inputs_prepared")

    def _prepare_microphone_tone(self, label: str, event: str, *, channels: int = 1) -> None:
        result = subprocess.run(
            [
                sys.executable,
                str(ROOT / "tests/uiflow2/make_pcm_tone.py"),
                str(self.microphone_source_pcm),
                "--frequency",
                "440",
                "--sample-rate",
                "16000",
                "--seconds",
                "1",
                "--amplitude",
                "12000",
                "--channels",
                str(channels),
            ],
            cwd=ROOT,
            text=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            check=False,
        )
        if result.returncode != 0:
            raise RuntimeError(
                label + " fixture generation failed: " + result.stdout.strip()
            )
        self._record_event(event)

    def _prepare_core2_peripheral_inputs(self) -> None:
        self._prepare_microphone_tone("Core2", "core2_peripheral_inputs_prepared")

    def _plain_qemu_audio_enabled(self) -> bool:
        return self.runtime == "qemu" and self.spec.id in PLAIN_QEMU_AUDIO_DEVICES

    def _qemu_wifi_speaker_enabled(self) -> bool:
        return (
            self.runtime == QEMU_WIFI_RUNTIME
            and self.spec.id in CARDPUTER_AUDIO_DEVICES
            and self.network_config.get("profile") == GENERIC_WIFI_PROFILE
        )

    def _native_qemu_audio_environment(self, env: dict[str, str]) -> None:
        plain_audio = self._plain_qemu_audio_enabled()
        if not (plain_audio or self._qemu_wifi_speaker_enabled()):
            return
        # Do not inherit another session's output/input paths from the server
        # shell. Existing explicit diagnostic runtime_env overrides are kept.
        defaults = {
            "M5SW_I2S_DMA_IRQ": "1",
            "M5SW_I2S_PCM_FILE": str(self.speaker_pcm),
        }
        if plain_audio:
            defaults["M5SW_I2S_RX_PCM_FILE"] = str(self.microphone_source_pcm)
        for key, value in defaults.items():
            env[key] = self.runtime_env.get(key, value)

    def _unit_audio_attachment(self) -> dict | None:
        return next((unit for unit in self.units if unit.get("media_wav_artifact_ids")), None)

    def _unit_audio_environment(self, env: dict[str, str]) -> None:
        env.pop("M5SW_UNIT_AUDIO_PCM_DIR", None)
        env.pop("M5SW_UNIT_AUDIO_PCM_OUT", None)
        attachment = self._unit_audio_attachment()
        if attachment is None:
            return
        media_dir = self.dir / "unit-audio-media"
        media_dir.mkdir(mode=0o700, exist_ok=True)
        tracks = []
        for index, artifact_id in enumerate(attachment["media_wav_artifact_ids"], 1):
            self._check_cancelled()
            pcm = read_wave_artifact(self.service.artifacts.path(artifact_id), artifact_id)
            (media_dir / f"{index}.pcm").write_bytes(pcm)
            tracks.append({"index": index, "artifact_id": artifact_id, "frames": len(pcm) // 2,
                           "pcm_sha256": hashlib.sha256(pcm).hexdigest()})
        atomic_write_json(self.unit_audio_fixture, {
            "unit_id": attachment["id"], "sample_rate_hz": MICROPHONE_RATE,
            "sample_format": "s16le", "channels": 1, "tracks": tracks,
        })
        self.unit_audio_pcm.unlink(missing_ok=True)
        env["M5SW_UNIT_AUDIO_PCM_DIR"] = str(media_dir)
        env["M5SW_UNIT_AUDIO_PCM_OUT"] = str(self.unit_audio_pcm)

    def _qemu_storage_environment(self, env: dict[str, str]) -> None:
        # The SPI SD model opens this path itself; -drive if=sd only feeds the
        # SoC SDMMC model. Never inherit an unrelated host/session disk path.
        env.pop("M5SW_SPI_SD_IMAGE", None)
        env.pop("M5SW_SPI_SD_EJECTED", None)
        if self.storage_config:
            if self.spec.id == "paperdiy" and not self.spec.has_sd_card:
                raise ServiceError(
                    "storage_not_supported",
                    "PaperDIY requires a native SPI SD card-detect model",
                    409,
                )
            if storage_interface(self.spec) == "spi":
                env["M5SW_SPI_SD_IMAGE"] = str(self.sd_card_image)
                if self.storage_config.get("sd_initially_ejected"):
                    env["M5SW_SPI_SD_EJECTED"] = "1"

    def _apply_profile_qom(
        self,
        marker: str,
        profile: str,
        setup: tuple[tuple[str, str, Any], ...],
        pause: bool = True,
    ) -> None:
        deadline = time.time() + max(0.1, self.ready_timeout)
        while time.time() < deadline:
            self._check_cancelled()
            serial = (
                self.serial0.read_text(errors="replace")
                if self.serial0.is_file()
                else ""
            )
            if marker in serial:
                break
            if self._proc is None or self._proc.poll() is not None:
                raise ServiceError(
                    "session_exited",
                    f"device exited before marker {marker!r}",
                    409,
                )
            self._stop_event.wait(0.05)
        else:
            raise ServiceError(
                "qom_timeout",
                f"timed out waiting for marker {marker!r}",
                408,
            )
        assert self._qmp is not None
        try:
            if pause:
                self._qmp.cmd("stop")
            for path, prop, value in setup:
                self._qmp.cmd("qom-set", path=path, property=prop, value=value)
            if pause:
                self._qmp.cmd("cont")
        except (OSError, RuntimeError) as error:
            if pause:
                try:
                    self._qmp.cmd("cont")
                except (OSError, RuntimeError):
                    pass
            raise ServiceError(
                "qom_error",
                f"{profile} runtime state injection failed: {error}",
                503,
            ) from error
        self._record_event(
            "profile_qom_applied",
            profile=profile,
            property_count=len(setup),
        )

    def _exercise_nanoc6_button(self) -> None:
        def wait_for_serial(marker: str, timeout: float = 10) -> None:
            deadline = time.time() + timeout
            while time.time() < deadline:
                if (
                    self.serial0.is_file()
                    and marker in self.serial0.read_text(errors="replace")
                ):
                    return
                if self._proc is None or self._proc.poll() is not None:
                    raise ServiceError(
                        "session_exited",
                        "NanoC6 QEMU exited before button input injection",
                        409,
                    )
                time.sleep(0.05)
            raise ServiceError(
                "ready_timeout",
                f"NanoC6 serial marker timed out: {marker}",
                408,
            )

        wait_for_serial("NANOC6_HCI_BUTTON_READY")
        self._qmp_call(
            "qom-set",
            path="/machine",
            property="button-gpio9",
            value=True,
        )
        wait_for_serial("NANOC6_HCI_BUTTON_PRESS")
        self._qmp_call(
            "qom-set",
            path="/machine",
            property="button-gpio9",
            value=False,
        )
        wait_for_serial("NANOC6_HCI_BUTTON_RELEASE")
        self._record_event("nanoc6_button_input", press=True, release=True)

    def _exercise_nesso_unified(self) -> None:
        def wait_for_serial(marker: str, timeout: float = 20) -> None:
            deadline = time.time() + timeout
            while time.time() < deadline:
                if (
                    self.serial0.is_file()
                    and marker in self.serial0.read_text(errors="replace")
                ):
                    return
                if self._proc is None or self._proc.poll() is not None:
                    raise ServiceError(
                        "session_exited",
                        "Nesso QEMU exited before unified input injection",
                        409,
                    )
                time.sleep(0.05)
            raise ServiceError(
                "ready_timeout",
                f"Nesso serial marker timed out: {marker}",
                408,
            )

        wait_for_serial("UNIFIED_NESSO_IO_CONFIG_READY", timeout=40)
        for path, prop, value in (
            ("/machine/nesso-bq27220", "battery-mv", 4300),
            ("/machine/nesso-bq27220", "current-ma", 250),
            ("/machine/nesso-bq27220", "battery-level", 96),
            ("/machine/nesso-aw32001", "charging", True),
            ("/machine/nesso-bmi270", "accel-x", 0.25),
            ("/machine/nesso-bmi270", "accel-y", -0.50),
            ("/machine/nesso-bmi270", "accel-z", 0.75),
            ("/machine/nesso-bmi270", "gyro-x", 10),
            ("/machine/nesso-bmi270", "gyro-y", -20),
            ("/machine/nesso-bmi270", "gyro-z", 30),
        ):
            self._qmp_call(
                "qom-set",
                path=path,
                property=prop,
                value=value,
            )
        wait_for_serial("UNIFIED_NESSO_READY", timeout=60)
        before = self.frame_metrics(force_persist=True)
        send_input(SimpleNamespace(cmd=self._qmp_call), "touch:67,175", (135, 240), 1.0)
        send_input(SimpleNamespace(cmd=self._qmp_call), "key:a", (135, 240), 0.8)
        wait_for_serial("UNIFIED_NESSO_TOUCH")
        wait_for_serial("UNIFIED_NESSO_BUTTON 1")
        after = self.frame_metrics(force_persist=True)
        self.unified_frame_changed = before["png"] != after["png"]
        self._record_event(
            "nesso_unified_input",
            touch=True,
            button=True,
            frame_changed=self.unified_frame_changed,
        )

    def _launch(self) -> None:
        self._check_cancelled()
        assert self.virtual_flash is not None
        efuse = self.dir / "efuse.bin"
        efuse_data = bytearray(4096)
        # Classic ESP32 and ESP32-S3 store PKG_VERSION in different eFuse blocks.
        if "efuse_pkg_version" in self.service.raw_device(self.spec.id):
            set_qemu_efuse_package(
                efuse_data,
                self.spec.backend,
                self.service.raw_device(self.spec.id)["efuse_pkg_version"],
            )
        # Keep the NIC and attached eFuse identity consistent. This does not
        # rewrite uploaded NVS calibration records or establish app readiness.
        wifi_mac = self.device_identity["mac"] if self.device_identity else qemu_station_mac(self.id)
        efuse_identity = prepare_qemu_efuse_identity(efuse_data, self.spec, self.id, self.device_identity)
        if self.spec.backend == "qemu-esp32s3":
            adc_path = None
            adc_raw = None
            if any(unit["unit_id"] in {"angle", "light"} for unit in self.units):
                frozen = (self.unit_contract or {}).get("fixtures", {}).get("esp32s3-adc")
                if frozen:
                    adc_raw = frozen["raw_utf8"].encode("utf-8")
                    if hashlib.sha256(adc_raw).hexdigest() != frozen["sha256"]:
                        raise ServiceError("runtime_model_gap", "frozen ADC fixture hash mismatch", 409)
                    adc_path = UNIT_ADC_FIXTURE
            elif self.spec.id == "cardputer-adv":
                adc_path = CARDPUTER_FIXTURE
            if adc_path is not None:
                fixture = load_adc_fixture(path=adc_path, raw=adc_raw)
                fixture_bytes = adc_raw if adc_raw is not None else adc_path.read_bytes()
                firmware = self.firmware_path.read_bytes()
                try:
                    verify_adc_firmware(firmware, fixture)
                except ValueError:
                    receipt = {
                        "schema_version": 1, "status": "not-applied",
                        "fixture_sha256": hashlib.sha256(fixture_bytes).hexdigest(),
                        "reason": "application bytes do not match the synthetic calibration profile; raw ADC remains available",
                        "hardware_validation": False,
                    }
                else:
                    calibration_args = {
                        "backend": self.spec.backend,
                        "firmware": firmware,
                        "fixture_path": adc_path,
                    }
                    if adc_raw is not None:
                        calibration_args["fixture_raw"] = adc_raw
                    receipt = {
                        **apply_s3_adc_calibration(efuse_data, **calibration_args),
                        "status": "applied",
                    }
                atomic_write_json(self.unit_adc_calibration_path, receipt)
        efuse.write_bytes(efuse_data)
        self.efuse_identity = efuse_identity
        try:
            self.qmp_path.unlink()
        except FileNotFoundError:
            pass
        unified = self.network_config.get("profile") in UNIFIED_PROFILES
        core2_radio = (
            self.spec.id == "core2"
            and self.runtime in QEMU_RADIO_RUNTIMES
        )
        qemu_path = (
            core2_radio_qemu_path()
            if core2_radio
            else self.spec.qemu
        )
        profile = self.network_config.get("profile")
        monitor_fixture = profile == STICKS3_MONITOR_PROFILE
        raw_monitor = monitor_fixture and self.network_config.get("fixture") == "raw"
        native_vhci = profile == CORE2_NATIVE_VHCI_PROFILE
        native_hci = profile == CORE2_NATIVE_HCI_PROFILE
        native_bt = native_vhci or native_hci
        policy = NetworkPolicy.from_mapping(
            self.network_config.get("policy")
        )
        isolated = policy.isolation == "namespace"
        native_hid = profile == STICKS3_NATIVE_HID_PROFILE
        hci_gatt = self._requires_hci_probe()
        guestfwd_http_command: str | None = None
        ble_probe_command: list[str] | None = None
        ble_probe_env: dict[str, str] = {}
        if hci_gatt and not isolated:
            self._launch_hci_probe()
        elif hci_gatt:
            ble_probe_command, ble_probe_env = self._hci_probe_command()
        if self._requires_http_fixture() and not isolated:
            if profile == CORE2_NATIVE_HCI_PROFILE:
                guestfwd_http_command = (
                    self._configure_guestfwd_http_fixture()
                )
            else:
                self._launch_http_fixture()
        if profile == STACKCHAN_UNIFIED_PROFILE:
            self._prepare_stackchan_peripheral_inputs()
        elif profile in {
            CORE2_UNIFIED_PROFILE,
            CORE2_NATIVE_VHCI_PROFILE,
            CORE2_NATIVE_HCI_PROFILE,
        }:
            self._prepare_core2_peripheral_inputs()
        elif self._plain_qemu_audio_enabled():
            self._prepare_microphone_tone(
                self.spec.id, "plain_qemu_audio_inputs_prepared",
                channels=2 if self.spec.id == "cores3" else 1,
            )
        if native_vhci:
            self.gdb_port = free_tcp_port()
        command = [
            str(qemu_path),
            "-M", self.spec.machine,
            "-drive", f"file={self.virtual_flash},if=mtd,format=raw",
            "-L", str(self.spec.rom_dir),
            "-display", "none",
            "-no-shutdown",
        ]
        if native_vhci:
            command[1:1] = [
                "-S",
                "-gdb",
                f"tcp::{self.gdb_port}",
            ]
        if self.spec.backend == "qemu-esp32lx6":
            # Classic LX6 boards share the dual-core CPU/controller clock.
            command.extend(core2_accel_args())
        if self.storage_config:
            if not self.sd_card_image.is_file():
                raise RuntimeError("session SD image is unavailable")
            if storage_interface(self.spec) == "sdmmc":
                command.extend([
                    "-drive", f"file={self.sd_card_image},if=sd,format=raw",
                ])
        plain_nanoc6_usb_capture = False
        if profile in {NANOC6_HCI_BLE_PROFILE, NESSO_UNIFIED_PROFILE}:
            assert self.hci_port is not None
            command.extend(
                [
                    "-serial",
                    "null",
                    "-chardev",
                    (
                        "socket,id=hci,host=127.0.0.1,"
                        f"port={self.hci_port},nodelay=on"
                    ),
                    "-serial",
                    "chardev:hci",
                    "-serial",
                    f"file:{self.serial0}",
                ]
            )
        elif native_hci:
            assert self.hci_port is not None
            elf_artifact_id = self.network_config.get("elf_artifact_id")
            if not elf_artifact_id:
                raise RuntimeError("native HCI ELF artifact is missing")
            try:
                native_hci_device = core2_native_hci_device_args(
                    self.service.artifacts.path(str(elf_artifact_id))
                )
            except ElfSymbolError as error:
                raise ServiceError(
                    "native_bt_elf_invalid",
                    f"native HCI ELF symbols are unavailable: {error}",
                    409,
                ) from error
            command.extend(
                [
                    "-serial",
                    f"file:{self.serial0}",
                    "-serial",
                    f"file:{self.serial1}",
                    "-chardev",
                    (
                        "socket,id=hci,host=127.0.0.1,"
                        f"port={self.hci_port},server=off,nodelay=on"
                    ),
                    "-device",
                    native_hci_device,
                ]
            )
        else:
            if self.spec.qemu_console_index:
                command.extend(["-serial", f"file:{self.serial1}"])
                command.extend(["-serial", "null"] * (self.spec.qemu_console_index - 1))
            if self.program_transport == "uart-repl":
                # Start paused: the unique reader must own the socket before
                # any guest UART output, including the initial REPL banner.
                command.extend([
                    "-S", "-chardev",
                    f"socket,id=program-console,path={self.console_path},server=on,wait=off",
                    "-serial", "chardev:program-console",
                ])
            else:
                command.extend(["-serial", f"file:{self.serial0}"])
            if hci_gatt and not native_bt and not native_hid:
                assert self.hci_port is not None
                if profile == STACKCHAN_UNIFIED_PROFILE:
                    command.extend(["-serial", f"file:{self.serial1}"])
                command.extend(
                    [
                        "-chardev",
                        (
                            "socket,id=hci,host=127.0.0.1,"
                            f"port={self.hci_port},nodelay=on"
                        ),
                        "-serial",
                        "chardev:hci",
                    ]
                )
            elif not self.spec.qemu_console_index:
                command.extend(["-serial", f"file:{self.serial1}"])
            if self.spec.backend == "qemu-esp32c6" and not self.spec.qemu_console_index:
                # C6 has two UARTs, followed by its fixed USB Serial-JTAG
                # chardev. Keep its bytes separate from either UART console.
                command.extend(["-serial", f"file:{self.dir / USB_SERIAL_JTAG_LOG_NAME}"])
                plain_nanoc6_usb_capture = (
                    self.spec.id == "nanoc6" and self.runtime == "qemu" and not profile
                )
        if native_hid:
            assert self.hci_port is not None
            command.extend(airmouse_native_hid_args(self.hci_port))
        command.extend(
            ["-qmp", f"unix:{self.qmp_path},server=on,wait=off"]
        )
        if self.runtime_env.get(STICKS3_USB_SERIAL_JTAG_CAPTURE_ENV) == "1":
            # Advance SOF and guest timers on the same instruction-counted clock.
            # Wall-clock stalls can make FreeRTOS service several ticks at once.
            command.extend([
                "-accel", "tcg,thread=single",
                "-icount", "shift=5,align=off,sleep=off",
                "-chardev",
                f"file,id=usb-serial-jtag,path={self.dir / USB_SERIAL_JTAG_LOG_NAME}",
            ])
        elif plain_nanoc6_usb_capture:
            # The separate C6 USB host needs the same SOF/guest-clock ordering
            # as StickS3 capture. Keep other serial/network profiles unchanged.
            command.extend([
                "-accel", "tcg,thread=single",
                "-icount", "shift=5,align=off,sleep=off",
            ])
        nic: str | None = None
        if monitor_fixture:
            command.extend(["-S", "-net", f"nic,model={STICKS3_MONITOR_NIC},macaddr={STICKS3_MONITOR_MAC}"])
            if raw_monitor:
                command.extend([
                    "-global", f"driver={STICKS3_MONITOR_NIC},property=raw-fixture,value=on",
                ])
        elif self.runtime == QEMU_WIFI_RUNTIME or unified:
            configured_nic = self.network_config.get("nic")
            if configured_nic:
                nic = configured_nic
            else:
                s3_wifi = (
                    unified
                    or self.network_config.get("profile")
                    == STICKS3_WIFI_PROFILE
                )
                nic = (
                    "misc.esp32s3.wifi"
                    if s3_wifi
                    else "misc.esp32_wifi"
                )
            if profile in SOFTAP_PROFILE_BOARDS:
                peer_mac = qemu_station_mac(f"softap-peer:{self.id}")
                def persist(receipt):
                    atomic_write_json(self.softap_fixture_receipt, receipt)
                if profile == STOPWATCH_PROVISION_PROFILE:
                    self._unix_wifi_peer = StopWatchProvisionPeer(peer_mac, wifi_mac, persist)
                elif profile == S3_WATCH_PROFILE:
                    self._unix_wifi_peer = S3WatchPeer(peer_mac, persist)
                elif profile == STICKS3_PROVISION_PROFILE:
                    self._unix_wifi_peer = PortalStationPeer(peer_mac, wifi_mac, persist)
                else:
                    self._unix_wifi_peer = SoftAPPeer(peer_mac, persist, portal=profile == STICKS3_PORTAL_PROFILE)
                peer_fd = self._unix_wifi_peer.child.fileno()
                command.extend([
                    "-global", f"driver={SOFTAP_NIC},property={S3_WATCH_QOM_PROPERTY if profile == S3_WATCH_PROFILE else SOFTAP_QOM_PROPERTY},value=on",
                    "-nic", f"socket,fd={peer_fd},model={nic},mac={peer_mac},id=wifi0",
                ])
                if profile in {STICKS3_PORTAL_PROFILE, STICKS3_PROVISION_PROFILE}:
                    command.extend([
                        "-global", f"driver={SOFTAP_NIC},property={SOFTAP_PORTAL_QOM_PROPERTY},value=on",
                    ])
                if profile == STOPWATCH_PROVISION_PROFILE:
                    command.extend([
                        "-global", f"driver={SOFTAP_NIC},property={STOPWATCH_QOM_PROPERTY},value=on",
                    ])
                if profile == STICKS3_PROVISION_PROFILE:
                    command.extend([
                        "-global", f"driver={SOFTAP_NIC},property={SOFTAP_STATION_QOM_PROPERTY},value=on",
                    ])
            elif profile == STA_TIME_PROFILE:
                self._unix_wifi_peer = StationTimePeer(
                    wifi_mac, lambda receipt: atomic_write_json(self.sta_time_fixture_receipt, receipt),
                    withhold_ntp=self.network_config["withhold_ntp"],
                )
                peer_fd = self._unix_wifi_peer.child.fileno()
                command.extend(["-nic", f"socket,fd={peer_fd},model={nic},mac={wifi_mac},id=wifi0"])
            elif profile == REVIEW_STA_PROFILE:
                # The station MAC is the session's eFuse identity; the peer
                # answers only frames from it. No host IP backend exists.
                self._unix_wifi_peer = ReviewStaPeer(
                    wifi_mac, self.network_config,
                    lambda receipt: atomic_write_json(self.review_sta_receipt, receipt),
                )
                peer_fd = self._unix_wifi_peer.child.fileno()
                command.extend(["-nic", f"socket,fd={peer_fd},model={nic},mac={wifi_mac},id=wifi0"])
            else:
                command.extend([
                    "-nic",
                    qemu_user_netdev(
                        nic=nic,
                        policy=policy,
                        mac=wifi_mac,
                        guest_forwards=(
                            [
                                (
                                    "tcp:10.0.2.2:"
                                    f"{UNIFIED_HTTP_PORTS[profile]}"
                                    f"-cmd:{guestfwd_http_command}"
                                )
                            ]
                            if guestfwd_http_command is not None
                            else None
                        ),
                    ),
                ])
            if self.network_config.get("capture_pcap", False):
                self.network_pcap.unlink(missing_ok=True)
                self.network_pcap_summary.unlink(missing_ok=True)
                command.extend(qemu_pcap_options(self.network_pcap))
        if self.spec.efuse_driver != "none":
            command.extend(
                [
                    "-drive", f"if=none,id=efuse,file={efuse},format=raw",
                    "-global",
                    f"driver={self.spec.efuse_driver},property=drive,value=efuse",
                ]
            )
        # Keep the memory policy explicit: native-controller profiles request
        # `-m 0`, while other QEMU devices use their declared emulated PSRAM
        # size. The m5core2 machine resolves `-m 0` to its 8 MiB default, so
        # evidence reports the QOM-effective value separately. Board inventory
        # size is not a runtime-memory claim, and neither setting proves
        # physical cache/PSRAM timing.
        if self.spec.memory is not None or native_bt:
            command.extend(
                [
                    "-m",
                    "0" if native_bt else str(self.spec.memory),
                ]
            )
        env = os.environ.copy()
        # A Cardputer ADV expansion belongs to the session's wiring.
        env.pop(CARDPUTER_ADV_CAP_CC1101_ENV, None)
        env.update(self.spec.env)
        env.update(self.runtime_env)
        self._native_qemu_audio_environment(env)
        self._unit_audio_environment(env)
        self._qemu_storage_environment(env)
        # Never inherit another session's external wiring from the host shell.
        env.pop("M5_UNIT_CONFIG", None)
        if self.units:
            atomic_write_json(self.unit_config_path, {
                "schema_version": 1, "attachments": self.units,
            })
            env["M5_UNIT_CONFIG"] = str(self.unit_config_path)
        if monitor_fixture:
            apply_sticks3_monitor_environment(env)
        else:
            apply_qemu_wifi_environment(env, nic, self.network_config)
        if unified:
            env["M5SW_I2S_DMA_IRQ"] = "1"
            env["M5SW_I2S_PCM_FILE"] = str(self.speaker_pcm)
        if native_hci:
            env["M5_NATIVE_HCI_TRACE"] = "1"
        if profile == STACKCHAN_UNIFIED_PROFILE:
            env["M5SW_I2S_RX_PCM_FILE"] = str(self.microphone_source_pcm)
            env["M5SW_RMT_RX_FILE"] = str(self.rmt_source)
            env["M5SW_RMT_TX_FILE"] = str(self.rmt_capture)
            env["M5SW_RMT_TRACE"] = "1"
        if profile == STAMPLC_UNIFIED_PROFILE:
            env["M5SW_CAN_ECHO"] = "1"
            env["M5SW_RS485_ECHO"] = "1"
        if profile in {
            CORE2_UNIFIED_PROFILE,
            CORE2_NATIVE_VHCI_PROFILE,
            CORE2_NATIVE_HCI_PROFILE,
        }:
            env["M5SW_I2S_RX_PCM_FILE"] = str(self.microphone_source_pcm)
        if profile == NANOC6_HCI_BLE_PROFILE:
            env["M5SW_RMT_TX_FILE"] = str(self.rmt_capture)
            env["M5SW_RMT_TRACE"] = "1"
        if profile == NESSO_UNIFIED_PROFILE:
            env["M5SW_I2S_PCM_FILE"] = str(self.speaker_pcm)
            env["M5SW_RMT_TX_FILE"] = str(self.rmt_capture)
            env["M5SW_RMT_TRACE"] = "1"
            env["M5SW_SX1262_TRACE"] = "1"
        launch_command = command
        if isolated:
            sandbox_config: dict[str, Any] = {
                "policy": policy.evidence(),
            }
            control_tcp_ports = sorted(
                {
                    port
                    for port in (self.hci_port, self.gdb_port)
                    if port is not None
                }
            )
            if control_tcp_ports:
                sandbox_config["control"] = {
                    "tcp_ports": control_tcp_ports,
                }
            if policy.dns == "controlled":
                cname_records = (
                    self.network_config.get("cname_records", {})
                    if isinstance(
                        self.network_config.get("cname_records", {}),
                        dict,
                    )
                    else {}
                )
                dns_host_records = self.network_config.get("dns_host_records", {})
                dns_hosts = {
                    host: dns_host_records.get(host, "10.0.2.2")
                    for host in policy.allowed_hosts
                    if host not in cname_records
                }
                dns_domain_records = {
                    domain: ["10.0.2.2"]
                    for domain in policy.allowed_domains
                }
                sandbox_config["dns"] = {
                    "mode": "controlled",
                    "host": "127.0.0.1",
                    "port": 53,
                    "hosts": dns_hosts,
                    "domain_records": dns_domain_records,
                    "cname_records": cname_records,
                    "log": str(self.dns_fixture_log),
                }
            udp_fixture = self.network_config.get("udp_fixture")
            if udp_fixture:
                self.udp_fixture_log.unlink(missing_ok=True)
                sandbox_config["udp"] = udp_fixture
                sandbox_config["udp_log"] = str(self.udp_fixture_log)
            for key in STA_STREAM_PORTS:
                if key in self.network_config:
                    log = self.sta_stream_logs[key]
                    log.unlink(missing_ok=True)
                    sandbox_config[key] = {"fixture": self.network_config[key], "log": str(log)}
            http_profile = profile in UNIFIED_HTTP_PORTS
            if (
                http_profile and self.network_config.get("http_fixture", True)
                and (profile != GENERIC_WIFI_PROFILE or self.network_config.get("generic_http_fixture") is True)
                and (profile != CORE2_WIFI_PROFILE or self.network_config.get("core2_http_fixture") is True)
            ):
                http_body = UNIFIED_HTTP_BODIES.get(profile)
                http_port = UNIFIED_HTTP_PORTS.get(profile)
                if http_body is None or http_port is None:
                    raise ServiceError(
                        "http_fixture_failed",
                        f"no controlled HTTP port for profile {profile}",
                        500,
                    )
                http_fixture: dict[str, Any] = {
                    "port": http_port,
                    "body": http_body.decode(),
                    "log": str(self.http_fixture_log),
                }
                if policy.allowed_hosts:
                    http_fixture["allowed_hosts"] = list(
                        policy.allowed_hosts
                    )
                if policy.allowed_domains:
                    http_fixture["allowed_domains"] = list(
                        policy.allowed_domains
                    )
                sandbox_config["http"] = http_fixture
            if hci_gatt:
                assert ble_probe_command is not None
                sandbox_config["ble_probe"] = {
                    "command": ble_probe_command,
                    "log": str(self.hci_probe_log),
                    "ready_marker": "BLE_PROBE_READY",
                    "ready_timeout_seconds": 10,
                    "env": {
                        key: value
                        for key, value in ble_probe_env.items()
                        if key == "BLE_HCI_TRACE"
                    },
                }
            sandbox_config["isolation_evidence"] = str(
                self.network_isolation_path
            )
            sandbox_config["launch_id"] = uuid.uuid4().hex
            self.network_isolation_path.unlink(missing_ok=True)
            self.network_gateway_recovery_path.unlink(missing_ok=True)
            self.network_gateway_handoff_path.unlink(missing_ok=True)
            atomic_write_json(self.network_sandbox_config_path, sandbox_config)
            try:
                launch_command = build_sandbox_command(
                    command,
                    config_path=self.network_sandbox_config_path,
                )
            except NetworkPolicyError as error:
                raise ServiceError(
                    "network_isolation_unavailable",
                    str(error),
                    503,
                ) from error
            self._record_event(
                "network_sandbox_started",
                isolation=policy.isolation,
                egress=policy.egress,
                dns=policy.dns,
                allowed_domains=list(policy.allowed_domains),
            )
        stdout = self.stdout_path.open("wb")
        stderr = self.stderr_path.open("wb")
        try:
            self._check_cancelled()
            peer = self._unix_wifi_peer
            self._proc = subprocess.Popen(
                launch_command,
                cwd=ROOT,
                env=env,
                stdout=stdout,
                stderr=stderr,
                **({"pass_fds": (peer.child.fileno(),)} if peer is not None else {}),
            )
            if peer is not None:
                peer.child.close()
                peer.start()
            self._check_cancelled()
        finally:
            stdout.close()
            stderr.close()
        self.pid = self._proc.pid
        if policy.isolation == "namespace":
            self.process_start_token = namespace_supervisor_identity(self.pid)
        else:
            identity = inspect_process(self.pid)
            self.process_start_token = identity["start_token"] if identity["exists"] else None
        self._reattached_process = False
        self._persist_session()
        if native_vhci:
            self._launch_native_vhci_gdb()
        named_gateway = (policy.isolation == "namespace" and policy.egress == "allowlist"
                         and requires_external_gateway(policy.allowed_endpoints))

        def check_gateway_startup() -> None:
            self._check_cancelled()
            if self._proc.poll() is not None:
                self.interrupted = True
                raise ServiceError("gateway_supervisor_exited", "named gateway supervisor exited before QMP was ready", 503)

        with self._lock:
            try:
                # Booting frame/state requests may already own the connection.
                if self._qmp is None:
                    if named_gateway:
                        self._qmp = wait_qmp(self.qmp_path, timeout=QMP_START_TIMEOUT, before_attempt=check_gateway_startup)
                    else:
                        self._qmp = wait_qmp(self.qmp_path, timeout=QMP_START_TIMEOUT)
                self._check_cancelled()
            except RuntimeError as error:
                raise ServiceError(
                    "qmp_timeout",
                    f"QEMU QMP socket did not become ready: {error}",
                    504,
                ) from error
            self._qmp.sock.settimeout(QMP_COMMAND_TIMEOUT)
            if monitor_fixture:
                enabled = self.network_config["radio_enabled"]
                qom_path = configure_sticks3_monitor_radio(
                    self._qmp.cmd, enabled, raw=raw_monitor,
                )
                self._check_cancelled()
                self._record_event(
                    "wifi_monitor_fixture_verified",
                    fixture_sha256=self.network_config["fixture_sha256"],
                    radio_enabled=enabled,
                    host_backends=0,
                )
                self._qmp.cmd("cont")
                self.network_result = {**self.network_config, "status": "FIXTURE_READY"}
                if raw_monitor:
                    self.network_result["raw_qom_path"] = qom_path
        if self.program_transport == "uart-repl":
            from guest_console import GuestConsole

            self._console = GuestConsole(self.console_path, self.serial0)
            self._console.connect(timeout=5, cancelled=self._stop_event.is_set)
            self._check_cancelled()
            self._qmp_call("cont")
            self._record_event("program_console_connected", transport="uart-repl")
        self._verify_units_runtime()
        if profile == NANOC6_HCI_BLE_PROFILE:
            self._exercise_nanoc6_button()
        elif profile == NESSO_UNIFIED_PROFILE:
            self._exercise_nesso_unified()
        if profile == STACKCHAN_UNIFIED_PROFILE:
            self._apply_profile_qom(
                "UNIFIED_STACKCHAN_IMU_CONFIG_READY",
                STACKCHAN_UNIFIED_PROFILE,
                STACKCHAN_UNIFIED_QOM,
            )
        elif profile == STAMPLC_UNIFIED_PROFILE:
            self._apply_profile_qom(
                "UNIFIED_STAMPLC_IO_CONFIG_READY",
                STAMPLC_UNIFIED_PROFILE,
                STAMPLC_UNIFIED_QOM,
            )
        elif profile in {
            CORE2_UNIFIED_PROFILE,
            CORE2_NATIVE_VHCI_PROFILE,
            CORE2_NATIVE_HCI_PROFILE,
        }:
            self._apply_profile_qom(
                "UNIFIED_CORE2_IO_CONFIG_READY",
                str(profile),
                CORE2_UNIFIED_QOM,
                pause=False,
            )

    def _has_live_qmp_process(self) -> bool:
        if self._proc is not None:
            return self._proc.poll() is None
        return self._reattached_process and self._process_identity_matches()

    def _qmp_call(self, name: str, **arguments):
        with self._lock:
            if not self._has_live_qmp_process():
                raise ServiceError("session_not_running", "device process is not running", 409)
            if self._qmp is None:
                self._qmp = wait_qmp(self.qmp_path, timeout=5)
                self._qmp.sock.settimeout(QMP_COMMAND_TIMEOUT)
            try:
                self._qmp.sock.settimeout(QMP_COMMAND_TIMEOUT)
                return self._qmp.cmd(name, **arguments)
            except (OSError, RuntimeError) as error:
                if isinstance(error, QMPCommandError) and name == "qom-set" and str(arguments.get("path", "")).startswith("/machine/units/"):
                    # A real controller rejection (for example a full UART RX
                    # FIFO) is an input conflict. The QMP transport is healthy.
                    raise ServiceError("unit_input_rejected", str(error), 409) from error
                if isinstance(error, QMPCommandError) and name == "qom-set" and arguments.get("property") == STICKS3_RAW_RX_PROPERTY:
                    raise ServiceError("wifi_monitor_mpdu_rejected", str(error), 409) from error
                if (isinstance(error, QMPCommandError) and name == "qom-get"
                        and arguments.get("property") == STICKS3_RAW_TX_WINDOW_PROPERTY):
                    raise ServiceError("wifi_monitor_raw_window_unavailable", str(error), 409) from error
                try:
                    self._qmp.close()
                except OSError:
                    pass
                self._qmp = None
                timeout = isinstance(error, TimeoutError)
                raise ServiceError(
                    "qmp_timeout" if timeout else "qmp_error",
                    f"QMP command {'timed out' if timeout else 'failed'}: {error}",
                    504 if timeout else 503,
                ) from error

    def _qmp_execute(self, name: str, arguments: dict):
        """Execute a QMP command whose argument names collide with Python."""

        with self._lock:
            if not self._has_live_qmp_process():
                raise ServiceError(
                    "session_not_running",
                    "device process is not running",
                    409,
                )
            if self._qmp is None:
                self._qmp = wait_qmp(self.qmp_path, timeout=5)
                self._qmp.sock.settimeout(QMP_COMMAND_TIMEOUT)
            try:
                self._qmp.sock.settimeout(QMP_COMMAND_TIMEOUT)
                request = {
                    "execute": name,
                    "arguments": arguments,
                }
                self._qmp.sock.sendall(
                    (json.dumps(request) + "\n").encode()
                )
                while True:
                    reply = json.loads(self._qmp.readline())
                    if reply.get("event") == "SHUTDOWN":
                        self._qmp.last_shutdown_event = reply.get("data", {})
                    if "event" in reply:
                        continue
                    if "error" in reply:
                        raise RuntimeError(reply["error"])
                    return reply
            except (OSError, RuntimeError, ValueError) as error:
                try:
                    self._qmp.close()
                except OSError:
                    pass
                self._qmp = None
                raise ServiceError(
                    "qmp_error",
                    f"QMP command failed: {error}",
                    503,
                ) from error

    def require_serial_read(self) -> None:
        DeviceSession._require_runtime_permission(self, "serial.read")

    def wait_for_marker(self, marker: str, timeout: float) -> dict:
        deadline = time.time() + max(0.1, timeout)
        while time.time() < deadline:
            self._observe_guest_poweroff()
            self._check_cancelled()
            if self.serial0.exists() and marker in self.serial0.read_text(
                errors="replace"
            ):
                self._check_cancelled()
                self._record_event("serial_marker", marker=marker)
                return self.snapshot()
            if self._proc and self._proc.poll() is not None:
                raise ServiceError(
                    "session_exited",
                    f"device exited before marker {marker!r}",
                    409,
                )
            self._stop_event.wait(0.1)
        raise ServiceError(
            "ready_timeout",
            f"timed out waiting for serial marker {marker!r}",
            408,
        )

    def wait_ready(self, payload: dict) -> dict:
        """Wait for application-level serial and/or framebuffer readiness."""

        timeout = float(payload.get("timeout_seconds", 30))
        conditions = payload.get("ready", payload)
        if not isinstance(conditions, dict):
            raise ServiceError("invalid_ready", "ready must be an object", 400)
        serial_markers = conditions.get("serial_markers", [])
        if isinstance(serial_markers, str):
            serial_markers = [serial_markers]
        if not isinstance(serial_markers, list):
            raise ServiceError(
                "invalid_ready", "serial_markers must be a list", 400
            )
        frame_nonblank = bool(conditions.get("frame_nonblank", False))
        frame_min_bytes = int(conditions.get("frame_min_bytes", 1024))
        frame_min_nonblack = int(
            conditions.get("frame_min_nonblack_pixels", 16)
        )
        require_all = bool(conditions.get("require_all", True))
        if frame_nonblank and not self.spec.has_display:
            raise ServiceError(
                "display_not_available",
                "frame_nonblank was requested for a serial-only device",
                400,
            )
        if not serial_markers and not frame_nonblank:
            return self.snapshot()

        deadline = time.time() + max(0.1, timeout)
        found_markers: list[str] = []
        first_serial_at: str | None = None
        first_frame_at: str | None = None
        last_frame: dict | None = None
        while time.time() < deadline:
            self._observe_guest_poweroff()
            self._check_cancelled()
            if serial_markers:
                serial_text = (
                    self.serial0.read_text(errors="replace")
                    if self.serial0.exists()
                    else ""
                )
                for marker in serial_markers:
                    if marker in serial_text and marker not in found_markers:
                        found_markers.append(marker)
                        first_serial_at = first_serial_at or iso_now()
                        self._record_event("serial_marker", marker=marker)
            serial_ready = (
                not serial_markers
                or (
                    len(found_markers) == len(serial_markers)
                    if require_all
                    else bool(found_markers)
                )
            )
            frame_ready = False
            if frame_nonblank and (serial_ready or not serial_markers or not require_all):
                try:
                    last_frame = self.frame_metrics()
                    frame_ready = (
                        last_frame["png_bytes"] >= frame_min_bytes
                        and last_frame["nonblack_pixels"] >= frame_min_nonblack
                    )
                    if frame_ready and first_frame_at is None:
                        first_frame_at = iso_now()
                        self._record_event(
                            "frame_nonblank",
                            nonblack_pixels=last_frame["nonblack_pixels"],
                            png_bytes=last_frame["png_bytes"],
                        )
                except ServiceError:
                    frame_ready = False
            criteria = [
                criterion
                for criterion, matched in (
                    ("serial_marker", serial_ready),
                    ("frame_nonblank", frame_ready),
                )
                if criterion in conditions or (
                    criterion == "serial_marker" and serial_markers
                ) or (criterion == "frame_nonblank" and frame_nonblank)
                if matched
            ]
            ready = (
                serial_ready and (frame_ready or not frame_nonblank)
                if require_all
                else bool(criteria)
            )
            if ready:
                self._check_cancelled()
                self._record_event("application_ready", criteria=criteria)
                return {
                    **self.snapshot(),
                    "ready": True,
                    "ready_reason": criteria,
                    "serial_markers": found_markers,
                    "first_serial_at": first_serial_at,
                    "first_frame_at": first_frame_at,
                    "frame": (
                        {
                            key: value
                            for key, value in last_frame.items()
                            if key not in {"png", "captured_monotonic"}
                        }
                        if last_frame
                        else None
                    ),
                }
            if self._proc is not None and self._proc.poll() is not None:
                raise ServiceError(
                    "session_exited",
                    "device exited before application readiness",
                    409,
                )
            self._stop_event.wait(0.75)
        raise ServiceError(
            "ready_timeout",
            "application did not satisfy the requested readiness conditions",
            408,
            serial_markers=found_markers,
        )

    def serial_channels(self) -> list[dict]:
        """Advertise retained streams, without treating the console as UART0."""
        if not DeviceSession._runtime_permission_allowed(self, "serial.read"):
            return []
        profile = (self.network_config or {}).get("profile")
        console_transport = ("usb-serial-jtag" if profile in {
            NANOC6_HCI_BLE_PROFILE, NESSO_UNIFIED_PROFILE,
        } else "console")
        streams = [("console", console_transport, self.serial0)]
        uart0 = self.dir / UART0_SERIAL_LOG_NAME
        usb = self.dir / USB_SERIAL_JTAG_LOG_NAME
        has_uart0 = uart0.is_file()
        if has_uart0:
            streams.append(("uart0", "uart0", uart0))
        # A separate capture is advertised only once the launcher has created
        # its file. HCI profiles already use USB as their default console.
        has_separate_usb = console_transport != "usb-serial-jtag" and usb.is_file()
        if has_separate_usb:
            streams.append(("usb-serial-jtag", "usb-serial-jtag", usb))
        merged = (self.runtime == esp32sim.RUNTIME and not self.program_transport
                  and has_uart0 and has_separate_usb)
        cdc = self.dir / USB_CDC_LOG_NAME
        if cdc.is_file():
            streams.append(("usb-cdc", "usb-cdc", cdc))
        result = []
        for channel, transport, path in streams:
            try:
                size = path.stat().st_size
            except FileNotFoundError:
                size = 0
            item = {"channel": channel, "transport": transport, "bytes": size}
            if channel == "console" and merged:
                item["merged"] = True
            result.append(item)
        return result

    def serial_read(self, offset: int = 0, limit: int = 65536, *,
                    channel: str = "console", raw: bool = False) -> dict:
        DeviceSession._require_runtime_permission(self, "serial.read")
        paths = {"console": self.serial0, "usb-serial-jtag": self.dir / USB_SERIAL_JTAG_LOG_NAME,
                 "usb-cdc": self.dir / USB_CDC_LOG_NAME, "uart0": self.dir / UART0_SERIAL_LOG_NAME}
        if channel not in paths:
            raise ServiceError("invalid_serial_channel", "unknown serial channel", 400)
        if channel != "console" and not any(item["channel"] == channel for item in self.serial_channels()):
            name = {"uart0": "UART0", "usb-serial-jtag": "USB Serial/JTAG", "usb-cdc": "USB OTG CDC"}[channel]
            raise ServiceError("serial_channel_unavailable", f"separate {name} capture is unavailable", 409)
        path = paths[channel]
        limit = min(max(int(limit), 1), MAX_SERIAL_READ)
        with self._lock:
            serial_epoch = self._serial_epoch
            try:
                with path.open("rb") as stream:
                    size = stream.seek(0, os.SEEK_END)
                    offset = min(max(int(offset), 0), size)
                    stream.seek(offset)
                    chunk = stream.read(min(limit, size - offset))
            except FileNotFoundError:
                chunk = b""
        return {
            "session_id": self.id,
            "channel": channel,
            "offset": offset,
            "next_offset": offset + len(chunk),
            "data": chunk.decode("utf-8", errors="replace"),
            "bytes": len(chunk),
            "serial_epoch": serial_epoch,
            **({"data_base64": base64.b64encode(chunk).decode("ascii")} if raw else {}),
        }

    def _reset_serial_capture(self) -> None:
        """Truncate the console capture and invalidate readers of older bytes."""
        self._open_new_serial_capture().close()

    def _open_new_serial_capture(self) -> BinaryIO:
        with self._lock:
            # Save the epoch before truncating, independently of lifecycle
            # records. A restart between the two can only force a safe reread.
            epoch = self._serial_epoch + 1
            atomic_write_json(self._serial_epoch_path, epoch)
            self._serial_epoch = epoch
            return self.serial0.open("wb")

    def crash_diagnostics(
        self, elf_artifact_id: str | None = None, *, console_bytes: bytes | None = None,
        stderr_bytes: bytes | None = None, stream_bytes: dict[str, bytes] | None = None,
    ) -> dict:
        DeviceSession._require_runtime_permission(self, "serial.read")
        if elf_artifact_id is not None and not _is_sha256(elf_artifact_id):
            raise ServiceError("invalid_elf_artifact_id", "elf_artifact_id must be a SHA-256 artifact id", 400)
        artifact = self.service.artifacts.path(elf_artifact_id) if elf_artifact_id else None
        stderr_source, stderr = output_tail(self.stderr_path, stderr_bytes)
        chip_id = expected_chip_id(self.spec.soc)
        native_qemu = self.spec.service_kind == "qemu" and self.runtime == "qemu"
        expected_machine = EM_RISCV if chip_id == ESP32C6_CHIP_ID and native_qemu else EM_XTENSA
        core_dump_chip_id = chip_id if native_qemu and (
            (self.spec.id == "core2" and self.spec.backend == "qemu-esp32lx6" and chip_id == ESP32_CHIP_ID)
            or (self.spec.id == "cardputer-adv" and self.spec.backend == "qemu-esp32s3" and chip_id == ESP32S3_CHIP_ID)
            or (self.spec.backend == "qemu-esp32c6" and chip_id == ESP32C6_CHIP_ID)
        ) else None
        dump_has_qualified_task_layout = (
            core_dump_chip_id in {ESP32_CHIP_ID, ESP32S3_CHIP_ID}
            or (core_dump_chip_id == ESP32C6_CHIP_ID and self.spec.id == "nesso-n1")
        )
        task_core: list[bytes] = []
        capture_task_core = task_core.append if dump_has_qualified_task_layout and artifact is not None else None

        def decode_flash(prefix: str) -> dict:
            if not DeviceSession._runtime_permission_allowed(self, "flash.read"):
                return {"status": "unavailable", "reason": "flash_read_denied"}
            return decode_flash_task_contexts(
                self.virtual_flash, self.firmware_path, self.spec.flash_size, prefix,
                chip_id=ESP32S3_CHIP_ID, capture_task_core=capture_task_core,
            )

        console_source, observed = crash_console_observations(
            self.serial0, stderr, console_bytes, native_s3=(
                self.spec.service_kind == "qemu" and self.spec.backend == "qemu-esp32s3"
                and self.runtime in QEMU_QMP_RUNTIMES
            ), esp32sim_core2=self.runtime == esp32sim.RUNTIME and self.spec.id == "core2",
            core_dump_chip_id=core_dump_chip_id,
            capture_task_core=capture_task_core,
            decode_flash_dump=decode_flash if core_dump_chip_id == ESP32S3_CHIP_ID else None,
        )
        # A USB Serial/JTAG board can print the same ROM banner on UART0 and on
        # USB. serial0 stays the merged console stream existing consumers read,
        # but boot counts come from the per-source logs so one mirrored boot is
        # not evidence of a second boot.
        stream_sources: dict[str, dict] = {"console": console_source}
        boot_inputs: list[tuple[str, Path, bytes | None]] = []
        uart0_path = self.dir / UART0_SERIAL_LOG_NAME
        uart0_captured = (stream_bytes or {}).get("uart0")
        uart0_present = uart0_captured is not None
        if not uart0_present:
            try:
                uart0_present = uart0_path.stat().st_size > 0
            except OSError:
                uart0_present = False
        boot_inputs.append(
            ("uart0", uart0_path, uart0_captured) if uart0_present
            else ("console", self.serial0, console_bytes)
        )
        usb_path = self.dir / USB_SERIAL_JTAG_LOG_NAME
        usb_captured = (stream_bytes or {}).get("usb_serial_jtag")
        usb_present = usb_captured is not None
        if not usb_present:
            try:
                usb_present = usb_path.stat().st_size > 0
            except OSError:
                usb_present = False
        if usb_present:
            boot_inputs.append(("usb_serial_jtag", usb_path, usb_captured))
        if len(boot_inputs) > 1:
            per_source: list[tuple[str, dict]] = []
            for name, path, captured in boot_inputs:
                source, stream_observed = crash_console_observations(
                    path, "", captured, native_s3=False, esp32sim_core2=False,
                    core_dump_chip_id=None, capture_task_core=None, decode_flash_dump=None,
                )
                stream_sources[name] = source
                per_source.append((name, stream_observed))
            boot_merged = merge_stream_observations(per_source)
            observed["boot"] = boot_merged["boot"]
            observed["boot_by_source"] = boot_merged["boot_by_source"]
            observed["panic_count"] = boot_merged["panic_count"]
            observed["task_watchdog_reports"] = boot_merged["task_watchdog_reports"]
        else:
            name = boot_inputs[0][0]
            observed["boot_by_source"] = {name: {
                "rom_banners": observed["boot"]["rom_banners"],
                "idf_banners": observed["boot"]["idf_banners"],
                "reboot_requests": observed["boot"]["reboot_requests"],
                "reset_reports": len(observed["boot"]["reset_reports"]),
            }}
        panic = observed["panic"] or {}
        reported = panic.get("elf_sha256_prefix")
        data = None
        if artifact is not None and reported:
            try:
                path = self.firmware_path
                if not path.is_file() and self.firmware_source == "uploaded":
                    path = self.service.firmware.path(self.firmware_id)
                payload = path.read_bytes()
                if hashlib.sha256(payload).hexdigest() == self.firmware_sha:
                    data = payload
            except (OSError, ServiceError):
                pass
        try:
            elf = identify_crash_elf(
                reported, data, self.spec.flash_size, chip_id,
                artifact, elf_artifact_id,
            )
        except OSError:
            elf = {"status": "artifact_unavailable", "reported_sha256_prefix": reported,
                   "artifact_sha256": elf_artifact_id, "expected_sha256": None,
                   "symbolization_eligible": False}
        decoded = observed["core_dump"].get("decoding") or {}
        if task_core and elf["symbolization_eligible"] and elf_artifact_id.startswith(decoded["dump_elf_sha256_prefix"]):
            annotate_task_metadata(decoded, task_core[0], artifact, machine=expected_machine)
        boot = observed["boot"]
        if (
            panic or observed["task_watchdog_reports"] or observed["backend_observations"]
            or observed["core_dump"]["status"] != "not_observed"
            or max(boot["rom_banners"], boot["idf_banners"], len(boot["reset_reports"])) > 1
            or boot["reboot_requests"]
            or any("WDT" in item["reason"].upper() for item in boot["reset_reports"])
        ):
            status = "observed"
        elif any(source["status"] == "available" for source in stream_sources.values()):
            status = "no_evidence"
        else:
            status = "observation_unavailable"
        symbols = crash_function_symbols(
            observed, artifact if elf["symbolization_eligible"] else None,
            expected_machine=expected_machine, artifact_sha256=elf_artifact_id,
        )
        return {
            "schema_version": 1,
            "session_id": self.id,
            "firmware_sha256": self.firmware_sha,
            "device_id": self.spec.id,
            "runtime": self.runtime,
            "status": status,
            "sources": {**stream_sources, "runtime_stderr": stderr_source},
            **observed,
            "elf": elf,
            "symbols": symbols,
        }

    def live_cpu_pcs(self) -> dict:
        DeviceSession._require_runtime_permission(self, "serial.read")
        if self.spec.service_kind != "qemu" or self.runtime not in QEMU_QMP_RUNTIMES:
            raise ServiceError("cpu_pc_not_supported", "live PC sampling requires native QEMU", 409)
        with self._lock:
            if self.state != "running" or self._stop_event.is_set():
                raise ServiceError("session_not_running", "device process is not running", 409)
            # Only the plain, board-selected native C6 path is admitted here.
            native_c6 = (
                self.runtime == "qemu" and self.spec.backend == "qemu-esp32c6"
                and self.spec.machine == "esp32c6"
            )
            sample = qmp_cpu_pc_sample(self._qmp_call, native_c6=native_c6)
            if self._stop_event.is_set():
                raise ServiceError("session_not_running", "device process is stopping", 409)
            return {
                "schema_version": 1, "session_id": self.id, "device_id": self.spec.id,
                "firmware_sha256": self.firmware_sha, "runtime": self.runtime,
                "sampled_at": iso_now(), **sample,
            }

    def _program_identity(self) -> dict:
        return {"session_id": self.id, "device_id": self.spec.id,
                "firmware_sha256": self.firmware_sha, "runtime": self.runtime,
                "pid": self.pid, "process_start_token": self.process_start_token,
                "worker_generation": self.worker_generation}

    def program_capabilities(self) -> dict:
        """Resolve this live guest's evidence, never caller or historical claims."""
        identity = self._program_identity()
        record = getattr(self, "_program_capabilities", {})
        process = getattr(self, "_proc", None)
        if (self.state == "running" and self.program_transport == "uart-repl"
                and (process is None or process.poll() is None)
                and type(identity["pid"]) is int and identity["pid"] > 0
                and isinstance(identity["process_start_token"], str) and identity["process_start_token"]
                and record.get("identity") == identity):
            if main_loader_verified(record):
                return json.loads(json.dumps(record))
            if record.get("status") == "unsupported" and record.get("mpy_entrypoint") is False:
                return json.loads(json.dumps(record))
        return {"schema_version": 1, "status": "unknown", "mpy_entrypoint": False, "identity": identity,
                "reason": record.get("reason", "live-loader-evidence-unavailable")}

    def _invalidate_program_loader(self, reason: str) -> None:
        was_verified = main_loader_verified(getattr(self, "_program_capabilities", None))
        self._program_capabilities = {"schema_version": 1, "status": "unknown", "mpy_entrypoint": False, "reason": reason}
        if was_verified:
            self._record_event("program_loader_invalidated", reason=reason)
            self._persist_session()

    @contextmanager
    def program_admission(self):
        """Keep a known loader revocation from racing a Preview intent write."""
        with self._lock:
            yield self.program_capabilities()

    def _check_program_loader_restoration(self, program: dict | None, console, *, prompt_confirmed: bool = False) -> bool:
        if not program or program.get("entrypoint") != "main.mpy":
            return True
        scanner = getattr(self, "_program_scanner", None)
        if scanner is None or scanner.execution_id != program["execution_id"]:
            scanner = ExecutionStateScanner(program["execution_id"], program.get("serial_offset", 0))
        end = console.offset()
        while scanner.cursor < end:
            scanner.scan(console)
        # LOAD is only an import request. Once a fresh raw prompt confirms the
        # binary has stopped, only DONE/ERROR positively prove wrapper cleanup.
        # An actively running import has no terminal marker yet and keeps its
        # proof; cancellation before LOAD never changed the importer owner.
        missing_terminal = prompt_confirmed and scanner.load_requested and scanner.state not in {"completed", "failed"}
        if not scanner.restore_failed and not missing_terminal:
            return True
        with self._lock:
            self._invalidate_program_loader("binary-repl-owner-restoration-unconfirmed")
            program.update(loader_restore_failed=True, owner_restored=False,
                           execution_phase="owner-unconfirmed", state="unknown",
                           error={"code": "program_main_loader_restore_failed", "message": "Binary execution did not confirm its original REPL owner"})
            atomic_write_json(self.dir / "programs" / f"{program['execution_id']}.json", program)
            if self._program is program:
                self._persist_program()
        return False

    def _probe_program_loader(self) -> None:
        """Probe only our inert bootstrap, before public Run becomes available."""
        self._check_cancelled()
        if self._console is None or not self._program_lock.acquire(blocking=False):
            raise UIFlowRuntimeError("program_loader_probe_unavailable", "bootstrap console ownership is unavailable")
        try:
            timeout = min(20.0, self.ready_timeout)
            if self.runtime == esp32sim.RUNTIME and self.spec.id == "corematrix":
                from micropython_repl import RawREPL

                # This board's bytecode loader canary times out after source
                # transfer. Admit source only after a complete guest exchange.
                nonce = uuid.uuid4().hex
                client = RawREPL(self._console, timeout=timeout, cancelled=self._stop_event.is_set)
                client.synchronize()
                response = client.execute(f"print({nonce!r})")
                if response["stdout"].strip() != nonce.encode():
                    raise UIFlowRuntimeError("program_source_probe_unconfirmed", "guest did not return the source probe nonce")
                record = {"schema_version": 1, "status": "unsupported", "mpy_entrypoint": False,
                          "reason": "source-only-bootstrap", "probe": {"owner_restored": True, "nonce": nonce}}
            else:
                record = probe_main_loader(self._console, timeout=timeout, cancelled=self._stop_event.is_set)
            self._check_cancelled()
            if (not isinstance(record, dict) or record.get("status") not in {"verified", "unsupported"}
                    or record.get("probe", {}).get("owner_restored") is not True
                    or record.get("status") == "verified" and not main_loader_verified(record)):
                raise UIFlowRuntimeError("program_loader_probe_unconfirmed", "guest loader proof or owner restoration is incomplete")
            self._program_capabilities = {**record, "identity": self._program_identity(), "observed_at": iso_now()}
            atomic_write_json(self.dir / "program-capabilities.json", self._program_capabilities)
            self._record_event("program_loader_observed", capabilities=self._program_capabilities)
        finally:
            self._program_lock.release()

    def _persist_program(self) -> None:
        if self._stop_purge:
            return
        atomic_write_json(self.program_path, self._program)
        atomic_write_json(self.dir / "programs" / f"{self._program['execution_id']}.json", self._program)

    def program_status(self) -> dict:
        from guest_console import GuestConsoleError

        DeviceSession._require_runtime_permission(self, "program.read")
        with self._lock:
            program = getattr(self, "_program", None)
            if program is not None and not program.get("cancel_requested") and program["state"] in {"running", "submitting", "unknown"}:
                console = getattr(self, "_console", None)
                if self.state != "running" or console is None:
                    program.update(state="unknown", error={"code": "program_runtime_unverified"})
                    self._persist_program()
                else:
                    scanner = getattr(self, "_program_scanner", None)
                    if scanner is None or scanner.execution_id != program["execution_id"]:
                        scanner = ExecutionStateScanner(program["execution_id"], program.get("serial_offset", 0))
                        self._program_scanner = scanner
                    try:
                        state = scanner.scan(console)
                        if scanner.restore_failed:
                            self._check_program_loader_restoration(program, console)
                            state = None
                        elif program.get("entrypoint") == "main.mpy" and state in {"completed", "failed"}:
                            program.update(owner_restored=True, execution_phase="import-returned" if state == "completed" else "load-or-execute-failed")
                        if state == "running" and program.get("output_gap_possible"):
                            state = "unknown"
                        if state not in {"completed", "failed"}:
                            console.check_alive()
                    except GuestConsoleError as error:
                        state = None
                        program.update(state="unknown", observed_at=iso_now(),
                                       error={"code": error.code, "message": error.message})
                        self._persist_program()
                    if state and state != program["state"]:
                        program.update(state=state, observed_at=iso_now())
                        program.pop("error", None)
                        self._persist_program()
            return {"session_id": self.id, "program_transport": self.program_transport,
                    "program_capabilities": self.program_capabilities(),
                    "program": json.loads(json.dumps(program)),
                    "history_error": self._program_restore_error}

    def run_program(self, payload: dict) -> dict:
        """Run one source checkpoint in the existing MicroPython VM over UART."""
        self.require_management_handle()
        return self._run_program(payload)

    def require_management_handle(self, handle=None) -> None:
        """Trusted internal capability; HTTP must never deserialize a handle."""
        if getattr(self, "management_binding", None) is not None and handle is not self._management_handle:
            raise ServiceError("session_managed_by_preview", "session mutations are managed by its Preview", 409)

    def run_revision(self, revision_id: str, *, execution_id: str, expected_execution_id: str | None,
                     timeout_seconds: float = 120, cancelled=None, on_synchronized=None,
                     management_handle=None) -> dict:
        """Run an existing immutable package using a caller-reserved execution ID."""
        self.require_management_handle(management_handle)
        if not isinstance(execution_id, str) or re.fullmatch(r"[0-9a-f]{32}", execution_id) is None:
            raise ServiceError("invalid_program", "execution_id must be a reserved lowercase UUID hex", 400)
        return self._run_program({"revision_id": revision_id, "expected_execution_id": expected_execution_id,
                                  "timeout_seconds": timeout_seconds}, reserved_execution_id=execution_id,
                                 cancelled=cancelled, on_synchronized=on_synchronized)

    def _run_program(self, payload: dict, *, reserved_execution_id=None, cancelled=None, on_synchronized=None) -> dict:
        from guest_console import GuestConsoleError

        cancellation_seen = False

        def run_cancelled():
            nonlocal cancellation_seen
            if cancelled is not None and cancelled():
                cancellation_seen = True
            return cancellation_seen

        def transport_cancelled():
            return self._stop_event.is_set() or run_cancelled()

        if not isinstance(payload, dict) or sum(key in payload for key in ("source", "files", "revision_id")) != 1:
            raise ServiceError("invalid_program", "exactly one of source, files or revision_id is required", 400)
        reference = "revision_id" in payload
        package = reference or "files" in payload
        allowed = ({"revision_id", "expected_execution_id", "timeout_seconds"} if reference else
                   {"files", "entrypoint", "source_kind", "expected_execution_id", "timeout_seconds"} if package else
                   {"source", "expected_execution_id", "timeout_seconds"})
        if set(payload) - allowed or "expected_execution_id" not in payload:
            raise ServiceError("invalid_program", "invalid program fields or missing expected_execution_id", 400)
        if reference and (not isinstance(payload["revision_id"], str)
                          or re.fullmatch(r"[0-9a-f]{64}", payload["revision_id"]) is None):
            raise ServiceError("invalid_program", "revision_id must be a lowercase SHA256 package ID", 400)
        if not package and not isinstance(payload["source"], str):
            raise ServiceError("invalid_program", "source must be a UTF-8 string", 400)
        source = "" if package else payload["source"]
        try:
            source_size = len(source.encode("utf-8"))
        except UnicodeEncodeError as error:
            raise ServiceError("invalid_program", "source must be valid UTF-8", 400) from error
        if source_size > 65536:
            raise ServiceError("program_too_large", "live source execution is limited to 64 KiB", 413)
        timeout = payload.get("timeout_seconds", 120 if package else 10)
        maximum_timeout = 120 if package else 30
        if type(timeout) not in {int, float} or not 1 <= timeout <= maximum_timeout:
            raise ServiceError("invalid_program", f"timeout_seconds must be between 1 and {maximum_timeout}", 400)
        acl_entrypoint = (
            None
            if reference
            else payload.get("entrypoint", "main.py")
            if package
            else "main.py"
        )
        acl_policy_id = (
            DeviceSession._require_runtime_operation(
                self,
                "program.execute",
            )
            if reference
            else DeviceSession._require_runtime_permission(
                self,
                "program.execute",
                entrypoint=acl_entrypoint,
            )
        )
        if package and not reference:
            try:
                if acl_entrypoint == "main.mpy":
                    # Known rejection precedes package publication or interruption.
                    _require_live_package_entrypoint(
                        payload,
                        self.program_capabilities(),
                    )
                _, _, inline_package_files = program_package_snapshot(
                    {
                        key: payload[key]
                        for key in ("files", "entrypoint", "source_kind")
                        if key in payload
                    }
                )
                if acl_entrypoint == "main.mpy":
                    _validate_checkpoint_bytecode(inline_package_files)
                    validate_mpy(inline_package_files, self.program_capabilities())
            except (ProgramPackageError, UIFlowRuntimeError) as error:
                raise ServiceError(
                    error.code,
                    error.message,
                    getattr(error, "status", 409),
                ) from error
            for path in sorted(inline_package_files):
                DeviceSession._require_runtime_permission(
                    self,
                    "filesystem.write",
                    path=path,
                )
        if not self._program_lock.acquire(blocking=False):
            raise ServiceError("program_busy", "a program transfer already owns this console", 409)
        try:
            if transport_cancelled():
                raise ServiceError("program_cancelled", "session is stopping or stopped", 409)
            if self.state != "running" or self.program_transport != "uart-repl" or self._console is None:
                raise ServiceError("program_transport_unavailable", "a running uart-repl session is required", 409)
            if self._program_restore_error:
                raise ServiceError("program_history_unavailable", self._program_restore_error, 409)
            current_id = self._program["execution_id"] if self._program else None
            if payload["expected_execution_id"] != current_id:
                raise ServiceError("program_generation_conflict", "expected_execution_id is stale", 409)
            if reserved_execution_id is not None and (self.dir / "programs" / f"{reserved_execution_id}.json").exists():
                raise ServiceError("program_execution_conflict", "reserved execution_id already exists; observe it instead of resubmitting", 409,
                                   execution_id=reserved_execution_id)
            try:
                if reference:
                    revision = self.service.program_packages.get(
                        payload["revision_id"]
                    )
                    _require_live_package_entrypoint(
                        revision,
                        self.program_capabilities(),
                    )
                    package_files = self.service.program_packages.read_files(
                        payload["revision_id"]
                    )
                    _validate_checkpoint_bytecode(package_files)
                    if revision["entrypoint"] == "main.mpy":
                        validate_mpy(package_files, self.program_capabilities())
                    acl_policy_id = DeviceSession._require_runtime_permission(
                        self,
                        "program.execute",
                        entrypoint=revision["entrypoint"],
                    )
                    for path in sorted(package_files):
                        DeviceSession._require_runtime_permission(
                            self,
                            "filesystem.write",
                            path=path,
                        )
                elif package:
                    revision = self.service.program_packages.create({key: payload[key] for key in ("files", "entrypoint", "source_kind") if key in payload})
                    package_files = self.service.program_packages.read_files(revision["revision_id"])
                else:
                    revision = self.service.program_revisions.create({"files": {"main.py": source}})
            except (RevisionError, ProgramPackageError, UIFlowRuntimeError) as error:
                raise ServiceError(error.code, error.message, getattr(error, "status", 409)) from error
            if len(list((self.dir / "programs").glob("*.json"))) >= 256:
                raise ServiceError("program_quota_exceeded", "this session retains at most 256 executions", 429)
            execution_id = reserved_execution_id or uuid.uuid4().hex
            with self._lock:
                # Revision storage may block while stop closes the transport.
                # Re-admit after that work and retain the exact console owner.
                if transport_cancelled():
                    raise ServiceError("program_cancelled", "session is stopping or stopped", 409)
                console = self._console
                if self.state != "running" or console is None:
                    raise ServiceError("program_transport_unavailable", "a running uart-repl session is required", 409)
                if package and revision["entrypoint"] == "main.mpy":
                    _require_live_package_entrypoint(revision, self.program_capabilities())
                previous = self._program
                if self._program and self._program["state"] in {"running", "unknown"}:
                    self._program.update(state="interrupt-requested", interruption_confirmed=False)
                    self._persist_program()
                self._program = {
                    "execution_id": execution_id, "revision_id": revision["revision_id"],
                    "source_sha256": revision["source_sha256"], "source_bytes": len(source.encode("utf-8")),
                    "state": "submitting", "submitted_at": iso_now(),
                    "firmware_sha256": self.firmware_sha, "pid": self.pid,
                    "execution_mode": "same-guest-uart-repl", "cleanup_mode": "interrupt-only",
                    "serial_offset": console.offset(),
                    "runtime_acl_policy_id": acl_policy_id,
                }
                if package:
                    self._program.update(source_kind="uiflow2-package", entrypoint=revision["entrypoint"],
                                         source_bytes=len(package_files[revision["entrypoint"]]),
                                         total_file_bytes=revision["total_file_bytes"], file_count=len(package_files))
                    if revision["entrypoint"] == "main.mpy":
                        self._program.update(loader_capabilities=self.program_capabilities(),
                                             execution_phase="preparing", application_started=None, application_ready=None)
                if reserved_execution_id is not None and previous is not None:
                    self._program["replaces_execution_id"] = previous["execution_id"]
                self._preview_frames.invalidate()
                self._persist_program()
                self._record_event("program_submitted", **self._program)

            synchronization_notified = False

            def synchronized():
                nonlocal synchronization_notified
                if transport_cancelled():
                    raise UIFlowRuntimeError("program_cancelled", "session is stopping")
                if previous and not self._check_program_loader_restoration(previous, console, prompt_confirmed=True):
                    self._record_event("program_previous_owner_unconfirmed", execution_id=previous["execution_id"])
                if previous and previous["state"] == "interrupt-requested":
                    with self._lock:
                        if transport_cancelled():
                            raise UIFlowRuntimeError("program_cancelled", "session is stopping")
                        previous.update(state="interrupted", interruption_confirmed=True, interrupted_at=iso_now())
                        atomic_write_json(self.dir / "programs" / f"{previous['execution_id']}.json", previous)
                if not synchronization_notified and on_synchronized is not None:
                    synchronization_notified = True
                    on_synchronized()

            def package_progress(values):
                with self._lock:
                    if self._stop_purge:
                        raise UIFlowRuntimeError("program_cancelled", "session was purged")
                    deployment = self._program.setdefault("deployment", {})
                    deployment.update(values)
                    deployment.setdefault("events", []).append({**values, "observed_at": iso_now()})
                    self._persist_program()
                    if transport_cancelled():
                        raise UIFlowRuntimeError("program_cancelled", "session is stopping")

            try:
                execution_timeout = float(timeout)
                if package:
                    package_started = time.monotonic()
                    deployment = deploy_package(console, package_files, revision, timeout=execution_timeout,
                                                cancelled=transport_cancelled, on_synchronized=synchronized,
                                                on_progress=package_progress,
                                                **({"loader_capabilities": self.program_capabilities()} if revision["entrypoint"] == "main.mpy" else {}))
                    execution_timeout -= time.monotonic() - package_started
                    if execution_timeout <= 0:
                        raise UIFlowRuntimeError("program_timeout", "package deployment used its execution acknowledgement budget")
                if package and revision["entrypoint"] == "main.mpy":
                    result = run_mpy(console, execution_id, package_path=deployment["package_path"],
                                     entrypoint_sha256=hashlib.sha256(package_files["main.mpy"]).hexdigest(),
                                     loader_capabilities=self.program_capabilities(), timeout=execution_timeout,
                                     cancelled=transport_cancelled, on_synchronized=synchronized)
                else:
                    result = run_source(console, source, execution_id,
                                        timeout=execution_timeout, cancelled=transport_cancelled,
                                        on_synchronized=synchronized,
                                        **({"source_path": "main.py"} if package else {}))
            except (GuestConsoleError, UIFlowRuntimeError) as error:
                with self._lock:
                    if error.code == "program_main_loader_restore_failed":
                        self._invalidate_program_loader("binary-repl-owner-restoration-unconfirmed")
                    if self._stop_purge:
                        raise ServiceError("program_cancelled", "session was purged", 409,
                                           execution_id=execution_id) from error
                    if previous and previous["state"] == "interrupt-requested":
                        previous.update(state="unknown", interruption_confirmed=False)
                        atomic_write_json(self.dir / "programs" / f"{previous['execution_id']}.json", previous)
                    known_package_failure = package and error.code in {
                        "program_mpy_invalid", "program_mpy_incompatible", "program_mpy_native_unsupported",
                        "program_mpy_capability_unknown", "program_package_integrity", "program_package_guest_quota",
                        "program_package_no_space", "program_package_short_write", "program_rpc_failed",
                    }
                    token_cancelled = run_cancelled()
                    self._program.update(state="cancelled" if self._stop_event.is_set() else "interrupt-requested" if token_cancelled else "failed" if known_package_failure else "unknown",
                                         error={"code": error.code, "message": error.message})
                    if token_cancelled:
                        self._program.update(cancel_requested=True, interruption_confirmed=False)
                    self._persist_program()
                    self._record_event("program_unconfirmed", execution_id=execution_id, code=error.code)
                raise ServiceError("program_cancelled" if token_cancelled else error.code, error.message,
                                   409 if self._stop_event.is_set() or token_cancelled or known_package_failure else 504,
                                   execution_id=execution_id) from error
            with self._lock:
                if self._stop_purge:
                    raise ServiceError("program_cancelled", "session was purged", 409,
                                       execution_id=execution_id)
                if self._stop_event.is_set():
                    result["state"] = "cancelled"
                elif run_cancelled():
                    self._program.update(state="interrupt-requested", cancel_requested=True, interruption_confirmed=False,
                                         error={"code": "program_cancelled", "message": "Run cancellation requested; guest interruption is unconfirmed"})
                    self._persist_program()
                    self._record_event("program_unconfirmed", execution_id=execution_id, code="program_cancelled")
                    raise ServiceError("program_cancelled", "Run cancellation requested; guest interruption is unconfirmed", 409,
                                       execution_id=execution_id)
                self._program.update(result, observed_at=iso_now())
                self._persist_program()
                self._record_event("program_observed", execution_id=execution_id, program_state=result["state"])
            return self.program_status()
        finally:
            self._program_lock.release()

    def interrupt_program(self, *, expected_execution_id: str | None, timeout_seconds: float = 10,
                          management_handle=None) -> dict:
        """Independently confirm raw REPL after a cancelled/unknown transaction."""
        from guest_console import GuestConsoleError

        self.require_management_handle(management_handle)
        acl_policy_id = DeviceSession._require_runtime_permission(
            self,
            "program.interrupt",
            entrypoint="main.py",
        )
        if type(timeout_seconds) not in {int, float} or not 1 <= timeout_seconds <= 120:
            raise ServiceError("invalid_program", "timeout_seconds must be between 1 and 120", 400)
        if not self._program_lock.acquire(blocking=False):
            raise ServiceError("program_busy", "a program transfer already owns this console", 409)
        try:
            with self._lock:
                if self._stop_event.is_set():
                    raise ServiceError("program_cancelled", "session is stopping or stopped", 409)
                current_id = self._program["execution_id"] if self._program else None
                if current_id != expected_execution_id:
                    raise ServiceError("program_generation_conflict", "expected_execution_id is stale", 409)
                console = self._console
                if self.state != "running" or self.program_transport != "uart-repl" or console is None:
                    raise ServiceError("program_transport_unavailable", "a running uart-repl session is required", 409)
                self._preview_frames.invalidate()
                if self._program:
                    self._program.update(state="interrupt-requested", cancel_requested=True, interruption_confirmed=False)
                    self._persist_program()
            try:
                receipt = synchronize_raw_repl(console, timeout=float(timeout_seconds), cancelled=self._stop_event.is_set)
                if not self._check_program_loader_restoration(self._program, console, prompt_confirmed=True):
                    receipt["owner_restored"] = False
            except (GuestConsoleError, UIFlowRuntimeError) as error:
                with self._lock:
                    if not self._stop_purge and self._program:
                        self._program.update(state="cancelled" if self._stop_event.is_set() else "unknown", interruption_confirmed=False,
                                             error={"code": error.code, "message": error.message})
                        self._persist_program()
                raise ServiceError(error.code, error.message, 409 if self._stop_event.is_set() else 504,
                                   execution_id=expected_execution_id) from error
            with self._lock:
                if self._stop_purge or self._stop_event.is_set():
                    raise ServiceError("program_cancelled", "session is stopping or stopped", 409, execution_id=expected_execution_id)
                if self._program:
                    self._program.update(state="interrupted", interruption_confirmed=True, interrupted_at=iso_now(), interrupt_ack=receipt)
                    if receipt.get("owner_restored") is not False:
                        self._program.pop("error", None)
                    self._persist_program()
                previous_id = self._program.get("replaces_execution_id") if self._program else None
                if previous_id:
                    try:
                        if not isinstance(previous_id, str) or re.fullmatch(r"[0-9a-f]{32}", previous_id) is None:
                            raise ValueError("invalid prior execution identity")
                        previous_path = self.dir / "programs" / f"{previous_id}.json"
                        previous = json.loads(previous_path.read_text())
                        if not isinstance(previous, dict) or previous.get("execution_id") != previous_id:
                            raise ValueError("invalid prior execution record")
                    except (OSError, UnicodeError, ValueError):
                        self._record_event("program_previous_history_unavailable", execution_id=expected_execution_id)
                    else:
                        if previous.get("state") in {"running", "submitting", "unknown", "interrupt-requested"}:
                            previous.update(state="interrupted", interruption_confirmed=True, interrupted_at=iso_now())
                            atomic_write_json(previous_path, previous)
                self._record_event(
                    "program_interrupted",
                    execution_id=expected_execution_id,
                    runtime_acl_policy_id=acl_policy_id,
                )
            return {**self.program_status(), "interrupt_ack": receipt}
        finally:
            self._program_lock.release()

    def _frame_generation(self) -> tuple:
        with self._lock:
            return (self.state, self._stop_event.is_set(), self.pid,
                    self.process_start_token, self._frame_epoch,
                    self._proc.poll() if self._proc is not None else None,
                    self._program.get("execution_id") if self._program else None)

    def preview_frame(self, max_age_ms: int) -> dict:
        """Opt-in shared sample. Ordinary frame/evidence captures remain fresh."""
        if self.spec.service_kind == "tab5" or self.runtime in {"tab5", "network"}:
            raise ServiceError("frame_preview_not_available", "shared preview capture is currently admitted for QEMU runtimes only; omit max_age_ms for the existing backend capture", 409)
        generation = self._frame_generation()
        if generation[1] and generation[0] not in {"stopped", "failed"}:
            raise ServiceError("session_stopping", "session is stopping; wait for retained history", 409)

        def capture():
            metrics = self.frame_metrics(analyze=False)
            return CaptureResult(
                png=metrics["png"], width=metrics["width"], height=metrics["height"],
                source=metrics.get("source", "live"), captured_at=metrics.get("captured_at"),
                captured_monotonic=metrics.get("captured_monotonic"),
                execution_id=metrics.get("execution_id"), revision_id=metrics.get("revision_id"),
                program_state=metrics.get("program_state"),
                presentation=FramePresentation.from_dict(metrics.get("presentation")),
            )

        try:
            sample = self._preview_frames.get(
                capture, generation=generation, max_age_ms=max_age_ms,
                is_current=lambda value: self._frame_generation() == value,
            )
        except FrameGenerationChanged as error:
            raise ServiceError("frame_generation_changed", "session changed during frame capture; request its current frame", 409) from error
        return sample.as_dict()

    def _frame_program_context(self) -> dict:
        # This labels the execution current during capture, not application
        # readiness or an atomic snapshot with separately sampled Unit state.
        program = self._program or {}
        return {"execution_id": program.get("execution_id"),
                "revision_id": program.get("revision_id"),
                "program_state": program.get("state")}

    def _frame_presentation(self) -> FramePresentation:
        # Discover once per process. Old runtimes and non-SPI displays have no
        # observer; their raw captures remain available with unknown orientation.
        identity = (self.pid, self.process_start_token)
        if getattr(self, "_frame_panel_identity", None) != identity:
            panel_path = None
            listing = self._qmp_call("qom-list", path="/machine/unattached").get("return", [])
            panels = [entry for entry in listing if entry.get("type") == "child<m5.spi-panel>"]
            paths = ["/machine/unattached/" + entry["name"] for entry in panels]
            if not panels:
                children = self._qmp_call("qom-list", path="/machine").get("return", [])
                paths = ["/machine/" + entry["name"] for entry in children
                         if entry.get("type") == "child<esp32c6.nesso-panel>"]
            if len(paths) == 1:
                path = paths[0]
                properties = self._qmp_call("qom-list", path=path).get("return", [])
                if any(entry.get("name") == "frame-presentation" for entry in properties):
                    panel_path = path
            self._frame_panel_path = panel_path
            self._frame_panel_identity = identity
        path = getattr(self, "_frame_panel_path", None)
        if path is None:
            return FramePresentation()
        value = self._qmp_call("qom-get", path=path, property="frame-presentation").get("return")
        return presentation_from_controller(value)

    def frame_metrics(
        self, *, analyze: bool = True, force_persist: bool = False
    ) -> dict:
        if not self.spec.has_display:
            raise ServiceError(
                "display_not_available",
                "this device has no framebuffer display",
                409,
            )
        with self._lock:
            if self.state not in {"running", "booting"}:
                persisted = self.persisted_frame_metrics()
                if persisted:
                    return persisted
                raise ServiceError(
                    "session_not_running", f"session state is {self.state}", 409
                )
            ppm = self.dir / f"frame-{uuid.uuid4().hex}.ppm"
            png = ppm.with_suffix(".png")
            try:
                before = self._frame_presentation()
                self._qmp_call("screendump", filename=str(ppm))
                captured_at = iso_now()
                captured_monotonic = time.monotonic()
                after = self._frame_presentation()
                program_context = self._frame_program_context()
                width, height, pixels = read_ppm(ppm)
                presentation = bind_presentation(before, after, width, height)
                write_rgb_png(png, width, height, pixels)
                png_bytes = png.read_bytes()
                metrics = {
                    "png": png_bytes,
                    "width": width,
                    "height": height,
                    "png_bytes": len(png_bytes),
                    "source": "live",
                    "captured_at": captured_at,
                    "captured_monotonic": captured_monotonic,
                    "presentation": presentation.as_dict(),
                    "coordinate_space": "panel",
                    **program_context,
                }
                if analyze:
                    nonblack, unique_colors = rgb_metrics(pixels)
                    metrics["nonblack_pixels"] = nonblack
                    metrics["unique_colors"] = unique_colors
                if force_persist or time.monotonic() - self._last_frame_persisted_at >= 1:
                    self._persist_frame(metrics)
                return metrics
            finally:
                ppm.unlink(missing_ok=True)
                png.unlink(missing_ok=True)

    def _persist_frame(self, metrics: dict) -> None:
        with self._lock:
            self.last_frame_path.write_bytes(metrics["png"])
            self.last_frame_meta_path.write_text(
                json.dumps(
                    {
                        key: value
                        for key, value in metrics.items()
                        if key not in {"png", "captured_monotonic"}
                    }
                    | {"captured_at": metrics.get("captured_at") or iso_now()},
                    ensure_ascii=False,
                    indent=2,
                )
                + "\n"
            )
            self._last_frame_persisted_at = time.monotonic()

    def persisted_frame_metrics(self) -> dict | None:
        with self._lock:
            if not self.last_frame_path.is_file():
                return None
            meta = {}
            if self.last_frame_meta_path.is_file():
                try:
                    meta = json.loads(self.last_frame_meta_path.read_text())
                except json.JSONDecodeError:
                    meta = {}
            png = self.last_frame_path.read_bytes()
            return {
                **meta,
                "png": png,
                "png_bytes": len(png),
                "source": "persisted",
            }

    def frame_png(self) -> tuple[bytes, int, int]:
        metrics = self.frame_metrics(analyze=False)
        return metrics["png"], metrics["width"], metrics["height"]

    def _verify_units_runtime(self) -> None:
        if not self.units:
            return
        if self._unit_registry()[0] is None:
            raise ServiceError("unit_contract_unavailable", "Unit session contract is unrecorded or invalid", 409)
        schema = self._qmp_call(
            "qom-get", path="/machine/units", property="schema-version"
        ).get("return")
        if schema != 1:
            raise ServiceError(
                "runtime_model_gap", "QEMU has no compatible Unit controller manager", 409,
            )
        snapshot = self.unit_state()
        if any(not unit["available"] for unit in snapshot["units"]):
            raise ServiceError(
                "runtime_model_gap", "QEMU Unit model/state contract is incomplete", 409,
            )
        attachment = self._unit_audio_attachment()
        if attachment is not None:
            path = f"/machine/units/{attachment['id']}"
            supported = self._qmp_call("qom-get", path=path, property="media-pcm-supported").get("return")
            count = self._qmp_call("qom-get", path=path, property="media-pcm-track-count").get("return")
            if supported is not True or count != len(attachment["media_wav_artifact_ids"]):
                raise ServiceError("runtime_model_gap", "Native AudioPlayer did not load the requested WAV media", 409)

    def _unit_registry(self) -> tuple[UnitRegistry | None, str]:
        if not self.units:
            return UnitRegistry(contract={
                "schema_version": 1, "units": {}, "profiles": {}, "source_hashes": {},
            }), "none"
        if self.unit_contract is None:
            return None, "unrecorded"
        try:
            registry = UnitRegistry(contract=self.unit_contract)
            if any(unit["unit_id"] not in registry.units for unit in self.units):
                return None, "invalid"
            return registry, "frozen"
        except (UnitError, KeyError, TypeError):
            return None, "invalid"

    def unit_state(self) -> dict:
        registry, contract_status = self._unit_registry()
        if registry is None:
            saved = json.loads(self.unit_state_path.read_text()) if self.unit_state_path.is_file() else {"units": []}
            prior = {unit["id"]: unit for unit in saved.get("units", []) if isinstance(unit, dict) and "id" in unit}
            reason = "Unit session schema was not recorded or is invalid; writes are disabled"
            return {
                **saved, "session_id": self.id, "state": self.state,
                "source": "persisted" if self.unit_state_path.is_file() else "unavailable",
                "definitions": [], "contract_hashes": {}, "contract_status": contract_status,
                "units": [{
                    **unit, **prior.get(unit["id"], {}), "available": False,
                    "errors": {"contract": reason},
                } for unit in self.units],
                "errors": {"contract": reason},
            }
        if self.state not in {"booting", "running"}:
            if self.unit_state_path.is_file():
                saved = json.loads(self.unit_state_path.read_text())
                return {
                    **saved, "state": self.state, "source": "persisted",
                    "definitions": [registry.unit(unit_id) for unit_id in dict.fromkeys(
                        attachment["unit_id"] for attachment in self.units
                    )],
                    "contract_hashes": registry.source_hashes, "contract_status": contract_status,
                }
            return {
                "session_id": self.id, "state": self.state,
                "source": "unavailable", "units": [],
                "definitions": [registry.unit(unit_id) for unit_id in dict.fromkeys(
                    attachment["unit_id"] for attachment in self.units
                )],
                "contract_hashes": registry.source_hashes, "contract_status": contract_status,
            }
        def read(path, prop):
            with self._lock:
                return self._qmp_call("qom-get", path=path, property=prop).get("return")
        result = {
            "session_id": self.id, "state": self.state,
            "source": "live", "captured_at": iso_now(),
            "units": registry.state(self.units, read),
            "definitions": [registry.unit(unit_id) for unit_id in dict.fromkeys(
                attachment["unit_id"] for attachment in self.units
            )],
            "contract_hashes": registry.source_hashes,
            "contract_status": contract_status,
        }
        if self.units:
            atomic_write_json(self.unit_state_path, result)
        return result

    def validate_unit_input(self, payload: dict) -> dict:
        """Validate all frozen Unit intent before any QMP write or held receipt."""
        if not isinstance(payload, dict) or set(payload) != {"id", "values"}:
            raise ServiceError("invalid_unit_input", "id and values are required", 400)
        attachment = next((unit for unit in self.units if unit["id"] == payload["id"]), None)
        if attachment is None:
            raise ServiceError("unknown_unit_instance", "Unit is not attached to this session", 404)
        registry, contract_status = self._unit_registry()
        if registry is None:
            raise ServiceError("unit_contract_unavailable", f"Unit session contract is {contract_status}; writes are disabled", 409)
        try:
            values = registry.input_values(attachment["unit_id"], payload["values"], live=True)
        except UnitError as error:
            raise ServiceError(error.code, error.message, error.status) from error
        profile = registry.profiles[attachment["unit_id"]]
        for field in values:
            descriptor = profile["inputs"][field]
            if (not isinstance(descriptor, dict)
                    or not isinstance(descriptor.get("property"), str) or not descriptor["property"]
                    or not isinstance(descriptor.get("path", ""), str)):
                raise ServiceError("unit_contract_unavailable", "Unit input descriptor is invalid; writes are disabled", 409)
        return {"id": attachment["id"], "values": values}

    def unit_input(self, payload: dict) -> dict:
        self._check_cancelled()
        acl_policy_id = DeviceSession._require_runtime_permission(
            self,
            "input.write",
        )
        if self.state != "running":
            raise ServiceError("session_not_running", f"session state is {self.state}", 409)
        command = self.validate_unit_input(payload)
        attachment = next(unit for unit in self.units if unit["id"] == command["id"])
        registry, _ = self._unit_registry()
        profile = registry.profiles[attachment["unit_id"]]
        values = command["values"]
        with self._lock:
            # Validate the complete payload before changing any physical input.
            for field, value in values.items():
                descriptor = profile["inputs"][field]
                path = f"/machine/units/{attachment['id']}{descriptor.get('path', '')}"
                self._qmp_call("qom-set", path=path, property=descriptor["property"], value=value)
            self._record_event(
                "unit_input",
                unit_id=attachment["id"],
                values=values,
                runtime_acl_policy_id=acl_policy_id,
            )
        # Read back guest state; accepting an input does not prove the firmware consumed it.
        return self.unit_state()

    def device_state(self) -> dict:
        if not self.spec.state_probes:
            return {
                "session_id": self.id,
                "device_id": self.spec.id,
                "state": self.state,
                "supported": False,
                "available": False,
                "reason": "device_state_not_modelled",
                "components": {},
                "errors": {},
            }
        if self.state not in {"running", "booting"}:
            if self.device_state_path.is_file():
                try:
                    persisted = json.loads(self.device_state_path.read_text())
                    return {
                        **persisted,
                        "state": self.state,
                        "source": "persisted",
                    }
                except json.JSONDecodeError:
                    pass
            return {
                "session_id": self.id,
                "device_id": self.spec.id,
                "state": self.state,
                "supported": True,
                "available": False,
                "reason": "session_not_running",
                "components": {},
                "errors": {},
            }

        components: dict[str, dict[str, Any]] = {}
        errors: dict[str, dict[str, str]] = {}
        for component_id, probe in self.spec.state_probes.items():
            path = probe.get("path")
            properties = probe.get("properties", [])
            if not isinstance(path, str) or not isinstance(properties, list):
                errors[component_id] = {
                    "probe": "invalid runtime_state probe"
                }
                continue
            values: dict[str, Any] = {}
            component_errors: dict[str, str] = {}
            for prop in properties:
                if not isinstance(prop, str):
                    continue
                try:
                    with self._lock:
                        result = self._qmp_call(
                            "qom-get", path=path, property=prop
                        )
                    values[prop] = result.get("return")
                except ServiceError as error:
                    component_errors[prop] = error.message
            if values:
                components[component_id] = {
                    "path": path,
                    "properties": values,
                }
            if component_errors:
                errors[component_id] = component_errors

        response = {
            "session_id": self.id,
            "device_id": self.spec.id,
            "state": self.state,
            "supported": True,
            "available": bool(components),
            "source": "live",
            "captured_at": iso_now(),
            "components": components,
            "errors": errors,
        }
        if components:
            self.device_state_path.write_text(
                json.dumps(response, ensure_ascii=False, indent=2) + "\n"
            )
        return response

    def validate_input(self, payload: dict) -> dict:
        """Normalize a board command without QMP, sleeps, events or file writes."""
        if not isinstance(payload, dict):
            raise ServiceError("invalid_input", "input must be an object", 400)
        def duration(field, default):
            value = payload.get(field, default)
            try:
                if isinstance(value, bool):
                    raise ValueError("boolean duration")
                value = float(value)
                if not math.isfinite(value) or not 0 <= value < threading.TIMEOUT_MAX:
                    raise ValueError("duration outside supported range")
            except (ValueError, TypeError, OverflowError) as error:
                raise ServiceError("invalid_input", f"{field} must be finite, nonnegative and supported by the host clock", 400) from error
            return value
        def coordinate(field):
            value = payload.get(field, 0)
            try:
                if isinstance(value, bool) or not math.isfinite(float(value)):
                    raise ValueError("invalid coordinate")
                value = int(value)
                # Coordinates are expressed in the frame passed to send_input.
                axis = 0 if field.startswith("x") else 1
                size = (self.spec.expected_size or (1, 1))[axis]
                if not 0 <= value < size:
                    raise ValueError("coordinate outside frame")
            except (ValueError, TypeError, OverflowError) as error:
                raise ServiceError("invalid_input", f"{field} must be a finite coordinate within the frame", 400) from error
            return value
        kind = payload.get("kind")
        if not isinstance(kind, str):
            raise ServiceError("invalid_input", "input kind is required", 400)
        action = str(payload.get("action", "tap")).lower()
        if kind in SEMANTIC_INPUT_KINDS or (kind == "touch" and action != "tap"):
            command = normalize_semantic_input(self, payload, native=self.runtime in QEMU_QMP_RUNTIMES)
            if kind == "touch":
                command.update(x=coordinate("x"), y=coordinate("y"))
            return command
        command = {"kind": kind, "action": action}
        settle_default = 0.3
        if kind == "key":
            key = str(payload.get("key", ""))
            if not key:
                raise ServiceError("invalid_input", "key is required", 400)
            if self.spec.id != "nanoc6" and key not in QEMU_INPUT_QCODES:
                raise ServiceError("invalid_input", "key must be a supported QEMU qcode", 400)
            if action not in {"tap", "down", "up"}:
                raise ServiceError(
                    "invalid_input",
                    "key action must be tap, down or up",
                    400,
                )
            command["key"] = key
            if action in {"down", "up"}:
                if "hold_seconds" in payload:
                    raise ServiceError("invalid_input", "hold_seconds requires key action tap", 400)
                settle_default = 0.02
            elif self.spec.id == "nanoc6" or getattr(self, "management_binding", None):
                # Preview drains synchronous input before replacing a Run. The
                # QEMU key queue has no per-Run completion/cancellation fence.
                if "hold_seconds" in payload:
                    raise ServiceError("unsupported_input", "timed key taps require an independent QMP key session", 409)
            else:
                hold = duration("hold_seconds", 0.45)
                if not 0.001 <= hold <= 5:
                    raise ServiceError("invalid_input", "key hold_seconds must be between 0.001 and 5", 400)
                command["hold_seconds"] = hold
        elif kind == "touch":
            command.update(x=coordinate("x"), y=coordinate("y"))
        elif kind == "longpress":
            command.update(x=coordinate("x"), y=coordinate("y"), hold_seconds=duration("hold_seconds", 0.5))
        elif kind == "drag":
            command.update({field: coordinate(field) for field in ("x1", "y1", "x2", "y2")})
        else:
            raise ServiceError(
                "invalid_input",
                "kind must be key, touch, longpress, drag, button, keyboard, chord or encoder",
                400,
            )
        command["settle_seconds"] = duration("settle_seconds", settle_default)
        return command

    def inject(self, payload: dict) -> dict:
        self._check_cancelled()
        acl_policy_id = DeviceSession._require_runtime_permission(
            self,
            "input.write",
        )
        if self.state != "running":
            raise ServiceError(
                "session_not_running", f"session state is {self.state}", 409
            )
        command = self.validate_input(payload)
        kind, action, settle = command["kind"], command["action"], command["settle_seconds"]
        if kind in SEMANTIC_INPUT_KINDS or (kind == "touch" and action != "tap"):
            return self._inject_semantic(command, acl_policy_id)
        if kind == "key":
            spec = f"{'key' if action == 'tap' else 'key' + action}:{command['key']}"
        elif kind == "touch":
            spec = f"touch:{command['x']},{command['y']}"
        elif kind == "longpress":
            spec = f"longpress:{command['x']},{command['y']},{command['hold_seconds']}"
        else:
            spec = f"drag:{command['x1']},{command['y1']},{command['x2']},{command['y2']}"
        frame_size = self.spec.expected_size or (1, 1)
        timing = {}
        with self._lock:
            if self.spec.id == "nanoc6" and kind == "key":
                path = "/machine"
                property_name = "button-gpio9"
                if action in {"tap", "down"}:
                    self._qmp_call(
                        "qom-set",
                        path=path,
                        property=property_name,
                        value=True,
                    )
                if action == "tap":
                    time.sleep(settle)
                if action in {"tap", "up"}:
                    self._qmp_call(
                        "qom-set",
                        path=path,
                        property=property_name,
                        value=False,
                    )
                if action == "tap":
                    timing = {"clock": "host", "hold_seconds": settle,
                              "completion": "events_sent"}
            elif kind == "key" and action == "tap" and "hold_seconds" in command:
                # Use QEMU's virtual timer and ordered keyboard queue, not a
                # host sleep: slow guests must still see the requested hold.
                hold_ms = math.ceil(command["hold_seconds"] * 1000)
                self._qmp_call(
                    "send-key",
                    keys=[{"type": "qcode", "data": command["key"]}],
                    **{"hold-time": hold_ms},
                )
                timing = {"clock": "virtual", "hold_seconds": command["hold_seconds"],
                          "hold_time_ms": hold_ms, "completion": "queued"}
                time.sleep(settle)
            else:
                # QMP errors clear the cached connection. Route every input
                # command through the same reconnect/error handling as QOM.
                send_input(SimpleNamespace(cmd=self._qmp_call), spec, frame_size, settle)
                if kind == "key" and action == "tap":
                    timing = {"clock": "host", "hold_seconds": 0.45,
                              "completion": "events_sent"}
            self._record_event(
                "input",
                spec=spec,
                action=action,
                runtime_acl_policy_id=acl_policy_id,
                **({"timing": timing} if timing else {}),
            )
        return {
            "session_id": self.id,
            "input": spec,
            "action": action,
            "accepted": True,
            **({"timing": timing} if timing else {}),
        }

    def _inject_semantic(self, command: dict, acl_policy_id: str) -> dict:
        kind, action = command["kind"], command["action"]
        if kind == "encoder":
            spec = f"encoder:{command['delta']}"
        elif kind == "touch":
            spec = f"touch:{command['x']},{command['y']}"
        else:
            spec = f"{kind}:{'+'.join(command['names'])}"

        with self._lock:
            self._check_cancelled()
            if self.state != "running":
                raise ServiceError("session_not_running", f"session state is {self.state}", 409)
            if kind == "encoder":
                controller = rotate_encoder(
                    self, command["delta"], edge_period_ms=command.get("edge_period_ms")
                )
                observation = {"controller": controller}
            else:
                timing = send_semantic_input(self, command, pointer_events)
                observation = {"timing": timing}
            self._record_event(
                "input",
                spec=spec,
                action=action,
                runtime_acl_policy_id=acl_policy_id,
                **observation,
            )
            self._stop_event.wait(command["settle_seconds"])
        return {
            "session_id": self.id,
            "input": spec,
            "action": action,
            "accepted": True,
            **observation,
        }

    def qom_set(self, payload: dict) -> dict:
        self._check_cancelled()
        path = payload.get("path")
        prop = payload.get("property")
        if not isinstance(path, str) or not isinstance(prop, str):
            raise ServiceError(
                "invalid_qom", "path and property are required strings", 400
            )
        value = payload.get("value")
        details = {"path": path, "property": prop}
        with self._lock:
            if prop == STICKS3_RAW_RX_PROPERTY:
                self._require_raw_monitor_qom(path, "input.write")
                mpdu = parse_sticks3_raw_mpdu(value)
                details.update(mpdu_sha256=hashlib.sha256(mpdu).hexdigest(), mpdu_bytes=len(mpdu))
            else:
                if prop == "sd-card-present":
                    details["runtime_acl_policy_id"] = self._require_runtime_permission("input.write")
                    if type(value) is not bool:
                        raise ServiceError("invalid_qom", "sd-card-present requires a boolean", 400)
                    if path != "/machine/et047tc1" or not self.spec.has_sd_hotplug or self.runtime != "qemu":
                        raise ServiceError("sd_hotplug_not_supported", "session has no modeled hot-plug SD slot", 409)
                    if value and not self.storage_config:
                        raise ServiceError("sd_media_not_prepared", "prepare the session SD image at creation", 409)
                    # A lost QMP reply cannot prove the previous attachment lasted.
                    self._sd_attachment_generation += 1
                details["value"] = value
            result = self._qmp_call("qom-set", path=path, property=prop, value=value)
            self._record_event("qom_set", **details)
        return {"session_id": self.id, "qom_set": result}

    def network_fault(self, payload: dict) -> dict:
        self._check_cancelled()
        action = payload.get("action")
        if action not in {"down", "up"}:
            raise ServiceError(
                "invalid_network_fault",
                "network fault action must be down or up",
                400,
            )
        if self.runtime not in QEMU_RADIO_RUNTIMES:
            raise ServiceError(
                "network_fault_not_supported",
                "network link fault injection requires a QEMU radio runtime",
                409,
            )
        if not self.network_config:
            raise ServiceError(
                "network_fault_not_supported",
                "session has no QEMU network profile",
                409,
            )
        target = payload.get("target", "link")
        if target not in {"link", "radio"}:
            raise ServiceError(
                "invalid_network_fault",
                "network fault target must be link or radio",
                400,
            )
        up = action == "up"
        qom_path = None
        if target == "radio":
            qom_path = self._radio_qom_path()
            result = self._qmp_execute(
                "qom-set",
                {
                    "path": qom_path,
                    "property": "radio-enabled",
                    "value": up,
                },
            )
        else:
            result = self._qmp_execute(
                "set_link",
                {"name": "wifi0", "up": up},
            )
        self._record_event(
            "network_fault",
            action=action,
            target=target,
            netdev="wifi0",
            qom_path=qom_path,
            up=up,
        )
        return {
            "session_id": self.id,
            "network_fault": {
                "action": action,
                "target": target,
                "netdev": "wifi0",
                "qom_path": qom_path,
                "up": up,
                "qmp_result": result.get("return"),
            },
        }

    def _radio_qom_path(self) -> str:
        listing = self._qmp_call(
            "qom-list",
            path="/machine/unattached",
        )["return"]
        candidates = [
            f"/machine/unattached/{entry['name']}"
            for entry in listing
            if entry.get("type")
            in {
                "child<misc.esp32_wifi>",
                "child<misc.esp32c6.wifi>",
                "child<misc.esp32s3.wifi>",
            }
        ]
        for path in candidates:
            properties = self._qmp_call("qom-list", path=path)["return"]
            if any(
                entry.get("name") == "radio-enabled"
                for entry in properties
            ):
                return path
        raise ServiceError(
            "radio_fault_not_supported",
            "this QEMU WiFi model has no radio-enabled QOM property",
            409,
        )

    def _require_raw_monitor_qom(self, path: str, permission: str) -> None:
        self._check_cancelled()
        if (self.state != "running" or self.network_config.get("fixture") != "raw"
                or (self.network_result or {}).get("raw_qom_path") != path):
            raise ServiceError(
                "wifi_monitor_raw_not_ready",
                "raw Wi-Fi QOM requires the audited controller in a running raw fixture",
                409,
            )
        DeviceSession._require_runtime_permission(self, permission)

    def qom_get(self, path: str, prop: str) -> dict:
        if prop == SPI_SD_READ_STATS_PROPERTY:
            raise ServiceError("qom_property_restricted", "use the session SD read-stats endpoint", 403)
        with self._lock:
            if prop in {STICKS3_RAW_TX_PROPERTY, STICKS3_RAW_TX_WINDOW_PROPERTY}:
                self._require_raw_monitor_qom(path, "serial.read")
            result = self._qmp_call("qom-get", path=path, property=prop)
        return {
            "session_id": self.id,
            "path": path,
            "property": prop,
            "value": result.get("return"),
        }

    def qom_list(self, path: str = "/machine") -> dict:
        with self._lock:
            result = self._qmp_call("qom-list", path=path)
        fields = sorted(
            result.get("return", []), key=lambda item: item.get("name", "")
        )
        return {"session_id": self.id, "path": path, "properties": fields}

    def qom_snapshot(
        self, path: str = "/machine", depth: int = 2, max_nodes: int = 500
    ) -> dict:
        depth = max(0, min(int(depth), 8))
        max_nodes = max(1, min(int(max_nodes), 5000))
        budget = {"remaining": max_nodes}

        def walk(current_path: str, current_depth: int) -> dict:
            if budget["remaining"] <= 0:
                return {"truncated": True}
            with self._lock:
                fields = self._qmp_call("qom-list", path=current_path).get(
                    "return", []
                )
            output = {}
            for field in sorted(fields, key=lambda item: item.get("name", "")):
                if budget["remaining"] <= 0:
                    output["__truncated__"] = True
                    break
                name = field.get("name")
                field_type = str(field.get("type", ""))
                if not name or name in {
                    STICKS3_RAW_RX_PROPERTY, STICKS3_RAW_TX_PROPERTY, STICKS3_RAW_TX_WINDOW_PROPERTY,
                    SPI_SD_READ_STATS_PROPERTY,
                }:
                    continue
                budget["remaining"] -= 1
                if field_type.startswith("child<") and current_depth < depth:
                    output[name] = {
                        "__type__": field_type,
                        "children": walk(f"{current_path}/{name}", current_depth + 1),
                    }
                    continue
                try:
                    with self._lock:
                        value = self._qmp_call(
                            "qom-get", path=current_path, property=name
                        ).get("return")
                    output[name] = {"type": field_type, "value": value}
                except ServiceError as error:
                    output[name] = {
                        "type": field_type,
                        "error": error.message,
                    }
            return output

        snapshot = {
            "path": path,
            "depth": depth,
            "created_at": iso_now(),
            "nodes": walk(path, 0),
        }
        return self._store_qom_snapshot(snapshot)

    def _store_qom_snapshot(self, snapshot):
        snapshot_id = uuid.uuid4().hex
        snapshot_path = self.dir / f"qom-{snapshot_id}.json"
        snapshot_path.write_text(
            json.dumps(snapshot, ensure_ascii=False, indent=2) + "\n"
        )
        self._record_event("qom_snapshot", snapshot_id=snapshot_id, path=snapshot["path"])
        return {
            "session_id": self.id,
            "snapshot_id": snapshot_id,
            **snapshot,
        }

    def _load_qom_snapshot(self, snapshot_id: str) -> dict:
        if not isinstance(snapshot_id, str) or not all(
            char in "0123456789abcdef" for char in snapshot_id
        ):
            raise ServiceError("unknown_snapshot", "invalid qom snapshot id", 404)
        path = self.dir / f"qom-{snapshot_id}.json"
        if not path.is_file():
            raise ServiceError(
                "unknown_snapshot", f"unknown qom snapshot: {snapshot_id}", 404
            )
        return json.loads(path.read_text())

    def qom_diff(self, before: str, after: str) -> dict:
        before_snapshot = self._load_qom_snapshot(before)
        after_snapshot = self._load_qom_snapshot(after)

        def flatten(value: Any, prefix: str = "") -> dict[str, Any]:
            output = {}
            if isinstance(value, dict):
                for key, child in value.items():
                    child_prefix = f"{prefix}/{key}" if prefix else key
                    output.update(flatten(child, child_prefix))
            else:
                output[prefix] = value
            return output

        left = flatten(before_snapshot["nodes"])
        right = flatten(after_snapshot["nodes"])
        added = {key: right[key] for key in sorted(right.keys() - left.keys())}
        removed = {key: left[key] for key in sorted(left.keys() - right.keys())}
        changed = {
            key: {"before": left[key], "after": right[key]}
            for key in sorted(left.keys() & right.keys())
            if left[key] != right[key]
        }
        self._record_event(
            "qom_diff",
            before=before,
            after=after,
            added=len(added),
            removed=len(removed),
            changed=len(changed),
        )
        return {
            "session_id": self.id,
            "before": before,
            "after": after,
            "added": added,
            "removed": removed,
            "changed": changed,
        }

    def _require_cardputer_audio(self, *, speaker: bool = False) -> None:
        if speaker and self._qemu_wifi_speaker_enabled():
            return
        if self.runtime != "qemu" or self.spec.id not in CARDPUTER_AUDIO_DEVICES:
            raise ServiceError("audio_unsupported", "audio routes require a native Cardputer or Cardputer ADV session", 409)

    def audio_capture(
        self, output_format: str, offset: int, limit: int, sample_rate_hz: int | None,
        *, source: str = "speaker", expected_recording_id: str | None = None,
    ) -> tuple[bytes | None, dict]:
        DeviceSession._require_runtime_permission(self, "audio.read")
        if source not in {"speaker", "unit"}:
            raise ServiceError("invalid_audio_source", "audio source must be speaker or unit", 400)
        if expected_recording_id is not None and not _is_sha256(expected_recording_id):
            raise ServiceError("invalid_audio_recording", "expected_recording_id must be a SHA-256 identity", 400)
        if source == "speaker" and self._tab5_speaker_enabled():
            return self._tab5_speaker_capture(output_format, offset, limit, sample_rate_hz, expected_recording_id)
        if output_format == "cursor" or expected_recording_id is not None:
            raise ServiceError("audio_unsupported", "recording identity requires an admitted Tab5 speaker capture", 409)
        unit = self._unit_audio_attachment() if source == "unit" else None
        if source == "unit":
            if unit is None or self.spec.id != "dial" or self.runtime != "qemu":
                raise ServiceError("audio_unsupported", "Unit PCM requires a native Dial session with WAV media", 409)
            if offset % 2 or limit % 2 or sample_rate_hz not in {None, MICROPHONE_RATE}:
                raise ServiceError("invalid_audio_layout", "Unit PCM uses aligned 16 kHz s16le mono samples", 400)
            if output_format == "metrics":
                sample_rate_hz = MICROPHONE_RATE
            path = self.unit_audio_pcm
        else:
            self._require_cardputer_audio(speaker=True)
            path = self.speaker_pcm
        if output_format not in {"pcm", "metrics"} or offset < 0 or not 1 <= limit <= PCM_MAX_READ_BYTES:
            raise ServiceError("invalid_audio_range", "expected pcm or metrics and a bounded byte range", 400)
        if output_format == "metrics":
            if (
                offset % 2 or limit % 2 or type(sample_rate_hz) is not int
                or not 8000 <= sample_rate_hz <= 192000
            ):
                raise ServiceError("invalid_audio_layout", "metrics require aligned s16le mono and an explicit sample rate", 400)
        elif sample_rate_hz is not None:
            raise ServiceError("invalid_audio_layout", "sample_rate_hz applies to metrics only", 400)
        if unit is None and "M5SW_I2S_PCM_FILE" in self.runtime_env:
            raise ServiceError("audio_capture_unavailable", "speaker capture is redirected by a diagnostic override", 409)
        try:
            with path.open("rb") as stream:
                observed = os.fstat(stream.fileno()).st_size
                if unit is not None:
                    observed = min(observed, UNIT_AUDIO_MAX_CAPTURE_BYTES) & ~1
                if offset > observed:
                    raise ServiceError("audio_range_unavailable", "offset exceeds the observed capture length", 416)
                stream.seek(offset)
                data = stream.read(min(limit, observed - offset))
        except OSError as error:
            raise ServiceError("audio_capture_unavailable", "no session-owned PCM has been captured", 409) from error
        if output_format == "metrics":
            data = data[:len(data) & ~1]
            if not data:
                raise ServiceError("audio_capture_unavailable", "no complete sample at the requested offset", 409)
        receipt = {
            "session_id": self.id,
            "firmware_sha256": self.firmware_sha,
            "source": UNIT_AUDIO_SOURCE if unit is not None else "native_i2s_dma",
            "offset": offset,
            "bytes": len(data),
            "next_offset": offset + len(data),
            "observed_bytes": observed,
            "sha256": hashlib.sha256(data).hexdigest(),
        }
        if unit is not None:
            receipt.update(unit_id=unit["id"], sample_rate_hz=MICROPHONE_RATE, channels=1, sample_format="s16le")
        if output_format == "metrics":
            metrics = pcm_metrics(data, sample_rate_hz)
            if unit is not None:
                metrics["layout_source"] = "native_unit_fixed_mono"
            return None, receipt | metrics
        return data, receipt

    def _tab5_speaker_enabled(self) -> bool:
        return self.spec.id == "tab5" and self._tab5_speaker_source() in {
            TAB5_AUDIO_SOURCE, TAB5_ESP32SIM_AUDIO_SOURCE, TAB5_ESP32SIM_I2S0_AUDIO_SOURCE,
        }

    def _tab5_speaker_source(self) -> str | None:
        return (self.flash_info or {}).get("tab5", {}).get("speaker_capture")

    def _tab5_speaker_seed(self) -> str | None:
        generation = self._speaker_recording_generation
        return f"{self.id}:{generation}" if generation else None

    def _tab5_speaker_bytes(
        self, offset: int, limit: int, *, expected_recording_id: str | None = None,
    ) -> tuple[bytes, dict]:
        with self._lock:
            if self.state not in {"stopped", "failed"}:
                raise ServiceError("audio_capture_pending", "Tab5 speaker PCM becomes readable after the session stops", 409)
            return read_tab5_speaker_pcm(
                self.dir / "tab5-speaker.wav", offset, limit,
                recording_seed=self._tab5_speaker_seed(), expected_recording_id=expected_recording_id,
                source=self._tab5_speaker_source(),
            )

    def _tab5_speaker_capture(
        self, output_format: str, offset: int, limit: int, sample_rate_hz: int | None,
        expected_recording_id: str | None,
    ) -> tuple[bytes | None, dict]:
        if output_format == "cursor":
            if offset != 0 or limit != 65536 or sample_rate_hz is not None or expected_recording_id is not None:
                raise ServiceError("invalid_audio_range", "cursor does not accept range parameters", 400)
            with self._lock:
                seed = self._tab5_speaker_seed()
                if self.state != "running" or not seed:
                    raise ServiceError("audio_capture_unavailable", "Tab5 cursor requires an active recording", 409)
                cursor = read_tab5_speaker_cursor(self.dir / "tab5-speaker.wav", seed)
            return None, {
                "session_id": self.id, "firmware_sha256": self.firmware_sha,
                "source": self._tab5_speaker_source(),
                **cursor,
            }
        if output_format not in {"pcm", "metrics"} or offset < 0 or not 1 <= limit <= PCM_MAX_READ_BYTES:
            raise ServiceError("invalid_audio_range", "expected pcm or metrics and a bounded byte range", 400)
        data, layout = self._tab5_speaker_bytes(offset, limit, expected_recording_id=expected_recording_id)
        if sample_rate_hz is not None and (
            output_format != "metrics" or sample_rate_hz != layout["sample_rate_hz"]
        ):
            raise ServiceError("invalid_audio_layout", "Tab5 metrics use the rate in the native recording", 400)
        receipt = {
            "session_id": self.id, "firmware_sha256": self.firmware_sha, **layout,
            "offset": offset, "next_offset": offset + len(data), "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(),
        }
        if output_format == "metrics":
            if not data:
                raise ServiceError("audio_capture_unavailable", "no complete frame at the requested offset", 409)
            metrics = tab5_stereo_pcm_metrics(data, layout["sample_rate_hz"])
            if layout["source"] != TAB5_AUDIO_SOURCE:
                metrics["layout_source"] = layout["source"]
            return None, receipt | metrics
        return data, receipt

    def audio_inject(self, payload: dict) -> dict:
        DeviceSession._require_runtime_permission(self, "audio.inject")
        self._require_cardputer_audio()
        artifact_id = payload.get("artifact_id")
        if set(payload) != {"artifact_id"} or not isinstance(artifact_id, str) or not _is_sha256(artifact_id):
            raise ServiceError("invalid_audio_fixture", "provide the SHA-256 artifact_id of a WAV file", 400)
        if "M5SW_I2S_RX_PCM_FILE" in self.runtime_env:
            raise ServiceError("audio_fixture_conflict", "microphone source is redirected by a diagnostic override", 409)
        artifact = self.service.artifacts.path(artifact_id)
        pcm = read_wave_artifact(artifact, artifact_id)
        receipt = {
            "session_id": self.id,
            "status": "staged",
            "source_kind": "owned_wave_artifact",
            "artifact_id": artifact_id,
            "pcm_sha256": hashlib.sha256(pcm).hexdigest(),
            "sample_format": "s16le",
            "sample_rate_hz": MICROPHONE_RATE,
            "channels": 1,
            "frames": len(pcm) // 2,
            "applies_on": "next_i2s_rx_start",
        }
        if not self._lifecycle_lock.acquire(blocking=False):
            raise ServiceError("audio_session_busy", "session lifecycle operation is in progress", 409)
        try:
            with self._lock:
                if self.state != "running" or self._stop_event.is_set() or not self._process_identity_matches():
                    raise ServiceError("audio_session_not_running", "a live guest is required to stage audio", 409)
                path = self.microphone_source_pcm
                temporary = path.with_name(f".{path.name}.{uuid.uuid4().hex}.tmp")
                try:
                    temporary.write_bytes(pcm)
                    atomic_write_json(self.audio_fixture_path, receipt)
                    os.replace(temporary, path)
                finally:
                    temporary.unlink(missing_ok=True)
                self._record_event("audio_fixture_staged", artifact_id=artifact_id, pcm_sha256=receipt["pcm_sha256"])
        finally:
            self._lifecycle_lock.release()
        return receipt

    def _sd_read_runtime_identity(self) -> tuple:
        if (self.state != "running" or self._stop_event.is_set()
                or not self._process_identity_matches()):
            raise ServiceError("sd_read_stats_unavailable", "a live owned QEMU process is required", 409)
        return (self.id, self.worker_generation, self.pid, self.process_start_token)

    def _sd_read_attachment(self) -> tuple[str | None, str | None, int]:
        epoch = self._sd_attachment_generation
        source = self.storage_config.get("sd_image_artifact_id")
        storage = self.storage_info
        if source is None and storage is None:
            return None, None, epoch
        if (not isinstance(source, str) or not re.fullmatch(r"[0-9a-f]{64}", source)
                or not storage or storage.get("artifact_id") != source
                or storage.get("sha256") != source or storage.get("interface") != "spi"
                or storage.get("session_isolated_copy") is not True):
            raise ServiceError("sd_read_stats_invalid", "SD source and prepared attachment do not match", 409)
        if self._sd_read_media_inode is None:
            raise ServiceError("sd_read_stats_unavailable", "the original SD attachment identity is unavailable", 409)
        try:
            info = self.sd_card_image.lstat()
        except OSError as error:
            raise ServiceError("sd_read_stats_unavailable", "the original SD attachment is unavailable", 409) from error
        if (not stat.S_ISREG(info.st_mode) or info.st_size != storage.get("bytes")
                or (info.st_dev, info.st_ino) != self._sd_read_media_inode):
            raise ServiceError("sd_read_stats_invalid", "the prepared SD attachment changed", 409)
        media_identity = (self.id, source, info.st_dev, info.st_ino, info.st_size, epoch)
        return source, hashlib.sha256(repr(media_identity).encode()).hexdigest(), epoch

    def sd_read_stats(self) -> dict:
        """Read one atomic SPI controller snapshot, bound to the live attachment."""
        self._require_runtime_permission("storage.read")
        if self.runtime != "qemu" or self.spec.id not in SPI_SD_READ_STATS_DEVICES:
            raise ServiceError("sd_read_stats_unsupported", "native Cardputer or Cardputer ADV QEMU is required", 409)
        if not self._lifecycle_lock.acquire(blocking=False):
            raise ServiceError("sd_read_stats_unavailable", "session lifecycle operation is in progress", 409)
        try:
            with self._lock:
                generation = self._sd_read_runtime_identity()
                attachment = self._sd_read_attachment()
                try:
                    listing = self._qmp_call("qom-list", path="/machine")
                except (ServiceError, OSError, RuntimeError) as error:
                    raise ServiceError("sd_read_stats_unavailable", "the native QEMU controller is unavailable", 409) from error
                fields = listing.get("return") if isinstance(listing, dict) else None
                if (not isinstance(fields, list) or any(not isinstance(field, dict)
                        or not isinstance(field.get("name"), str) for field in fields)):
                    raise ServiceError("sd_read_stats_invalid", "native QEMU returned an invalid QOM property list", 409)
                if not any(field.get("name") == SPI_SD_READ_STATS_PROPERTY for field in fields):
                    raise ServiceError("sd_read_stats_unsupported", "the native QEMU controller has no SD read counters", 409)
                try:
                    result = self._qmp_call("qom-get", path="/machine", property=SPI_SD_READ_STATS_PROPERTY)
                except (ServiceError, OSError, RuntimeError) as error:
                    raise ServiceError("sd_read_stats_unavailable", "the native SD controller snapshot is unavailable", 409) from error
                stats = result.get("return") if isinstance(result, dict) else None
                if (not isinstance(stats, dict)
                        or stats.keys() != {"schema_version", "media_present", *SPI_SD_READ_STATS_COUNTERS}
                        or type(stats["schema_version"]) is not int or stats["schema_version"] != 1
                        or type(stats["media_present"]) is not bool
                        or any(type(stats[key]) is not int or not 0 <= stats[key] < 2**64
                               for key in SPI_SD_READ_STATS_COUNTERS)):
                    raise ServiceError("sd_read_stats_invalid", "native QEMU returned invalid SPI SD read counters", 409)
                source, media_id, epoch = attachment
                if (stats["media_present"] != (source is not None)
                        or (source is None and any(stats[key] for key in SPI_SD_READ_STATS_COUNTERS[1:]))):
                    raise ServiceError("sd_read_stats_invalid", "native media presence contradicts the session attachment", 409)
                if generation != self._sd_read_runtime_identity() or attachment != self._sd_read_attachment():
                    raise ServiceError("sd_read_stats_unavailable", "session or SD attachment changed during sampling", 409)
                return {
                    "session_id": self.id,
                    "device_id": self.spec.id,
                    "firmware_sha256": self.firmware_sha,
                    "runtime": self.runtime,
                    "runtime_generation": hashlib.sha256(repr(generation).encode()).hexdigest(),
                    "source_artifact_id": source,
                    "media_id": media_id,
                    "attachment_generation": epoch,
                    **stats,
                }
        finally:
            self._lifecycle_lock.release()

    def sd_write_stamp(self) -> dict:
        """Observe flushed writes to an owned, running guest's SD image."""
        self._require_runtime_permission("storage.read")
        if not self._lifecycle_lock.acquire(blocking=False):
            raise ServiceError("sd_session_busy", "session lifecycle operation is in progress", 409)
        try:
            storage = self.storage_info or {}
            native_tab5 = (
                self.spec.service_kind == "tab5" and storage.get("interface") == "sdmmc"
                and (self.flash_info or {}).get("tab5", {}).get("runtime_sha256") == TAB5_DSI_RUNTIME_SHA256
            )
            spi = self.spec.has_sd_write_stamp and storage.get("interface") == "spi"
            if (
                self.runtime != "qemu"
                or not (spi or native_tab5)
                or storage.get("session_isolated_copy") is not True
                or storage.get("writable") is not True
            ):
                raise ServiceError("sd_write_stamp_unsupported", "a supported session-owned SD fixture is required", 409)
            with self._lock:
                generation = self._frame_generation()
                # Native Tab5 owns the esp-emu child directly and has no QMP socket.
                live = (
                    self._proc is not None and self._proc.pid == self.pid and self._proc.poll() is None
                    if native_tab5 else self._process_identity_matches()
                )
                if generation[0] != "running" or generation[1] or not live:
                    raise ServiceError("sd_session_not_running", "a live guest is required for an SD write stamp", 409)
                if self.spec.id == "paperdiy":
                    present = self.qom_get("/machine/et047tc1", "sd-card-present")["value"]
                    if present is False:
                        raise ServiceError("sd_media_ejected", "the session SD medium is ejected", 409)
                    if present is not True:
                        raise ServiceError("sd_media_unavailable", "the session SD presence is unavailable", 409)
                try:
                    info = self.sd_card_image.lstat()
                except OSError as error:
                    raise ServiceError("sd_media_unavailable", "the session SD medium is unavailable", 409) from error
                if not stat.S_ISREG(info.st_mode) or info.st_size != storage["bytes"]:
                    raise ServiceError("invalid_storage_image", "the session SD medium changed size or type", 409)
                if self._frame_generation() != generation:
                    raise ServiceError("sd_session_busy", "session changed during the SD sample", 409)
                # Include the runtime and inode identities without exposing host process metadata.
                media_identity = (self.id, generation, info.st_dev, info.st_ino)
                if self.spec.id == "paperdiy":
                    media_identity += (self.worker_generation, self._sd_attachment_generation)
                media_id = hashlib.sha256(repr(media_identity).encode()).hexdigest()
            return {
                "session_id": self.id,
                "firmware_sha256": self.firmware_sha,
                "source_artifact_id": storage["artifact_id"],
                "media_id": media_id,
                "modified_ns": str(info.st_mtime_ns),
            }
        finally:
            self._lifecycle_lock.release()

    def _read_stopped_sd_media(self) -> tuple[bytes, dict]:
        self._require_runtime_permission("storage.read")
        if not self._lifecycle_lock.acquire(blocking=False):
            raise ServiceError("sd_session_busy", "session lifecycle operation is in progress", 409)
        try:
            if (
                self.state not in {"stopped", "failed"}
                or self._worker_lease_active
                or (self._proc is not None and self._proc.poll() is None)
                or self._process_identity_matches()
            ):
                raise ServiceError(
                    "sd_session_active",
                    "stop the session and wait for its writable SD media to close",
                    409,
                )
            if self._stop_purge or not self.storage_info or self.sd_card_image.is_symlink():
                raise ServiceError("sd_media_unavailable", "session SD media is not retained", 409)
            flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
            try:
                with os.fdopen(os.open(self.sd_card_image, flags), "rb") as disk:
                    info = os.fstat(disk.fileno())
                    if (
                        not stat.S_ISREG(info.st_mode)
                        or not 0 < info.st_size <= MAX_ARTIFACT_BYTES
                        or info.st_size % 512
                        or info.st_size != self.storage_info["bytes"]
                    ):
                        raise ServiceError("invalid_storage_image", "retained SD media has an invalid size or type", 409)
                    data = disk.read(info.st_size + 1)
            except OSError as error:
                raise ServiceError("sd_media_unavailable", "session SD media could not be read", 409) from error
            if len(data) != info.st_size:
                raise ServiceError("invalid_storage_image", "retained SD media size changed while reading", 409)
            return data, {
                "session_id": self.id,
                "source_artifact_id": self.storage_info["artifact_id"],
                "interface": self.storage_info["interface"],
                "size": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
            }
        finally:
            self._lifecycle_lock.release()

    def sd_storage_inventory(self) -> dict:
        data, metadata = self._read_stopped_sd_media()
        return {**metadata, **inventory_sd_filesystems(data)}

    def sd_storage_export(self) -> dict:
        data, metadata = self._read_stopped_sd_media()
        digest = metadata["sha256"]
        try:
            self.service.artifacts.path(digest)
        except ServiceError as error:
            if error.code != "unknown_artifact":
                raise
            self.service.upload_artifact(data, name="sd-card.img")
        return {**metadata, "artifact_id": digest}

    def _read_stopped_filesystem(self) -> tuple[bytes, dict, dict]:
        self._require_runtime_permission("storage.read")
        self._require_runtime_permission("flash.read")
        if not self._lifecycle_lock.acquire(blocking=False):
            raise ServiceError("filesystem_session_busy", "session lifecycle operation is in progress", 409)
        try:
            if (
                self.state not in {"stopped", "failed"} or self._worker_lease_active
                or (self._proc is not None and self._proc.poll() is None)
                or self._process_identity_matches()
            ):
                raise ServiceError("filesystem_session_active", "stop the session with retained Flash before reading its filesystem", 409)
            receipt = self.filesystem_info
            flash = self.virtual_flash
            if (self._stop_purge or not receipt or receipt.get("status") != "PREPARED"
                    or receipt.get("session_isolated_overlay") is not True or flash is None or flash.is_symlink()):
                raise ServiceError("filesystem_snapshot_unavailable", "an applied fixture and retained session Flash are required", 409)
            start, size = receipt.get("offset"), receipt.get("size")
            if (
                type(start) is not int or type(size) is not int or start < PARTITION_TABLE_OFFSET + PARTITION_TABLE_SIZE
                or not 2 * SECTOR_BYTES <= size <= MAX_FS_FIXTURE_BYTES or start + size > self.spec.flash_size
                or start % SECTOR_BYTES or size % SECTOR_BYTES
            ):
                raise ServiceError("filesystem_snapshot_invalid", "recorded filesystem partition is outside the Flash contract", 409)
            flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
            try:
                with os.fdopen(os.open(flash, flags), "rb") as disk:
                    info = os.fstat(disk.fileno())
                    if not stat.S_ISREG(info.st_mode) or info.st_size != self.spec.flash_size:
                        raise ServiceError("filesystem_snapshot_invalid", "retained Flash has an invalid size or type", 409)
                    disk.seek(start)
                    data = disk.read(size)
            except OSError as error:
                raise ServiceError("filesystem_snapshot_unavailable", "retained session Flash could not be read", 409) from error
            if len(data) != size:
                raise ServiceError("filesystem_snapshot_invalid", "recorded partition changed while reading", 409)
            metadata = {
                "session_id": self.id, "source_artifact_id": receipt["fixture_sha256"],
                "partition_label": receipt["partition_label"], "format": receipt["format"],
                "offset": start, "size": size, "sha256": hashlib.sha256(data).hexdigest(),
            }
            return data, metadata, dict(receipt)
        finally:
            self._lifecycle_lock.release()

    def filesystem_storage_inventory(self, *, include_source: bool = False) -> dict:
        data, metadata, receipt = self._read_stopped_filesystem()
        result = {**metadata, "filesystem": inspect_fs_snapshot(data, receipt)}
        if include_source:
            try:
                source = self.service.artifacts.read(metadata["source_artifact_id"])
            except ServiceError as error:
                if error.code != "unknown_artifact":
                    raise
                raise ServiceError(
                    "filesystem_source_unavailable", "the applied source fixture is no longer available", 409
                ) from error
            except OSError as error:
                raise ServiceError(
                    "filesystem_source_unavailable", "the applied source fixture cannot be read", 409
                ) from error
            if len(source) != len(data) or hashlib.sha256(source).hexdigest() != metadata["source_artifact_id"]:
                raise ServiceError(
                    "filesystem_source_mismatch", "source bytes differ from the applied fixture identity", 409
                )
            result["source_filesystem"] = (
                result["filesystem"] if metadata["source_artifact_id"] == metadata["sha256"]
                else inspect_fs_snapshot(source, receipt)
            )
        return result

    def filesystem_storage_export(self) -> dict:
        data, metadata, receipt = self._read_stopped_filesystem()
        inspect_fs_snapshot(data, receipt)
        digest = metadata["sha256"]
        try:
            self.service.artifacts.path(digest)
        except ServiceError as error:
            if error.code != "unknown_artifact":
                raise
            self.service.upload_artifact(data, name="filesystem-" + metadata["format"] + ".bin")
        return {**metadata, "artifact_id": digest}

    def _read_flash_bytes(self) -> bytes:
        if self.virtual_flash is None or not self.virtual_flash.is_file():
            raise ServiceError(
                "flash_not_available",
                "session flash was released; stop with retain_flash=1 "
                "when the full image is required",
                409,
            )
        return self.virtual_flash.read_bytes()

    def flash_get(self, output_format: str = "sha256") -> tuple[bytes | None, dict]:
        DeviceSession._require_runtime_permission(self, "flash.read")
        data = self._read_flash_bytes()
        digest = hashlib.sha256(data).hexdigest()
        metadata = {
            "session_id": self.id,
            "format": output_format,
            "size": len(data),
            "sha256": digest,
        }
        if output_format == "bin":
            return data, metadata
        if output_format != "sha256":
            raise ServiceError(
                "invalid_format", "format must be bin or sha256", 400
            )
        return None, metadata

    def flash_snapshot(self) -> dict:
        data, metadata = self.flash_get("bin")
        snapshot_id = uuid.uuid4().hex
        target = self.dir / f"flash-{snapshot_id}.bin"
        pending = target.with_suffix(".tmp")
        try:
            with pending.open("xb") as stream:
                stream.write(data)
            pending.replace(target)
        finally:
            pending.unlink(missing_ok=True)
        self._record_event(
            "flash_snapshot", snapshot_id=snapshot_id, sha256=metadata["sha256"]
        )
        return {
            "session_id": self.id,
            "snapshot_id": snapshot_id,
            "size": metadata["size"],
            "sha256": metadata["sha256"],
            "created_at": iso_now(),
        }

    def _flash_snapshot_path(self, snapshot_id: str) -> Path:
        if not isinstance(snapshot_id, str) or not all(
            char in "0123456789abcdef" for char in snapshot_id
        ):
            raise ServiceError("unknown_snapshot", "invalid flash snapshot id", 404)
        path = self.dir / f"flash-{snapshot_id}.bin"
        if not path.is_file():
            raise ServiceError(
                "unknown_snapshot", f"unknown flash snapshot: {snapshot_id}", 404
            )
        return path

    def flash_diff(self, before: str, after: str) -> dict:
        DeviceSession._require_runtime_permission(self, "flash.read")
        before_path = self._flash_snapshot_path(before)
        after_path = self._flash_snapshot_path(after)
        left = before_path.read_bytes()
        right = after_path.read_bytes()
        if len(left) != len(right):
            raise ServiceError(
                "flash_size_mismatch",
                f"snapshot sizes differ: {len(left)} != {len(right)}",
                409,
            )
        ranges = []
        changed_bytes = 0
        start = None
        for index, (old, new) in enumerate(zip(left, right)):
            if old != new:
                changed_bytes += 1
                if start is None:
                    start = index
            elif start is not None:
                ranges.append({"offset": start, "length": index - start})
                start = None
        if start is not None:
            ranges.append({"offset": start, "length": len(left) - start})
        self._record_event(
            "flash_diff",
            before=before,
            after=after,
            changed_bytes=changed_bytes,
            ranges=len(ranges),
        )
        return {
            "session_id": self.id,
            "before": before,
            "after": after,
            "size": len(left),
            "changed_bytes": changed_bytes,
            "ranges": ranges[:1000],
            "truncated_ranges": len(ranges) > 1000,
        }

    def evidence_bundle(
        self, include: set[str] | None = None, *, elf_artifact_id: str | None = None,
        audio_window: tuple[int, int, str] | None = None,
    ) -> bytes:
        if audio_window is not None:
            DeviceSession._require_runtime_permission(self, "audio.read")
            offset, limit, recording_id = audio_window
            if ("audio" not in (include or ()) or offset < 0 or not 1 <= limit <= TAB5_AUDIO_WINDOW_EVIDENCE_BYTES
                    or not _is_sha256(recording_id)):
                raise ServiceError("invalid_audio_range", "include audio and provide a bounded recording range", 400)
            if not self._tab5_speaker_enabled():
                raise ServiceError("audio_unsupported", "scoped audio evidence requires an admitted Tab5 recording", 409)
        include = include or {
            "manifest",
            "serial",
            "frames",
            "logs",
            "qom",
        }
        files: dict[str, bytes] = {}
        serial_read_allowed = DeviceSession._runtime_permission_allowed(
            self,
            "serial.read",
        )
        manifest: dict[str, Any] = {
            "schema_version": 1,
            "generated_at": iso_now(),
            "session": self.snapshot(),
            "device": self.service.get_device(self.spec.id),
            "timeline": self.visible_events(),
            "included": sorted(include),
            "files": {},
        }
        if self.firmware_provenance:
            provenance_name = "uiflow-cloud-reference.json" if self.firmware_provenance.get("kind") == "uiflow-cloud" else "uiflow-source.json"
            files[f"firmware/{provenance_name}"] = json.dumps(
                self.firmware_provenance, ensure_ascii=False, indent=2,
            ).encode("utf-8")
        if self.program_transport and DeviceSession._runtime_permission_allowed(
            self,
            "program.read",
        ):
            capability_path = self.dir / "program-capabilities.json"
            if capability_path.is_file():
                files["program-capabilities.json"] = capability_path.read_bytes()
            for record_path in sorted((self.dir / "programs").glob("*.json")):
                raw = record_path.read_bytes()
                files[f"programs/{record_path.name}"] = raw
                record = json.loads(raw)
                revision_id = record["revision_id"]
                try:
                    if record.get("source_kind") == "uiflow2-package":
                        source = self.service.program_packages.source(revision_id)
                        metadata = self.service.program_packages.get(revision_id)
                        for path, content in self.service.program_packages.read_files(revision_id).items():
                            files[f"programs/{revision_id}/files/{path}"] = content
                    else:
                        source = self.service.program_revisions.source(revision_id)
                        metadata = self.service.program_revisions.get(revision_id)
                except (RevisionError, ProgramPackageError) as error:
                    raise ServiceError(error.code, error.message, error.status) from error
                files[f"programs/{revision_id}/source.json"] = json.dumps(
                    source, ensure_ascii=False, sort_keys=True, separators=(",", ":"),
                ).encode("utf-8")
                files[f"programs/{revision_id}/revision.json"] = json.dumps(metadata).encode("utf-8")
        elif self.program_transport:
            manifest["program_redaction"] = {
                "status": "OMITTED",
                "reason": "runtime_acl_program_read_denied",
                "policy_id": DeviceSession.runtime_acl_summary(self).get("policy_id"),
            }
        if self.units:
            manifest["units"] = self.unit_state()
            if manifest["units"].get("contract_status") == "frozen":
                files["units/contract.json"] = json.dumps(
                    self.unit_contract, ensure_ascii=False, indent=2,
                ).encode("utf-8")
            if self.unit_config_path.is_file():
                files["units/runtime.json"] = self.unit_config_path.read_bytes()
            if self.unit_state_path.is_file():
                files["units/state.json"] = self.unit_state_path.read_bytes()
        if self.unit_adc_calibration_path.is_file():
            files["units/adc-calibration.json"] = self.unit_adc_calibration_path.read_bytes()
        if "serial" in include and serial_read_allowed:
            for name, path in (
                ("serial.log", self.serial0),
                ("serial1.log", self.serial1),
                (USB_SERIAL_JTAG_LOG_NAME, self.dir / USB_SERIAL_JTAG_LOG_NAME),
                (USB_CDC_LOG_NAME, self.dir / USB_CDC_LOG_NAME),
                (UART0_SERIAL_LOG_NAME, self.dir / UART0_SERIAL_LOG_NAME),
            ):
                if path.is_file():
                    files[name] = path.read_bytes()
        if "logs" in include and serial_read_allowed:
            stdout_name = (
                "network-runner.stdout"
                if self.runtime == "network"
                else "qemu.stdout"
            )
            stderr_name = (
                "network-runner.stderr"
                if self.runtime == "network"
                else "qemu.stderr"
            )
            for name, path in (
                (stdout_name, self.stdout_path),
                (stderr_name, self.stderr_path),
                ("ble-probe.log", self.hci_probe_log),
                ("native-vhci-gdb.log", self.native_vhci_log),
                ("http-fixture.json", self.http_fixture_log),
                ("dns-fixture.json", self.dns_fixture_log),
                ("c6.log", self.dir / "c6.log"),
            ):
                if path.is_file():
                    files[name] = path.read_bytes()
        if {"serial", "crash"} & include and serial_read_allowed:
            diagnostics = self.crash_diagnostics(
                elf_artifact_id, console_bytes=files.get("serial.log"),
                stderr_bytes=files.get("network-runner.stderr", files.get("qemu.stderr")),
                stream_bytes={
                    name: files[filename] for name, filename in (
                        ("usb_serial_jtag", USB_SERIAL_JTAG_LOG_NAME),
                        ("uart0", UART0_SERIAL_LOG_NAME),
                    ) if filename in files
                },
            )
            files["diagnostics/crash.json"] = json.dumps(
                diagnostics, ensure_ascii=False, indent=2,
            ).encode("utf-8")
        if (
            {"serial", "logs", "crash"} & include
            and not serial_read_allowed
        ):
            manifest["runtime_output_redaction"] = {
                "status": "OMITTED",
                "reason": "runtime_acl_serial_read_denied",
                "policy_id": DeviceSession.runtime_acl_summary(self).get("policy_id"),
            }
        if (
            "frames" in include
            and self.spec.has_display
            and self.runtime in {*QEMU_QMP_RUNTIMES, esp32sim.RUNTIME}
        ):
            try:
                frame = self.frame_metrics()
                files["frames/current.png"] = frame["png"]
                manifest["frame"] = {
                    key: value for key, value in frame.items() if key not in {"png", "captured_monotonic"}
                }
            except ServiceError as error:
                manifest["frame"] = {"status": "NOT_AVAILABLE", "reason": error.message}
        audio_read_allowed = DeviceSession._runtime_permission_allowed(self, "audio.read")
        if self.runtime == esp32sim.RUNTIME:
            identity = (self.flash_info or {}).get("runtime_identity")
            if identity:
                files["runtime/identity.json"] = json.dumps(identity, indent=2).encode()
            if "telemetry" in include and serial_read_allowed:
                try:
                    report = self.controller_report()
                    files["runtime/controller-report.json"] = json.dumps(report, indent=2).encode()
                except ServiceError as error:
                    manifest["telemetry"] = {"status": "NOT_AVAILABLE", "reason": error.code}
            if ("network" in include and self.network_pcap.is_file() and serial_read_allowed
                    and self.network_config.get("profile") != REVIEW_STA_PROFILE):
                files["network/capture.pcap"] = self.network_pcap.read_bytes()
                manifest["network"] = self.network_evidence()
            if "audio" in include and audio_read_allowed and self.speaker_pcm.is_file():
                files["audio/speaker.pcm"] = self.speaker_pcm.read_bytes()
                manifest["audio"] = json.loads(self._audio_metadata.read_text())
        if audio_read_allowed and "audio" in include and self.spec.id == "tab5":
            microphone = (self.flash_info or {}).get("tab5", {}).get("microphone")
            if microphone:
                manifest["audio_fixture"] = microphone
        if audio_read_allowed and "audio" in include and self._tab5_speaker_enabled():
            offset, limit, expected = audio_window if audio_window else (0, TAB5_AUDIO_EVIDENCE_BYTES, None)
            try:
                pcm, layout = self._tab5_speaker_bytes(offset, limit, expected_recording_id=expected)
            except ServiceError as error:
                if audio_window is not None:
                    raise
                manifest["audio"] = {"status": "NOT_AVAILABLE", "reason": error.code}
            else:
                files["audio/speaker.pcm"] = pcm
                manifest["audio"] = {
                    **layout, "bytes": len(pcm), "sha256": hashlib.sha256(pcm).hexdigest(),
                    "truncated": audio_window is None and len(pcm) < layout["observed_bytes"],
                }
                if audio_window is not None:
                    manifest["audio"].update(offset=offset, next_offset=offset + len(pcm))
        if audio_read_allowed and "audio" in include and self._unit_audio_attachment() is not None:
            if self.unit_audio_fixture.is_file():
                files["audio/unit-fixture.json"] = self.unit_audio_fixture.read_bytes()
            if self.unit_audio_pcm.is_file():
                with self.unit_audio_pcm.open("rb") as stream:
                    pcm = stream.read(UNIT_AUDIO_MAX_CAPTURE_BYTES)
                pcm = pcm[:len(pcm) & ~1]
                if pcm:
                    files["audio/unit-output.pcm"] = pcm
                    manifest["unit_audio"] = {
                        "source": UNIT_AUDIO_SOURCE, "sample_rate_hz": MICROPHONE_RATE,
                        "channels": 1, "sample_format": "s16le", "bytes": len(pcm),
                        "sha256": hashlib.sha256(pcm).hexdigest(),
                    }
        if (
            audio_read_allowed
            and (
                self.network_config.get("profile") in UNIFIED_PROFILES
                or self.network_config.get("profile") == NESSO_UNIFIED_PROFILE
                or self._plain_qemu_audio_enabled()
                or self._qemu_wifi_speaker_enabled()
            )
            and self.speaker_pcm.is_file()
        ):
            pcm = self.speaker_pcm.read_bytes()
            files["audio/speaker.pcm"] = pcm
            manifest["audio"] = {
                "bytes": len(pcm),
                "nonzeros": sum(value != 0 for value in pcm),
                "sha256": hashlib.sha256(pcm).hexdigest(),
            }
        profile = self.network_config.get("profile")
        if self._plain_qemu_audio_enabled() or profile in {
            STACKCHAN_UNIFIED_PROFILE,
            CORE2_UNIFIED_PROFILE,
            CORE2_NATIVE_VHCI_PROFILE,
            CORE2_NATIVE_HCI_PROFILE,
        }:
            data_entries = [
                ("audio/microphone-source.pcm", self.microphone_source_pcm),
            ] if audio_read_allowed else []
            if self._plain_qemu_audio_enabled() and audio_read_allowed:
                overridden = "M5SW_I2S_RX_PCM_FILE" in self.runtime_env
                manifest["audio_fixture"] = {
                    "source_kind": "explicit-diagnostic-override" if overridden else "generated-deterministic-tone",
                    "input_override": overridden,
                }
                if overridden:
                    # An unused generated fixture is not evidence of the
                    # explicitly supplied diagnostic source; never copy an
                    # arbitrary caller-selected host file into the bundle.
                    data_entries = []
                else:
                    manifest["audio_fixture"].update({
                        "sample_rate_hz": 16000,
                        "channels": 2 if self.spec.id == "cores3" else 1,
                        "sample_format": "s16le",
                        "frequency_hz": 440,
                        "duration_seconds": 1,
                    })
            if profile == STACKCHAN_UNIFIED_PROFILE:
                data_entries.extend(
                    (
                        ("ir/nec-source.rmt", self.rmt_source),
                        ("ir/nec-capture.rmt", self.rmt_capture),
                    )
                )
            for name, path in data_entries:
                if not path.is_file():
                    continue
                data = path.read_bytes()
                digest = hashlib.sha256(data).hexdigest()
                if name == "audio/microphone-source.pcm" and self.audio_fixture_path.is_file():
                    try:
                        fixture = json.loads(self.audio_fixture_path.read_bytes())
                    except (OSError, ValueError):
                        fixture = None
                    if isinstance(fixture, dict) and fixture.get("pcm_sha256") == digest:
                        manifest["audio_fixture"] = fixture
                    else:
                        manifest["audio_fixture"] = {"source_kind": "unverified_owned_pcm"}
                files[name] = data
                manifest.setdefault("device_data", {})[name] = {
                    "bytes": len(data),
                    "sha256": digest,
                }
        if profile in {NANOC6_HCI_BLE_PROFILE, NESSO_UNIFIED_PROFILE}:
            for name, path in (
                ("rmt/capture.bin", self.rmt_capture),
                ("pcm/buzzer.pcm", self.speaker_pcm),
            ):
                if not path.is_file() or (name == "pcm/buzzer.pcm" and not audio_read_allowed):
                    continue
                data = path.read_bytes()
                files[name] = data
                manifest.setdefault("device_data", {})[name] = {
                    "bytes": len(data),
                    "sha256": hashlib.sha256(data).hexdigest(),
                }
        if (
            "qom" in include
            and (self.runtime == esp32sim.RUNTIME or (
                self.spec.service_kind == "qemu" and self.runtime in QEMU_QMP_RUNTIMES
            ))
        ):
            try:
                snapshot = self.qom_snapshot(path="/machine", depth=2, max_nodes=500)
                qom_bytes = (
                    self.dir / f"qom-{snapshot['snapshot_id']}.json"
                ).read_bytes()
                files["qom/snapshot.json"] = qom_bytes
                manifest["qom"] = {
                    "snapshot_id": snapshot["snapshot_id"],
                    "path": snapshot["path"],
                    "depth": snapshot["depth"],
                    "created_at": snapshot["created_at"],
                }
            except ServiceError as error:
                manifest["qom"] = {"status": "NOT_AVAILABLE", "reason": error.message}
        if "device-state" in include and self.supports_device_state():
            state_json = json.dumps(self.device_state(), ensure_ascii=False, indent=2) + "\n"
            files["device-state.json"] = state_json.encode("utf-8")
        storage = self._storage_snapshot()
        if storage:
            files["storage/summary.json"] = (json.dumps(storage, ensure_ascii=False, indent=2) + "\n").encode()
            manifest["storage"] = storage
        if self.nvs_info:
            nvs_bytes = (
                json.dumps(
                    self.nvs_info,
                    ensure_ascii=False,
                    indent=2,
                )
                + "\n"
            ).encode()
            files["nvs/summary.json"] = nvs_bytes
            manifest["nvs"] = self.nvs_info
        if "network" in include and serial_read_allowed:
            egress_events = [
                event for event in manifest["timeline"]
                if event.get("event") in {"tcp_egress", "tcp_egress_summary", "tcp_egress_flush_failed",
                                          "uiflow_push_download_changed", "uiflow_push_download_reboot",
                                          "uiflow_push_download_revoked"}
            ]
            if egress_events:
                files["network/tcp-egress.json"] = (
                    json.dumps({"events": egress_events}, ensure_ascii=False, indent=2) + "\n"
                ).encode()
        network_dir = getattr(self, "network_dir", None)
        if isinstance(network_dir, Path) and network_dir.is_dir():
            for name, path in (
                ("network/evidence.json", network_dir / "evidence.json"),
                ("network/lifecycle.json", network_dir / "lifecycle.json"),
                ("network/serial.log", network_dir / "serial.log"),
                ("network/ble-probe.log", network_dir / "ble-probe.log"),
            ):
                if path.is_file():
                    files[name] = path.read_bytes()
            manifest["network"] = self.network_evidence()
        elif (self.runtime in QEMU_RADIO_RUNTIMES
              or ("network" in include and serial_read_allowed
                  and self.network_config.get("profile") in ESP32SIM_CAPTURE_PROFILES)):
            network_payload = self.network_evidence()
            files["network/evidence.json"] = (
                json.dumps(network_payload, ensure_ascii=False, indent=2) + "\n"
            ).encode()
            manifest["network"] = network_payload
            if self.network_pcap.is_file():
                files["network/capture.pcap"] = self.network_pcap.read_bytes()
            if self.network_pcap_summary.is_file():
                files["network/pcap-summary.json"] = (
                    self.network_pcap_summary.read_bytes()
                )
            if self.dns_fixture_log.is_file():
                files["network/dns-requests.json"] = (
                    self.dns_fixture_log.read_bytes()
                )
            if self.http_fixture_log.is_file():
                files["network/http-fixture.json"] = (
                    self.http_fixture_log.read_bytes()
                )
            if self.network_config.get("profile") in SOFTAP_PROFILE_BOARDS:
                files["network/softap-fixture.json"] = (
                    json.dumps(network_payload["softap_fixture"], indent=2) + "\n"
                ).encode()
            elif self.network_config.get("profile") == REVIEW_STA_PROFILE:
                files["network/review-sta-fixture.json"] = (
                    json.dumps(self._read_wifi_peer_receipt(self.review_sta_receipt), indent=2) + "\n"
                ).encode()
                files["network/review-sta-verdict.json"] = (
                    json.dumps({k: network_payload.get(k) for k in (
                        "status", "data_plane", "failure_codes", "assertions", "events", "isolation",
                        "pcap_isolation", "pcap_sha256", "fixture_log_sha256", "window",
                    )}, indent=2) + "\n"
                ).encode()
            elif self.network_config.get("profile") == STA_TIME_PROFILE:
                files["network/sta-time-fixture.json"] = (
                    json.dumps(network_payload["sta_time_fixture"], indent=2) + "\n"
                ).encode()
            if self.network_config.get("udp_fixture") and self.udp_fixture_log.is_file():
                files["network/udp-fixture.json"] = self.udp_fixture_log.read_bytes()
            for key in STA_STREAM_PORTS:
                if key in network_payload:
                    files[f"network/{key.replace('_', '-')}.json"] = (
                        json.dumps(network_payload[key], indent=2) + "\n"
                    ).encode()
            if self.network_isolation_path.is_file():
                files["network/isolation.json"] = (
                    self.network_isolation_path.read_bytes()
                )
        if self.virtual_flash and self.virtual_flash.is_file():
            if DeviceSession._runtime_permission_allowed(self, "flash.read"):
                flash_data = self.virtual_flash.read_bytes()
                manifest["flash"] = {
                    "size": len(flash_data),
                    "sha256": hashlib.sha256(flash_data).hexdigest(),
                    "retained": True,
                }
                if "flash" in include:
                    files["flash/virtual-flash.bin"] = flash_data
            else:
                manifest["flash"] = {
                    "status": "OMITTED",
                    "reason": "runtime_acl_flash_read_denied",
                    "policy_id": DeviceSession.runtime_acl_summary(self).get("policy_id"),
                }
        elif self.flash_info and self.runtime == esp32sim.RUNTIME:
            if "flash" in include:
                try:
                    flash_data, metadata = self.flash_get("bin")
                    files["flash/virtual-flash.bin"] = flash_data
                    manifest["flash"] = {"size": metadata["size"], "sha256": metadata["sha256"], "retained": False}
                except ServiceError as error:
                    manifest["flash"] = {"retained": False, "status": "NOT_AVAILABLE", "reason": error.code}
            else:
                manifest["flash"] = {"retained": False, "reason": "esp32sim live flash is volatile"}
        elif self.flash_info:
            manifest["flash"] = {
                "size": self.spec.flash_size,
                "sha256": self.firmware_sha,
                "retained": False,
                "reason": "session flash released after stop",
            }
        for name, data in files.items():
            manifest["files"][name] = {
                "size": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
            }
        files["manifest.json"] = (
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n"
        ).encode()
        output = io.BytesIO()
        with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for name, data in files.items():
                archive.writestr(name, data)
        self._record_event("evidence_bundle", included=sorted(include))
        return output.getvalue()

    def _resume_suspended_reset(self, qmp: QMP, previous_reset_events: int) -> None:
        # system_reset queues work. Do not continue based on a status sampled
        # before its RESET event, or if the timer already woke the guest.
        deadline = time.monotonic() + QMP_COMMAND_TIMEOUT
        while time.monotonic() < deadline:
            self._check_cancelled()
            status = (self._qmp_call("query-status").get("return") or {}).get("status")
            if qmp.host_reset_events > previous_reset_events:
                if status == "prelaunch":
                    self._check_cancelled()
                    self._qmp_call("cont")
                    return
                if status in ("running", "paused"):
                    return
            self._stop_event.wait(0.03)
        raise ServiceError("qmp_timeout", "QMP did not confirm suspended guest reset", 504)

    def reset(self) -> dict:
        self._check_cancelled()
        acl_policy_id = DeviceSession._require_runtime_permission(
            self,
            "guest.reset",
        )
        owns_program = False
        if self.program_transport:
            owns_program = self._program_lock.acquire(blocking=False)
            if not owns_program:
                raise ServiceError("program_busy", "a program transfer owns the console", 409)
        try:
            peer = getattr(self, "_unix_wifi_peer", None)
            lifecycle = self._lifecycle_operation() if peer is not None else nullcontext()
            with lifecycle, self._lock:
                suspended_qmp = None
                if self.runtime in QEMU_QMP_RUNTIMES:
                    status = (self._qmp_call("query-status").get("return") or {}).get("status")
                    if status == "suspended":
                        suspended_qmp = self._qmp
                        previous_reset_events = suspended_qmp.host_reset_events
                if peer is not None:
                    operation = UNIX_WIFI_PEER_OPERATIONS[self.network_config["profile"]]
                    self._require_runtime_permission(operation)
                    peer.invalidate_for_reset()
                capture_start_offset = None
                if isinstance(peer, PortalStationPeer):
                    try:
                        capture_size = self.network_pcap.stat().st_size
                    except FileNotFoundError:
                        pass
                    else:
                        if capture_size >= 24:
                            capture_start_offset = capture_size
                self._frame_epoch += 1
                self._preview_frames.invalidate()
                self._qmp_call("system_reset")
                if self.program_transport:
                    self._invalidate_program_loader("reset-requires-new-loader-proof")
                if self.program_transport and self._program:
                    self._program.update(state="interrupted", interrupted_at=iso_now())
                    self._persist_program()
                if suspended_qmp is not None:
                    self._resume_suspended_reset(suspended_qmp, previous_reset_events)
                if peer is not None:
                    self._check_cancelled()
                    if isinstance(peer, PortalStationPeer):
                        peer.start(capture_start_offset=capture_start_offset)
                    else:
                        peer.start()
                self._record_event(
                    "reset",
                    runtime_acl_policy_id=acl_policy_id,
                )
        finally:
            if owns_program:
                self._program_lock.release()
        return {"session_id": self.id, "state": self.state, "reset": True}

    def renew(self, ttl_seconds: int) -> dict:
        now = time.time()
        deadline = now + ttl_seconds
        if self.workbench_lease_deadline_ms is not None:
            deadline = min(deadline, self.workbench_lease_deadline_ms / 1000)
            ttl_seconds = min(ttl_seconds, max(0, math.ceil(deadline - now)))
        self.ttl_seconds = ttl_seconds
        self.expires_at = deadline
        self._persist_session()
        return self.snapshot()

    def _terminate_hci_probe(self) -> None:
        probe = self._hci_probe
        if probe is not None and probe.poll() is None:
            try:
                os.killpg(probe.pid, signal.SIGTERM)
            except (ProcessLookupError, PermissionError):
                try:
                    probe.terminate()
                except ProcessLookupError:
                    pass
            try:
                probe.wait(timeout=5)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(probe.pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    try:
                        probe.kill()
                    except ProcessLookupError:
                        pass
                probe.wait(timeout=5)
        self._hci_probe = None

        pid = self._external_hci_probe_pid
        start_token = self._external_hci_probe_start_token
        command_sha256 = self._external_hci_probe_command_sha256
        if (
            pid is not None
            and start_token
            and command_sha256
            and self._companion_process_matches(
                pid,
                start_token,
                command_sha256,
            )
        ):
            def owned() -> bool:
                return self._companion_process_matches(
                    pid,
                    start_token,
                    command_sha256,
                )

            def signal_owned(sig: signal.Signals) -> None:
                try:
                    if os.getpgid(pid) == pid:
                        os.killpg(pid, sig)
                    else:
                        os.kill(pid, sig)
                except (ProcessLookupError, PermissionError):
                    pass

            signal_owned(signal.SIGTERM)
            deadline = time.time() + 5
            while time.time() < deadline and owned():
                time.sleep(0.05)
            if owned():
                signal_owned(signal.SIGKILL)
                deadline = time.time() + 5
                while time.time() < deadline and owned():
                    time.sleep(0.05)
            if owned():
                raise ServiceError("session_cleanup_pending", "owned BLE peer did not terminate", 503)
        self._external_hci_probe_pid = None
        self._external_hci_probe_start_token = None
        self._external_hci_probe_command_sha256 = None
        if "ble" in self._companions:
            self._update_companion(
                "ble",
                state="terminated",
                ownership_verified=False,
                adopted=False,
                terminated_at=iso_now(),
            )

    def _terminate_process(self) -> None:
        external_pid = self.pid if self._reattached_process else None
        external_start = self.process_start_token
        native_gdb = self._native_vhci_gdb
        if native_gdb is not None and native_gdb.poll() is None:
            try:
                os.killpg(native_gdb.pid, signal.SIGTERM)
            except (ProcessLookupError, PermissionError):
                try:
                    native_gdb.terminate()
                except ProcessLookupError:
                    pass
            try:
                native_gdb.wait(timeout=5)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(native_gdb.pid, signal.SIGKILL)
                except (ProcessLookupError, PermissionError):
                    try:
                        native_gdb.kill()
                    except ProcessLookupError:
                        pass
                native_gdb.wait(timeout=5)
        self._native_vhci_gdb = None
        proc = self._proc
        if proc is not None and proc.poll() is None:
            isolation = self.network_config.get("policy", {}).get(
                "isolation"
            )
            termination_timeout = 20 if isolation == "namespace" else 5
            try:
                proc.terminate()
                proc.wait(timeout=termination_timeout)
            except subprocess.TimeoutExpired:
                if self.network_gateway_recovery_path.exists():
                    raise ServiceError("session_cleanup_pending", "named gateway cooperative stop is pending", 503)
                proc.kill()
                proc.wait(timeout=5)
        if proc is not None and self.network_gateway_recovery_path.exists():
            try:
                config = json.loads(self.network_sandbox_config_path.read_text())
            except (OSError, ValueError) as error:
                raise ServiceError("session_cleanup_pending", "named gateway launch config is unavailable", 503) from error
            if not isinstance(config, dict):
                raise ServiceError("session_cleanup_pending", "named gateway launch config is invalid", 503)
            receipt = self._gateway_receipt(config.get("launch_id"), self.pid, self.process_start_token)
            if not self._gateway_receipt_complete(receipt):
                self._cleanup_orphaned_gateway(receipt)
        if external_pid is not None:
            def owns_external_process() -> bool:
                identity = inspect_process(external_pid)
                return bool(
                    identity["exists"]
                    and identity["start_token"] == external_start
                    and str(self.qmp_path)
                    in str(identity["command"] or "")
                )

            if owns_external_process():
                try:
                    os.kill(external_pid, signal.SIGTERM)
                except (ProcessLookupError, PermissionError):
                    pass
                deadline = time.time() + 5
                while time.time() < deadline and owns_external_process():
                    time.sleep(0.05)
                if owns_external_process():
                    try:
                        os.kill(external_pid, signal.SIGKILL)
                    except (ProcessLookupError, PermissionError):
                        pass
                    deadline = time.time() + 5
                    while time.time() < deadline and owns_external_process():
                        time.sleep(0.05)
                if owns_external_process():
                    raise ServiceError("session_cleanup_pending", "owned QEMU process did not terminate", 503)
            self._reattached_process = False
            self.pid = None
        self._close_http_fixture()
        self._terminate_hci_probe()
        peer = getattr(self, "_unix_wifi_peer", None)
        if peer is not None:
            peer.close()
            self._unix_wifi_peer = None
        elif external_pid is not None and self.network_config.get("profile") in UNIX_WIFI_PEER_PROFILES:
            receipt_path = (self.sta_time_fixture_receipt if self.network_config["profile"] == STA_TIME_PROFILE
                            else self.review_sta_receipt if self.network_config["profile"] == REVIEW_STA_PROFILE
                            else self.softap_fixture_receipt)
            peer_receipt = self._read_wifi_peer_receipt(receipt_path)
            if peer_receipt.get("status", "NOT_RUN") != "NOT_RUN":
                atomic_write_json(receipt_path, {
                    **peer_receipt, "released": True, "status": "INTERRUPTED", "stage": "recovery",
                })
        console = getattr(self, "_console", None)
        if console is not None:
            console.close()
            self._console = None
            with self._lock:
                if self._program and self._program["state"] in {"running", "submitting", "unknown"}:
                    self._program.update(state="interrupted", interrupted_at=iso_now())
                    self._persist_program()
        if self._qmp is not None:
            try:
                self._qmp.close()
            except OSError:
                pass
            self._qmp = None
        if not self._process_identity_matches():
            if getattr(self, "program_transport", None):
                self.console_path.unlink(missing_ok=True)
            try:
                self.qmp_path.unlink()
            except FileNotFoundError:
                pass

    def _release_virtual_flash(self) -> int:
        path = self.virtual_flash
        if path is None or not path.is_file():
            self.virtual_flash = None
            return 0
        size = path.stat().st_size
        path.unlink(missing_ok=True)
        self.virtual_flash = None
        self._record_event("flash_released", bytes=size)
        return size

    def stop(
        self, purge: bool = False, *, retain_flash: bool | None = None
    ) -> dict:
        with self._stop_request_lock:
            self._stop_event.set()
            self._preview_frames.invalidate()
            previous = (self._stop_purge, self._stop_retain_flash)
            self._stop_purge = self._stop_purge or purge
            retain = (
                self.service.storage_policy.retain_session_flash
                if retain_flash is None else bool(retain_flash)
            )
            if self._stop_retain_flash is None:
                self._stop_retain_flash = retain
            elif retain_flash is not None:
                self._stop_retain_flash = self._stop_retain_flash and retain
            if previous != (self._stop_purge, self._stop_retain_flash):
                self._stop_intent_version += 1
                self._stop_complete.clear()
        if not self._lifecycle_lock.acquire(timeout=SESSION_STOP_WAIT_SECONDS):
            return self._pending_stop_snapshot()
        try:
            if self._purged_snapshot is not None:
                with self._stop_request_lock:
                    self._stop_complete.set()
                return dict(self._purged_snapshot)
            while True:
                with self._stop_request_lock:
                    purge = self._stop_purge
                    retain = self._stop_retain_flash
                    version = self._stop_intent_version
                result = self._finish_stop(purge=purge, retain_flash=retain)
                with self._stop_request_lock:
                    if purge:
                        self._purged_snapshot = dict(result)
                    if version == self._stop_intent_version or purge:
                        self._stop_complete.set()
                        return result
                    # A second request tightened cleanup while teardown was
                    # busy. Consume it before completing this transaction.
                    self._stop_complete.clear()
        except Exception as error:
            with self._lock:
                self._stop_complete.clear()
                self.state = "stopping"
                self.completed_at = None
                self.error = self._provision_error or str(error)
                self._record_event("stop_cleanup_pending", error=str(error))
                self._persist_session()
            raise
        finally:
            self._lifecycle_lock.release()

    def _finish_stop(
        self, purge: bool = False, *, retain_flash: bool | None = None
    ) -> dict:
        retain_flash = (
            self.service.storage_policy.retain_session_flash
            if retain_flash is None
            else bool(retain_flash)
        )
        with self._lock:
            if self.state in {"stopped", "failed"}:
                if self.state == "failed" and self._provision_error is None:
                    self._provision_error = self.error or "session failed"
                self._terminate_runtime()
                if self.runtime in QEMU_RADIO_RUNTIMES:
                    self._finalize_network_capture()
                release_error = self._release_worker_lease(
                    state=self.state,
                    error=self.error,
                )
                if release_error:
                    raise ServiceError("worker_lease_release_pending", release_error, 503)
                if not purge and not retain_flash:
                    self._release_virtual_flash()
                self._persist_session()
                self._stop_complete.set()
                result = self.snapshot()
                if purge:
                    observe = getattr(self.service, "_observe_session", None)
                    if observe is not None:
                        observe(self, purged=True)
                    shutil.rmtree(self.dir, ignore_errors=True)
                    result["flash_retained"] = False
                return result
            if self.state in {"running", "booting"} and self.spec.has_display:
                try:
                    self.frame_metrics(force_persist=True)
                except ServiceError:
                    pass
            if self.state == "running" and self.spec.state_probes:
                try:
                    self.device_state()
                except ServiceError:
                    pass
            if self.units and self.state in {"running", "booting"}:
                try:
                    self.unit_state()
                except (ServiceError, UnitError, OSError):
                    pass
            if self.runtime in QEMU_RADIO_RUNTIMES:
                try:
                    self.network_evidence()
                except ServiceError:
                    pass
            self.state = "stopping"
            if self._qmp is not None:
                try:
                    self._qmp.cmd("quit")
                except (OSError, RuntimeError):
                    pass
            self._terminate_runtime()
            if (self.runtime in QEMU_RADIO_RUNTIMES
                    or self.network_config.get("profile") in ESP32SIM_CAPTURE_PROFILES):
                self._finalize_network_capture()
                self.network_result = self.network_evidence()
            if self.runtime == "network":
                evidence = self.network_evidence()
                if evidence.get("status") != "RUNNING":
                    self.network_result = evidence
            network_status = str(
                (self.network_result or {}).get("status", "RUNNING")
            )
            if self._provision_error is not None:
                self.state = "failed"
                self.error = self._provision_error
                self._record_event("failed", error=self.error)
            elif self.runtime == "network" and network_status not in {
                "PASS",
                "PARTIAL",
                "RUNNING",
            }:
                self.state = "failed"
                self.error = (
                    f"network lane completed with status {network_status}"
                )
            else:
                self.state = "stopped"
            self.completed_at = iso_now()
            self._record_event("stopped", purge=purge)
            release_error = self._release_worker_lease(
                state=self.state,
                error=self.error,
            )
            if release_error:
                raise ServiceError("worker_lease_release_pending", release_error, 503)
            if not purge and not retain_flash:
                self._release_virtual_flash()
            self._stop_complete.set()
            result = self.snapshot()
            self._persist_session()
        if purge:
            observe = getattr(self.service, "_observe_session", None)
            if observe is not None:
                observe(self, purged=True)
            shutil.rmtree(self.dir, ignore_errors=True)
            result["flash_retained"] = False
        return result


class NetworkDeviceSession(DeviceSession):
    """One-shot network/BLE proof executed through the reusable network lane."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.network_dir = self.dir / "network"
        self.network_dir.mkdir(parents=True, exist_ok=True)
        self.serial0 = self.network_dir / "serial.log"
        self.serial1 = self.network_dir / "serial1.log"
        self.stdout_path = self.dir / "network-runner.stdout"
        self.stderr_path = self.dir / "network-runner.stderr"
        self._network_runner_command_sha256: str | None = None
        self._persist_session()

    def _provision_runtime(self) -> None:
        self._set_state("flashing")
        self.virtual_flash = self.dir / "virtual-flash.bin"
        shutil.copyfile(self.firmware_path, self.virtual_flash)
        self._check_cancelled()
        self.flash_info = {
            "transport": "network-direct-image",
            "verified": self.virtual_flash.stat().st_size == self.spec.flash_size,
            "flash_size": self.spec.flash_size,
            "firmware_sha256": self.firmware_sha,
            "session_isolated_copy": True,
        }
        self._record_event("flash_prepared", **self.flash_info)
        self._persist_session()
        self._set_state("booting")
        self._launch()
        self._set_state("running")

    def _launch(self) -> None:
        self._check_cancelled()
        assert self.virtual_flash is not None
        chip = self.network_config.get("chip")
        if not chip:
            raise ServiceError(
                "network_not_supported",
                f"{self.spec.id} has no esp-emu network chip",
                409,
            )
        emulator = Path(
            os.environ.get("M5_NETWORK_EMULATOR", str(DEFAULT_NETWORK_EMULATOR))
        )
        if not emulator.is_file():
            raise RuntimeError(f"network emulator is missing: {emulator}")
        profile = self.network_config.get("profile")
        elf_artifact_id = self.network_config.get("elf_artifact_id")
        command = [
            sys.executable,
            str(NETWORK_LANE),
            "--profile",
            str(profile),
            "--chip",
            str(chip),
            "--firmware",
            str(self.virtual_flash),
            "--emulator",
            str(emulator),
            "--out-dir",
            str(self.network_dir),
            "--timeout",
            str(self.network_config.get("timeout_seconds", 60)),
            "--ssid",
            str(self.network_config.get("wifi_ssid", "myssid")),
            "--password",
            str(self.network_config.get("wifi_password", "mypassword")),
            "--wifi-auth",
            str(self.network_config.get("wifi_auth", "wpa2-wpa3")),
            "--psram-size",
            str(self.network_config.get("psram_size", "8M")),
            "--net-mode",
            str(self.network_config.get("net_mode", "user")),
            "--console-mode",
            str(self.network_config.get("console_mode", "uart0")),
            "--ble-name",
            str(self.network_config.get("ble_name", "M5-NETWORK-LANE")),
            "--wifi" if self.network_config.get("wifi") else "--no-wifi",
            "--ble" if self.network_config.get("ble") else "--no-ble",
            "--tcp" if self.network_config.get("tcp") else "--no-tcp",
            "--json",
        ]
        if elf_artifact_id:
            command.extend(
                [
                    "--elf",
                    str(self.service.artifacts.path(str(elf_artifact_id))),
                ]
            )
        firmware_ap_password = self.network_config.get(
            "firmware_ap_password"
        )
        if firmware_ap_password is not None:
            command.extend(
                ["--firmware-ap-password", str(firmware_ap_password)]
            )
        for hostfwd in self.network_config.get("hostfwd", []):
            command.extend(["--hostfwd", str(hostfwd)])
        for marker in self.network_config.get("expected_markers", []):
            command.extend(["--expect", str(marker)])
        for i2c_device in self.network_config.get("i2c_devices", []):
            command.extend(["--i2c-dev", str(i2c_device)])
        env = os.environ.copy()
        env["PYTHONPATH"] = os.pathsep.join(
            filter(
                None,
                [
                    str(ROOT / ".work/py"),
                    env.get("PYTHONPATH", ""),
                ],
            )
        )
        stdout = self.stdout_path.open("wb")
        stderr = self.stderr_path.open("wb")
        try:
            self._check_cancelled()
            self._proc = subprocess.Popen(
                command,
                cwd=ROOT,
                env=env,
                stdout=stdout,
                stderr=stderr,
                start_new_session=True,
            )
            self._check_cancelled()
        finally:
            stdout.close()
            stderr.close()
        self.pid = self._proc.pid
        identity = inspect_process(self.pid)
        self.process_start_token = identity.get("start_token")
        command_text = identity.get("command")
        self._network_runner_command_sha256 = (
            hashlib.sha256(command_text.encode()).hexdigest()
            if command_text else None
        )
        self._persist_session()
        self._record_event(
            "network_started",
            profile=profile,
            chip=chip,
            pid=self.pid,
        )
        threading.Thread(
            target=self._monitor_network_process,
            name=f"m5-network-monitor-{self.id}",
            daemon=True,
        ).start()

    def _network_evidence_path(self) -> Path:
        return self.network_dir / "evidence.json"

    def network_evidence(self) -> dict:
        evidence_path = self._network_evidence_path()
        if evidence_path.is_file():
            try:
                payload = json.loads(evidence_path.read_text())
                if isinstance(payload, dict):
                    return payload
            except json.JSONDecodeError:
                pass
        return {
            "schema_version": 1,
            "kind": "m5stack-network-lane-proof",
            "scope": "simulation-only-not-hardware-validation",
            "status": self.network_result.get("status", "RUNNING")
            if self.network_result
            else "RUNNING",
            "session_id": self.id,
            "profile": self.network_config.get("profile"),
        }

    def _monitor_network_process(self) -> None:
        proc = self._proc
        if proc is None:
            return
        returncode = proc.wait()
        self._handle_process_exit(returncode)

    def _handle_process_exit(self, returncode: int | None) -> None:
        with self._lock:
            if self._lifecycle_depth or self._stop_event.is_set():
                return
            try:
                self._verify_network_cleanup()
            except ServiceError as error:
                self._request_failure(error)
                self.state = "stopping"
                self._record_event("stop_cleanup_pending", error=str(error))
                self._persist_session()
                return
            if self.state not in ACTIVE_STATES:
                return
            evidence_path = self._network_evidence_path()
            evidence: dict | None = None
            if evidence_path.is_file():
                try:
                    candidate = json.loads(evidence_path.read_text())
                    if isinstance(candidate, dict):
                        evidence = candidate
                except json.JSONDecodeError:
                    evidence = None
            if evidence is None:
                super()._handle_process_exit(returncode)
                return
            self.network_result = evidence
            status = str(evidence.get("status") or "FAIL")
            self.state = "stopped" if status in {"PASS", "PARTIAL"} else "failed"
            self.error = (
                None
                if status in {"PASS", "PARTIAL"}
                else f"network lane completed with status {status}"
            )
            self.completed_at = self.completed_at or iso_now()
            self._record_event(
                "network_completed",
                status=status,
                returncode=returncode,
                evidence=self._network_evidence_path().name,
            )
            if not self.service.storage_policy.retain_session_flash:
                self._release_virtual_flash()
            release_error = self._release_worker_lease(state=self.state, error=self.error)
            if release_error:
                self.state = "stopping"
                self.completed_at = None
                self._stop_event.set()
            self._persist_session()

    def _terminate_process(self) -> None:
        proc = self._proc
        if proc is not None and proc.poll() is None:
            try:
                if os.name == "posix":
                    os.killpg(proc.pid, signal.SIGTERM)
                else:
                    proc.terminate()
            except (OSError, ProcessLookupError):
                proc.terminate()
            try:
                # Runner cleanup can terminate two independent process groups,
                # each with TERM/KILL grace. Do not kill it mid-finally at 8s.
                proc.wait(timeout=30)
            except subprocess.TimeoutExpired:
                try:
                    if os.name == "posix":
                        os.killpg(proc.pid, signal.SIGKILL)
                    else:
                        proc.kill()
                except (OSError, ProcessLookupError):
                    proc.kill()
                proc.wait(timeout=5)
        self._verify_network_cleanup()

    def _verify_network_cleanup(self) -> None:
        proc = self._proc
        if proc is None:
            return
        path = self.network_dir / "lifecycle.json"
        if not path.is_file() and proc.poll() in {-signal.SIGTERM, -signal.SIGINT}:
            # The runner atomically journals before its first child creation.
            # A default-signal exit without a receipt is the pre-child path.
            return
        try:
            receipt = json.loads(path.read_text())
        except (OSError, ValueError):
            receipt = {}
        if not isinstance(receipt, dict):
            receipt = {}
        runner = receipt.get("runner") or {}
        if not isinstance(runner, dict):
            runner = {}
        children = receipt.get("children")
        complete = (
            receipt.get("schema_version") == 1
            and proc.poll() is not None
            and receipt.get("kind") == "m5stack-network-lane-lifecycle"
            and receipt.get("state") == "cleanup-complete"
            and receipt.get("cleanup_complete") is True
            and runner.get("pid") == proc.pid
            and (not self.process_start_token or runner.get("start_token") == self.process_start_token)
            and (not self._network_runner_command_sha256 or runner.get("command_sha256") == self._network_runner_command_sha256)
            and isinstance(children, dict)
            and set(children) == {"ble", "emulator"}
            and all(child is None or (
                isinstance(child, dict)
                and child.get("state") == "exited"
                and type(child.get("returncode")) is int
            ) for child in children.values())
        )
        if not complete:
            raise ServiceError(
                "session_cleanup_pending",
                "network runner child cleanup is unconfirmed; lease and ownership retained",
                503,
            )

    def _unavailable(self, feature: str):
        raise ServiceError(
            "runtime_feature_not_available",
            f"{feature} is not available in a network-only session",
            409,
        )

    def frame_metrics(self, *, analyze: bool = True, force_persist: bool = False):
        self._unavailable("framebuffer capture")

    def frame_png(self):
        self._unavailable("framebuffer capture")

    def device_state(self):
        self._unavailable("board device state")

    def inject(self, payload: dict):
        self._check_cancelled()
        self._unavailable("input injection")

    def qom_set(self, payload: dict):
        self._check_cancelled()
        self._unavailable("QOM")

    def qom_get(self, path: str, prop: str):
        self._unavailable("QOM")

    def qom_list(self, path: str = "/machine"):
        self._unavailable("QOM")

    def qom_snapshot(
        self, path: str = "/machine", depth: int = 2, max_nodes: int = 500
    ):
        self._unavailable("QOM")

    def qom_diff(self, before: str, after: str):
        self._unavailable("QOM")

    def reset(self):
        self._check_cancelled()
        self._unavailable("network session reset")


_TAB5_SD_BOARDS = frozenset({"st7123", "gt911-ili9881c"})
# ESP-EMU's SDHC CSD represents capacity in units of 512 KiB.
_TAB5_SD_CAPACITY_UNIT = 512 * 1024


def _probe_tab5_symbols(spec: DeviceSpec, firmware_source: str, original: bytes, actual: bytes) -> tuple[dict, bytes | None]:
    """Identify the selected app and any exact symbol match before choosing a backend."""
    try:
        identity = admit_tab5_image(
            original, actual, None, probe_only=True,
            allow_ota0=firmware_source != "reference",
        )
    except ValueError as error:
        if firmware_source == "reference":
            raise ServiceError("invalid_tab5_image", str(error), 400) from error
        # Generic intake already admits uploaded P4 images. Identity can
        # remain unresolved while the native DSI lane observes the guest.
        identity = {
            "application": None, "elf_sha256": None,
            "gdb_app_identity_matched": False,
            "symbols_unavailable_reason": str(error),
        }
    configured = spec.elf
    elf_bytes = configured.read_bytes() if configured and configured.is_file() else None
    elf_sha = hashlib.sha256(elf_bytes).hexdigest() if elf_bytes is not None else None
    application = identity["application"] or {}
    if application.get("selection") == "ota0_erased_otadata":
        identity["symbols_unavailable_reason"] = "Tab5 source ELF binding requires a factory application"
    elif elf_sha and elf_sha == application.get("elf_sha256"):
        identity.update(elf_sha256=elf_sha, gdb_app_identity_matched=True)
        return identity, elf_bytes
    elif firmware_source == "reference":
        raise ServiceError(
            "tab5_elf_mismatch",
            "Tab5 reference ELF does not match the actual application; "
            "framebuffer and touch symbols are unsafe", 409,
        )
    return identity, None


class Tab5DeviceSession(DeviceSession):
    """Tab5 esp-emu session with native DSI or matching-ELF framebuffer capture."""

    def __init__(
        self, *args, speaker_capture: bool = False,
        speaker_recording_generation: str | None = None,
        microphone_wav_artifact_id: str | None = None, **kwargs,
    ):
        self._tab5_microphone_artifact_id = microphone_wav_artifact_id
        self._speaker_recording_generation = speaker_recording_generation
        super().__init__(*args, **kwargs)
        self._c6_proc: subprocess.Popen | None = None
        self._capture_tab5_speaker = speaker_capture
        self._gdb_port: int | None = None
        self._hosted_socket = Path("/tmp") / f"m5-service-tab5-{self.id}.sock"
        self._tab5_elf: Path | None = None
        self._tab5_efuse = self.dir / "runtime.efuse"
        self._tab5_dsi_emulator: Path | None = None
        self._tab5_dsi: Tab5DsiReceiver | None = None
        self._tab5_rendered_frame: tuple[DsiFrame, dict] | None = None
        self._tab5_dsi_devices: tuple[str, ...] = ()
        self._tab5_gt911_board: Path | None = None
        self._tab5_st7123_board: Path | None = None
        self._tab5_st7123_touch_enabled = False
        self._tab5_st7123_hold_enabled = False
        self._tab5_st7123_drag_enabled = False
        self._tab5_native_touch: Tab5Gt911Touch | Tab5St7123Touch | None = None

    def _session_record(self) -> dict:
        record = super()._session_record()
        if self._speaker_recording_generation:
            record["speaker_recording_generation"] = self._speaker_recording_generation
        return record

    def _prepare_tab5_identity(self) -> dict:
        """Admit the actual session image before starting either companion."""
        assert self.virtual_flash is not None
        original = self.firmware_path.read_bytes()
        if hashlib.sha256(original).hexdigest() != self.firmware_sha:
            raise ServiceError(
                "firmware_hash_mismatch", "Tab5 source firmware changed before launch", 409
            )
        actual = self.virtual_flash.read_bytes()
        expected = _padded(original, self.spec.flash_size)
        if actual != expected:
            raise ServiceError(
                "tab5_flash_mismatch",
                "Tab5 execution image changed the admitted firmware bytes", 409,
            )
        identity, elf_bytes = _probe_tab5_symbols(self.spec, self.firmware_source, original, actual)
        self._tab5_elf = None
        if elf_bytes is not None:
            self._tab5_elf = self.dir / "runtime.elf"
            self._tab5_elf.write_bytes(elf_bytes)
        # An uploaded image may boot without the service reference's ELF. Never
        # hand symbols from another build to either esp-emu or the GDB helpers.
        identity["symbols_status"] = "matched" if self._tab5_elf else "unavailable"
        candidate = getattr(self.service, "tab5_dsi_emulator", "")
        part = getattr(self.service, "tab5_gt911_part", "")
        codec_part = (
            getattr(self.service, "tab5_userdemo_codec_part", "")
            if self.firmware_sha == TAB5_USERDEMO_FLASH_SHA256 else ""
        )
        allowed_firmware = getattr(self.service, "tab5_dsi_firmware_sha256s", frozenset())
        excluded = bool(allowed_firmware and self.firmware_sha not in allowed_firmware)
        if self._tab5_elf and not codec_part:
            identity["frame_capture_admission"] = "matching_elf"
        elif not candidate:
            identity["frame_capture_admission"] = "native_dsi_not_configured"
        elif excluded:
            identity["frame_capture_admission"] = "native_dsi_firmware_not_admitted"
        else:
            identity["frame_capture_admission"] = "native_dsi"
        if excluded:
            candidate = part = ""
        if part and not candidate and self._tab5_elf is None:
            raise ServiceError(
                "tab5_gt911_part_unavailable", "Tab5 GT911 requires the native DSI runtime", 409
            )
        if candidate and (self._tab5_elf is None or codec_part):
            self._tab5_dsi_emulator = tab5_dsi_runtime(candidate)
            identity.update(frame_capture="esp-emu-dsi", runtime_sha256=TAB5_DSI_RUNTIME_SHA256)
            board = getattr(self.service, "tab5_dsi_board_overrides", {}).get(
                self.firmware_sha, getattr(self.service, "tab5_dsi_board", "")
            )
            self._tab5_dsi_devices = tab5_dsi_board_devices(board)
            if board:
                identity.update(panel_board=board, touch_model="idle-identification-registers")
            if board == "st7123":
                st_touch_part = getattr(self.service, "tab5_st7123_touch_part", "")
                if st_touch_part:
                    self._tab5_st7123_board, digest = stage_tab5_st7123_touch_part(st_touch_part, self.dir)
                    self._tab5_st7123_touch_enabled = True
                    self._tab5_st7123_drag_enabled = digest in {
                        TAB5_ST7123_DRAG_PART_SHA256, *TAB5_ST7123_POWER_PART_SHA256S,
                    }
                    if digest in TAB5_ST7123_POWER_PART_SHA256S:
                        identity["power_model"] = "esp-emu-tab5-standby-latch"
                    self._tab5_st7123_hold_enabled = (
                        self._tab5_st7123_drag_enabled or digest == TAB5_ST7123_HOLD_PART_SHA256
                    )
                    identity.update(
                        touch_model="esp-emu-st7123", touch_part_sha256=digest,
                        touch_coordinate_space="panel-native",
                        touch_hold_supported=self._tab5_st7123_hold_enabled,
                        touch_drag_supported=self._tab5_st7123_drag_enabled,
                    )
                else:
                    self._tab5_st7123_board = stage_tab5_st7123_i2c_part(
                        getattr(self.service, "tab5_st7123_i2c_part", ""), self.dir,
                    )
                    digest = TAB5_ST7123_I2C_PART_SHA256
                identity.update(
                    board_probe="esp-emu-gpio-i2c",
                    board_probe_part_sha256=digest,
                )
            elif part or codec_part:
                self._tab5_gt911_board, digest = stage_tab5_gt911_part(
                    codec_part or part, board, self.dir, codec_control=bool(codec_part),
                )
                identity.update(
                    touch_model="esp-emu-gt911",
                    touch_part_sha256=digest,
                    touch_coordinate_space="panel-native",
                )
                if codec_part and self._capture_tab5_speaker:
                    identity["speaker_capture"] = TAB5_AUDIO_SOURCE
                if codec_part and self._tab5_microphone_artifact_id:
                    artifact_id = self._tab5_microphone_artifact_id
                    wav, identity["microphone"] = read_tab5_microphone_artifact(
                        self.service.artifacts.path(artifact_id), artifact_id,
                    )
                    path = self.dir / "tab5-microphone.wav"
                    path.write_bytes(wav)
                    path.chmod(0o600)
        if self._tab5_microphone_artifact_id and "microphone" not in identity:
            raise ServiceError(
                "audio_unsupported", "Tab5 microphone requires the admitted native UserDemo codec", 409,
            )
        assert self.spec.efuse is not None
        seed = self.spec.efuse.read_bytes()
        self._tab5_efuse.write_bytes(seed)
        self._tab5_efuse.chmod(0o600)
        identity.update(
            input_firmware_sha256=self.firmware_sha,
            execution_firmware_sha256=hashlib.sha256(actual).hexdigest(),
            application_bytes_unchanged=True,
            efuse_input_sha256=hashlib.sha256(seed).hexdigest(),
            efuse_session_owned=True,
        )
        return identity

    def _require_tab5_symbols(self, code: str, operation: str) -> Path:
        identity = (self.flash_info or {}).get("tab5", {})
        if not self._tab5_elf or not identity.get("gdb_app_identity_matched"):
            details = {}
            admission = identity.get("frame_capture_admission")
            if code == "screenshot_requires_matching_elf" and admission in (
                "native_dsi_not_configured", "native_dsi_firmware_not_admitted",
            ):
                details["capture_admission"] = admission
            raise ServiceError(
                code, f"Tab5 {operation} requires an ELF matching this session's application", 409, **details
            )
        try:
            actual_sha = hashlib.sha256(self._tab5_elf.read_bytes()).hexdigest()
        except OSError as error:
            raise ServiceError(
                "tab5_elf_mismatch", "Tab5 session ELF is unavailable after admission", 409
            ) from error
        if actual_sha != identity.get("elf_sha256"):
            raise ServiceError(
                "tab5_elf_mismatch", "Tab5 session ELF changed after admission", 409
            )
        return self._tab5_elf

    def _provision_runtime(self) -> None:
        self._set_state("flashing")
        prepared = self.service.prepare_flash(
            self.spec, self.firmware_path, self.firmware_sha
        )
        self._check_cancelled()
        self.virtual_flash = self.dir / "virtual-flash.bin"
        shutil.copyfile(prepared["path"], self.virtual_flash)
        self._check_cancelled()
        self.flash_info = {
            **prepared["info"],
            "session_isolated_copy": True,
            "tab5": self._prepare_tab5_identity(),
        }
        self._record_event("flash_prepared", **self.flash_info)
        self._prepare_sd_image()
        self._persist_session()
        self._set_state("booting")
        self._launch_tab5()
        if self.ready_conditions:
            self.wait_ready(
                {
                    "timeout_seconds": self.ready_timeout,
                    **self.ready_conditions,
                }
            )
        elif self.ready_marker:
            self.wait_for_marker(self.ready_marker, self.ready_timeout)
        self._set_state("running")

    def _tab5_sd_launch_args(self) -> list[str]:
        if not self.storage_config:
            return []
        if self._tab5_dsi_emulator is None:
            raise ServiceError("storage_not_supported", "Tab5 SD requires the native DSI runtime", 409)
        image = self.sd_card_image
        media = self.storage_info or {}
        try:
            info = image.lstat()
            disk_path = image.resolve(strict=True)
            session_dir = self.dir.resolve(strict=True)
        except (OSError, RuntimeError) as error:
            raise ServiceError("sd_media_unavailable", "session SD image is unavailable", 409) from error
        if (not stat.S_ISREG(info.st_mode) or info.st_size != media.get("bytes")
                or media.get("artifact_id") != self.storage_config["sd_image_artifact_id"]
                or media.get("session_isolated_copy") is not True
                or disk_path.parent != session_dir or "," in str(disk_path)):
            raise ServiceError("invalid_storage_image", "invalid session-owned Tab5 SD image", 409)
        # ESP-Hosted reserves slot 1 for the ESP32-C6 companion.
        return ["--sd", f"{disk_path},slot=0"]

    def _launch_tab5(self) -> None:
        self._check_cancelled()
        if self._tab5_speaker_enabled():
            (self.dir / "tab5-speaker.wav").unlink(missing_ok=True)
            self._speaker_recording_generation = uuid.uuid4().hex
        assert self.virtual_flash is not None
        assert self.spec.emulator is not None
        assert self.spec.rom is not None
        assert self.spec.efuse is not None
        assert self.spec.c6_firmware is not None
        emulator = self.spec.emulator
        if self._tab5_dsi_emulator is not None:
            emulator = tab5_dsi_runtime(str(self._tab5_dsi_emulator))
        elf = (
            self._require_tab5_symbols("tab5_elf_mismatch", "launch")
            if self._tab5_elf else None
        )
        if elf:
            try:
                admit_tab5_image(
                    self.firmware_path.read_bytes(), self.virtual_flash.read_bytes(),
                    elf, probe_only=False,
                )
            except ValueError as error:
                raise ServiceError(
                    "tab5_elf_mismatch", f"Tab5 application changed before launch: {error}", 409
                ) from error
        if (not self._tab5_efuse.is_file()
                or self._tab5_efuse.resolve() == self.spec.efuse.resolve()):
            raise ServiceError(
                "tab5_efuse_not_isolated",
                "Tab5 requires a session-owned eFuse seed before launch", 409,
            )
        save_args = []
        if self._tab5_dsi_emulator is not None:
            try:
                flash = self.virtual_flash.lstat()
                isolated = (
                    self.virtual_flash.resolve() == self.dir.resolve() / "virtual-flash.bin"
                    and stat.S_ISREG(flash.st_mode) and flash.st_nlink == 1
                    and flash.st_size == self.spec.flash_size
                )
            except (OSError, RuntimeError):
                isolated = False
            if not isolated:
                raise ServiceError(
                    "tab5_flash_not_isolated", "Tab5 Flash writeback requires a session-owned image", 409,
                )
            # The qualified runtime flushes P4 Flash on orderly exit. The C6 seed is shared.
            save_args = ["--save-state"]
        sd_args = self._tab5_sd_launch_args()
        audio_args = []
        if self._tab5_speaker_enabled():
            audio_args.extend(["--i2s-wav", str(self.dir / "tab5-speaker.wav")])
        microphone = (self.flash_info or {}).get("tab5", {}).get("microphone")
        if microphone:
            path = self.dir / "tab5-microphone.wav"
            read_tab5_microphone_artifact(path, microphone["artifact_id"])
            audio_args.extend(["--i2s-wav-in", str(path)])
        if audio_args:
            audio_args.extend(["--i2s-instance", "1"])
        try:
            self._hosted_socket.unlink()
        except FileNotFoundError:
            pass
        launch_env = os.environ.copy()
        launch_env.update(self.spec.env)
        launch_env.update(self.runtime_env)
        with (self.dir / "c6.log").open("wb") as c6_stdout:
            self._check_cancelled()
            self._c6_proc = subprocess.Popen(
                [
                    str(emulator),
                    "--chip", "esp32c6",
                    "--firmware", str(self.spec.c6_firmware),
                    "--hosted", f"bridge:slave:{self._hosted_socket}",
                ],
                cwd=ROOT,
                env=launch_env,
                stdout=c6_stdout,
                stderr=subprocess.STDOUT,
            )
            self._check_cancelled()
            wait_for_fs_path(self._hosted_socket, self._c6_proc, 25)
            self._check_cancelled()
        self._gdb_port = free_tcp_port()
        p4_stdout = self._open_new_serial_capture()
        p4_stderr = self.stderr_path.open("wb")
        command = [
            str(emulator),
            "--chip", "esp32p4",
            "--firmware", str(self.virtual_flash),
            "--rom", str(self.spec.rom),
            "--efuse", str(self._tab5_efuse),
            "--hosted", f"bridge:host:{self._hosted_socket}",
            "--hosted-reset-gpio", "15",
            "--hosted-reset-active-high",
            "--psram-size", "32M",
            "--console", "uart0",
            "--gdb", str(self._gdb_port),
            "--timeout", f"{int(self.ttl_seconds + 120)}s",
        ]
        command.extend(save_args)
        command.extend(sd_args)
        command.extend(audio_args)
        if elf:
            command.extend(["--elf", str(elf)])
        touch_board = self._tab5_gt911_board
        touch_port = None
        if self._tab5_st7123_touch_enabled:
            touch_board = self._tab5_st7123_board
        if touch_board is not None:
            touch_port = free_tcp_port()
            command.extend([
                "--cosim-board", str(touch_board),
                "--control-tcp", f"127.0.0.1:{touch_port}",
            ])
        else:
            for i2c_device in (*TAB5_I2C_DEVICES, *self._tab5_dsi_devices):
                command.extend(["--i2c-dev", i2c_device])
            if self._tab5_st7123_board is not None:
                command.extend(["--cosim-board", str(self._tab5_st7123_board)])
        dsi_port = free_tcp_port() if self._tab5_dsi_emulator is not None else None
        if dsi_port is not None:
            command.extend(["--cosim-tcp", f"127.0.0.1:{dsi_port}"])
        try:
            self._check_cancelled()
            self._proc = subprocess.Popen(
                command,
                cwd=ROOT,
                env=launch_env,
                stdout=p4_stdout,
                stderr=p4_stderr,
            )
            if dsi_port is not None:
                self._tab5_dsi = Tab5DsiReceiver(dsi_port)
                self._tab5_dsi.start()
            self._check_cancelled()
        finally:
            p4_stdout.close()
            p4_stderr.close()
        self.pid = self._proc.pid
        self._persist_session()
        wait_for_tcp_port(self._gdb_port, self._proc, 25)
        if touch_port is not None:
            wait_for_tcp_port(touch_port, self._proc, 8)
            controller = Tab5St7123Touch if self._tab5_st7123_touch_enabled else Tab5Gt911Touch
            self._tab5_native_touch = controller(touch_port)
        self._check_cancelled()

    def _close_dsi_receiver(self) -> None:
        with self._lock:
            receiver = self._tab5_dsi
            self._tab5_dsi = None
            self._tab5_rendered_frame = None
        if receiver is not None:
            receiver.close()

    def _terminate_tab5(self) -> int | None:
        self._tab5_native_touch = None
        self._close_dsi_receiver()
        p4_exit_code = None
        for proc in (self._proc, self._c6_proc):
            if proc is not None and proc.poll() is None:
                try:
                    proc.send_signal(signal.SIGINT)
                except ProcessLookupError:
                    pass
        for proc in (self._proc, self._c6_proc):
            if proc is None:
                continue
            try:
                exit_code = proc.wait(timeout=15)
            except subprocess.TimeoutExpired:
                proc.kill()
                exit_code = proc.wait(timeout=5)
            if proc is self._proc:
                p4_exit_code = exit_code
        self._proc = None
        self._c6_proc = None
        try:
            self._hosted_socket.unlink()
        except FileNotFoundError:
            pass
        return p4_exit_code

    def frame_metrics(
        self, *, analyze: bool = True, force_persist: bool = False
    ) -> dict:
        if self.state not in {"running", "booting"} or self._gdb_port is None:
            persisted = self.persisted_frame_metrics()
            if persisted:
                return persisted
            raise ServiceError(
                "session_not_running", f"session state is {self.state}", 409
            )
        if self._tab5_dsi_emulator is not None:
            return self._dsi_frame_metrics(analyze=analyze, force_persist=force_persist)
        elf = self._require_tab5_symbols("screenshot_requires_matching_elf", "screenshot capture")
        name = f"api-frame-{uuid.uuid4().hex}"
        raw_width, raw_height, raw565, _ = capture_framebuffer(
            elf, self._gdb_port, self.dir, name
        )
        width, height, oriented = orient_rgb565(
            raw565, raw_width, raw_height, 1
        )
        pixels = rgb565_to_rgb(oriented)
        png = self.dir / f"{name}.png"
        write_tab5_png(png, width, height, pixels)
        try:
            png_bytes = png.read_bytes()
            metrics = {
                "png": png_bytes,
                "width": width,
                "height": height,
                "png_bytes": len(png_bytes),
                "source": "live",
            }
            if analyze:
                nonblack, unique_colors = rgb_metrics(pixels)
                metrics["nonblack_pixels"] = nonblack
                metrics["unique_colors"] = unique_colors
            if force_persist or time.monotonic() - self._last_frame_persisted_at >= 1:
                self._persist_frame(metrics)
            return metrics
        finally:
            png.unlink(missing_ok=True)
            (self.dir / f"{name}.rgb565").unlink(missing_ok=True)

    def _dsi_frame_metrics(self, *, analyze: bool, force_persist: bool) -> dict:
        with self._lock:
            if self.state not in {"booting", "running"}:
                persisted = self.persisted_frame_metrics()
                if persisted is not None:
                    return persisted
                raise ServiceError("session_not_running", f"session state is {self.state}", 409)
            receiver = self._tab5_dsi
            frame, capture_status = receiver.snapshot() if receiver else (None, "starting")
            if frame is None:
                raise ServiceError(
                    "tab5_dsi_frame_unavailable", "Tab5 has not delivered a complete native DSI frame", 409,
                    capture_status=capture_status,
                )
            rendered = self._tab5_rendered_frame
            pixels = None
            if rendered is None or rendered[0] is not frame:
                pixels = self._dsi_rgb_pixels(frame)
                png = self.dir / f"dsi-frame-{uuid.uuid4().hex}.png"
                try:
                    write_rgb_png(png, frame.width, frame.height, pixels)
                    png_bytes = png.read_bytes()
                finally:
                    png.unlink(missing_ok=True)
                metrics = {
                    "png": png_bytes,
                    "width": frame.width,
                    "height": frame.height,
                    "png_bytes": len(png_bytes),
                    "source": "live",
                    "capture_backend": "esp-emu-dsi",
                    "capture_frame_number": frame.number,
                    "capture_guest_time_ns": frame.guest_time_ns,
                    "captured_at": datetime.fromtimestamp(frame.captured_at, timezone.utc).isoformat(),
                }
                self._tab5_rendered_frame = frame, metrics
            else:
                metrics = rendered[1]
            if analyze and "nonblack_pixels" not in metrics:
                nonblack, unique_colors = rgb_metrics(pixels if pixels is not None else self._dsi_rgb_pixels(frame))
                metrics.update(nonblack_pixels=nonblack, unique_colors=unique_colors)
            result = dict(metrics)
            if not analyze:
                result.pop("nonblack_pixels", None)
                result.pop("unique_colors", None)
            if force_persist or time.monotonic() - self._last_frame_persisted_at >= 1:
                self._persist_frame(result)
            return result

    @staticmethod
    def _dsi_rgb_pixels(frame: DsiFrame) -> bytes:
        if frame.pixel_format == RGB565_LE:
            return rgb565_to_rgb(frame.pixels)
        rgb = bytearray(len(frame.pixels))
        rgb[0::3], rgb[1::3], rgb[2::3] = frame.pixels[2::3], frame.pixels[1::3], frame.pixels[0::3]
        return bytes(rgb)

    def frame_png(self) -> tuple[bytes, int, int]:
        metrics = self.frame_metrics(analyze=False)
        return metrics["png"], metrics["width"], metrics["height"]

    def inject(self, payload: dict) -> dict:
        self._check_cancelled()
        if self.state != "running" or self._gdb_port is None:
            raise ServiceError(
                "session_not_running", f"session state is {self.state}", 409
            )
        if not isinstance(payload, dict):
            raise ServiceError("invalid_input", "input must be an object", 400)
        if self._tab5_gt911_board is not None or self._tab5_st7123_touch_enabled:
            return self._inject_tab5_native_touch(payload)
        kind = payload.get("kind")
        if kind not in ("touch", "longpress") or str(payload.get("action", "tap")).lower() != "tap":
            raise ServiceError(
                "unsupported_input",
                "Tab5 service currently supports legacy touch and longpress only",
                409,
            )
        elf = self._require_tab5_symbols("input_requires_matching_elf", "touch injection")
        x = int(payload.get("x", 0))
        y = int(payload.get("y", 0))
        hold = (
            float(payload.get("hold_seconds", 0.5))
            if kind == "longpress"
            else float(payload.get("settle_seconds", 0.15))
        )
        raw_x, raw_y = logical_to_raw_touch(x, y, 720, 1280, 1)
        inject_touch(
            elf,
            self._gdb_port,
            self.dir,
            f"api-touch-down-{uuid.uuid4().hex}",
            down=True,
            x=raw_x,
            y=raw_y,
        )
        time.sleep(max(0.05, hold))
        inject_touch(
            elf,
            self._gdb_port,
            self.dir,
            f"api-touch-up-{uuid.uuid4().hex}",
            down=False,
            x=raw_x,
            y=raw_y,
        )
        return {
            "session_id": self.id,
            "input": kind,
            "logical": [x, y],
            "raw": [raw_x, raw_y],
            "accepted": True,
        }

    def device_state(self) -> dict:
        if (self.flash_info or {}).get("tab5", {}).get("power_model") != "esp-emu-tab5-standby-latch":
            return super().device_state()
        with self._lock:
            if self.state not in {"running", "booting"}:
                try:
                    persisted = json.loads(self.device_state_path.read_text())
                except (OSError, ValueError):
                    persisted = None
                if isinstance(persisted, dict):
                    return {**persisted, "state": self.state, "source": "persisted"}
            response = {
                "session_id": self.id,
                "device_id": self.spec.id,
                "state": self.state,
                "supported": True,
                "available": False,
                "components": {},
                "errors": {},
            }
            touch = self._tab5_native_touch
            if self.state != "running" or not isinstance(touch, Tab5St7123Touch):
                return response
            try:
                power = touch.power_state()
            except ServiceError as error:
                response["errors"]["power"] = {"probe": error.message}
                return response
            response.update(available=True, source="live", captured_at=iso_now())
            response["components"]["power"] = {
                "path": "esp-emu:software-i2c",
                "properties": power,
            }
            atomic_write_json(self.device_state_path, response)
            return response

    def _inject_tab5_native_touch(self, payload: dict) -> dict:
        acl_policy_id = self._require_runtime_permission("input.write")
        kind = payload.get("kind")
        st7123 = self._tab5_st7123_touch_enabled
        controller = "st7123" if st7123 else "gt911"
        supported = ("touch",) if st7123 and not self._tab5_st7123_drag_enabled else ("touch", "drag")
        action = str(payload.get("action", "tap")).lower()
        hold = self._tab5_st7123_hold_enabled and kind == "touch" and action == "hold"
        if kind not in supported or (action != "tap" and not hold):
            if self._tab5_st7123_drag_enabled:
                gestures = "taps, holds, and single-contact drags"
            elif st7123:
                gestures = "taps and single-contact holds" if self._tab5_st7123_hold_enabled else "taps"
            else:
                gestures = "taps and single-contact drags"
            raise ServiceError("unsupported_input", f"Native Tab5 {controller.upper()} supports {gestures}", 409)
        hold_ms = None
        if hold:
            seconds = action_seconds(payload, "seconds", 1, minimum=0.25, maximum=5)
            hold_ms = math.ceil(seconds * 1000)
        fields = ("x1", "y1", "x2", "y2") if kind == "drag" else ("x", "y")
        coordinates = tuple(payload.get(field) for field in fields)
        width, height = TAB5_GT911_SIZE
        if any(type(value) is not int or not 0 <= value < extent
               for value, extent in zip(coordinates, (width, height) * (len(fields) // 2))):
            raise ServiceError(
                "invalid_input",
                f"Tab5 {controller.upper()} coordinates must be integers inside the {width}×{height} frame", 400,
            )
        if st7123 and kind == "drag" and coordinates[:2] == coordinates[2:]:
            raise ServiceError("invalid_input", "Tab5 ST7123 drag endpoints must differ", 400)
        with self._lifecycle_operation():
            touch = self._tab5_native_touch
            if self.state != "running" or touch is None:
                raise ServiceError("session_not_running", f"session state is {self.state}", 409)
            timing = None
            if kind == "drag":
                if st7123:
                    evidence, timing = touch.drag(*coordinates, self._check_cancelled)
                else:
                    try:
                        evidence = touch.drag(*coordinates, self._check_cancelled)
                    except ServiceError as error:
                        if error.code == "tab5_gt911_release_uncertain":
                            self._request_failure(error)
                        raise
            elif hold_ms is not None:
                evidence, timing = touch.hold(*coordinates, hold_ms, self._check_cancelled)
            else:
                evidence = touch.tap(*coordinates, self._check_cancelled)
            receipt = {
                "session_id": self.id,
                "input": kind,
                "logical": list(coordinates),
                "raw": list(coordinates),
                "accepted": True,
                "coordinate_space": "panel-native",
                "controller": controller,
                "controller_reports": evidence,
            }
            if timing is not None:
                receipt["timing"] = timing
                if hold_ms is not None:
                    receipt["action"] = "hold"
            self._record_event(
                f"{controller}_touch_acknowledged", kind=kind, raw=receipt["raw"],
                runtime_acl_policy_id=acl_policy_id, **evidence, **(timing or {}),
            )
            return receipt

    def qom_set(self, payload: dict) -> dict:
        self._check_cancelled()
        raise ServiceError(
            "qom_not_supported",
            "Tab5 esp-emu sessions do not expose QMP QOM",
            409,
        )

    def qom_get(self, path: str, prop: str) -> dict:
        raise ServiceError(
            "qom_not_supported",
            "Tab5 esp-emu sessions do not expose QMP QOM",
            409,
        )

    def reset(self) -> dict:
        self._check_cancelled()
        with self._lifecycle_operation():
            if self.state != "running":
                raise ServiceError(
                    "session_not_running", f"session state is {self.state}", 409
                )
            try:
                with self._lock:
                    self._set_state("booting")
                    if self._tab5_dsi_emulator is not None:
                        self._frame_epoch += 1
                        self._close_dsi_receiver()
                        self.last_frame_path.unlink(missing_ok=True)
                        self.last_frame_meta_path.unlink(missing_ok=True)
                        self.device_state_path.unlink(missing_ok=True)
                        self._last_frame_persisted_at = 0
                self._reset_serial_capture()
                p4_exit_code = self._terminate_tab5()
                if self._tab5_dsi_emulator is not None and p4_exit_code != 0:
                    raise ServiceError(
                        "tab5_flash_save_failed", "Tab5 P4 did not exit cleanly to save session Flash", 409,
                    )
                self._launch_tab5()
                self._set_state("running")
                self._record_event("reset")
                return {"session_id": self.id, "state": self.state, "reset": True}
            except Exception as error:
                self._request_failure(error)
                raise

    def _terminate_runtime(self) -> None:
        self._terminate_tab5()

    def renew(self, ttl_seconds: int) -> dict:
        if self._capture_tab5_speaker:
            raise ServiceError("audio_capture_lease_fixed", "Tab5 speaker capture leases cannot be renewed", 409)
        return super().renew(ttl_seconds)


class Esp32SimDeviceSession(DeviceSession):
    """Device Service lease backed by the private esp32sim control stream."""

    def __init__(self, *args, board=None, speaker_capture=False, speaker_recording_generation=None,
                 microphone_wav_artifact_id=None,
                 camera_image_artifact_id=None, radio_slot=None, ble_config=None,
                 usb_msc_image_artifact_id=None, **kwargs):
        # Only ordered runtime notifications update the observed state.
        self._uiflow_push_download_state = (0, False)
        self._ble_config = ble_config
        self.control = None
        self._radio_slot = radio_slot
        self._console_peer = None
        self._capture_speaker = speaker_capture
        self._speaker_recording_generation = speaker_recording_generation
        self._mic = microphone_wav_artifact_id
        self._camera = camera_image_artifact_id
        self._usb_msc_image_artifact_id = usb_msc_image_artifact_id
        self._audio_rate = None
        self._audio_finished = False
        super().__init__(*args, **kwargs)
        self.board = board or self.service._esp32sim_board(self.spec.id)
        self._audio_metadata = self.dir / "esp32sim-audio.json"
        self._flash_readback = self.dir / "esp32sim-flash-readback.bin"
        self._tcp_egress_path = self.dir / "tcp-egress.json"
        self._tcp_egress_stop_checked = False

    def _session_record(self):
        record = super()._session_record()
        if self._usb_msc_image_artifact_id:
            record["usb_msc_image_artifact_id"] = self._usb_msc_image_artifact_id
        if self._ble_config is not None:
            record["ble"] = self._ble_config
        if self._speaker_recording_generation:
            record["speaker_recording_generation"] = self._speaker_recording_generation
        return record

    def _supports_service_feature(self, name):
        identity = (self.flash_info or {}).get("runtime_identity") or {}
        return name in identity.get("service_features", ())

    def visible_events(self):
        events = super().visible_events()
        audit = self._read_wifi_peer_receipt(self._tcp_egress_path)
        events.extend(audit.get("download", []))
        if not self._runtime_permission_allowed("serial.read"):
            return sorted((event for event in events if event.get("event") != "tcp_egress_flush_failed"),
                          key=lambda event: event.get("at", ""))
        summary = audit.get("summary")
        failure = next((event for event in reversed(events) if event.get("event") == "tcp_egress_flush_failed"), None)
        if failure is not None:
            summary = {
                **(summary or {}), "event": "tcp_egress_summary", "at": failure["at"],
                "complete": False, "reason": failure["reason"],
            }
        if summary is not None:
            events.extend(audit.get("attempts", []))
            events.append(summary)
        events.sort(key=lambda event: event.get("at", ""))
        return events

    def _has_tcp_egress_audit(self):
        return (self.network_config.get("profile") == "esp32sim-sta"
                and self.network_config.get("mode") in {"allowlist", "restricted"}
                and self._supports_service_feature(esp32sim.TCP_EGRESS_AUDIT_FEATURE))

    def _uiflow_push_download_blocked(self):
        if (self.network_config.get("cloud_egress", {}).get("state") != "granted"
                or self._uiflow_push_download_state[1]
                or not self._has_tcp_egress_audit()
                or not self._runtime_permission_allowed("serial.read")):
            return False
        host = esp32sim.UIFLOW_PUSH_DOWNLOAD_HOST
        endpoints = self.network_config.get("policy", {}).get("endpoints", ())
        if any(rule.get("name") == host and rule.get("port") == 443 for rule in endpoints):
            return False
        audit = self._read_wifi_peer_receipt(self._tcp_egress_path)
        # The fallback address is shared. The audit lists the newest DNS association first.
        return any(row.get("decision") == "denied" and row.get("reason") == "tuple_not_allowlisted"
                   and row.get("dest_port") == 443 and row.get("dns_names", [])[:1] == [host]
                   for row in audit.get("attempts", ()))

    def owner_session_view(self, snapshot, owner):
        if (snapshot["state"] == "running" and self._can_toggle_uiflow_push_download()
                and (owner and self.matches_session_owner(owner))):
            snapshot["uiflow_push_download"] = self._uiflow_push_download_state[1]
        return snapshot

    def _can_toggle_uiflow_push_download(self):
        return (self._session_owner_digest is not None
                and self.network_config.get("cloud_egress", {}).get("state") == "granted"
                and self._has_tcp_egress_audit()
                and self._supports_service_feature(esp32sim.UIFLOW_PUSH_DOWNLOAD_FEATURE))

    def set_uiflow_push_download(self, payload, *, owner):
        if not (owner and self.matches_session_owner(owner)):
            raise ServiceError("session_owner_required", "Use the Bearer token that created this session", 403)
        enabled = payload.get("enabled")
        if payload.keys() != {"enabled"} or type(enabled) is not bool:
            raise ServiceError("invalid_uiflow_push_download", "Expected a single boolean enabled field", 400)
        self._require_runtime_permission("input.write")
        try:
            with self._lifecycle_operation():
                return self._apply_uiflow_push_download(enabled)
        except SessionCancelled as error:
            raise ServiceError("session_not_running", "esp32sim session is stopping or stopped", 409) from error

    def _apply_uiflow_push_download(self, enabled):
        with self._lock:
            if self.state != "running" or self.control is None:
                raise ServiceError("session_not_running", "esp32sim is not running", 409)
            if not self._can_toggle_uiflow_push_download():
                raise ServiceError("uiflow_push_download_unavailable",
                                   "Requires an official UIFlow2 image with an active measured cloud grant", 409)
            if enabled == self._uiflow_push_download_state[1]:
                return {"session_id": self.id, "uiflow_push_download": enabled}
            policy = self.network_config["policy"]
            remaining = esp32sim.MAX_CLOUD_GRANTS - len(policy["grants"]) - len(policy["unresolved_names"])
            control = self.control
        args = ("off",)
        if enabled:
            endpoint = esp32sim.cloud_push_download_endpoint()
            if endpoint is None:
                raise ServiceError("uiflow_push_download_unavailable", "The operator disabled the download endpoint", 409)
            if remaining <= 0:
                raise ServiceError("grant_budget_exhausted", "The session's cloud grant budget is full", 409)
            binding, _ = esp32sim.pin_cloud_egress([endpoint], max_grants=remaining)
            if not binding["grants"]:
                raise ServiceError("uiflow_push_download_dns_unavailable", "The download host could not be resolved", 503)
            args = ("on", *(grant["address"] for grant in binding["grants"]))
        with self._lock:
            self._check_cancelled()
            try:
                for _ in range(2):
                    self._check_cancelled()
                    if not self._can_toggle_uiflow_push_download():
                        raise ServiceError("uiflow_push_download_unavailable", "The measured cloud grant was revoked", 409)
                    generation = self._uiflow_push_download_state[0]
                    receipt = control.request(esp32sim.UIFLOW_PUSH_DOWNLOAD_FEATURE, (generation, *args))
                    value = receipt.get("value") if isinstance(receipt, dict) else None
                    if not isinstance(value, dict):
                        raise ServiceError("invalid_runtime_state", "Missing esp32sim download policy acknowledgement", 502)
                    reset_count, applied, actual = (value.get(key) for key in ("reset_count", "applied", "enabled"))
                    if (type(reset_count) is not int or reset_count < generation or type(applied) is not bool
                            or type(actual) is not bool or applied != (reset_count == generation)
                            or (applied and actual is not enabled)):
                        raise ServiceError("invalid_runtime_state", "Invalid esp32sim download policy acknowledgement", 502)
                    if not self._can_toggle_uiflow_push_download():
                        raise ServiceError("uiflow_push_download_unavailable", "The measured cloud grant was revoked", 409)
                    observed_generation, observed_enabled = self._uiflow_push_download_state
                    if (observed_generation < reset_count
                            or (observed_generation == reset_count and observed_enabled is not actual)):
                        raise ServiceError("invalid_runtime_state", "esp32sim did not publish the download policy", 502)
                    if observed_enabled is enabled:
                        return {"session_id": self.id, "uiflow_push_download": enabled}
                raise ServiceError("uiflow_push_download_boot_changed", "The guest rebooted while changing download consent", 409)
            except ServiceError as error:
                if error.status >= 500:
                    # A lost acknowledgement leaves the guest policy unknown.
                    self._request_failure(error)
                raise

    def _request_tcp_egress_flush(self):
        control = self.control
        if control is None or control.closed:
            raise ServiceError("runtime_control_closed", "esp32sim control socket is closed", 503)
        control.request(esp32sim.TCP_EGRESS_FLUSH_FEATURE)

    def _flush_tcp_egress_on_stop(self):
        if self._tcp_egress_stop_checked or not self._has_tcp_egress_audit():
            return
        try:
            if not self._supports_service_feature(esp32sim.TCP_EGRESS_FLUSH_FEATURE):
                raise ServiceError("runtime_flush_unsupported", "esp32sim cannot flush the egress audit", 503)
            self._request_tcp_egress_flush()
        except ServiceError as error:
            self._record_event("tcp_egress_flush_failed", reason=error.code)
        self._tcp_egress_stop_checked = True

    def evidence_bundle(self, include=None, *, elf_artifact_id=None, audio_window=None):
        if (self.state in {"booting", "running"} and self.control is not None
                and not self.control.closed and self._has_tcp_egress_audit()
                and self._supports_service_feature(esp32sim.TCP_EGRESS_FLUSH_FEATURE)
                and self._runtime_permission_allowed("serial.read")):
            self._request_tcp_egress_flush()
        return super().evidence_bundle(include, elf_artifact_id=elf_artifact_id, audio_window=audio_window)

    def _receive_tcp_egress(self, message):
        if not self._has_tcp_egress_audit():
            return
        parsed = esp32sim.parse_tcp_egress_audit(message)
        if parsed is None:
            return
        counts, rows = parsed
        audit = self._read_wifi_peer_receipt(self._tcp_egress_path)
        attempts = audit.get("attempts", [])
        retained = Counter(event["decision"] for event in attempts)
        previous = audit.get("summary", {})
        batch = Counter(row["decision"] for row in rows)
        if any(count < previous.get(decision, 0)
               or retained[decision] + batch[decision] > min(count, esp32sim.TCP_EGRESS_SAMPLE_LIMIT)
               for decision, count in counts.items()):
            return
        at = iso_now()
        attempts.extend({"at": at, "event": "tcp_egress", **row} for row in rows)
        summary = {"at": at, "event": "tcp_egress_summary", **counts, "omitted": {
            decision: count - retained[decision] - batch[decision] for decision, count in counts.items()
        }}
        # The runtime reader writes separately from lifecycle events. Callers
        # waiting on an ordered runtime reply may hold the lifecycle lock.
        atomic_write_json(self._tcp_egress_path, {**audit, "attempts": attempts, "summary": summary})

    def _receive_push_download_state(self, message):
        generation, enabled, active = (message.get(key) for key in ("reset_count", "push_download", "active"))
        previous_generation, previous_enabled = self._uiflow_push_download_state
        if (type(generation) is not int or generation < previous_generation
                or type(active) is not bool or type(enabled) is not bool or (enabled and not active)):
            return
        if (generation, enabled) == (previous_generation, previous_enabled):
            return
        event = ("uiflow_push_download_reboot" if generation > previous_generation
                 else "uiflow_push_download_changed" if active else "uiflow_push_download_revoked")
        audit = self._read_wifi_peer_receipt(self._tcp_egress_path)
        audit.setdefault("download", []).append({
            "at": iso_now(), "event": event, "reset_count": generation, "enabled": enabled,
            "host": esp32sim.UIFLOW_PUSH_DOWNLOAD_HOST, "port": 443, "risk": "oss_http_host_bucket_routing",
        })
        # This is the same ordered reader as TCP decisions and command acknowledgements.
        try:
            atomic_write_json(self._tcp_egress_path, audit)
        except OSError:
            self._request_failure(ServiceError("uiflow_push_download_audit_failed", "Could not persist the download audit", 503))
            raise
        self._uiflow_push_download_state = generation, enabled

    def _receive_text(self, message):
        if message.get("t") == "tcp-egress":
            self._receive_tcp_egress(message)
            return
        if message.get("t") == "cloud-egress":
            cloud = self.network_config.get("cloud_egress", {})
            state = cloud.get("state")
            if state in {"pending", "granted"} and message.get("active") is False:
                self.network_config["cloud_egress"] = {**cloud, "state": "revoked", "reason": "executable_flash_modified"}
            elif state == "pending" and message.get("active") is True:
                self.network_config["cloud_egress"] = {**cloud, "state": "granted"}
            if self._has_tcp_egress_audit() and self._supports_service_feature(esp32sim.UIFLOW_PUSH_DOWNLOAD_FEATURE):
                self._receive_push_download_state(message)
            return
        if message.get("t") == "stereo-reset":
            self._speaker_recording_generation = uuid.uuid4().hex
            (self.dir / "tab5-speaker.wav").unlink(missing_ok=True)
            self._audio_rate = None
            self._audio_finished = False
            return
        if message.get("t") != "serial" or message.get("src") not in {"uart0", "usb"}:
            return
        data = bytes.fromhex(message["hex"]) if "hex" in message else message["data"].encode()
        usb = message["src"] == "usb"
        if usb:
            with (self.dir / USB_SERIAL_JTAG_LOG_NAME).open("ab") as stream:
                stream.write(data)
        if not usb and self.board.chip_id != 0:
            # A USB Serial/JTAG board mirrors its ROM banner on UART0. Keep the
            # UART0 source on its own so /crash can count each console once,
            # while serial0 stays the merged console stream existing consumers
            # already read.
            with (self.dir / UART0_SERIAL_LOG_NAME).open("ab") as stream:
                stream.write(data)
        if self._console_peer is not None:
            if message["src"] == self.board.repl_console:
                self._console_peer.sendall(data)
        else:
            with self.serial0.open("ab") as stream:
                stream.write(data)

    @staticmethod
    def _relay_console(peer, control, source):
        try:
            while data := peer.recv(4096):
                control.send({"t": "bytes", "src": source, "hex": data.hex()})
        except (OSError, ServiceError):
            pass

    def _receive_audio(self, rate, data):
        if not self._capture_speaker or self._audio_finished or not data:
            return
        if self._audio_rate is None:
            self._audio_rate = rate
            atomic_write_json(self._audio_metadata, {"sample_rate_hz": rate, "sample_format": "s16le", "channels": 1})
        if rate != self._audio_rate:
            self._audio_finished = True
            return
        with self.speaker_pcm.open("ab") as stream:
            remaining = esp32sim.MAX_PCM_BYTES - stream.tell()
            stream.write(data[:remaining])
            self._audio_finished = len(data) >= remaining

    def _receive_stereo(self, rate, data):
        if self._audio_finished or not data or len(data) % TAB5_PCM_FRAME_BYTES:
            return
        path = self.dir / "tab5-speaker.wav"
        if self._audio_rate is None:
            if not 8000 <= rate <= 192000:
                return
            with path.open("xb") as stream:
                stream.write(TAB5_WAV_PLACEHOLDER)
            self._audio_rate = rate
        if rate != self._audio_rate:
            self._audio_finished = True
            return
        with path.open("ab") as stream:
            remaining = esp32sim.MAX_PCM_BYTES - (stream.tell() - TAB5_WAV_HEADER_BYTES)
            stream.write(data[:remaining])
            self._audio_finished = len(data) >= remaining

    def unit_state(self) -> dict:
        registry, contract_status = self._unit_registry()
        return {
            "session_id": self.id,
            "state": self.state,
            "source": "unavailable",
            "units": [
                {**unit, "available": False, "properties": {},
                 "errors": {"readback": "esp32sim Unit state is observable through guest I2C"}}
                for unit in self.units
            ],
            "definitions": [registry.unit(unit["unit_id"]) for unit in self.units] if registry else [],
            "contract_hashes": registry.source_hashes if registry else {},
            "contract_status": contract_status,
        }

    def unit_input(self, payload: dict) -> dict:
        self._check_cancelled()
        DeviceSession._require_runtime_permission(self, "input.write")
        if not isinstance(payload, dict) or set(payload) != {"id", "values"}:
            raise ServiceError("invalid_unit_input", "id and values are required", 400)
        if not any(unit["id"] == payload["id"] for unit in self.units):
            raise ServiceError("unknown_unit_instance", "Unit is not attached to this session", 404)
        raise ServiceError("unit_input_not_supported", "esp32sim Unit inputs are set at session creation", 409)

    def _supports_usb_cdc(self):
        return (self.spec.id == "cores3" and not self.program_transport
                and self._supports_service_feature("usb-otg-cdc"))

    def _launch(self):
        installation = self.spec.esp32sim_installation
        sidecar_ble = {"ble": self._ble_config} if self.board.is_tab5 and self._ble_config is not None else {}
        identity = installation.identity(self.board, self.virtual_flash, **sidecar_ble)
        no_jit = os.environ.get("M5_ESP32SIM_NO_JIT") == "1"
        if no_jit:
            identity["cpu_execution"] = "interpreter"
        self.flash_info["runtime_identity"] = identity
        live_flash = self._supports_service_feature("flash-snapshot")
        grove_tmp105 = (
            not self.units and self.spec.id in esp32sim.GROVE_TMP105_DEVICES
            and self._supports_service_feature("grove-tmp105")
        )
        self.flash_info["live_flash"] = "snapshot" if live_flash else "volatile"
        self.flash_info["media"] = {
            **({"camera_image_artifact_id": self._camera} if self._camera else {}),
            **({"microphone_wav_artifact_id": self._mic} if self._mic else {}),
            **({"grove": "tmp105"} if grove_tmp105 else {}),
            "speaker_capture": self._capture_speaker,
        }
        stereo_capture = self.board.is_tab5 and self._capture_speaker
        stereo_capture_i2s0 = stereo_capture and self.firmware_sha in TAB5_ESP32SIM_I2S0_FLASH_SHA256S
        if self.board.is_tab5 and self._supports_service_feature("tab5-touch-receipt"):
            self.flash_info["tab5"] = {
                "frame_capture": "esp32sim-dsi", "touch_coordinate_space": "panel-native",
            }
        if self.board.is_tab5 and self._mic and self._supports_service_feature("tab5-tdm-microphone"):
            try:
                _, microphone = read_tab5_microphone_artifact(self.service.artifacts.path(self._mic), self._mic)
            except ServiceError as error:
                if error.code != "invalid_audio_fixture":
                    raise
            else:
                self.flash_info.setdefault("tab5", {})["microphone"] = {
                    **microphone, "source": "esp32sim-es7210-tdm",
                }
        if stereo_capture:
            self._speaker_recording_generation = uuid.uuid4().hex
            (self.dir / "tab5-speaker.wav").unlink(missing_ok=True)
            self.flash_info.setdefault("tab5", {})["speaker_capture"] = (
                TAB5_ESP32SIM_I2S0_AUDIO_SOURCE if stereo_capture_i2s0 else TAB5_ESP32SIM_AUDIO_SOURCE
            )
        cloud_egress = self.network_config.get("mode") == "allowlist"
        if cloud_egress:
            measured = _padded(self.virtual_flash.read_bytes(), self.spec.flash_size)
            view = memoryview(measured)
            if any(hashlib.sha256(view[offset:offset + size]).hexdigest() != digest
                   for offset, size, digest in self.network_config["cloud_flash_measurements"]):
                self.network_config.update(
                    mode="restricted", cloud_egress={"state": "denied", "reason": "unrecognized_image"},
                    policy={"isolation": "emulator", "egress": "deny-all", "dns": "emulated"},
                )
                cloud_egress = False
        if cloud_egress and self.network_config["cloud_egress"]["state"] == "pending":
            policy = self.network_config["policy"]
            binding, resolver_indices = esp32sim.pin_cloud_egress(policy["endpoints"])
            self._check_cancelled()
            policy.update(binding)
            if not binding["grants"]:
                self.network_config["cloud_egress"] = {"state": "denied", "reason": "dns_unavailable"}
            elif resolver_indices:
                self.network_config["cloud_egress"]["dns_resolver_indices"] = resolver_indices
        self._persist_session()
        controller, child = socket.socketpair()
        try:
            if self.program_transport:
                from guest_console import GuestConsole

                console_socket, self._console_peer = socket.socketpair()
                try:
                    self._console = GuestConsole(self.console_path, self.serial0)
                    self._console.attach_socket(console_socket, cancelled=self._stop_event.is_set)
                except BaseException:
                    console_socket.close()
                    raise
            fixture_mac = None
            portal_mac = None
            if self.spec.id == "timercamera" and self.network_config.get("profile") == "esp32sim-softap":
                fixture_mac = qemu_station_mac(self.id)
                portal_mac = qemu_station_mac(f"softap-peer:{self.id}")
                self._unix_wifi_peer = TimerCameraCapturePeer(
                    portal_mac, lambda receipt: atomic_write_json(self.softap_fixture_receipt, receipt),
                )
            elif self.network_config.get("profile") in {STICKS3_PROVISION_PROFILE, STOPWATCH_PROVISION_PROFILE}:
                fixture_mac = qemu_station_mac(self.id)
                portal_mac = qemu_station_mac(f"softap-peer:{self.id}")
                peer_type = (StopWatchProvisionPeer if self.network_config["profile"] == STOPWATCH_PROVISION_PROFILE
                             else PortalStationPeer)
                self._unix_wifi_peer = peer_type(
                    portal_mac, fixture_mac,
                    lambda receipt: atomic_write_json(self.softap_fixture_receipt, receipt),
                )
            elif self.network_config.get("profile") == CARDPUTER_SOFTAP_PROFILE:
                fixture_mac = qemu_station_mac(self.id)
                portal_mac = qemu_station_mac(f"softap-peer:{self.id}")
                self._unix_wifi_peer = SoftAPPeer(
                    portal_mac, lambda receipt: atomic_write_json(self.softap_fixture_receipt, receipt),
                )
            elif self.network_config.get("profile") in {REVIEW_STA_PROFILE, PAPERCOLOR_UNIFIED_PROFILE}:
                if self.network_config["profile"] == PAPERCOLOR_UNIFIED_PROFILE:
                    self._launch_hci_probe()
                fixture_mac = qemu_station_mac(self.id)
                self._unix_wifi_peer = ReviewStaPeer(
                    fixture_mac, self.network_config,
                    lambda receipt: atomic_write_json(self.review_sta_receipt, receipt),
                )
            peer = self._unix_wifi_peer
            inherited = (child.fileno(),) + ((peer.child.fileno(),) if peer else ())
            command = esp32sim.spawn_command(
                installation, self.board, child.fileno(), self.virtual_flash,
                sd=self.sd_card_image if self.storage_info else None,
                cam=self.service.artifacts.path(self._camera) if self._camera else None,
                mic=self.service.artifacts.path(self._mic) if self._mic else None,
                usb_msc_image=(
                    self.service.artifacts.path(self._usb_msc_image_artifact_id)
                    if self._usb_msc_image_artifact_id else None
                ),
                network=self.network_config,
                pcap=self.network_pcap if self.network_config and not (cloud_egress or self.uiflow_startup) else None,
                station_mac=qemu_station_mac(self.id) if cloud_egress else None,
                flash_readback=self._flash_readback if live_flash or self._supports_service_feature(_native_microphone_feature(self.spec.id)) else None,
                sd_initially_ejected=self.storage_config.get("sd_initially_ejected", False),
                grove_tmp105=grove_tmp105,
                stereo_capture=stereo_capture, stereo_capture_i2s0=stereo_capture_i2s0,
                fixture_fd=peer.child.fileno() if peer else None, fixture_mac=fixture_mac,
                portal_mac=portal_mac, hci_port=self.hci_port, ble=self._ble_config,
            )
            for unit in self.units:
                values = unit["initial"]
                kind = unit["unit_id"]
                pins = unit.get("pins", {})
                route = f"{pins.get('yellow')},{pins.get('white')}"
                if "channel" in unit:
                    route += f",channel={unit['channel']}"
                if kind in {"pahub-v20", "pahub-v21"}:
                    address = values.get("i2c-address", 0x70)
                    command += ["--i2c-unit", f"{route},pahub,{address},0"]
                    continue
                if kind in NATIVE_REGISTER_DEFAULTS:
                    fixture = native_register_fixture(kind, values)
                    command += ["--i2c-unit", f"{route},{fixture}"]
                    continue
                if kind == "unit-id":
                    command += ["--i2c-unit", f"{route},{kind}"]
                    continue
                if kind in {"joystick", "joystick-v11", "ncir"}:
                    defaults = ({"ambient-c": 25, "object-c": 32} if kind == "ncir" else
                                {"x-raw": 128, "y-raw": 128, "button-raw": 0})
                    fixture = ",".join([kind, *(str(values.get(field, default)) for field, default in defaults.items())])
                    command += ["--i2c-unit", f"{route},{fixture}"]
                    continue
                if kind == "8angle":
                    adc12 = values.get("adc12-raw", [0] * 8)
                    adc8 = values.get("adc8-raw", [0] * 8)
                    switch = str(values.get("switch-pressed", False)).lower()
                    fixture = ",".join([kind, *map(str, adc12), *map(str, adc8), switch])
                    command += ["--i2c-unit", f"{route},{fixture}"]
                    continue
                if kind == "cardkb2":
                    key = values.get("key-code", 0)
                    command += ["--i2c-unit", f"{route},{kind},{key}"]
                    continue
                if kind == "bldc-driver":
                    fields = {"mode": 0, "direction": 0, "pole-pairs": 7, "pwm": 0, "rpm": 1000, "status": 0}
                    fixture = ",".join([kind, *(str(values.get(field, default)) for field, default in fields.items())])
                    command += ["--i2c-unit", f"{route},{fixture}"]
                    continue
                if kind == "ac-measure":
                    fields = {"voltage-v": 230, "current-a": 1, "active-power-w": 230,
                              "apparent-power-va": 230, "power-factor": 1, "energy-kwh": 0}
                    fixtures = [str(values.get(field, default)) for field, default in fields.items()]
                    ready = str(values.get("data-ready", True)).lower()
                    fixture = ",".join([kind, *fixtures, ready])
                    command += ["--i2c-unit", f"{route},{fixture}"]
                    continue
                if kind == "8servos2-i2c":
                    fixtures = [str(values.get("rotary", 0))]
                    fixtures.extend(values.get(field, "") for field in NATIVE_SERVOS8_HEX_FIELDS)
                    telemetry = {"sys-ref-mv": 3300, "sys-grove-mv": 5000, "sys-dc-mv": 12000, "sys-ma": 10}
                    fixtures.extend(str(round(values.get(field, default))) for field, default in telemetry.items())
                    fixture = ",".join([kind, *fixtures, "1"])
                    command += ["--i2c-unit", f"{route},{fixture}"]
                    continue
                if kind in {"ina226-1a", "ina226-10a"}:
                    voltage = values.get("bus-voltage-v", 5)
                    current = values.get("current-a", 1)
                    command += ["--i2c-unit", f"{route},{kind},{voltage},{current}"]
                    continue
                if kind in {"dof6", "dof9", "dof10"}:
                    axes = [values.get(f"{sensor}-{axis}", 0) for sensor in ("acceleration", "gyroscope")
                            for axis in ("x", "y", "z")]
                    fixture_values = [*axes, values.get("temperature-c", 25), values.get("pressure-pa", 101325), values.get("imu-address", 0x68)]
                    if kind != "dof6":
                        fixture_values.extend(values.get(f"magnetic-{axis}", 0) for axis in "xyz")
                        fixture_values.append(values.get("temperature-c", 25))
                    fixture = ",".join([kind, *map(str, fixture_values)])
                    command += ["--i2c-unit", f"{route},{fixture}"]
                    continue
                if kind == "bmm350":
                    x = values.get("magnetic-x", 0)
                    y = values.get("magnetic-y", 0)
                    z = values.get("magnetic-z", 0)
                    temperature = values.get("temperature-c", 25)
                    fixture = f"{kind},{x},{y},{z},{temperature}"
                    command += ["--i2c-unit", f"{route},{fixture}"]
                    continue
                if kind == "thermal2":
                    median = values.get("median-c", 25)
                    average = values.get("average-c", 25)
                    differential = values.get("differential-c", 0)
                    most_x = values.get("most-diff-x", 0)
                    most_y = values.get("most-diff-y", 0)
                    lowest = values.get("lowest-c", 25)
                    lowest_x = values.get("lowest-x", 0)
                    lowest_y = values.get("lowest-y", 0)
                    highest = values.get("highest-c", 25)
                    highest_x = values.get("highest-x", 0)
                    highest_y = values.get("highest-y", 0)
                    button = str(values.get("button-pressed", False)).lower()
                    alarm = values.get("alarm-status", 0)
                    refresh = values.get("refresh-rate", 4)
                    fixture = (f"{kind},{median},{average},{differential},{most_x},{most_y},"
                               f"{lowest},{lowest_x},{lowest_y},{highest},{highest_x},{highest_y},"
                               f"{button},{alarm},{refresh}")
                    command += ["--i2c-unit", f"{route},{fixture}"]
                    continue
                if kind in {"bytebutton", "byteswitch"}:
                    bitmap = values.get("state-bitmap", 255)
                    brightness = values.get("brightness", 128)
                    mode = values.get("led-mode", 0)
                    irq = str(values.get("irq-enable", False)).lower()
                    rgb = values.get("rgb-hex", "")
                    fixture = f"{kind},{bitmap},{brightness},{mode},{irq},{rgb}"
                    command += ["--i2c-unit", f"{route},{fixture}"]
                    continue
                if kind == "joystick2":
                    first, second = values.get("x-position", 0), values.get("y-position", 0)
                elif kind == "ncir2":
                    first, second = (
                        max(-32768, min(32767, round(values.get(field, default) * 100)))
                        for field, default in (("object-c", 32), ("chip-c", 25))
                    )
                else:
                    first, second = 0, 0
                pressed = str(values.get("button-pressed", False)).lower()
                fixture = f"{kind},{first},{second},{pressed}"
                if self._supports_service_feature("i2c-unit"):
                    command += ["--i2c-unit", f"{route},{fixture}"]
                else:
                    command += ["--port-a-unit", fixture]
            if self._supports_usb_cdc():
                command.append("--service-usb-cdc")
            if no_jit:
                command.append("--no-jit")
            medium = self._radio_slot.medium if self._radio_slot else None
            if self._radio_slot:
                command += self._radio_slot.arguments()
            with self.stdout_path.open("wb") as stdout, self.stderr_path.open("wb") as stderr:
                self._check_cancelled()
                self._proc = subprocess.Popen(
                    command, cwd=ROOT, stderr=stderr, pass_fds=inherited,
                    stdin=subprocess.PIPE if medium else subprocess.DEVNULL,
                    stdout=subprocess.PIPE if medium else stdout,
                )
            child.close()
            self.pid = self._proc.pid
            self.process_start_token = inspect_process(self.pid)["start_token"]
            if peer:
                peer.child.close()
                peer.start()
            self.control = esp32sim.Control(
                controller, self._receive_text, self._receive_audio,
                on_stereo=self._receive_stereo if stereo_capture else None,
            )
            if medium:
                medium.attach(self._radio_slot.index, self._proc, self._receive_radio_log, self._request_failure)
            hello = self.control.request("hello")
            if hello.get("protocol") != identity["control_protocol"] or hello.get("board") != self.board.control_name:
                raise ServiceError("runtime_identity_mismatch", "esp32sim control board or protocol differs from the pinned runtime", 503)
            if self.board.name == esp32sim.DUAL_KMETER_BOARD:
                meter = self.control.request("state-get", (esp32sim.DUAL_KMETER_PATH,))
                if not isinstance(meter.get("value"), dict):
                    raise ServiceError("runtime_identity_mismatch", "esp32sim did not report the attached Dual Kmeter", 503)
            # The CLI loaded Flash into the emulator. The initial image is no
            # longer a live Flash readback and must never be returned as one.
            self._release_virtual_flash()
            if self._console_peer is not None:
                source = self.board.repl_console
                threading.Thread(target=self._relay_console, args=(self._console_peer, self.control, source),
                                 name=f"esp32sim-{source}", daemon=True).start()
                self._record_event("program_console_connected", transport="uart-repl")
            self._check_cancelled()
        finally:
            child.close()
            if self.control is None:
                controller.close()

    def _receive_radio_log(self, data):
        with self.serial0.open("ab") as stream:
            stream.write(data)

    def _terminate_runtime(self):
        # This also runs when the process exits and closes the control socket
        # before an explicit stop. Historical sessions have already finished.
        if self.state not in {"stopped", "failed"}:
            self._flush_tcp_egress_on_stop()
        medium = self._radio_slot.medium if self._radio_slot else None
        process = self._proc
        if medium:
            medium.close()
        super()._terminate_runtime()
        if medium and process is not None:
            for pipe in (process.stdin, process.stdout):
                pipe.close()
        if self._console_peer is not None:
            try:
                self._console_peer.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            self._console_peer.close()
            self._console_peer = None
        if self.control is not None:
            self.control.close()
            self.control = None
        if self._tab5_speaker_enabled() and self._audio_rate is not None:
            try:
                finalize_tab5_stereo_wav(self.dir / "tab5-speaker.wav", self._audio_rate)
            except (OSError, ValueError) as error:
                self._record_event("audio_finalization_failed", error=type(error).__name__)
        self._flash_readback.unlink(missing_ok=True)

    def snapshot(self):
        result = super().snapshot()
        if self._usb_msc_image_artifact_id:
            result["usb_msc_image_artifact_id"] = self._usb_msc_image_artifact_id
        if self._ble_config is not None:
            result["ble"] = self._ble_config
        result["display_available"] = self.board.size is not None
        result["runtime_memory"] = {
            "effective_psram_mib": self.board.psram >> 20,
            "effective_source": "esp32sim-board",
            "flash_mib": self.board.flash >> 20,
        }
        if self.flash_info:
            result["runtime_identity"] = self.flash_info.get("runtime_identity")
        if self.network_config:
            result["network"] = self.network_evidence()
        result["cloud_egress"] = (result.get("network") or {}).get("cloud_egress", {"state": "disabled"})
        if self._uiflow_push_download_blocked():
            result["uiflow_push_download_blocked"] = True
        return result

    def _guest_progress_control(self):
        if (not self._supports_service_feature("guest-progress") or self.state != "running"
                or self._stop_event.is_set() or not self._runtime_permission_allowed("serial.read")):
            return None
        return self.control

    def _guest_progress_fields(self, control):
        if control is None:
            return {}
        try:
            progress = esp32sim.read_guest_progress(control)
        except ServiceError:
            # Session inspection remains available when live guest telemetry fails.
            return {}
        return {
            "guest_progress": progress,
            "reset_count": progress["reset_count"],
            "reset_reason": progress["last_reset_reason"],
        }

    def session_state(self):
        with self._lock:
            control = self._guest_progress_control()
        progress = self._guest_progress_fields(control)
        with self._lock:
            result = self.snapshot()
            if result["state"] == "running" and control is self._guest_progress_control():
                result.update(progress)
            return result

    def network_evidence(self):
        if not self.network_config:
            return {"status": "DISABLED", "runtime": esp32sim.RUNTIME, "cloud_egress": {"state": "disabled"}}
        if self.network_config["profile"] in ESP32SIM_LEGACY_NETWORK_PROFILES:
            return super().network_evidence()
        if self.network_config["profile"] == REVIEW_STA_PROFILE:
            evidence = {"session_id": self.id, "device_id": self.spec.id, "runtime": esp32sim.RUNTIME,
                        "runtime_identity": (self.flash_info or {}).get("runtime_identity"),
                        "firmware_sha256": self.firmware_sha, "same_guest": True,
                        "packet_capture": self._network_capture_evidence()}
            self._review_sta_evidence(evidence)
            return evidence
        cloud = dict(self.network_config.get("cloud_egress", {"state": "disabled"}))
        revoked = cloud["state"] == "revoked"
        return {
            "status": "CONFIGURED", "runtime": esp32sim.RUNTIME,
            "profile": self.network_config["profile"],
            "policy": ({"isolation": "emulator", "egress": "deny-all", "dns": "emulated"}
                       if revoked else self.network_config["policy"]),
            "mode": "restricted" if revoked else self.network_config.get("mode", "nat"),
            "cloud_egress": cloud,
            "pcap_available": self.network_pcap.is_file(),
        }

    def _observe_guest_poweroff(self) -> bool:
        with self._lock:
            if (self.state not in {"booting", "running"} or self._stop_event.is_set()
                    or self.control is None or self.control.poweroff_frame is None):
                return False
        self.stop(purge=False, retain_flash=False)
        return True

    def _handle_process_exit(self, returncode, *, reason=None):
        with self._lock:
            # A process exit can race the private control reader. Let it drain
            # before classifying the exit, and let the janitor own a power-off.
            if self.control is not None and (
                    not self.control.closed or self.control.poweroff_frame is not None):
                return
            super()._handle_process_exit(returncode, reason=reason)

    def _finish_stop(self, purge=False, *, retain_flash=None):
        with self._lock:
            receipt = self.control.poweroff_frame if self.control is not None else None
            if receipt is not None and self.stop_reason is None:
                if receipt:
                    self._persist_frame(self._decode_frame_metrics(receipt, analyze=True))
                self.stop_reason = "guest_poweroff"
                self._record_event("guest_poweroff", source="esp32sim-board-power")
            if (not purge and retain_flash and self.state == "running"
                    and self.virtual_flash is None and self._supports_service_feature("flash-snapshot")):
                try:
                    if self.control is None or self._proc is None:
                        raise ServiceError("flash_not_available", "esp32sim Flash is unavailable", 409)
                    if self.spec.has_display:
                        try:
                            self.frame_metrics(force_persist=True)
                        except ServiceError:
                            pass
                    self._flash_readback.unlink(missing_ok=True)
                    self._flush_tcp_egress_on_stop()
                    self.control.request("flash-stop", allow_disconnect=True)
                    if self._proc.wait(timeout=3) != 0:
                        raise ServiceError("flash_export_failed", "esp32sim did not exit cleanly after Flash export", 502)
                    if self._flash_readback.stat().st_size != self.board.flash:
                        raise ServiceError("invalid_flash_readback", "esp32sim Flash export size does not match the board", 502)
                    retained = self.dir / "virtual-flash.bin"
                    self._flash_readback.replace(retained)
                except (OSError, ServiceError, subprocess.TimeoutExpired) as error:
                    self.flash_info["retention_error"] = getattr(error, "code", "flash_export_failed")
                    self._record_event("flash_retention_failed", error=self.flash_info["retention_error"])
                else:
                    self.virtual_flash = retained
                    self._record_event("flash_retained", source="esp32sim-final-checkpoint")
            return super()._finish_stop(purge=purge, retain_flash=retain_flash)

    def _export_live_flash(self):
        if self.state != "running" or self.control is None:
            raise ServiceError("flash_not_available", "esp32sim Flash is unavailable", 409)
        reply = self.control.request("flash-snapshot")
        receipt = reply.get("value") if isinstance(reply, dict) else None
        if (not isinstance(receipt, dict) or type(receipt.get("bytes")) is not int
                or receipt["bytes"] != self.board.flash or type(receipt.get("cycle")) is not int
                or receipt["cycle"] < 0):
            raise ServiceError("invalid_flash_readback", "Invalid esp32sim Flash export receipt", 502)
        try:
            with self._flash_readback.open("rb") as stream:
                data = stream.read(self.board.flash + 1)
        except OSError as error:
            raise ServiceError("flash_not_available", "esp32sim Flash export is unavailable", 409) from error
        if len(data) != self.board.flash:
            raise ServiceError("invalid_flash_readback", "esp32sim Flash export size does not match the board", 502)
        return data, receipt["cycle"]

    def _read_flash_bytes(self):
        with self._lock:
            if self.state == "running":
                self._check_cancelled()
                try:
                    data, _ = self._export_live_flash()
                    return data
                finally:
                    self._flash_readback.unlink(missing_ok=True)
            return super()._read_flash_bytes()

    def flash_get(self, output_format="sha256"):
        if not self._supports_service_feature("flash-snapshot"):
            return self._unsupported()
        return super().flash_get(output_format)

    def flash_diff(self, before, after):
        if not self._supports_service_feature("flash-snapshot"):
            return self._unsupported()
        return super().flash_diff(before, after)

    def frame_metrics(self, *, analyze=True, force_persist=False):
        if self.board.size is None and not self.spec.has_display:
            return super().frame_metrics(analyze=analyze, force_persist=force_persist)
        with self._lock:
            if (self.state not in {"booting", "running"} or self.control is None
                    or self.stop_reason == "guest_poweroff"):
                persisted = self.persisted_frame_metrics()
                if persisted:
                    return persisted
                raise ServiceError("frame_unavailable", "esp32sim framebuffer is unavailable", 409)
            result = self._decode_frame_metrics(self.control.request("frame"), analyze=analyze)
            if force_persist or result["captured_monotonic"] - self._last_frame_persisted_at >= 1:
                self._persist_frame(result)
            return result

    def _decode_frame_metrics(self, data, *, analyze):
        width, height, raw = esp32sim.decode_frame(data, self.board)
        captured_at, captured_monotonic = iso_now(), time.monotonic()
        pixels = rgb565_to_rgb(raw)
        path = self.dir / f"frame-{uuid.uuid4().hex}.png"
        try:
            write_rgb_png(path, width, height, pixels)
            png = path.read_bytes()
        finally:
            path.unlink(missing_ok=True)
        result = {
            "png": png, "width": width, "height": height, "png_bytes": len(png),
            "captured_at": captured_at, "captured_monotonic": captured_monotonic,
            "source": "live", "coordinate_space": "panel",
            "presentation": FramePresentation().as_dict(), **self._frame_program_context(),
        }
        if analyze:
            result["nonblack_pixels"], result["unique_colors"] = rgb_metrics(pixels)
        return result

    def validate_input(self, payload):
        if isinstance(payload, dict) and payload.get("kind") == "ble":
            if self._ble_config is None:
                raise ServiceError("unsupported_input", "This session has no virtual BLE radio", 409)
            args = esp32sim.ble_input_command(payload)
            native_s3 = self.board.name in esp32sim.S3_BLE_BOARDS
            if args[0] == "subscribe-hid" and not native_s3:
                raise ServiceError("unsupported_input", "subscribe-hid requires native CoreS3, StickS3 or StopWatch BLE", 409)
            if args[0] == "encrypt-test-bond" and native_s3:
                raise ServiceError("unsupported_input", "encrypt-test-bond requires a C6 BLE controller", 409)
            return {"kind": "ble", "op": "ble-command", "args": args, "settle_seconds": 0}
        if (self.spec.id in KEYBOARD_BOARDS and isinstance(payload, dict)
                and payload.get("kind") in ("key", "keyboard")):
            key = payload.get("key")
            name = key.strip().lower() if isinstance(key, str) else None
            action = payload.get("action", "tap")
            if isinstance(action, str):
                action = action.lower()
            if (name in NAVIGATION_KEYS or name == "escape") and action in ("tap", "click", "hold"):
                seconds = CLICK_SECONDS
                if action == "hold":
                    seconds = action_seconds(payload, "seconds", 1)
                elif payload["kind"] == "key":
                    seconds = action_seconds(payload, "hold_seconds", CLICK_SECONDS)
                settle = action_seconds(payload, "settle_seconds", 0.3, minimum=0)
                qcodes = keyboard_code(self.spec, board_controls(self.spec), name)
                return {"kind": payload["kind"], "op": "key-edges", "target": "keyboard",
                        "names": [name], "qcodes": qcodes, "action": action,
                        "seconds": seconds, "settle_seconds": settle}
        if isinstance(payload, dict) and (
            payload.get("kind") == "chord"
            or (payload.get("kind") == "button" and payload.get("action") == "double_click")
        ):
            command = normalize_semantic_input(
                self, payload, native=True,
                native_button_code=lambda name: esp32sim.gpio_button(self.spec.id, name),
            )
            if command["target"] == "keyboard":
                for key in command["qcodes"]:
                    if esp32sim.KEY_ALIASES.get(key, key) not in esp32sim.KEYS:
                        raise ServiceError("unsupported_input", f"keyboard key {key} has no esp32sim board mapping", 409)
                command["op"] = "key-edges"
            else:
                command.pop("qcodes")
                command["op"] = "button-edges"
            return command
        op, args, settle = esp32sim.input_command(self.spec.id, payload, board=self.board)
        if payload["kind"] == "usb-msc" and (
                not self._usb_msc_image_artifact_id or not self._supports_service_feature(esp32sim.USB_MSC_FEATURE)):
            raise ServiceError("unsupported_input", "USB MSC requires a session USB disk image", 409)
        return {"kind": payload["kind"], "op": op, "args": args, "settle_seconds": settle}

    def _inject_usb_cdc(self, payload, acl):
        if not self._supports_usb_cdc():
            raise ServiceError("unsupported_input", "USB OTG CDC requires a standalone native CoreS3 session", 409)
        action, args, tx_bytes = esp32sim.usb_cdc_input_command(payload)
        if action == "transfer":
            self._require_runtime_permission("serial.read")
        if tx_bytes:
            self._require_runtime_permission("serial.write")
        with self._lock:
            self._check_cancelled()
            if self.state != "running" or self.control is None:
                raise ServiceError("session_not_running", "esp32sim is not running", 409)
            reply = self.control.request("usb-cdc", args).get("value")
            serial = self.dir / USB_CDC_LOG_NAME
            if action == "open":
                fields = {"vid", "pid", "bulk_in", "bulk_out"}
                if not isinstance(reply, dict) or set(reply) != fields or any(
                        type(reply[key]) is not int or not 0 <= reply[key] <= 65535 for key in fields):
                    raise ServiceError("invalid_runtime_state", "USB CDC descriptor receipt is invalid", 502)
                serial.touch(exist_ok=True)
                controller = reply
            elif action == "transfer":
                try:
                    if reply["tx_bytes"] != tx_bytes or len(reply["rx_hex"]) > 8192:
                        raise ValueError("invalid USB CDC transfer length")
                    data = bytes.fromhex(reply["rx_hex"])
                except (KeyError, TypeError, ValueError) as error:
                    raise ServiceError("invalid_runtime_state", "USB CDC transfer receipt is invalid", 502) from error
                if data:
                    with serial.open("ab") as stream:
                        stream.write(data)
                controller = {"tx_bytes": tx_bytes, "rx_bytes": len(data), "read_ms": args[1]}
            else:
                controller = {}
            receipt = {"kind": "usb-cdc", "action": action}
            self._record_event("input", **receipt, controller=controller, runtime_acl_policy_id=acl)
        return {**self.snapshot(), "input": receipt, "accepted": True, "controller": controller}

    def inject(self, payload):
        acl = self._require_runtime_permission("input.write")
        if isinstance(payload, dict) and payload.get("kind") == "usb-cdc":
            return self._inject_usb_cdc(payload, acl)
        command = self.validate_input(payload)
        if command["op"] in {"key-edges", "button-edges"}:
            target = command["target"]
            field = "key" if target == "keyboard" else "control"
            names = command["qcodes"] if target == "keyboard" else command["names"]
            try:
                edges = self._input_edges(target, field, names)
            except ServiceError as error:
                if target != "button" or error.code not in {"invalid_input", "not_supported_on_runtime"}:
                    raise
                raise ServiceError("unsupported_input",
                                   "esp32sim requires an independent press and release mapping for each button",
                                   409) from error
            receipt = (
                {key: value for key, value in command.items() if key not in {"op", "qcodes"}}
                if command["kind"] == "chord" or command["op"] == "key-edges" else command
            )
            presses = 2 if command["action"] == "double_click" else 1
            timing = {"clock": "host", "completion": "events_sent",
                      "hold_seconds": command["seconds"], "presses": presses}
            with self._lock:
                self._send_input_edges(edges, command["seconds"], presses=presses)
                self._check_cancelled()
                self._record_event("input", **receipt, timing=timing, runtime_acl_policy_id=acl)
            self._stop_event.wait(command["settle_seconds"])
            return {**self.snapshot(), "input": receipt, "action": command["action"],
                    "accepted": True, "timing": timing}
        controller = None
        with self._lock:
            self._check_cancelled()
            if self.state != "running" or self.control is None:
                raise ServiceError("session_not_running", "esp32sim is not running", 409)
            if command["op"] == "drag" and not self._supports_service_feature("touch-drag"):
                return self._unsupported()
            if command["op"] == "module-llm" and not self._supports_service_feature("module-llm"):
                return self._unsupported()
            if (command["op"] == "ir-nec" and self.spec.id == "stackchan"
                    and not self._supports_service_feature("stackchan-ir-rx")):
                return self._unsupported()
            if command["op"] == "encoder" and self._supports_service_feature("dial-encoder-state"):
                before = self._encoder_state()
                current, delivered = before["detents"], before["delivered-detents"]
                if before["busy"] or current != delivered or before["gpio-edges"] % 4:
                    raise ServiceError("input_busy", "Dial encoder has pending physical movement", 409)
                delta, period = command["args"]
                target = current + delta
                if not -4096 <= target <= 4096:
                    raise ServiceError("invalid_input", "Dial encoder target must stay within -4096..4096", 400)
                controller = {
                    "delta": delta, "target_detents": target, "previous_detents": delivered,
                    "previous_gpio_edges": before["gpio-edges"], "edge_period_ms": period,
                    "completion": "queued",
                }
            self.control.request(command["op"], command["args"])
            if (self.board.is_tab5 and command["op"] == "touch" and payload.get("action", "tap") == "tap"
                    and self._supports_service_feature("tab5-touch-receipt")):
                x, y, _, _ = command["args"]
                controller = self._tab5_tap_receipt(x, y)
            self._record_event("input", **command, runtime_acl_policy_id=acl,
                               **({"controller": controller} if controller is not None else {}))
        self._stop_event.wait(command["settle_seconds"])
        if command["op"] == "encoder" and controller is not None:
            return {**self.snapshot(), "input": f"encoder:{controller['delta']}", "command": command,
                    "action": "rotate", "accepted": True, "controller": controller}
        if controller is not None:
            return {**self.snapshot(), "input": command, "accepted": True, **controller}
        return {**self.snapshot(), "input": command, "accepted": True}

    def _inject_review_setup(self, step: dict) -> dict:
        if step["kind"] != "chord":
            return self.inject(step)
        self._require_runtime_permission("input.write")
        keys = step.get("keys")
        if not isinstance(keys, list) or not 2 <= len(keys) <= 4:
            raise ServiceError("invalid_input", "chord keys must be an array of 2 to 4 names", 400)
        target = step.get("target", "keyboard" if self.spec.id in KEYBOARD_BOARDS else "button")
        if target not in {"keyboard", "button"}:
            raise ServiceError("invalid_input", "chord target must be button or keyboard", 400)
        field = "key" if target == "keyboard" else "control"
        duration = action_seconds(step, "seconds", 0.45)
        settle = action_seconds(step, "settle_seconds", 0.3, minimum=0)
        edges = self._input_edges(target, field, keys)
        with self._lock:
            self._send_input_edges(edges, duration)
            self._record_event("input", kind="chord", keys=keys, target=target, seconds=duration)
        self._stop_event.wait(settle)
        return {"input": {"kind": "chord", "keys": keys, "target": target}, "action": "hold"}

    def _input_edges(self, target, field, names):
        edges = [
            [esp32sim.input_command(self.spec.id, {"kind": target, field: key, "action": action},
                                    board=self.board)[:2] for action in ("down", "up")]
            for key in names
        ]
        presses = [press for press, _ in edges]
        if len(set(presses)) != len(presses):
            raise ServiceError("invalid_input", "chord keys must resolve to distinct physical controls", 400)
        if sum(op == "touch" for op, _ in presses) > 1:
            raise ServiceError("unsupported_input", "touch buttons share a single touch contact", 409)
        return edges

    def _send_input_edges(self, edges, duration, *, presses=1):
        self._check_cancelled()
        control = self.control
        if self.state != "running" or control is None:
            raise ServiceError("session_not_running", "esp32sim is not running", 409)
        for index in range(presses):
            if index:
                self._stop_event.wait(CLICK_SECONDS)
                self._check_cancelled()
            releases = []
            release_failed = False
            try:
                for press, release in edges:
                    releases.append(release)
                    control.request(*press)
                self._stop_event.wait(duration)
            finally:
                for release in reversed(releases):
                    try:
                        control.request(*release)
                    except ServiceError:
                        release_failed = True
                if release_failed:
                    self._record_event("input_release_failed")
            if release_failed:
                raise ServiceError("runtime_input_rejected", "esp32sim input release was not acknowledged", 409)

    def _tab5_tap_receipt(self, x, y):
        # The guest consumes both reports in simulated time. Give a busy P4
        # the same wall-clock bound as the native GT911 Part.
        deadline = time.monotonic() + 12
        acknowledged = 0
        controller = None
        while time.monotonic() < deadline:
            self._check_cancelled()
            state = self.control.request("state-get", ("/board/touch",)).get("value")
            if not isinstance(state, dict) or state.get("controller") not in {"gt911", "st7123"}:
                raise ServiceError("invalid_runtime_state", "Invalid Tab5 touch readback", 502)
            controller = state["controller"]
            if [state.get("x"), state.get("y")] == [x, y]:
                acknowledged = int(state.get("press_seen") is True) + int(state.get("release_seen") is True)
                if acknowledged == 2:
                    break
            self._stop_event.wait(.025)
        return {
            "controller": controller, "coordinate_space": "panel-native", "raw": [x, y], "logical": [x, y],
            "controller_reports": {"reports": 2, "acknowledged": acknowledged},
        }

    def _unsupported(self, *args, **kwargs):
        raise ServiceError("not_supported_on_runtime", "Operation is unavailable on esp32sim", 409)

    def audio_inject(self, payload):
        feature = _native_microphone_feature(self.spec.id)
        if feature is None or not self._supports_service_feature(feature):
            return self._unsupported()
        self._require_runtime_permission("audio.inject")
        artifact_id = payload.get("artifact_id")
        if set(payload) != {"artifact_id"} or not isinstance(artifact_id, str) or not _is_sha256(artifact_id):
            raise ServiceError("invalid_audio_fixture", "provide the SHA-256 artifact_id of a WAV file", 400)
        artifact = self.service.artifacts.path(artifact_id)
        pcm = read_wave_artifact(artifact, artifact_id)
        receipt = {
            "session_id": self.id,
            "status": "loaded",
            "source_kind": "owned_wave_artifact",
            "artifact_id": artifact_id,
            "pcm_sha256": hashlib.sha256(pcm).hexdigest(),
            "sample_format": "s16le",
            "sample_rate_hz": MICROPHONE_RATE,
            "channels": 1,
            "frames": len(pcm) // 2,
        }
        with self._lock:
            self._check_cancelled()
            if self.state != "running" or self.control is None:
                raise ServiceError("audio_session_not_running", "a live guest is required to load audio", 409)
            fixture = self._flash_readback.with_name("microphone-source.wav")
            try:
                with wave.open(str(fixture), "wb") as stream:
                    stream.setparams((1, 2, MICROPHONE_RATE, 0, "NONE", ""))
                    stream.writeframes(pcm)
                self.control.request("microphone-load")
                self._record_event("audio_fixture_loaded", **receipt)
            finally:
                fixture.unlink(missing_ok=True)
        return receipt

    def network_fault(self, payload):
        if not self._supports_service_feature("network-fault"):
            return self._unsupported()
        permission = self._require_runtime_permission("input.write")
        action, target = payload.get("action"), payload.get("target", "link")
        if action not in ("up", "down") or target not in ("link", "radio"):
            raise ServiceError("invalid_network_fault", "Expected up or down and link or radio", 400)
        if not self.network_config or self.board.is_tab5:
            raise ServiceError("network_fault_not_supported", "Session has no modeled Wi-Fi fault control", 409)
        with self._lock:
            self._check_cancelled()
            if self.state != "running" or self.control is None:
                raise ServiceError("session_not_running", "esp32sim is not running", 409)
            reply = self.control.request("network-fault", (target, action))
            state = reply.get("value") if isinstance(reply, dict) else None
            up = action == "up"
            if not isinstance(state, dict) or state.get(f"{target}_up") is not up:
                raise ServiceError("invalid_runtime_state", "Wi-Fi model did not confirm the fault", 502)
            self._record_event("network_fault", action=action, target=target, up=up,
                               runtime_acl_policy_id=permission)
        return {"session_id": self.id, "network_fault": {
            "action": action, "target": target, "up": up, "controller": state,
        }}

    def _model_state(self):
        if not self._supports_service_feature("state-snapshot"):
            return self._unsupported()
        self._require_runtime_permission("serial.read")
        if self.state != "running" or self.control is None:
            raise ServiceError("session_not_running", "esp32sim is not running", 409)
        state = esp32sim.read_state(self.control)
        if esp32sim.BLE_LINK_PATH in state and not self._runtime_permission_allowed("serial.read"):
            del state[esp32sim.BLE_LINK_PATH]
        if self.spec.id in esp32sim.ATOM_IO_DEVICES:
            onboard = esp32sim.atom_io_state(state)
        elif self.spec.id in esp32sim.S3_ATOM_IO_PINS:
            onboard = esp32sim.atom_io_state(
                state, esp32sim.S3_ATOM_IO_PINS[self.spec.id],
                with_leds=self.spec.id in {"atoms3-lite", "atoms3u"},
            )
        else:
            onboard = None
        if onboard is not None:
            state["/machine/onboard_io"] = onboard
        if self._supports_service_feature("board-device-state"):
            components, _ = esp32sim.legacy_device_state(state, self.spec.state_probes)
            for component in components.values():
                state.setdefault(component["path"], {}).update(component["properties"])
        return state

    def controller_report(self):
        if not self._supports_service_feature("controller-report"):
            return self._unsupported()
        self._require_runtime_permission("serial.read")
        with self._lock:
            if self.state != "running" or self.control is None:
                raise ServiceError("session_not_running", "esp32sim is not running", 409)
            reply = self.control.request("controller-report")
            report = reply.get("value") if isinstance(reply, dict) else None
            if not isinstance(report, dict):
                raise ServiceError("invalid_runtime_state", "Invalid esp32sim controller report", 502)
            return report

    def qom_get(self, path, prop):
        if (self.spec.id == "paperdiy" and path == "/machine/et047tc1"
                and prop == "sd-card-present" and self._supports_service_feature("sd-media")):
            with self._lock:
                value = self._sd_state()["present"]
            return {"session_id": self.id, "path": path, "property": prop, "value": value}
        with self._lock:
            fields, _ = esp32sim.state_properties(self._model_state(), self._modeled_qom_path(path))
        if prop not in fields:
            raise ServiceError("unknown_state_property", "No modeled esp32sim property", 404)
        return {"session_id": self.id, "path": path, "property": prop, "value": fields[prop]}

    def qom_list(self, path="/machine"):
        with self._lock:
            fields, children = esp32sim.state_properties(self._model_state(), self._modeled_qom_path(path))
        properties = {name: esp32sim.state_type(value) for name, value in fields.items()}
        properties.update({name: "child<esp32sim>" for name in children})
        return {"session_id": self.id, "path": path, "properties": [
            {"name": name, "type": kind} for name, kind in sorted(properties.items())
        ]}

    def qom_snapshot(self, path="/machine", depth=2, max_nodes=500):
        depth = max(0, min(int(depth), 8))
        remaining = max(1, min(int(max_nodes), 5000))

        def walk(tree, node, level):
            nonlocal remaining
            fields, children = esp32sim.state_properties(tree, node)
            output = {}
            for name in sorted(fields.keys() | set(children)):
                if remaining <= 0:
                    output["__truncated__"] = True
                    break
                remaining -= 1
                if name in children:
                    if level < depth:
                        output[name] = {"__type__": "child<esp32sim>",
                                        "children": walk(tree, f"{node}/{name}", level + 1)}
                    else:
                        output[name] = {"type": "child<esp32sim>", "value": f"{node}/{name}"}
                else:
                    value = fields[name]
                    output[name] = {"type": esp32sim.state_type(value), "value": value}
            return output

        with self._lock:
            tree = self._model_state()
            return self._store_qom_snapshot({
                "path": path, "depth": depth, "created_at": iso_now(),
                "source": "esp32sim", "nodes": walk(tree, self._modeled_qom_path(path), 0),
            })

    def _modeled_qom_path(self, path):
        if (path == "/machine/m5-lcd-cam" and self._supports_service_feature("camera-sequence")
                and self.spec.id in esp32sim.CAMERA_SEQUENCE_DEVICES):
            return "/machine/board/camera"
        return path

    def qom_diff(self, before, after):
        if not self._supports_service_feature("state-snapshot"):
            return self._unsupported()
        self._require_runtime_permission("serial.read")
        return super().qom_diff(before, after)

    def qom_set(self, payload):
        path, prop = payload.get("path"), payload.get("property")
        value = payload.get("value")
        if (path, prop) == ("/machine/soc/wifi", "monitor-probe"):
            if (self.spec.id != "sticks3" or self.network_config
                    or self.firmware_sha != esp32sim.STICKS3_MONITOR_FIRMWARE_SHA256
                    or not self._supports_service_feature(esp32sim.STICKS3_MONITOR_FEATURE)):
                return self._unsupported()
            if value is not True:
                raise ServiceError("invalid_qom", "monitor-probe requires boolean true", 400)
            return self._set_state_property(path, prop, value, "/soc/wifi")
        if (path, prop) == ("/machine" + esp32sim.DUAL_KMETER_PATH, "temperature-centi-c"):
            if self.board.name != esp32sim.DUAL_KMETER_BOARD or not self._supports_service_feature("dual-kmeter"):
                return self._unsupported()
            if type(value) is not int or not -20_000 <= value <= 135_000:
                raise ServiceError("invalid_qom", "temperature-centi-c must be an integer from -20000 to 135000", 400)
            return self._set_state_property(path, prop, value, esp32sim.DUAL_KMETER_PATH)
        if (path in ("/machine/m5-lcd-cam", "/machine/board/camera") and prop == "auto-increment"
                and self._supports_service_feature("camera-sequence")
                and self.spec.id in esp32sim.CAMERA_SEQUENCE_DEVICES):
            if type(value) is not bool:
                raise ServiceError("invalid_qom", "auto-increment must be a boolean", 400)
            runtime_path = path if path == "/machine/m5-lcd-cam" else "/board/camera"
            return self._set_state_property(path, prop, value, runtime_path)
        if (prop == "sd-card-present" and self._supports_service_feature("sd-media")
                and (path == "/machine/board/sd" or (
                    self.spec.id == "paperdiy" and path == "/machine/et047tc1"
                ))):
            return self._set_sd_media(path, prop, value)
        if (self._supports_service_feature("state-snapshot") and prop == "input_drive"
                and isinstance(path, str) and re.fullmatch(r"/machine/soc/gpio/[0-9]{1,2}", path)):
            if value is not None and type(value) is not bool:
                raise ServiceError("invalid_qom", "input_drive must be a boolean or null", 400)
            return self._set_state_property(path, prop, value, path.removeprefix("/machine"))
        if self._supports_service_feature("expanded-board-state") and type(value) in (int, float):
            board = self.spec.id
            if (board in {"nesso-n1", "tab5"} and path == "/machine/board/imu"
                    and prop in {"accel-x", "accel-y", "accel-z", "gyro-x", "gyro-y", "gyro-z"}):
                return self._set_state_property(path, prop, value, "/board/imu")
            if board == "tab5" and (
                path == "/machine/board/ina226" and prop in {"bus-voltage-mv", "current-ma"}
                or (path, prop) == ("/machine/board/rtc", "unix-time")
            ):
                return self._set_state_property(path, prop, value, path.removeprefix("/machine"))
        state_path = esp32sim.LEGACY_STATE_PATHS.get(path) if isinstance(path, str) else None
        if (self.spec.id == "stackchan" and state_path == "pmic" and prop == "battery-percent"
                and self._supports_service_feature("board-device-state")):
            if type(value) is not int or not 0 <= value <= 100:
                raise ServiceError("invalid_qom", "battery-percent must be an integer from 0 to 100", 400)
            return self._set_state_property(path, prop, value, "/board/pmic")
        if (state_path and self._supports_service_feature("board-device-state")
                and type(value) in (int, float, bool)
                and (any(probe["path"] == path and prop in probe["properties"]
                         for probe in self.spec.state_probes.values())
                     or (self.spec.id in {"sticks3", "stopwatch"} and state_path == "pmic"
                         and prop in {"adc1-mv", "adc2-mv", "wake-source"}))
                and state_path != "lm75"):
            return self._set_state_property(path, prop, value, f"/board/{state_path}")
        if (self.spec.id, path, prop) != ("stamplc", "/machine/lm75-48", "temperature-c"):
            return self._unsupported()
        self.inject({"kind": "plc-temperature", "temperature_c": value, "settle_seconds": 0})
        return {"session_id": self.id, "qom_set": {"return": {}}}

    def _set_state_property(self, path, prop, value, runtime_path):
        permission = self._require_runtime_permission("input.write")
        with self._lock:
            self._check_cancelled()
            if self.state != "running" or self.control is None:
                raise ServiceError("session_not_running", "esp32sim is not running", 409)
            self.control.request("state-set", (runtime_path, prop, json.dumps(value)))
            self._record_event("qom_set", path=path, property=prop, value=value,
                               runtime_acl_policy_id=permission)
        return {"session_id": self.id, "qom_set": {"return": {}}}

    def _sd_state(self):
        self._require_runtime_permission("storage.read")
        if self.state != "running" or self.control is None:
            raise ServiceError("sd_session_not_running", "A live guest is required for SD state", 409)
        result = self.control.request("state-get", ("/board/sd",))
        state = result.get("value") if isinstance(result, dict) else None
        if not isinstance(state, dict) or type(state.get("present")) is not bool:
            raise ServiceError("sd_media_unavailable", "The modeled SD state is unavailable", 409)
        return state

    def _set_sd_media(self, path, prop, value):
        permission = self._require_runtime_permission("input.write")
        if type(value) is not bool:
            raise ServiceError("invalid_qom", "sd-card-present requires a boolean", 400)
        if self.spec.id not in esp32sim.SD_DEVICES:
            raise ServiceError("sd_hotplug_not_supported", "Session has no modeled hot-plug SD slot", 409)
        if not self.storage_config:
            raise ServiceError("sd_media_not_prepared", "Prepare the session SD image at creation", 409)
        with self._lock:
            self._check_cancelled()
            if self.state != "running" or self.control is None:
                raise ServiceError("sd_session_not_running", "A live guest is required for SD hot-plug", 409)
            self._sd_attachment_generation += 1
            result = self.control.request("sd-media", ("insert" if value else "eject",))
            state = result.get("value") if isinstance(result, dict) else None
            if not isinstance(state, dict) or state.get("present") is not value:
                raise ServiceError("sd_media_unavailable", "The modeled SD did not confirm attachment state", 409)
            self._record_event("qom_set", path=path, property=prop, value=value,
                               runtime_acl_policy_id=permission)
        return {"session_id": self.id, "qom_set": {"return": {}}}

    def sd_write_stamp(self):
        if not self._supports_service_feature("sd-media"):
            return self._unsupported()
        self._require_runtime_permission("storage.read")
        if not self._lifecycle_lock.acquire(blocking=False):
            raise ServiceError("sd_session_busy", "Session lifecycle operation is in progress", 409)
        try:
            with self._lock:
                self._check_cancelled()
                storage = self.storage_info or {}
                if not storage.get("session_isolated_copy") or not storage.get("writable"):
                    raise ServiceError("sd_write_stamp_unsupported", "A session-owned SD image is required", 409)
                if not self._sd_state()["present"]:
                    raise ServiceError("sd_media_ejected", "The session SD medium is ejected", 409)
                try:
                    info = self.sd_card_image.lstat()
                except OSError as error:
                    raise ServiceError("sd_media_unavailable", "The session SD medium is unavailable", 409) from error
                if not stat.S_ISREG(info.st_mode) or info.st_size != storage["bytes"]:
                    raise ServiceError("invalid_storage_image", "The session SD medium changed size or type", 409)
                return {
                    "session_id": self.id, "firmware_sha256": self.firmware_sha,
                    "source_artifact_id": storage["artifact_id"],
                    "media_id": self._sd_media_identity(info),
                    "modified_ns": str(info.st_mtime_ns),
                }
        finally:
            self._lifecycle_lock.release()

    def _sd_media_identity(self, info):
        identity = (self.id, self._sd_read_runtime_identity(), info.st_dev, info.st_ino,
                    self._sd_attachment_generation)
        return hashlib.sha256(repr(identity).encode()).hexdigest()

    def _sd_read_runtime_identity(self):
        process = self._proc
        if (self.state != "running" or self._stop_event.is_set() or process is None
                or process.pid != self.pid or process.poll() is not None or not self.process_start_token):
            raise ServiceError("sd_read_stats_unavailable", "A live owned esp32sim process is required", 409)
        return (self.id, self.worker_generation, self.pid, self.process_start_token)

    def sd_read_stats(self):
        self._require_runtime_permission("storage.read")
        if self.spec.id not in SPI_SD_READ_STATS_DEVICES or not self._supports_service_feature("spi-sd-read-stats"):
            raise ServiceError("sd_read_stats_unsupported", "The runtime has no admitted SPI SD read counters", 409)
        if not self._lifecycle_lock.acquire(blocking=False):
            raise ServiceError("sd_session_busy", "Session lifecycle operation is in progress", 409)
        try:
            with self._lock:
                self._check_cancelled()
                state = self._sd_state()
                if any(type(state.get(key)) is not int or not 0 <= state[key] < 2**64
                       for key in SPI_SD_READ_STATS_COUNTERS):
                    raise ServiceError("sd_read_stats_invalid", "The runtime did not supply exact SPI SD counters", 409)
                counters = {key: state[key] for key in SPI_SD_READ_STATS_COUNTERS}
                present = state["present"]
                source = media_id = None
                if present:
                    storage = self.storage_info or {}
                    if storage.get("session_isolated_copy") is not True:
                        raise ServiceError("sd_read_stats_unavailable", "The runtime medium has no owned fixture", 409)
                    try:
                        info = self.sd_card_image.lstat()
                    except OSError as error:
                        raise ServiceError("sd_read_stats_unavailable", "The session SD medium disappeared", 409) from error
                    if (not stat.S_ISREG(info.st_mode) or info.st_size != storage["bytes"]
                            or (info.st_dev, info.st_ino) != self._sd_read_media_inode):
                        raise ServiceError("sd_read_stats_invalid", "The session SD medium changed", 409)
                    source = storage["artifact_id"]
                    media_id = self._sd_media_identity(info)
                elif any(counters[key] for key in SPI_SD_READ_STATS_COUNTERS[1:]):
                    raise ServiceError("sd_read_stats_invalid", "SPI SD counters persisted across media removal", 409)
                return {
                    "session_id": self.id, "device_id": self.spec.id, "firmware_sha256": self.firmware_sha,
                    "runtime": self.runtime, "schema_version": 1, "media_present": present,
                    "runtime_generation": hashlib.sha256(repr(self._sd_read_runtime_identity()).encode()).hexdigest(),
                    "source_artifact_id": source, "media_id": media_id,
                    "attachment_generation": self._sd_attachment_generation, **counters,
                }
        finally:
            self._lifecycle_lock.release()

    def supports_device_state(self):
        return esp32sim.supports_device_state(
            self.spec.id, (self.flash_info or {}).get("runtime_identity", {}).get("service_features", ()),
        )

    def device_state(self):
        native_paths = esp32sim.NATIVE_BOARD_STATE_PATHS.get(self.spec.id, {})
        native_schema = bool(native_paths) and self._supports_service_feature("expanded-board-state")
        if native_paths and not native_schema and not self.spec.state_probes:
            return super().device_state()
        if not self.supports_device_state():
            return self._unsupported()
        with self._lock:
            self._require_runtime_permission("serial.read")
            if self.control is None or self.state != "running":
                if native_schema or self._supports_service_feature("board-device-state") and self.spec.state_probes:
                    try:
                        persisted = json.loads(self.device_state_path.read_text())
                    except (OSError, ValueError):
                        return {
                            "session_id": self.id, "device_id": self.spec.id, "state": self.state,
                            "supported": True, "available": False, "reason": "session_not_running",
                            "components": {}, "errors": {},
                        }
                    return {**persisted, "state": self.state, "source": "persisted"}
                raise ServiceError("session_not_running", "esp32sim is not running", 409)
            errors = {}
            if self.spec.id == "dial":
                components = {"encoder": {"path": "/machine/encoder", "properties": self._encoder_state()}}
            elif self.spec.id in esp32sim.ATOM_IO_DEVICES:
                properties = self._model_state().get("/machine/onboard_io")
                if properties is None:
                    raise ServiceError("invalid_runtime_state", "Invalid esp32sim onboard I/O state", 502)
                components = {"onboard-io": {"path": "/machine/onboard_io", "properties": properties}}
            elif native_schema:
                model = self._model_state()
                components = {name: {"path": path, "properties": model[path]}
                              for name, path in native_paths.items() if model.get(path)}
                errors = {name: {"component": "No modeled esp32sim component"}
                          for name in native_paths if name not in components}
            else:
                components = {}
                if self._supports_service_feature("board-device-state"):
                    components, errors = esp32sim.legacy_device_state(
                        self._model_state(), self.spec.state_probes,
                    )
                if self.spec.id == "stackchan":
                    angles = self.control.request("servo-state")
                    components.update({f"servo-{axis}": {"properties": {"angle-deg": angles[axis]}}
                                       for axis in ("yaw", "pitch")})
            response = {
                "session_id": self.id, "device_id": self.spec.id, "state": self.state,
                "supported": True, "available": bool(components), "source": "live", "captured_at": iso_now(),
                "components": components, "errors": errors,
            }
            if components and (native_schema or self._supports_service_feature("board-device-state")):
                atomic_write_json(self.device_state_path, response)
            control = self._guest_progress_control()
        progress = self._guest_progress_fields(control)
        with self._lock:
            if control is self._guest_progress_control():
                response.update(progress)
        return response

    def _encoder_state(self):
        reply = self.control.request("state-get", ("/board/encoder",))
        state = reply.get("value") if isinstance(reply, dict) else None
        if (not isinstance(state, dict) or type(state.get("busy")) is not bool
                or any(type(state.get(key)) is not int
                       for key in ("detents", "delivered-detents", "gpio-edges"))
                or state["gpio-edges"] < 0):
            raise ServiceError("invalid_runtime_state", "Invalid esp32sim encoder state", 502)
        return state

    def reset(self):
        self._require_runtime_permission("guest.reset")
        if self.program_transport:
            return self._unsupported()
        peer = self._unix_wifi_peer if self.network_config.get("profile") == STOPWATCH_PROVISION_PROFILE else None
        lifecycle = self._lifecycle_operation() if peer is not None else nullcontext()
        with lifecycle, self._lock:
            self._check_cancelled()
            if self.state != "running" or self.control is None:
                raise ServiceError("session_not_running", "esp32sim is not running", 409)
            capture_start_offset = None
            if peer is not None:
                self._require_runtime_permission(PROVISION_ACL_OPERATION)
                peer.invalidate_for_reset()
                try:
                    capture_size = self.network_pcap.stat().st_size
                except FileNotFoundError:
                    pass
                else:
                    if capture_size >= 24:
                        capture_start_offset = capture_size
            self.control.request("reset")
            if peer is not None:
                self._check_cancelled()
                peer.start(capture_start_offset=capture_start_offset)
            self._record_event("reset")
            return self.snapshot()

    def renew(self, ttl_seconds):
        if self._tab5_speaker_enabled():
            raise ServiceError("audio_capture_lease_fixed", "Tab5 speaker capture leases cannot be renewed", 409)
        return super().renew(ttl_seconds)

    def audio_capture(self, output_format, offset, limit, sample_rate_hz, *,
                      source="speaker", expected_recording_id=None):
        self._require_runtime_permission("audio.read")
        if self._tab5_speaker_enabled():
            return super().audio_capture(
                output_format, offset, limit, sample_rate_hz,
                source=source, expected_recording_id=expected_recording_id,
            )
        if source != "speaker" or expected_recording_id is not None:
            return self._unsupported()
        if output_format not in {"pcm", "metrics"} or offset < 0 or not 1 <= limit <= PCM_MAX_READ_BYTES:
            raise ServiceError("invalid_audio_range", "Expected pcm or metrics and a bounded byte range", 400)
        if offset % 2 or limit % 2:
            raise ServiceError("invalid_audio_layout", "PCM requires aligned s16le samples", 400)
        try:
            layout = json.loads(self._audio_metadata.read_text())
            with self.speaker_pcm.open("rb") as stream:
                observed = os.fstat(stream.fileno()).st_size
                if offset > observed:
                    raise ServiceError("audio_range_unavailable", "Offset exceeds observed capture length", 416)
                stream.seek(offset)
                data = stream.read(min(limit, observed - offset))
        except OSError as error:
            raise ServiceError("audio_capture_unavailable", "No esp32sim speaker samples captured", 409) from error
        rate = layout["sample_rate_hz"]
        if sample_rate_hz is not None and (output_format != "metrics" or sample_rate_hz != rate):
            raise ServiceError("invalid_audio_layout", "Sample rate must match the esp32sim recording", 400)
        receipt = {
            **layout, "session_id": self.id, "firmware_sha256": self.firmware_sha,
            "source": "esp32sim_i2s", "offset": offset, "bytes": len(data),
            "next_offset": offset + len(data), "observed_bytes": observed,
            "sha256": hashlib.sha256(data).hexdigest(),
        }
        if output_format == "metrics":
            if not data:
                raise ServiceError("audio_capture_unavailable", "No sample at the requested offset", 409)
            return None, receipt | pcm_metrics(data, rate) | {"layout_source": "esp32sim_i2s"}
        return data, receipt


class DeviceService:
    def __init__(
        self,
        *,
        state_dir: Path = DEFAULT_STATE_DIR,
        max_sessions: int = DEFAULT_MAX_SESSIONS,
        max_per_device: int = DEFAULT_MAX_PER_DEVICE,
        max_program_revisions: int = MAX_REVISIONS,
        max_program_packages: int = MAX_PACKAGES,
        default_ttl: int = 1800,
        api_token: str | None = None,
        previous_api_token: str | None = None,
        flash_preparer=None,
        storage_policy: StoragePolicy | None = None,
        worker_id: str | None = None,
        worker_state_path: Path | None = None,
        worker_heartbeat_interval: float | None = None,
        worker_stale_after: float | None = None,
        runtime_acl: RuntimeACL | None = None,
        namespace_cold_recovery_receipt: Path | None = None,
    ):
        self.state_dir = Path(state_dir)
        worker_state_path = Path(worker_state_path or os.environ.get("M5_WORKER_STATE_PATH")
                                 or self.state_dir / "worker.json")
        self._validate_worker_state_path(worker_state_path)
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self._state_dir_lock = (self.state_dir / SERVICE_STATE_LOCK).open("a")
        try:
            fcntl.flock(self._state_dir_lock.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BaseException as error:
            self._state_dir_lock.close()
            if isinstance(error, BlockingIOError):
                raise ServiceError(
                    "device_service_state_locked", "another Device Service owns this state directory", 409,
                ) from error
            raise
        try:
            self._initialize_state(
                max_sessions=max_sessions, max_per_device=max_per_device,
                max_program_revisions=max_program_revisions, max_program_packages=max_program_packages,
                default_ttl=default_ttl, api_token=api_token, previous_api_token=previous_api_token,
                flash_preparer=flash_preparer, storage_policy=storage_policy, worker_id=worker_id,
                worker_state_path=worker_state_path, worker_heartbeat_interval=worker_heartbeat_interval,
                worker_stale_after=worker_stale_after, runtime_acl=runtime_acl,
                namespace_cold_recovery_receipt=namespace_cold_recovery_receipt,
            )
        except BaseException:
            self._state_dir_lock.close()
            raise

    def _validate_worker_state_path(self, worker_state_path: Path) -> None:
        def existing_inode(path: Path) -> tuple[int, int] | None:
            try:
                info = path.stat()
            except (FileNotFoundError, NotADirectoryError):
                return None
            return info.st_dev, info.st_ino

        state_dir = self.state_dir.resolve()
        reserved = [state_dir / name for name in RESERVED_SERVICE_STATE]
        reserved += [
            state_dir / f"{name}-{suffix}"
            for name in ("observations.sqlite", "preview-state.sqlite")
            for suffix in ("journal", "shm", "wal")
        ]
        # Check both the entry that replace() would write and its resolved target.
        # Reserve case variants as well on case-insensitive volumes.
        protected = {Path(str(path).casefold()) for entry in reserved for path in (entry, entry.resolve())}
        reserved_inodes = {existing_inode(entry) for entry in reserved} - {None}
        state_key = Path(str(state_dir).casefold())
        for kind, entry in (("worker state file", worker_state_path),
                            ("worker lock file", WorkerRegistry.lock_path_for(worker_state_path))):
            targets = (entry.parent.resolve() / entry.name, entry.resolve())
            overlaps = any(
                key.name == SERVICE_STATE_LOCK
                or key == state_key
                or any(key.is_relative_to(root) for root in protected)
                or (key.parent == state_key and key.name.startswith(".workbench-instance-id."))
                for key in (Path(str(path).casefold()) for path in targets)
            )
            if overlaps or existing_inode(entry) in reserved_inodes:
                raise ServiceError(
                    "worker_state_path_conflict",
                    f"{kind} conflicts with a reserved Device Service path; choose a different --worker-state",
                    400,
                )

    def _initialize_state(
        self, *, max_sessions, max_per_device, max_program_revisions, max_program_packages,
        default_ttl, api_token, previous_api_token, flash_preparer, storage_policy, worker_id,
        worker_state_path, worker_heartbeat_interval, worker_stale_after, runtime_acl,
        namespace_cold_recovery_receipt,
    ):
        self.gateway_cold_recovery = (
            GatewayColdRecoveryReceipt.from_file(namespace_cold_recovery_receipt, self.state_dir)
            if namespace_cold_recovery_receipt is not None else None
        )
        self.storage_policy = storage_policy or StoragePolicy.from_env()
        self.tab5_dsi_emulator = os.environ.get("M5_TAB5_DSI_EMULATOR", "").strip()
        self.tab5_dsi_board = os.environ.get("M5_TAB5_DSI_BOARD", "").strip()
        self.tab5_gt911_part = os.environ.get("M5_TAB5_GT911_PART", "").strip()
        self.tab5_userdemo_codec_part = os.environ.get("M5_TAB5_USERDEMO_CODEC_PART", "").strip()
        self.tab5_st7123_i2c_part = os.environ.get("M5_TAB5_ST7123_I2C_PART", "").strip()
        self.tab5_st7123_touch_part = os.environ.get("M5_TAB5_ST7123_TOUCH_PART", "").strip()
        hashes = os.environ.get("M5_TAB5_DSI_FIRMWARE_SHA256S", "").strip()
        self.tab5_dsi_firmware_sha256s = frozenset(value.strip() for value in hashes.split(",")) if hashes else frozenset()
        if any(re.fullmatch(r"[0-9a-f]{64}", value) is None for value in self.tab5_dsi_firmware_sha256s):
            raise ValueError("M5_TAB5_DSI_FIRMWARE_SHA256S requires comma-separated lowercase SHA-256 hashes")
        self.tab5_dsi_board_overrides = parse_tab5_board_overrides(
            os.environ.get("M5_TAB5_DSI_BOARD_OVERRIDES", "").strip(),
            self.tab5_dsi_firmware_sha256s,
        )
        if self.tab5_userdemo_codec_part and (
            not self.tab5_dsi_emulator or TAB5_USERDEMO_FLASH_SHA256 not in self.tab5_dsi_firmware_sha256s
            or self.tab5_dsi_board_overrides.get(TAB5_USERDEMO_FLASH_SHA256, self.tab5_dsi_board) != "gt911-ili9881c"
        ):
            raise ValueError("M5_TAB5_USERDEMO_CODEC_PART requires native DSI and the admitted UserDemo GT911 firmware")
        self.specs = load_device_specs()
        self.runtime_acl = runtime_acl or RuntimeACL.unconfigured()
        self.runtime_acl.validate_device_ids(set(self.specs))
        self.raw_matrix = json.loads(MATRIX.read_text())
        self.artifacts = ArtifactStore(self.state_dir / "artifacts")
        self.firmware = FirmwareStore(
            self.state_dir / "firmware", self.artifacts, self.specs
        )
        self.program_revisions = ProgramRevisionStore(
            self.state_dir / "program-revisions", max_count=max_program_revisions,
        )
        self.program_packages = ProgramPackageStore(
            self.state_dir / "program-packages", max_count=max_program_packages,
        )
        self.max_sessions = max(1, int(max_sessions))
        self.max_per_device = max(1, int(max_per_device))
        self.default_ttl = max(30, int(default_ttl))
        self.api_token = api_token
        self.previous_api_token = previous_api_token
        self.api_tokens = tuple(
            dict.fromkeys(
                token
                for token in (api_token, previous_api_token)
                if token
            )
        )
        self.worker_auth = WorkerAuthVerifier(
            api_token,
            previous_master_token=previous_api_token,
        )
        self.flash_preparer = flash_preparer or default_flash_preparer
        self._sessions: dict[str, DeviceSession] = {}
        self._lock = threading.RLock()
        self._preview_retention = PreviewRetention(self.state_dir, live_roots=self._preview_live_roots)
        self._preview_control_lock = threading.Lock()
        self._preview_control = None
        self._session_idempotency_path = (
            self.state_dir / "session-idempotency.json"
        )
        self._session_idempotency = self._load_session_idempotency()
        self._review_create = SessionCreateRecovery(self.state_dir / "review-session-create.json")
        self._workbench_create = SessionCreateRecovery(self.state_dir / "workbench-session-create.json")
        self._workbench_tickets = WorkbenchCreateRecovery(self.state_dir / "workbench-create-tickets.json")
        self._flash_lock = threading.Lock()
        self._reference_cache: dict[str, dict] = {}
        self._last_storage_prune_at: float | None = None
        self._last_storage_prune: dict[str, Any] = {}
        heartbeat_interval = float(
            worker_heartbeat_interval
            if worker_heartbeat_interval is not None
            else os.environ.get("M5_WORKER_HEARTBEAT_INTERVAL", "5")
        )
        stale_after = float(
            worker_stale_after
            if worker_stale_after is not None
            else os.environ.get("M5_WORKER_STALE_AFTER", "15")
        )
        capabilities = {
            "qemu": any(
                spec.supported and spec.backend.startswith("qemu-")
                for spec in self.specs.values()
            ),
            "network_namespace": (
                "probe-on-admission"
                if sys.platform == "linux"
                else "unavailable"
            ),
            "network_namespace_platform": sys.platform,
            "pcap": True,
            "tab5": any(
                spec.supported and spec.service_kind == "tab5"
                for spec in self.specs.values()
            ),
        }
        self.worker = WorkerRegistry(
            worker_state_path,
            worker_id=worker_id or os.environ.get("M5_WORKER_ID") or None,
            heartbeat_interval=heartbeat_interval,
            stale_after=stale_after,
            capabilities=capabilities,
        )
        self.worker_directory = WorkerDirectory(
            self.state_dir / "workers.json"
        )
        self.worker_queue = WorkerJobQueue(
            self.state_dir / "jobs.json",
            lease_seconds=float(
                os.environ.get("M5_JOB_LEASE_SECONDS", "60")
            ),
        )
        self.evidence_store = EvidenceStore(
            self.state_dir / "evidence",
            retention_seconds=float(
                os.environ.get(
                    "M5_EVIDENCE_RETENTION_SECONDS",
                    str(DEFAULT_EVIDENCE_RETENTION_SECONDS),
                )
            ),
        )
        try:
            self.worker.start()
        except WorkerRegistryError as error:
            raise ServiceError(
                error.code,
                error.message,
                error.status,
            ) from error
        try:
            self.workbench_instance_id = workbench_instance_id(self.state_dir / "workbench-instance-id")
            self.device_identities = DeviceIdentityStore(self.state_dir / "device-identities.json")
            self._observations = ObservationStore(self.state_dir / "observations.sqlite")
            self._restore_history()
            for record in self._observations.snapshot()["active"]:
                if record["session_id"] not in self._sessions:
                    # An unreadable/missing runtime record cannot be reanimated
                    # from the display journal, nor labelled a firmware failure.
                    self._observations.record({**record, "state": "unknown", "interrupted": True,
                                               "purged": not (self.state_dir / "sessions" / record["session_id"]).exists()})
            self._stop = threading.Event()
            self._shutdown_lock = threading.Lock()
            self._shutdown_thread: threading.Thread | None = None
            self._worker_closed = False
            self._janitor = threading.Thread(
                target=self._janitor_loop,
                name="m5-session-janitor",
                daemon=True,
            )
            self._janitor.start()
        except BaseException:
            self.worker.close()
            if hasattr(self, "_observations"):
                self._observations.close()
            raise

    def _load_session_idempotency(self) -> dict[str, dict[str, Any]]:
        path = self._session_idempotency_path
        if not path.is_file():
            return {}
        try:
            payload = json.loads(path.read_text())
        except (OSError, json.JSONDecodeError):
            return {}
        if (
            not isinstance(payload, dict)
            or payload.get("schema_version")
            != SESSION_IDEMPOTENCY_SCHEMA_VERSION
            or not isinstance(payload.get("entries"), dict)
        ):
            return {}
        entries: dict[str, dict[str, Any]] = {}
        for key_hash, raw in payload["entries"].items():
            if (
                not isinstance(key_hash, str)
                or len(key_hash) != 64
                or not isinstance(raw, dict)
                or not isinstance(raw.get("request_sha256"), str)
                or len(raw["request_sha256"]) != 64
                or not isinstance(raw.get("session_id"), str)
                or not raw["session_id"]
            ):
                continue
            entries[key_hash] = {
                "request_sha256": raw["request_sha256"],
                "session_id": raw["session_id"],
                "created_at": (
                    raw.get("created_at")
                    if isinstance(raw.get("created_at"), str)
                    else iso_now()
                ),
            }
        if len(entries) > MAX_SESSION_IDEMPOTENCY_ENTRIES:
            retained = sorted(
                entries.items(),
                key=lambda item: item[1]["created_at"],
                reverse=True,
            )[:MAX_SESSION_IDEMPOTENCY_ENTRIES]
            entries = dict(retained)
        return entries

    def _write_session_idempotency_locked(self) -> None:
        path = self._session_idempotency_path
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_name(
            f".{path.name}.{uuid.uuid4().hex}.tmp"
        )
        payload = {
            "schema_version": SESSION_IDEMPOTENCY_SCHEMA_VERSION,
            "entries": self._session_idempotency,
        }
        try:
            temporary.write_text(
                json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
            )
            temporary.chmod(0o600)
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)

    @staticmethod
    def _session_idempotency_fields(
        payload: dict[str, Any],
    ) -> tuple[str | None, str | None]:
        value = payload.get("idempotency_key")
        if value is None:
            return None, None
        if (
            not isinstance(value, str)
            or not 1 <= len(value) <= 128
            or any(ord(char) < 32 for char in value)
        ):
            raise ServiceError(
                "invalid_idempotency_key",
                "idempotency_key must be 1-128 printable characters",
                400,
            )
        key_hash = hashlib.sha256(value.encode()).hexdigest()
        canonical = {
            key: item
            for key, item in payload.items()
            if key != "idempotency_key"
        }
        request_hash = hashlib.sha256(
            json.dumps(
                canonical,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            ).encode()
        ).hexdigest()
        return key_hash, request_hash

    def _session_idempotency_replay_locked(
        self,
        key_hash: str | None,
        request_hash: str | None,
        expires_at: int | None = None,
        *,
        workbench: SessionCreateRecovery | None = None,
        session_owner: str | None = None,
    ) -> DeviceSession | None:
        if key_hash is None or request_hash is None:
            return None
        if expires_at is not None:
            if not workbench:
                self._require_review_create_auth()
            journal = workbench or self._review_create
            self._require_create_binding_owner(journal.entries().get(key_hash), session_owner)
            sid = journal.replay(key_hash, request_hash, expires_at)
            if sid is None:
                return None
            session = self._sessions.get(sid)
            if session is None:
                raise ServiceError("session_create_binding_unavailable", "review-v1 session binding remains reserved", 409)
            return session
        entry = self._session_idempotency.get(key_hash)
        if entry is None:
            return None
        if entry["session_id"] in self._sessions:
            self._require_create_binding_owner(entry, session_owner)
        if entry["request_sha256"] != request_hash:
            raise ServiceError(
                "session_idempotency_conflict",
                "idempotency_key was already used with a different request",
                409,
            )
        session = self._sessions.get(str(entry["session_id"]))
        if session is not None:
            return session
        self._session_idempotency.pop(key_hash, None)
        self._write_session_idempotency_locked()
        return None

    def _remember_session_idempotency_locked(
        self,
        key_hash: str | None,
        request_hash: str | None,
        session_id: str,
        expires_at: int | None = None,
        *,
        workbench: SessionCreateRecovery | None = None,
    ) -> None:
        if key_hash is None or request_hash is None:
            return
        if expires_at is not None:
            journal = workbench or self._review_create
            active = self._workbench_live_ids() if workbench else self._active_review_create_ids()
            journal.bind(key_hash, request_hash, expires_at, session_id, active)
            return
        self._session_idempotency[key_hash] = {
            "request_sha256": request_hash,
            "session_id": session_id,
            "created_at": iso_now(),
        }
        if len(self._session_idempotency) > MAX_SESSION_IDEMPOTENCY_ENTRIES:
            retained = sorted(
                self._session_idempotency.items(),
                key=lambda item: item[1]["created_at"],
                reverse=True,
            )[:MAX_SESSION_IDEMPOTENCY_ENTRIES]
            self._session_idempotency = dict(retained)
        try:
            self._write_session_idempotency_locked()
        except Exception:
            self._session_idempotency.pop(key_hash, None)
            raise

    def _require_review_create_auth(self) -> None:
        if not self.api_tokens:
            raise ServiceError("session_create_recovery_auth_required", "review-v1 requires configured Bearer authentication", 503)

    def _active_review_create_ids(self) -> set[str]:
        return {session_id for session_id, session in self._sessions.items()
                if session.state in OCCUPIED_STATES or session._worker_lease_active}

    def _workbench_live_ids(self) -> set[str]:
        active = self._active_review_create_ids() | set(self.worker.snapshot()["active_lease_ids"])
        # If startup could not restore a session on disk, retain its binding
        # until there is evidence that the old state has been reclaimed.
        sessions = self.state_dir / "sessions"
        if sessions.is_dir():
            active.update(path.name for path in sessions.iterdir() if path.name not in self._sessions)
        return active

    def _require_workbench_instance(self, instance_id: Any) -> None:
        if not isinstance(instance_id, str) or re.fullmatch(r"[0-9a-f]{32}", instance_id) is None:
            raise ServiceError("invalid_request", "invalid workbench instance_id", 400)
        if instance_id != self.workbench_instance_id:
            raise ServiceError("workbench_instance_mismatch", "workbench service instance has changed", 409)

    def prepare_workbench_create(self, payload: dict, *, owner: str) -> dict:
        if set(payload) != {"instance_id"}:
            raise ServiceError("invalid_request", "expected workbench instance_id", 400)
        self._require_workbench_instance(payload["instance_id"])
        with self._lock:
            if self._stop.is_set():
                raise ServiceError("service_stopping", "device service is shutting down", 503)
            key, expires_at = self._workbench_tickets.reserve(owner, self._workbench_live_ids())
        return {"instance_id": self.workbench_instance_id, "idempotency_key": key, "expires_at": expires_at}

    def _workbench_create_identity_locked(self, key: str, owner: str | None) -> tuple[str, int, SessionCreateRecovery]:
        if owner is None:
            raise ServiceError("session_create_recovery_auth_required", "workbench recovery requires an HTTP control owner", 403)
        if WORKBENCH_TICKET.fullmatch(key):
            key_hash, expires_at = self._workbench_tickets.authorize(key, owner)
            return key_hash, expires_at, self._workbench_tickets
        legacy = workbench_identity(key, owner)
        if legacy is None:
            raise ServiceError("invalid_idempotency_key", "invalid workbench session create key", 400)
        if workbench_digest(key) in self._workbench_tickets.entries():
            raise ServiceError("session_create_reconciled", "workbench session create is sealed", 409)
        return (*legacy, self._workbench_create)

    def _reconcile_workbench_create_locked(self, payload: dict, owner: str | None) -> tuple[str, str | None]:
        if owner is None:
            raise ServiceError("session_create_recovery_auth_required", "workbench recovery requires an HTTP control owner", 403)
        if set(payload) - {"idempotency_key", "instance_id", "terminal_only"} or type(payload.get("terminal_only", False)) is not bool:
            raise ServiceError("invalid_request", "invalid workbench recovery fields", 400)
        if "instance_id" in payload:
            self._require_workbench_instance(payload["instance_id"])
        key = payload["idempotency_key"]
        terminal_only = payload.get("terminal_only", False)
        active = self._workbench_live_ids()
        ticket = isinstance(key, str) and WORKBENCH_TICKET.fullmatch(key)
        if ticket:
            key_hash, journal = workbench_digest(key), self._workbench_tickets
        else:
            legacy = workbench_identity(key, owner)
            if legacy is None:
                raise ServiceError("invalid_idempotency_key", "expected workbench create key", 400)
            key_hash, legacy_expiry = legacy
            journal = self._workbench_create
        entry = journal.entries().get(key_hash)
        if entry is None:
            if ticket or workbench_digest(key) in self._workbench_tickets.entries():
                return "not_created", None
            # Legacy entries contain only a credential-scoped digest, so an
            # unmatched key can be a rotated credential's live binding.
            if any(row["session_id"] in active for row in journal.entries().values()):
                return "pending", None
            if terminal_only:
                return "pending", None
            self._workbench_tickets.seal_legacy(key, legacy_expiry, active)
            return "not_created", None
        can_resolve = not terminal_only and (not ticket or entry["owner_sha256"] == workbench_digest(owner))
        sid = entry["session_id"]
        if sid is not None:
            if sid not in active:
                return "released", None
            session = self._sessions.get(sid)
            if not can_resolve or session is None or not session.matches_session_owner(owner):
                return "pending", None
            journal.seal(key_hash, entry, active)
            return "bound", sid
        if not entry["sealed"] and entry["expires_at"] > time.time():
            if not can_resolve:
                return "pending", None
            journal.seal(key_hash, entry, active)
        return "not_created", None

    def _require_create_binding_owner(self, entry: dict | None, session_owner: str | None) -> None:
        if session_owner is None or entry is None or entry["session_id"] is None:
            return
        session = self._sessions.get(entry["session_id"])
        if session is None or not session.matches_session_owner(session_owner):
            raise ServiceError("session_create_binding_unavailable", "session create binding unavailable", 409)

    def reconcile_session_create(self, payload: dict, *, workbench_owner: str | None = None,
                                 session_owner: str | None = None) -> dict:
        with self._lock:
            if self._stop.is_set():
                raise ServiceError("service_stopping", "device service is shutting down", 503)
            if isinstance(payload, dict) and "idempotency_key" in payload:
                state, sid = self._reconcile_workbench_create_locked(payload, workbench_owner)
                return {"state": state, "session_id": sid, "worker_id": self.worker.worker_id,
                        "instance_id": self.workbench_instance_id}
            self._require_review_create_auth()
            key_hash, request_hash, expires_at = parse_reconcile(payload)
            self._require_create_binding_owner(self._review_create.entries().get(key_hash), session_owner)
            sid = self._review_create.reconcile(key_hash, request_hash, expires_at, self._active_review_create_ids())
            return {"state": "bound" if sid is not None else "not_created", "session_id": sid,
                    "worker_id": self.worker.worker_id}

    def _restore_history(self) -> None:
        """Restore history and safely re-attach only verified live QEMU PIDs."""

        sessions_root = self.state_dir / "sessions"
        if not sessions_root.is_dir():
            return
        for record_path in sorted(
            sessions_root.glob("*/session.json"),
            key=lambda path: path.name,
        ):
            try:
                record = json.loads(record_path.read_text())
            except (OSError, json.JSONDecodeError):
                continue
            if not isinstance(record, dict):
                continue
            session_id = record.get("session_id")
            device_id = record.get("device_id")
            if (
                not isinstance(session_id, str)
                or session_id != record_path.parent.name
                or not isinstance(device_id, str)
            ):
                continue
            spec = self.specs.get(device_id)
            if spec is None or session_id in self._sessions:
                continue
            persisted_state = str(record.get("state") or "failed")
            was_active = persisted_state in ACTIVE_STATES
            interrupted = was_active or persisted_state == "stopping"
            restored_state = "failed" if interrupted else persisted_state
            if restored_state not in {"stopped", "failed"}:
                restored_state = "failed"
                interrupted = True
            events: list[dict] = []
            events_path = record_path.parent / "events.json"
            if events_path.is_file():
                try:
                    loaded_events = json.loads(events_path.read_text())
                    if isinstance(loaded_events, list):
                        events = [
                            event for event in loaded_events if isinstance(event, dict)
                        ]
                except (OSError, json.JSONDecodeError):
                    events = []
            try:
                expires_at = datetime.fromisoformat(
                    str(record.get("expires_at")).replace("Z", "+00:00")
                ).timestamp()
            except (TypeError, ValueError):
                expires_at = time.time()
            completed_at = record.get("completed_at")
            if interrupted and not completed_at:
                completed_at = iso_now()
            error = record.get("error")
            if interrupted:
                error = (
                    "service restarted before the session completed; "
                    f"previous state was {persisted_state}"
                )
            source_artifacts = record.get("source_artifacts")
            if not isinstance(source_artifacts, list):
                source_artifacts = []
            try:
                ttl_seconds = max(30, int(record.get("ttl_seconds") or 30))
                ready_timeout = float(
                    record.get("ready_timeout_seconds") or 30
                )
            except (TypeError, ValueError):
                continue
            runtime = (
                record.get("runtime")
                if record.get("runtime") in SESSION_RUNTIMES
                else "qemu"
            )
            try:
                persisted_pid = (
                    int(record["pid"])
                    if isinstance(record.get("pid"), int)
                    else None
                )
            except (TypeError, ValueError):
                persisted_pid = None
            process_start_token = (
                record.get("process_start_token")
                if isinstance(record.get("process_start_token"), str)
                else None
            )
            worker_lease_active = bool(
                record.get("worker_lease_active")
            )
            reattach_candidate = bool(
                was_active
                and runtime in QEMU_QMP_RUNTIMES
                and persisted_pid is not None
                and persisted_pid > 0
                and process_start_token
                and expires_at > time.time()
            )
            if reattach_candidate:
                interrupted = False
                restored_state = persisted_state
                completed_at = None
                error = None
            network_config = (
                record.get("network")
                if isinstance(record.get("network"), dict)
                else None
            )
            network_result = (
                record.get("network_result")
                if isinstance(record.get("network_result"), dict)
                else None
            )
            storage_config = (
                record.get("storage_config")
                if isinstance(record.get("storage_config"), dict)
                else None
            )
            storage_info = (
                record.get("storage")
                if isinstance(record.get("storage"), dict)
                else None
            )
            nvs_config = (
                record.get("nvs_config")
                if isinstance(record.get("nvs_config"), dict)
                else None
            )
            nvs_info = (
                record.get("nvs")
                if isinstance(record.get("nvs"), dict)
                else None
            )
            if runtime == esp32sim.RUNTIME:
                session_class = Esp32SimDeviceSession
            elif runtime == "network":
                session_class = NetworkDeviceSession
            elif spec.service_kind == "tab5":
                session_class = Tab5DeviceSession
            else:
                session_class = DeviceSession
            session = session_class(
                self,
                session_id=session_id,
                spec=spec,
                firmware_id=str(record.get("firmware_id") or ""),
                firmware_path=record_path.parent / "firmware.bin",
                firmware_sha=str(record.get("firmware_sha256") or ""),
                firmware_source=str(record.get("firmware_source") or "unknown"),
                program_transport=record.get("program_transport"),
                program_bootstrap=record.get("program_bootstrap") is True,
                uiflow_startup=record.get("uiflow_startup"),
                management_binding=record.get("management_binding"),
                session_owner_digest=record.get("session_owner_digest"),
                source_artifacts=[
                    artifact
                    for artifact in source_artifacts
                    if isinstance(artifact, str)
                ],
                firmware_provenance=(
                    record.get("firmware_provenance")
                    if isinstance(record.get("firmware_provenance"), dict) else None
                ),
                ttl_seconds=ttl_seconds,
                ready_marker=(
                    record.get("ready_marker")
                    if isinstance(record.get("ready_marker"), str)
                    else None
                ),
                ready_timeout=ready_timeout,
                ready_conditions=(
                    record.get("ready_conditions")
                    if isinstance(record.get("ready_conditions"), dict)
                    else None
                ),
                runtime_env={
                    key: value
                    for key, value in (
                        record.get("runtime_env")
                        if isinstance(record.get("runtime_env"), dict)
                        else {}
                    ).items()
                    if key in ALLOWED_RUNTIME_ENV and isinstance(value, str)
                },
                runtime=runtime,
                efuse_identity=record.get("efuse_identity"),
                device_identity=record.get("device_identity"),
                network_config=network_config,
                network_result=network_result,
                units=(record.get("units") if isinstance(record.get("units"), list) else []),
                unit_contract=record.get("unit_contract"),
                storage_config=storage_config,
                storage_info=storage_info,
                filesystem_config=record.get("filesystem_config"),
                filesystem_info=record.get("filesystem"),
                nvs_config=nvs_config,
                nvs_info=nvs_info,
                events=events,
                created_at=(
                    record.get("created_at")
                    if isinstance(record.get("created_at"), str)
                    else None
                ),
                completed_at=(
                    completed_at if isinstance(completed_at, str) else None
                ),
                expires_at=expires_at,
                workbench_lease_deadline_ms=(
                    record["workbench_lease_deadline_ms"]
                    if type(record.get("workbench_lease_deadline_ms")) is int
                    and 0 < record["workbench_lease_deadline_ms"] < 10_000_000_000_000 else None
                ),
                initial_state=restored_state,
                stop_reason=record.get("stop_reason"),
                error=error if isinstance(error, str) else None,
                flash_info=(
                    record.get("flash")
                    if isinstance(record.get("flash"), dict)
                    else None
                ),
                restored=True,
                interrupted=interrupted,
                worker_id=(
                    record.get("worker_id")
                    if isinstance(record.get("worker_id"), str)
                    else None
                ),
                worker_generation=(
                    int(record["worker_generation"])
                    if isinstance(record.get("worker_generation"), int)
                    else None
                ),
                worker_lease_active=worker_lease_active,
                process_start_token=process_start_token,
                companions=(
                    record.get("companions")
                    if isinstance(record.get("companions"), dict)
                    else None
                ),
                persist=False,
                **({"ble_config": record.get("ble"),
                    "usb_msc_image_artifact_id": record.get("usb_msc_image_artifact_id"),
                    } if session_class is Esp32SimDeviceSession else {}),
                **({"speaker_recording_generation": record.get("speaker_recording_generation")}
                   if session_class in {Tab5DeviceSession, Esp32SimDeviceSession} else {}),
            )
            virtual_flash = record_path.parent / "virtual-flash.bin"
            session.virtual_flash = virtual_flash if virtual_flash.is_file() else None
            session.pid = persisted_pid
            restore_namespace = (
                persisted_state in OCCUPIED_STATES and runtime in QEMU_QMP_RUNTIMES
                and (session.network_config.get("policy") or {}).get("isolation") == "namespace"
                and (persisted_pid is not None or session.network_sandbox_config_path.exists())
            )
            if restore_namespace:
                self._restore_namespace_stop(session, persisted_state)
            elif reattach_candidate:
                try:
                    session.reattach()
                except ServiceError as error:
                    session.mark_interrupted(
                        persisted_state,
                        f"safe re-attach rejected: {error.message}",
                    )
            else:
                session._worker_lease_active = False
                if interrupted:
                    session.mark_interrupted(
                        persisted_state,
                        "service restarted before session completion",
                    )
                else:
                    session._persist_session()
            self._sessions[session.id] = session
            session._observation_registered = True
            self._observe_session(session)

    def _restore_namespace_stop(self, session: DeviceSession, previous_state: str) -> None:
        """Recover ownership before releasing a namespace session's resources."""
        self.worker.reserve_lease(session.id, owner="service-restart-cleanup")
        session.worker_generation = self.worker.generation
        session._worker_lease_active = True
        session._namespace_recovery_pending = True
        session.state = "stopping"
        session.interrupted = True
        session.completed_at = None
        session._provision_error = (
            f"service restarted before the namespace session completed; previous state was {previous_state}"
        )
        session._persist_session()
        try:
            session.stop()
        except ServiceError as error:
            if error.code != "session_cleanup_pending":
                raise
            # Stop persisted the pending state. The janitor retries while the
            # session keeps its lease and writable Flash.

    def raw_device(self, device_id: str) -> dict:
        for row in self.raw_matrix["devices"]:
            if row["id"] == device_id:
                return row
        raise KeyError(device_id)

    def _tab5_sd_board(self, firmware_sha: str) -> str:
        return self.tab5_dsi_board_overrides.get(firmware_sha, self.tab5_dsi_board)

    def _esp32sim_board(self, device_id: str):
        return esp32sim.TAB5_PANELS["auto"] if device_id == "tab5" else esp32sim.BOARDS[device_id]

    def _tab5_sd_path_supported(self) -> bool:
        # The CLI uses commas to delimit options in --sd FILE,slot=0.
        try:
            return "," not in str((self.state_dir / "sessions").resolve())
        except (OSError, RuntimeError):
            return False

    def _tab5_sd_worker_ready(self) -> bool:
        if (not self.tab5_dsi_emulator or not self._tab5_sd_path_supported()
                or not any(self._tab5_sd_board(digest) in _TAB5_SD_BOARDS
                           for digest in self.tab5_dsi_firmware_sha256s)):
            return False
        try:
            tab5_dsi_runtime(self.tab5_dsi_emulator)
        except ServiceError:
            return False
        return True

    def _admit_tab5_sd(self, spec: DeviceSpec, source: str, firmware_path: Path,
                       firmware_sha: str, runtime: str) -> None:
        if (runtime != "qemu" or source != "uploaded" or not self.tab5_dsi_emulator
                or firmware_sha not in self.tab5_dsi_firmware_sha256s
                or self._tab5_sd_board(firmware_sha) not in _TAB5_SD_BOARDS
                or not self._tab5_sd_path_supported()):
            raise ServiceError(
                "storage_not_supported", "Tab5 SD requires an admitted native DSI firmware and a supported session path", 409
            )
        tab5_dsi_runtime(self.tab5_dsi_emulator)
        original = firmware_path.read_bytes()
        if hashlib.sha256(original).hexdigest() != firmware_sha:
            raise ServiceError("firmware_hash_mismatch", "Tab5 source firmware changed before launch", 409)
        _, elf_bytes = _probe_tab5_symbols(spec, source, original, _padded(original, spec.flash_size))
        if elf_bytes is not None:
            raise ServiceError("storage_not_supported", "Tab5 matching-ELF sessions use the legacy backend", 409)

    def _native_network_capabilities(self, spec: DeviceSpec, board, features, review_network: dict) -> tuple[dict, list[str]]:
        capabilities = {}
        profiles = []
        if board and board.supports_default_station(features):
            profiles.append("esp32sim-sta")
            capabilities["default_station"] = {
                "profile": "esp32sim-sta", "mode": "restricted", "host_egress": "deny",
                **({"uiflow2_egress": "allowlist"}
                   if board.uiflow2 and esp32sim.cloud_egress_enabled(features) else {}),
            }
        if "net-restricted" in features and spec.id in {"nanoc6", "nesso-n1", "timercamera"}:
            profiles.append("esp32sim-softap")
        if review_network["review_sta"]:
            profiles.append(REVIEW_STA_PROFILE)
            capabilities["review_sta"] = review_network["review_sta"]
        if "sticks3-provisioning" in features:
            profile = {
                "sticks3": STICKS3_PROVISION_PROFILE,
                "stopwatch": STOPWATCH_PROVISION_PROFILE,
                esp32sim.CARDPUTER_SOFTAP_DEVICE: CARDPUTER_SOFTAP_PROFILE,
            }.get(spec.id)
            if profile:
                profiles.append(profile)
                if profile != CARDPUTER_SOFTAP_PROFILE:
                    capabilities["portal_provisioning_fixture"] = {
                        "runtime": esp32sim.RUNTIME, "profile": profile, "host_ip_backends": 0,
                        "scope": "json-submit-exit-to-station" if spec.id == "stopwatch" else "portal-to-station",
                    }
        if "papercolor-unified" in features and spec.id == "papercolor":
            profiles.append(PAPERCOLOR_UNIFIED_PROFILE)
        return capabilities, profiles

    def _public_device(self, spec: DeviceSpec) -> dict:
        board = self._esp32sim_board(spec.id) if spec.id in esp32sim.BOARDS else None
        ready = bool(board and spec.esp32sim_installation.ready(board))
        features = json.loads(esp32sim.LOCK.read_text()).get("service_features", []) if ready else []
        missing = spec.esp32sim_installation.missing(board) if board else []
        review_network = self._review_sta_capability(spec, native_ready=ready)
        native_network, profiles = self._native_network_capabilities(spec, board, features, review_network)
        provisioning = native_network.get("portal_provisioning_fixture", {}).get("profile")
        fixed_softap = CARDPUTER_SOFTAP_PROFILE if CARDPUTER_SOFTAP_PROFILE in profiles else provisioning
        live_program = ready and spec.id in esp32sim.REPL_DEVICES
        return {
            "device_id": spec.id,
            "name": spec.name,
            "group": spec.group,
            "soc": spec.soc,
            "sku": spec.sku,
            "device_codes": spec.device_codes,
            "supported": board is not None,
            "creatable": ready,
            "backend_ready": ready,
            **({"runtime": esp32sim.RUNTIME,
                "runtimes": {esp32sim.RUNTIME: {
                    "backend_ready": ready,
                    "board": board.name,
                    "frame_size": list(board.size) if board.size else None,
                    **({"fixed_softap_profile": fixed_softap} if fixed_softap else {}),
                    **({"service_features": features} if features else {}),
                    "variants": list(esp32sim.TAB5_PANELS if board.is_tab5 else
                                     esp32sim.BOARD_VARIANTS.get(spec.id, {})),
                    "radio_pair_modes": [mode for mode, device in radio_pair.PAIR_MODES.items()
                                         if device == spec.id],
                }}}
               if board else {}),
            "missing_runtime_files": [Path(os.path.relpath(path, ROOT)).as_posix() for path in missing],
            "reference_available": spec.reference_available,
            "backend": board.backend if board else None,
            "machine": board.name if board else None,
            "flash_size": spec.flash_size,
            "display": spec.display,
            "peripheral_status": spec.peripheral_status,
            "warnings": spec.warnings,
            "firmware_families": ["uiflow2", "generic-flash"],
            "uiflow_startup": cloud_startup_capability(spec, board, features),
            "device_identity": {"schema_version": 1, "selectors": [], "runtimes": [], "cloud_default": None},
            "program_modes": ["uiflow-live"] if live_program else [],
            "program_source_kinds": ["uiflow2-python", "uiflow2-package"] if live_program else [],
            "program_features": {
                "runtimes": [esp32sim.RUNTIME],
                "entrypoints": ["main.py"],
                "mpy_dependencies": "bytecode-only", "mpy_entrypoint": False,
                "native_mpy": False, "main_namespace": "fresh-exec-globals",
                "cleanup_mode": "interrupt-only",
            } if live_program else {},
            "coverage": {
                "peripheral_status": spec.peripheral_status,
                "complete": spec.peripheral_status == "simulated",
            },
            "features": {
                "flash": board is not None,
                "serial": board is not None,
                "screenshot": bool(board and board.size),
                "input": board is not None,
                "qom": "state-snapshot" in features,
                "device_state": esp32sim.supports_device_state(spec.id, features),
                "storage": spec.id in esp32sim.SD_DEVICES,
                "network": bool(profiles),
                "network_capture": bool(profiles),
            },
            **({"native_network": native_network} if native_network else {}),
            "network_review": {k: review_network[k] for k in ("network", "reason") if k in review_network},
            "network_profiles": profiles,
            "network_console": spec.network_console,
            "network_status": "validated" if profiles else "not-supported",
            "reason": None if board else (spec.reason or "device_id has no esp32sim model"),
        }

    def list_devices(self, include_unsupported: bool = True) -> dict:
        devices = [
            self._public_device(spec)
            for spec in sorted(self.specs.values(), key=lambda row: row.id)
            if include_unsupported or spec.id in esp32sim.BOARDS
        ]
        return {
            "service": "m5stack-device-service",
            "api_version": "v1",
            "workbench_create_recovery": WORKBENCH_PROTOCOL,
            "workbench_instance_id": self.workbench_instance_id,
            "network_enabled": any(row["features"]["network"] for row in devices),
            "tab5_enabled": any(row["device_id"] == "tab5" and
                                row.get("runtimes", {}).get(esp32sim.RUNTIME, {}).get("backend_ready")
                                for row in devices),
            "devices": devices,
        }

    def _device_spec(self, device_id: str) -> DeviceSpec:
        spec = self.specs.get(device_id)
        if spec is None:
            raise ServiceError("unknown_device", f"unknown device: {device_id}", 404)
        return spec

    def get_device(self, device_id: str) -> dict:
        return self._public_device(self._device_spec(device_id))

    def _apply_review_sta_presets(self, spec: DeviceSpec, payload: dict, network_config: dict,
                                  firmware_path: Path, *, native: bool = False) -> dict:
        """Expand review-sta presets into ordinary session storage/NVS fixtures."""
        preset = network_config.get("preset") or {}
        applied: dict = {}
        if preset.get("sd_card") == "blank" and payload.get("storage") is None:
            has_sd = spec.id in esp32sim.SD_DEVICES if native else spec.has_sd_card
            if not has_sd:
                applied["sd_card"] = "not_modeled"
            else:
                blank = self._blank_sd()
                payload = {**payload, "storage": {"sd_image_artifact_id": blank["artifact_id"]}}
                applied["sd_card"] = {"artifact_id": blank["artifact_id"], "format": "fat32-mbr",
                                      "bytes": blank["size"]}
        if preset.get("saved_station") and payload.get("nvs") is None:
            try:
                partition = resolve_nvs_partition(firmware_path, flash_size=spec.flash_size, partition_label="nvs")
            except ServiceError:
                partition = None
            built = None
            if partition is not None:
                built = build_station_nvs(int(partition["size"]), firmware_path.read_bytes(),
                                          ssid=network_config["wifi_ssid"],
                                          password=network_config["wifi_password"])
            if built is None:
                applied["saved_station"] = "no_known_layout"
            else:
                image, namespaces = built
                artifact = self.upload_artifact(image, name="review-sta-saved-station.nvs.bin")
                payload = {**payload, "nvs": {"partition_label": "nvs", "image_artifact_id": artifact["artifact_id"]}}
                applied["saved_station"] = {"namespaces": namespaces, "artifact_id": artifact["artifact_id"]}
        network_config["preset_applied"] = applied
        return payload

    def _blank_sd(self) -> dict:
        cached = getattr(self, "_blank_sd_artifact", None)
        if cached:
            try:
                self.artifacts.path(cached["artifact_id"])
                return cached
            except ServiceError:
                pass
        with tempfile.TemporaryDirectory() as directory:
            image = Path(directory) / "blank.img"
            create_fat32_mbr_image(image, size_mib=64, label="M5REVIEW")
            artifact = self.upload_artifact(image.read_bytes(), name="review-sta-blank-fat32.img")
        self._blank_sd_artifact = artifact
        return artifact

    def _review_sta_capability(self, spec: DeviceSpec, *, native_ready: bool) -> dict:
        board = esp32sim.BOARDS.get(spec.id)
        features = json.loads(esp32sim.LOCK.read_text()).get("service_features", ())
        available = bool(board and spec.id != "corematrix" and board.has_review_sta_radio and "review-sta" in features)
        result = review_sta_capability(spec, backend_ready=False, esp32sim_ready=available and native_ready)
        if result["network"] == "unsupported":
            result["reason"] = "backend_unavailable" if available else "no_review_sta_model"
        return result

    def get_network_capabilities(self, device_id: str) -> dict:
        spec = self._device_spec(device_id)
        board = esp32sim.BOARDS.get(spec.id)
        ready = bool(board and spec.esp32sim_installation.ready(board))
        return {"device_id": spec.id, **self._review_sta_capability(spec, native_ready=ready)}

    def get_device_capabilities(self, device_id: str) -> dict:
        spec = self._device_spec(device_id)
        board = self._esp32sim_board(spec.id) if spec.id in esp32sim.BOARDS else None
        ready = bool(board and spec.esp32sim_installation.ready(board))
        native_features = json.loads(esp32sim.LOCK.read_text()).get("service_features", ()) if ready else ()
        local_status = ("ready" if ready else "files_missing" if
                        board and spec.esp32sim_installation.missing(board) else
                        "unavailable" if board else "not_applicable")
        review_network = self._review_sta_capability(spec, native_ready=ready)
        native_network, profiles = self._native_network_capabilities(spec, board, native_features, review_network)
        ble_feature = esp32sim.ble_feature(board)
        ble = None
        if ble_feature in native_features:
            interface = {
                esp32sim.TAB5_BLE_FEATURE: "esp-hosted-sdio",
                esp32sim.BLE_LINK_FEATURE: "native-c6",
                esp32sim.S3_BLE_LINK_FEATURE: "native-s3",
            }[ble_feature]
            ble = {"admission": "eligible", "interface": interface}
            if board.is_tab5:
                installation = spec.esp32sim_installation
                versions = {
                    version: ("eligible" if installation.ready(board, ble={"sidecar_version": version})
                              else "backend_unavailable")
                    for version in esp32sim.TAB5_BLE_SIDECARS
                }
                ble.update(admission=versions[esp32sim.DEFAULT_TAB5_BLE_SIDECAR], sidecar_versions=versions)
        sd = {"admission": "unsupported"}
        if spec.id in esp32sim.SD_DEVICES:
            sd = {"admission": "backend_unavailable"}
            if "sd-media" in native_features:
                sd = {"admission": "eligible", "interface": "sdmmc" if board.is_tab5 else "spi",
                      "hotplug": True, "write_stamp": True}

        components = []
        for row in read_device_components(device_id):
            cases = row["runtime_cases"]
            components.append({
                **{key: row[key] for key in (
                    "id", "model", "kind", "interface", "model_status", "device_status", "blocker",
                )},
                "evidence": {"status": "case_registered" if cases else "not_tested", "case_ids": cases},
            })

        return {
            "schema_version": 1,
            "device_id": spec.id,
            "soc": spec.soc,
            "model_status": "supported" if board else "unsupported",
            "model_reason": None if board else (spec.reason or "device_id has no esp32sim model"),
            "runtime": {
                "default_mode": esp32sim.RUNTIME if board else None,
                "backend": board.backend if board else None,
                "machine": board.name if board else None,
                "local_status": local_status,
                "reference_available": spec.reference_available,
            },
            "network": {
                "catalog_status": "validated" if profiles else "not-supported",
                "catalog_profiles": profiles,
                **({"native": native_network} if native_network else {}),
                "review": review_network["network"],
                **({"review_reason": review_network["reason"]} if "reason" in review_network else {}),
            },
            "fixtures": {
                "sd": sd,
                **({"ble": ble} if ble else {}),
                **({"esp32sim_audio": {
                    "runtime": esp32sim.RUNTIME,
                    "microphone": {
                        "sample_format": "s16le", "sample_rate_hz": MICROPHONE_RATE,
                        "channels": 1, "applies_on": "load",
                    },
                }} if _native_microphone_feature(spec.id) in native_features else {}),
                **({"esp32sim_audio": {
                    "runtime": esp32sim.RUNTIME, "capture": TAB5_ESP32SIM_AUDIO_SOURCE,
                    "firmware_sha256": TAB5_USERDEMO_FLASH_SHA256, "cursor": True, "scoped_evidence": True,
                }} if spec.id == "tab5" and "tab5-stereo-capture" in native_features else {}),
            },
            "components": components,
        }

    def upload_artifact(
        self, data: bytes, *, name: str = "", content_type: str = ""
    ) -> dict:
        if data and len(data) <= MAX_ARTIFACT_BYTES:
            self._ensure_storage_capacity(len(data))
        return self.artifacts.create(
            data, name=name, content_type=content_type or "application/octet-stream"
        )

    def begin_artifact_upload(
        self,
        *,
        expected_size: int,
        expected_sha256: str,
        name: str = "",
        content_type: str = "",
    ) -> dict:
        if (
            not isinstance(expected_size, int)
            or isinstance(expected_size, bool)
            or expected_size <= 0
        ):
            raise ServiceError(
                "invalid_upload", "expected_size must be positive", 400
            )
        if expected_size > MAX_ARTIFACT_BYTES:
            raise ServiceError(
                "artifact_too_large",
                f"artifact exceeds {MAX_ARTIFACT_BYTES} bytes",
                413,
            )
        self._ensure_storage_capacity(expected_size)
        return self.artifacts.begin_upload(
            expected_size=expected_size,
            expected_sha256=expected_sha256,
            name=name,
            content_type=content_type or "application/octet-stream",
        )

    def append_artifact_upload(
        self,
        upload_id: str,
        *,
        offset: int,
        data: bytes,
        sha256: str,
    ) -> dict:
        if data:
            self._ensure_storage_capacity(len(data))
        return self.artifacts.append_upload_chunk(
            upload_id,
            offset=offset,
            data=data,
            sha256=sha256,
        )

    def get_artifact_upload(self, upload_id: str) -> dict:
        return self.artifacts.get_upload(upload_id)

    def complete_artifact_upload(self, upload_id: str) -> dict:
        return self.artifacts.complete_upload(upload_id)

    def abort_artifact_upload(self, upload_id: str) -> dict:
        return self.artifacts.abort_upload(upload_id)

    def import_firmware_package(self, payload: dict) -> dict:
        device_id = str(payload.get("device_id") or "")
        spec = self.specs.get(device_id)
        if spec is None:
            raise ServiceError("unknown_device", "device_id is required", 400)
        if not spec.supported and device_id not in esp32sim.BOARDS:
            raise ServiceError(
                "unsupported_device",
                spec.reason or "device is not enabled for this service",
                409,
            )
        artifact_id = payload.get("artifact_id")
        artifact = self.artifacts.get(artifact_id)
        try:
            required_capabilities = normalize_capability_declarations(
                payload.get("required_capabilities"),
                field="required_capabilities",
            )
            optional_capabilities = normalize_capability_declarations(
                payload.get("optional_capabilities"),
                field="optional_capabilities",
            )
        except ManifestError as error:
            raise ServiceError(
                "invalid_capability_requirements",
                str(error),
                400,
            ) from error
        original_name = str(artifact.get("name") or f"{artifact_id}.bin")
        suffix = Path(original_name).suffix.lower()
        if suffix not in {".bin", ".zip", ".m5burner", ".webburner"}:
            raise ServiceError(
                "unsupported_firmware_package",
                "package must be .bin, .zip, .m5burner or .webburner",
                400,
            )
        safe_stem = "".join(
            char if char.isalnum() or char in "._-" else "-"
            for char in Path(original_name).stem
        ).strip("-")[:80] or "firmware"
        import_root = self.state_dir / "firmware-imports"
        work_dir = import_root / uuid.uuid4().hex
        source_path = work_dir / f"{safe_stem}{suffix}"
        normalized_dir = work_dir / "normalized"
        self._ensure_storage_capacity(spec.flash_size * 2)
        try:
            work_dir.mkdir(parents=True, exist_ok=False)
            shutil.copyfile(self.artifacts.path(artifact_id), source_path)
            result = import_package(
                source_path,
                normalized_dir,
                device_id=device_id,
                flash_size=spec.flash_size,
                required_capabilities=required_capabilities,
                optional_capabilities=optional_capabilities,
            )
            manifest = result["manifest"]
            validation = manifest.get("validation", {})
            if validation.get("status") != "PASS":
                raise ServiceError(
                    "unsupported_firmware_capability",
                    (
                        "firmware package does not satisfy the target "
                        "device capability profile"
                    ),
                    409,
                    issues=list(validation.get("errors", [])),
                    warnings=list(validation.get("warnings", [])),
                    manifest_id=manifest.get("manifest_id"),
                )
            image_path = Path(result["image_path"])
            normalized = self.artifacts.create(
                image_path.read_bytes(),
                name=image_path.name,
                content_type="application/octet-stream",
            )
            original_artifact_kind = manifest["artifact"].get("kind")
            source_segments = manifest["artifact"].get("segments")
            manifest["artifact"].update(
                {
                    "kind": "merged-flash",
                    "file": image_path.name,
                    "artifact_id": normalized["artifact_id"],
                    "sha256": normalized["artifact_id"],
                    "size": normalized["size"],
                    "normalized_from": original_artifact_kind,
                }
            )
            if source_segments:
                manifest["artifact"]["source_segments"] = source_segments
                manifest["artifact"].pop("segments", None)
            manifest["device_id"] = device_id
            manifest["manifest_id"] = canonical_json_sha256(
                manifest_identity_payload(manifest)
            )
            return self.firmware.create(
                {
                    "device_id": device_id,
                    "kind": "manifest",
                    "manifest": manifest,
                }
            )
        except ManifestError as error:
            raise ServiceError(
                "invalid_firmware_package",
                str(error),
                400,
            ) from error
        finally:
            shutil.rmtree(work_dir, ignore_errors=True)
            try:
                import_root.rmdir()
            except OSError:
                pass

    def create_firmware(self, payload: dict) -> dict:
        spec = self.specs.get(str(payload.get("device_id") or ""))
        if spec is not None:
            self._ensure_storage_capacity(spec.flash_size)
        return self.firmware.create(payload)

    def create_uiflow_firmware(self, payload: dict) -> dict:
        if "kind" in payload:
            raise ServiceError("invalid_uiflow_request", "kind is not accepted on the UIFlow source endpoint", 400)
        result = self.create_firmware({**payload, "kind": "uiflow"})
        base_id = payload.get("base_firmware_id")
        if isinstance(base_id, str) and self.firmware._meta(base_id).is_file():
            # Successful composition is a use of the explicit base. Keep its
            # cache-use time fresh for the next close/open session.
            self.firmware.touch(base_id)
        return result

    def pin_firmware(self, firmware_id: str, payload: dict) -> dict:
        if not isinstance(payload, dict) or set(payload) - {"ttl_seconds"}:
            raise ServiceError("invalid_firmware_pin",
                               "only ttl_seconds is accepted", 400)
        ttl = payload.get("ttl_seconds", 86400)
        try:
            return self.firmware.pin(firmware_id, ttl)
        except ServiceError:
            raise

    def unpin_firmware(self, firmware_id: str) -> dict:
        try:
            return self.firmware.unpin(firmware_id)
        except ServiceError:
            raise

    def program_base_info(self, spec: DeviceSpec, *, base_firmware_id=None, expected_base_sha256=None) -> dict:
        """Re-admit an optional live-program base without publishing anything."""
        if base_firmware_id is None and expected_base_sha256 is None:
            return {**self.reference_info(spec), "kind": "cached-reference"}
        if base_firmware_id is None or expected_base_sha256 is None:
            raise ServiceError("invalid_program_base", "base_firmware_id and expected_base_sha256 must be supplied together", 400)
        _, _, provenance = self.firmware._explicit_uiflow_base(spec, {
            "base_firmware_id": base_firmware_id, "expected_base_sha256": expected_base_sha256,
        })
        return {"kind": "stored-manifest", "firmware_id": base_firmware_id,
                "sha256": provenance["stored_sha256"], "size": provenance["stored_size"]}

    def reference_info(self, spec: DeviceSpec) -> dict:
        with self._lock:
            if spec.id in self._reference_cache:
                return self._reference_cache[spec.id]
            if not spec.reference_path or not spec.reference_path.is_file():
                raise ServiceError(
                    "reference_firmware_missing",
                    f"reference firmware is not cached for {spec.id}",
                    409,
                )
            reference_path = spec.reference_path
            if spec.service_kind == "tab5":
                reference_path = self._tab5_reference_image(spec)
            data = reference_path.read_bytes()
            if len(data) > spec.flash_size:
                raise ServiceError(
                    "reference_firmware_too_large",
                    "reference firmware exceeds device flash size",
                    409,
                )
            record = {
                "firmware_id": hashlib.sha256(data).hexdigest(),
                "sha256": hashlib.sha256(data).hexdigest(),
                "size": len(data),
                "path": reference_path,
            }
            self._reference_cache[spec.id] = record
            return record

    def _tab5_reference_image(self, spec: DeviceSpec) -> Path:
        assert spec.reference_path is not None
        target = self.state_dir / "references" / "tab5-uiflow2-service.bin"
        target.parent.mkdir(parents=True, exist_ok=True)
        if (
            not target.is_file()
            or target.stat().st_mtime < spec.reference_path.stat().st_mtime
        ):
            env = os.environ.copy()
            env["PYTHONPATH"] = os.pathsep.join(
                filter(None, [str(ROOT / ".work/py"), env.get("PYTHONPATH", "")])
            )
            subprocess.run(
                [
                    sys.executable,
                    str(ROOT / "tests/uiflow2/tab5_ui_test/make_image.py"),
                    "--base",
                    str(spec.reference_path),
                    "--out",
                    str(target),
                ],
                cwd=ROOT,
                env=env,
                check=True,
            )
        return target

    def prepare_flash(
        self,
        spec: DeviceSpec,
        image: Path,
        firmware_sha: str,
        *,
        runtime: str = "qemu",
    ) -> dict:
        if runtime in QEMU_RADIO_RUNTIMES or runtime == esp32sim.RUNTIME:
            data = image.read_bytes()
            if runtime == esp32sim.RUNTIME:
                if hashlib.sha256(data).hexdigest() != firmware_sha:
                    raise ServiceError("firmware_hash_mismatch", "esp32sim source firmware digest changed", 409)
                data = _padded(data, spec.flash_size)
            info = validate_complete_flash_image(
                data,
                flash_size=spec.flash_size,
                firmware_sha=hashlib.sha256(data).hexdigest() if runtime == esp32sim.RUNTIME else firmware_sha,
                expected_chip_id_value=expected_chip_id(spec.soc),
                partition_offset=esp32sim.partition_table_offset(spec.id, firmware_sha),
            )
            return {
                "path": image,
                "info": _public_flash_info(info),
            }
        tab5_bytes = None
        if spec.service_kind == "tab5":
            source = image.read_bytes()
            if hashlib.sha256(source).hexdigest() != firmware_sha:
                raise ServiceError("firmware_hash_mismatch", "Tab5 source firmware changed before Flash preparation", 409)
            tab5_bytes = _padded(source, spec.flash_size)
        cache_dir = self.state_dir / "flash-cache" / spec.id
        cache_dir.mkdir(parents=True, exist_ok=True)
        cache_path = cache_dir / f"{firmware_sha}.bin"
        work_dir = cache_dir / f".work-{uuid.uuid4().hex}"
        with self._flash_lock:
            if (cache_path.is_file() and cache_path.stat().st_size == spec.flash_size
                    and (tab5_bytes is None or cache_path.read_bytes() == tab5_bytes)):
                return {
                    "path": cache_path,
                        "info": _public_flash_info({
                        "transport": "cache",
                        "verified": True,
                        "flash_size": spec.flash_size,
                        "firmware_sha256": firmware_sha,
                        }),
                }
            work_dir.mkdir(parents=True, exist_ok=True)
            try:
                if (
                    spec.id in {"core2", "tab5"}
                    or os.environ.get("M5_SERVICE_FLASH_MODE", "esptool")
                    == "host-image"
                ):
                    virtual_flash = work_dir / "virtual-flash.bin"
                    info = {
                        "transport": "host-image",
                        "verified": True,
                        "flash_size": spec.flash_size,
                        "firmware_sha256": firmware_sha,
                        "virtual_flash": str(virtual_flash),
                    }
                    virtual_flash.write_bytes(
                        tab5_bytes if tab5_bytes is not None else _padded(image.read_bytes(), spec.flash_size)
                    )
                else:
                    info = self.flash_preparer(spec, image, firmware_sha, work_dir)
                produced = Path(info["virtual_flash"])
                if produced.stat().st_size != spec.flash_size:
                    raise ServiceError(
                        "flash_size_mismatch",
                        f"prepared flash size {produced.stat().st_size} "
                        f"!= {spec.flash_size}",
                        500,
                    )
                if tab5_bytes is not None and produced.read_bytes() != tab5_bytes:
                    raise ServiceError("tab5_flash_mismatch", "Prepared Tab5 Flash changed the admitted firmware bytes", 500)
                shutil.copyfile(produced, cache_path)
                return {"path": cache_path, "info": _public_flash_info(info)}
            finally:
                shutil.rmtree(work_dir, ignore_errors=True)

    def _program_revision_response(self, revision: dict) -> dict:
        return {
            "revision": revision,
            "limits": {
                "max_revisions": self.program_packages.max_count,
                "max_files": MAX_PACKAGE_FILES,
                "max_file_bytes": MAX_PROGRAM_FILE_BYTES,
                "max_total_file_bytes": MAX_PACKAGE_BYTES,
                "max_http_body_bytes": 2 * 1024 * 1024,
                "gc_enabled": False,
            },
        }

    def create_program_revision(self, payload: dict) -> dict:
        """Save a complete immutable checkpoint; never interrupt or execute it."""
        if not isinstance(payload, dict) or set(payload) != {"source_kind", "entrypoint", "files"}:
            raise ServiceError(
                "invalid_program_revision", "source_kind, entrypoint and files are required and are the only accepted fields", 400,
            )
        try:
            _, _, files = program_package_snapshot(payload)
            _validate_checkpoint_bytecode(files)
            revision = self.program_packages.create(payload)
        except ProgramPackageError as error:
            raise ServiceError(error.code, error.message, error.status) from error
        return self._program_revision_response(revision)

    def get_program_revision(self, revision_id: str) -> dict:
        """Read metadata only; source bytes remain in the immutable store."""
        try:
            revision = self.program_packages.get(revision_id)
        except ProgramPackageError as error:
            raise ServiceError(error.code, error.message, error.status) from error
        return self._program_revision_response(revision)

    def get_program_revision_files(self, revision_id: str) -> dict:
        """Read the verified complete immutable package, without guest work."""
        try:
            revision = self.program_packages.get(revision_id)
            source = self.program_packages.source(revision_id)
        except ProgramPackageError as error:
            raise ServiceError(error.code, error.message, error.status) from error
        return {**self._program_revision_response(revision), "files": source["files"]}

    def collect_program_revisions(self) -> dict:
        """Release source revisions that no retained session records reference.

        Every retained session directory owns the revisions named by its
        program records, including stopped history that may still be exported
        as evidence. Only after a session is purged do its revisions become
        eligible. Complete package checkpoints use the independent package
        store and are not part of this collection.
        """
        with self._lock:
            live = [session for session in self._sessions.values()
                    if session.state in OCCUPIED_STATES]
            retained = list(self._sessions.values())
        session_dirs = {session.dir for session in retained}
        sessions_root = self.state_dir / "sessions"
        if sessions_root.is_dir():
            session_dirs.update(path for path in sessions_root.iterdir()
                                if path.is_dir())
        keep: set[str] = set()
        for directory in session_dirs:
            for path in (directory / "programs").glob("*.json"):
                try:
                    record = json.loads(path.read_text())
                except (OSError, ValueError, UnicodeError):
                    continue
                if not isinstance(record, dict):
                    continue
                if record.get("source_kind") == "uiflow2-package":
                    continue
                revision_id = record.get("revision_id")
                if isinstance(revision_id, str):
                    keep.add(revision_id)
        for session in live:
            program = getattr(session, "_program", None)
            if isinstance(program, dict) and program.get("revision_id"):
                keep.add(str(program["revision_id"]))
        try:
            result = self.program_revisions.gc(keep)
        except RevisionError as error:
            raise ServiceError(error.code, error.message, error.status) from error
        return {
            "revisions": {**result, "referenced": len(keep),
                          "live_sessions": len(live),
                          "retained_sessions": len(session_dirs)},
            "limits": {"max_revisions": self.program_revisions.max_count,
                       "gc_enabled": True},
        }

    def preview_control(self):
        """Initialize the optional Preview coordinator without importing it early."""
        with self._preview_control_lock:
            if self._stop.is_set():
                raise ServiceError("service_stopping", "device service is shutting down", 503)
            if self._preview_control is None:
                from preview_service import PreviewService
                self._preview_control = PreviewService(self)
            return self._preview_control

    def create_managed_session(self, payload: dict, *, preview_id: str, owner_epoch: str,
                               expected_reference_sha256: str,
                               session_owner_digest: str | None = None) -> tuple[dict, object]:
        binding = _normalize_management_binding({"preview_id": preview_id, "owner_epoch": owner_epoch,
                                                 "expected_reference_sha256": expected_reference_sha256})
        if payload.get("program_mode") != "uiflow-live":
            raise ServiceError("unsupported_program_mode", "managed sessions require uiflow-live", 409)
        snapshot = self.create_session(
            payload, _management_binding=binding, _session_owner_digest=session_owner_digest,
        )
        handle = self.recover_management_handle(snapshot["session_id"], **binding)
        return snapshot, handle

    def recover_management_handle(self, session_id: str, *, preview_id: str, owner_epoch: str,
                                  expected_reference_sha256: str):
        binding = _normalize_management_binding({"preview_id": preview_id, "owner_epoch": owner_epoch,
                                                 "expected_reference_sha256": expected_reference_sha256})
        session = self.get_session(session_id)
        if session.management_binding != binding:
            raise ServiceError("session_managed_by_preview", "session does not match this Preview binding", 409)
        return session._management_handle

    @staticmethod
    def _require_session_binding(session, binding):
        if getattr(session, "management_binding", None) != binding:
            raise ServiceError("session_managed_by_preview", "idempotent session binding differs", 409)

    def create_radio_pair(self, payload: dict, *, session_owner: str | None = None) -> dict:
        mode, firmware_ids = radio_pair.parse_pair(payload)
        device = radio_pair.PAIR_MODES[mode]
        medium = radio_pair.CoojaPair() if mode in radio_pair.COOJA_MODES else None
        ports = None if medium else radio_pair.allocate_loopback_ports()
        sessions = []
        try:
            # Allocate both ordinary lease slots before starting either radio.
            with self._lock:
                for index, firmware_id in enumerate(firmware_ids):
                    member = {
                        "device_id": device, "firmware_id": firmware_id, "runtime": esp32sim.RUNTIME,
                        **({"ttl_seconds": payload["ttl_seconds"]} if "ttl_seconds" in payload else {}),
                    }
                    row = self.create_session(member, _radio_slot=radio_pair.RadioSlot(mode, index, ports, medium),
                                              _session_owner=session_owner)
                    sessions.append(self._sessions[row["session_id"]])
                owner = sessions[0]
                record = {"pair_id": owner.id, "mode": mode, "session_ids": [session.id for session in sessions]}
                atomic_write_json(owner.dir / "radio-pair.json", record)
                if medium:
                    medium.trace_path = owner.dir / "radio-pair.ndjson"
            for session in sessions:
                session._record_event("radio_pair_linked", pair_id=owner.id, mode=mode)
                session.start()
        except Exception:
            self._stop_radio_members(sessions)
            raise
        return {**record, "sessions": [session.snapshot() for session in sessions]}

    def _get_radio_pair(self, pair_id: str, *, session_owner: str | None = None):
        if not re.fullmatch(r"[0-9a-f]{32}", pair_id):
            raise ServiceError("unknown_radio_pair", "Radio pair was not found", 404)
        try:
            path = self.get_session(pair_id, session_owner=session_owner).dir
            record = json.loads((path / "radio-pair.json").read_text())
            sessions = [self.get_session(sid, session_owner=session_owner) for sid in record["session_ids"]]
        except (FileNotFoundError, ServiceError) as error:
            raise ServiceError("unknown_radio_pair", "Radio pair was not found", 404) from error
        return path, record, sessions

    def get_radio_pair(self, pair_id: str, *, session_owner: str | None = None) -> dict:
        _, record, sessions = self._get_radio_pair(pair_id, session_owner=session_owner)
        return {**record, "sessions": [session.snapshot() for session in sessions]}

    def stop_radio_pair(self, pair_id: str, *, session_owner: str | None = None) -> dict:
        _, record, sessions = self._get_radio_pair(pair_id, session_owner=session_owner)
        return {**record, "sessions": self._stop_radio_members(sessions)}

    @staticmethod
    def _stop_radio_members(sessions):
        results = []
        failure = None
        for session in sessions:
            try:
                results.append(session.stop(purge=False, retain_flash=False))
            except Exception as error:
                # Pursue cleanup for both leases even if one is pending.
                failure = failure or error
        if failure is not None:
            raise failure
        return results

    def radio_pair_evidence(self, pair_id: str, *, session_owner: str | None = None) -> bytes:
        path, record, sessions = self._get_radio_pair(pair_id, session_owner=session_owner)
        output = io.BytesIO()
        with zipfile.ZipFile(output, "w") as archive:
            archive.writestr("pair.json", json.dumps(record, indent=2))
            for index, session in enumerate(sessions):
                bundle = session.evidence_bundle()
                if output.tell() + len(bundle) > MAX_EVIDENCE_BYTES - radio_pair.MAX_TRACE_BYTES - 4096:
                    raise ServiceError("radio_pair_evidence_too_large", "Pair evidence exceeds the service archive limit", 413)
                archive.writestr(f"member-{index + 1}.zip", bundle)
            trace = path / "radio-pair.ndjson"
            if trace.is_file() and all(session._runtime_permission_allowed("serial.read") for session in sessions):
                archive.write(trace, "radio.ndjson")
        return output.getvalue()

    def _native_session_network(self, spec, native_board, network_features, payload, uiflow_startup):
        requested_network = payload.get("network")
        default_native_station = False
        if spec.id == "corep4x" and requested_network is not None:
            if native_board.coprocessor != "a172":
                raise ServiceError("network_not_supported", "Core P4X Wi-Fi requires runtime_variant=a172", 409)
            if not native_board.supports_default_station(network_features):
                raise ServiceError("network_not_supported", "Core P4X A172 Wi-Fi requires the pinned runtime", 409)
        if spec.id == "corematrix" and requested_network and not native_board.supports_default_station(network_features):
            raise ServiceError("network_not_supported", "network is unavailable on CoreMatrix esp32sim", 409)
        restricted_supported = "net-restricted" in network_features
        if uiflow_startup:
            requested_network = {"mode": "restricted", "ssid": "myssid"}
            default_native_station = True
        elif "network" not in payload and native_board.supports_default_station(network_features):
            requested_network = {"mode": "restricted"}
            default_native_station = True
        requested_profile = requested_network.get("profile") if isinstance(requested_network, dict) else None
        if requested_profile == PAPERCOLOR_UNIFIED_PROFILE:
            if spec.id != "papercolor" or "papercolor-unified" not in network_features:
                raise ServiceError("not_supported_on_runtime", "network.profile PaperColor unified requires a pinned esp32sim runtime", 409)
            if any(key in requested_network for key in ("policy", "dns_host_records", "cname_records")):
                raise ServiceError("invalid_network", "esp32sim PaperColor unified uses a fixed isolated HTTP fixture", 400)
            legacy = parse_qemu_ble_execution(spec, requested_network, runtime=QEMU_UNIFIED_RUNTIME)
            if not legacy["http_fixture"]:
                raise ServiceError("invalid_network", "PaperColor unified requires its HTTP fixture", 400)
            portable = esp32sim.parse_network({
                "profile": REVIEW_STA_PROFILE, "security": "open", "ssid": "myssid",
                "fixtures": {"dhcp": True, "http": {
                    "port": UNIFIED_HTTP_PORTS[PAPERCOLOR_UNIFIED_PROFILE],
                    "routes": [{"method": "GET", "path": "/unified", "status": 200,
                                "body": UNIFIED_HTTP_BODIES[PAPERCOLOR_UNIFIED_PROFILE].decode()}],
                }},
                "assertions": [{"type": "dhcp_lease"},
                               {"type": "http_request", "method": "GET", "path": "/unified", "status": 200}],
            }, restricted_supported=restricted_supported, review_sta_supported=True)
            network_config = {**legacy, **portable, "profile": PAPERCOLOR_UNIFIED_PROFILE}
        elif requested_profile == CARDPUTER_SOFTAP_PROFILE:
            if spec.id != esp32sim.CARDPUTER_SOFTAP_DEVICE or "sticks3-provisioning" not in network_features:
                raise ServiceError("not_supported_on_runtime", "network.profile Cardputer SoftAP requires a pinned esp32sim runtime", 409)
            network_config = parse_qemu_wifi_execution(spec, requested_network)
            network_config.update(mode="restricted", ssid="isolated-transport", psk="", nic="esp32sim-virtual-station")
        elif requested_profile in (STICKS3_PROVISION_PROFILE, STOPWATCH_PROVISION_PROFILE):
            if (spec.id not in SOFTAP_PROFILE_BOARDS[requested_profile]
                    or "sticks3-provisioning" not in network_features):
                raise ServiceError("not_supported_on_runtime", "network.profile provisioning requires the matching board and a pinned esp32sim runtime", 409)
            network_config = parse_qemu_wifi_execution(spec, requested_network)
            network_config.update(mode="restricted", ssid=PROVISION_SSID, psk="", nic="esp32sim-virtual-ap")
        else:
            network_config = esp32sim.parse_network(
                requested_network,
                restricted_supported=restricted_supported,
                softap_supported=restricted_supported and spec.id in {"nanoc6", "nesso-n1", "timercamera"},
                review_sta_supported=(native_board.has_review_sta_radio
                                      and "review-sta" in network_features),
            )
        profile = network_config.get("profile")
        if profile in ESP32SIM_CAPTURE_PROFILES:
            acl_profile = REVIEW_STA_PROFILE if profile == PAPERCOLOR_UNIFIED_PROFILE else profile
            operation = UNIX_WIFI_PEER_OPERATIONS[acl_profile]
            try:
                self.runtime_acl.check(spec.id, operation)
            except RuntimeACLError as error:
                raise ServiceError(
                    error.code, str(error), error.status,
                    operation=error.operation, reason=error.reason, policy_id=error.policy_id,
                ) from error
        return network_config, default_native_station

    def create_session(self, payload: dict, *, _management_binding: dict | None = None,
                       _radio_slot: radio_pair.RadioSlot | None = None,
                       _session_owner: str | None = None,
                       _session_owner_digest: str | None = None) -> dict:
        if "uiflow_push_download" in payload:
            raise ServiceError("invalid_uiflow_push_download", "Use the live uiflow-push-download session action", 400)
        if any(key in payload for key in ("management_binding", "management_handle", "_management_binding", "preview_id", "owner_epoch", "expected_reference_sha256", "program_capabilities", "runtime_capabilities", "loader_capabilities", "main_mpy", "mpy_entrypoint", "program_bootstrap")):
            raise ServiceError("invalid_request", "Preview management fields are internal and cannot be supplied in a session body", 400)
        if _session_owner_digest is not None:
            if not isinstance(_session_owner_digest, str) or not _is_sha256(_session_owner_digest):
                raise ServiceError("invalid_session_owner_digest", "session owner digest must be a lowercase SHA256", 400)
            if _session_owner is not None and workbench_digest(_session_owner) != _session_owner_digest:
                raise ServiceError("invalid_session_owner_digest", "session owner digest differs from the owner", 400)
            session_owner_digest = _session_owner_digest
        else:
            session_owner_digest = workbench_digest(_session_owner) if _session_owner else None
        if _management_binding is not None:
            _management_binding = _normalize_management_binding(_management_binding)
        if self._stop.is_set():
            raise ServiceError("service_stopping", "device service is shutting down", 503)
        speaker_capture = payload.get("speaker_capture", False)
        if type(speaker_capture) is not bool:
            raise ServiceError("invalid_speaker_capture", "speaker_capture must be boolean", 400)
        microphone_artifact_id = payload.get("microphone_wav_artifact_id")
        if "microphone_wav_artifact_id" in payload and (
            not isinstance(microphone_artifact_id, str) or not _is_sha256(microphone_artifact_id)
        ):
            raise ServiceError("invalid_audio_fixture", "provide the SHA-256 microphone_wav_artifact_id", 400)
        usb_msc_artifact_id = payload.get("usb_msc_image_artifact_id")
        if "usb_msc_image_artifact_id" in payload and (
                not isinstance(usb_msc_artifact_id, str) or not _is_sha256(usb_msc_artifact_id)):
            raise ServiceError("invalid_usb_msc_image", "Provide a SHA-256 usb_msc_image_artifact_id", 400)
        runtime = session_runtime(payload)
        uiflow_startup = parse_uiflow_startup(payload)
        program_transport = payload.get("program_transport")
        if program_transport not in (None, "uart-repl"):
            raise ServiceError("unsupported_program_transport", "program_transport must be uart-repl", 400)
        program_mode = payload.get("program_mode")
        if program_mode not in (None, "uiflow-live"):
            raise ServiceError("unsupported_program_mode", "program_mode must be uiflow-live", 400)
        explicit_program_base = "base_firmware_id" in payload or "expected_base_sha256" in payload
        if explicit_program_base and (program_mode != "uiflow-live" or
                not all(isinstance(payload.get(key), str) and _is_sha256(payload[key])
                        for key in ("base_firmware_id", "expected_base_sha256"))):
            raise ServiceError("invalid_program_base", "uiflow-live with a base_firmware_id and normalized expected_base_sha256 pair is required", 400)
        if explicit_program_base and _management_binding is not None and payload["expected_base_sha256"] != _management_binding["expected_reference_sha256"]:
            raise ServiceError("program_base_binding_mismatch", "Preview base pin differs from its frozen request", 409)
        device_id = payload.get("device_id")
        if not isinstance(device_id, str):
            raise ServiceError("invalid_request", "device_id is required", 400)
        spec = self.specs.get(device_id)
        if spec is None:
            raise ServiceError("unknown_device", f"unknown device: {device_id}", 404)
        use_esp32sim = runtime == esp32sim.RUNTIME
        if use_esp32sim and device_id not in esp32sim.BOARDS:
            raise ServiceError("unsupported_device", "device_id has no esp32sim model", 409, field="device_id")
        if not use_esp32sim and not spec.supported:
            raise ServiceError("unsupported_device", spec.reason or "device is not enabled", 409)
        implicit_units = "runtime" not in payload and bool(payload.get("units"))
        if usb_msc_artifact_id and (not use_esp32sim or device_id != "tab5"):
            raise ServiceError("not_supported_on_runtime", "usb_msc_image_artifact_id requires native Tab5", 409)
        storage = payload.get("storage")
        filesystem_requested = isinstance(storage, dict) and "filesystem" in storage
        requested_network = payload.get("network")
        if use_esp32sim:
            for field in ("device_identity", "wifi_monitor_fixture"):
                if field in payload:
                    hint = (" Use the pinned StickS3 monitor-probe QOM input for the stock probe."
                            if field == "wifi_monitor_fixture" and device_id == "sticks3" else "")
                    raise ServiceError("not_supported_on_runtime", f"{field} is unavailable on esp32sim.{hint}",
                                       409, field=field)
            if not isinstance(payload.get("runtime_env"), (dict, type(None))):
                raise ServiceError("invalid_runtime_env", "runtime_env must be an object", 400)
            if payload.get("runtime_env"):
                raise ServiceError("not_supported_on_runtime", "runtime_env is unavailable on esp32sim", 409,
                                   field="runtime_env")
            profile = requested_network.get("profile") if isinstance(requested_network, dict) else None
            if isinstance(profile, str) and profile not in {
                "esp32sim-sta", "esp32sim-softap", REVIEW_STA_PROFILE, PAPERCOLOR_UNIFIED_PROFILE,
                CARDPUTER_SOFTAP_PROFILE, STICKS3_PROVISION_PROFILE, STOPWATCH_PROVISION_PROFILE,
            }:
                hint = (" Use the separate ble field for native C6 BLE."
                        if profile == NANOC6_HCI_BLE_PROFILE else "")
                raise ServiceError("not_supported_on_runtime", f"network.profile {profile!r} is unavailable on esp32sim.{hint}",
                                   409, field="network.profile")
            if isinstance(requested_network, dict):
                for key in ("udp_fixture", *STA_STREAM_PORTS):
                    if key in requested_network:
                        field = f"network.{key}"
                        raise ServiceError("not_supported_on_runtime", f"{field} is unavailable on esp32sim",
                                           409, field=field)
            if payload.get("nvs") is not None and not (
                device_id == "stopwatch" and profile == REVIEW_STA_PROFILE
                and parse_nvs_execution(payload["nvs"]) == STOPWATCH_SAVED_NVS_FIXTURE
            ):
                raise ServiceError("nvs_not_supported", "nvs is unavailable for this esp32sim request",
                                   409, field="nvs")
            if device_id == "tab5":
                for field in ("audio_capture", "uiflow_startup"):
                    if payload.get(field):
                        raise ServiceError("not_supported_on_runtime", f"{field} is unavailable on Tab5 esp32sim",
                                           409, field=field)
            if uiflow_startup and filesystem_requested:
                raise ServiceError("uiflow_startup_conflict", "storage.filesystem conflicts with stock uiflow_startup",
                                   409, field="storage.filesystem")
            if uiflow_startup and "network" in payload:
                validate_cloud_network(requested_network)
            if filesystem_requested and spec.service_kind != "qemu":
                raise ServiceError("filesystem_fixture_not_supported", "storage.filesystem is unavailable on esp32sim for this device",
                                   409, field="storage.filesystem")
        native_board = self._esp32sim_board(device_id) if use_esp32sim else None
        if "runtime_variant" in payload:
            variant = payload["runtime_variant"]
            variants = esp32sim.TAB5_PANELS if device_id == "tab5" else esp32sim.BOARD_VARIANTS.get(device_id, {})
            if not use_esp32sim or not isinstance(variant, str) or variant not in variants:
                raise ServiceError("invalid_runtime_variant", "Select a listed esp32sim board variant", 400)
            native_board = variants[variant]
        ble_config = esp32sim.parse_ble_execution(payload["ble"], board=native_board) if "ble" in payload else None
        identity_request = parse_device_identity(payload, device_id=device_id, cloud=bool(uiflow_startup) and not use_esp32sim)
        monitor_config = parse_sticks3_wifi_monitor(payload)
        repl_runtime = (runtime == "qemu" and device_id in QEMU_LIVE_PROGRAM_DEVICES
                        or use_esp32sim and device_id in esp32sim.REPL_DEVICES)
        if program_mode:
            if device_id not in LIVE_PROGRAM_DEVICES or not repl_runtime:
                raise ServiceError("unsupported_program_mode", "program_mode=uiflow-live requires an admitted UIFlow2 runtime and device",
                                   409, field="program_mode")
            if "firmware_id" in payload or "uiflow_source_sha256" in payload:
                raise ServiceError("program_mode_firmware_conflict", "uiflow-live prepares its UIFlow2 base; omit firmware_id and source pin", 409)
            if payload.get("ready_marker", LIVE_READY_MARKER) != LIVE_READY_MARKER or payload.get("ready"):
                raise ServiceError("program_mode_ready_conflict", "uiflow-live waits for its UART REPL bootstrap; application readiness belongs to each program", 400)
        try:
            unit_registry = UnitRegistry() if "units" in payload else None
            units = (
                unit_registry.attachments(device_id, runtime, payload.get("units"))
                if unit_registry is not None else []
            )
            unit_contract = unit_registry.freeze([unit["unit_id"] for unit in units]) if units else None
        except UnitError as error:
            if implicit_units and error.status == 409:
                raise ServiceError("units_not_supported", f"units: {error.message}", 409, field="units") from error
            raise ServiceError(error.code, error.message, error.status) from error
        if units and use_esp32sim and native_board.name == esp32sim.DUAL_KMETER_BOARD:
            raise ServiceError(
                "units_not_supported",
                "Port A Units are unavailable on the Dual Kmeter variant. "
                "Use standard CoreS3 without the variant",
                409,
            )
        if use_esp32sim:
            # Validate the installed pin before any firmware preparation.
            native_identity = spec.esp32sim_installation.identity(native_board)
            native_features = native_identity.get("service_features", ())
            if filesystem_requested and "flash-snapshot" not in native_features:
                raise ServiceError("filesystem_fixture_not_supported", "storage.filesystem requires esp32sim flash-snapshot",
                                   409, field="storage.filesystem")
            if uiflow_startup and not (native_board.uiflow2 and not native_board.is_tab5
                    and native_board.supports_default_station(native_features)
                    and esp32sim.cloud_egress_enabled(native_features)):
                raise ServiceError("uiflow_startup_unavailable", "uiflow_startup requires native UIFlow2 cloud egress",
                                   409, field="uiflow_startup")
            if usb_msc_artifact_id and esp32sim.USB_MSC_FEATURE not in native_features:
                raise ServiceError("not_supported_on_runtime", "The pinned runtime lacks Tab5 USB MSC", 409)
            if ble_config is not None:
                if esp32sim.ble_feature(native_board) not in native_features:
                    raise ServiceError("not_supported_on_runtime", "The pinned runtime lacks BLE support for this board", 409)
                if native_board.is_tab5:
                    spec.esp32sim_installation.identity(native_board, ble=ble_config)
            if units and device_id in {"corep4x", "nesso-n1", "tab5"} and "i2c-p4-c6" not in native_features:
                raise ServiceError("units_not_supported", "Runtime lacks native Port A support on this chip", 409)
            if any(unit["unit_id"] in {"pahub-v20", "pahub-v21"} for unit in units) and (
                "i2c-pahub" not in native_features
            ):
                raise ServiceError("units_not_supported", "Runtime lacks PaHub support", 409)
            if any(unit["unit_id"] in NATIVE_INSTRUMENT_DEFAULTS for unit in units) and (
                "i2c-port-a-instruments" not in native_features
            ):
                raise ServiceError("units_not_supported", "Runtime lacks Port A instrument fixtures", 409)
            if any(unit["unit_id"] in NATIVE_SENSOR_DEFAULTS for unit in units) and (
                "i2c-port-a-sensors" not in native_features
            ):
                raise ServiceError("units_not_supported", "Runtime lacks Port A sensor fixtures", 409)
            if any(unit["unit_id"] in NATIVE_CONTROL_DEFAULTS for unit in units) and (
                "i2c-port-a-controls" not in native_features
            ):
                raise ServiceError("units_not_supported", "Runtime lacks Port A control fixtures", 409)
            if any(unit["unit_id"] in {"joystick", "joystick-v11", "ncir", "unit-id"} for unit in units) and (
                "i2c-legacy" not in native_features
            ):
                raise ServiceError("units_not_supported", "Runtime lacks the legacy I2C fixture set", 409)
            if any(unit["unit_id"] in {"8angle", "cardkb2"} for unit in units) and (
                "i2c-angle-cardkb" not in native_features
            ):
                raise ServiceError("units_not_supported", "Runtime lacks 8Angle and CardKB2 support", 409)
            if any(unit["unit_id"] in {"bldc-driver", "ac-measure"} for unit in units) and (
                "i2c-drive-ac" not in native_features
            ):
                raise ServiceError("units_not_supported", "Runtime lacks BLDC Driver and AC Measure support", 409)
            if any(unit["unit_id"] in {"8servos2-i2c", "ina226-1a", "ina226-10a"} for unit in units) and (
                "i2c-servo-ina" not in native_features
            ):
                raise ServiceError("units_not_supported", "Runtime lacks Servos8 V2 and INA226 Unit support", 409)
            if any(unit["unit_id"] in {"dof6", "dof9", "dof10"} for unit in units) and (
                "i2c-dof" not in native_features
            ):
                raise ServiceError("units_not_supported", "Runtime lacks native DoF Unit support", 409)
            if any(unit["unit_id"] == "bmm350" for unit in units) and "i2c-bmm350" not in native_features:
                raise ServiceError("units_not_supported", "Runtime lacks BMM350 support", 409)
            if any(unit["unit_id"] == "thermal2" for unit in units) and "i2c-thermal2" not in native_features:
                raise ServiceError("units_not_supported", "Runtime lacks Thermal2 support", 409)
            if any(unit["unit_id"] in {"bytebutton", "byteswitch"} for unit in units) and (
                "i2c-byte-unit" not in native_features
            ):
                raise ServiceError("units_not_supported", "Runtime lacks ByteButton and ByteSwitch support", 409)
            if units and "i2c-unit" not in native_features and (
                len(units) != 1 or device_id not in {"core2", "cores3"}
                or "port-a-unit" not in native_features
            ):
                raise ServiceError(
                    "units_not_supported",
                    "Configured esp32sim runtime lacks Port A support for this Unit configuration",
                    409,
                )
            if (native_board.name == esp32sim.DUAL_KMETER_BOARD
                    and "dual-kmeter" not in native_identity.get("service_features", ())):
                raise ServiceError("not_supported_on_runtime", "The installed runtime lacks the Dual Kmeter model", 409)
        elif not spec.backend_ready or (
            runtime == "network" and spec.flash_emulator is not None and not spec.flash_emulator.is_file()
        ):
            missing_paths = spec.missing_backend_files
            if runtime == "network" and spec.flash_emulator is not None and not spec.flash_emulator.is_file():
                missing_paths = list(dict.fromkeys([*missing_paths, spec.flash_emulator]))
            missing = [
                Path(os.path.relpath(path, ROOT)).as_posix()
                for path in missing_paths
            ]
            detail = (
                f"; missing: {', '.join(missing)}"
                if missing
                else ""
            )
            machine = spec.missing_backend_machine if not missing else None
            message = (f"QEMU does not provide machine {machine} for {device_id}"
                       if machine else f"runtime files are missing for {device_id}{detail}")
            raise ServiceError(
                "backend_not_ready",
                f"{message}; see docs/deployment.md",
                503,
                missing=missing,
                documentation="docs/deployment.md",
            )
        idempotency_key_hash, idempotency_request_hash = (
            self._session_idempotency_fields(payload)
        )
        review_expires_at = review_expiration(payload.get("idempotency_key"))
        create_key = payload.get("idempotency_key")
        browser_create = workbench_key(create_key)
        create_journal = None
        with self._lock:
            if self._stop.is_set():
                raise ServiceError("service_stopping", "device service is shutting down", 503)
            if browser_create:
                idempotency_key_hash, review_expires_at, create_journal = self._workbench_create_identity_locked(
                    create_key, _session_owner)
            replayed = self._session_idempotency_replay_locked(
                idempotency_key_hash,
                idempotency_request_hash,
                review_expires_at,
                workbench=create_journal,
                session_owner=_session_owner,
            )
            if replayed is not None:
                self._require_session_binding(replayed, _management_binding)
                snapshot = replayed.snapshot()
                snapshot["idempotent_replay"] = True
                return snapshot
        if usb_msc_artifact_id:
            image_size = self.artifacts.get(usb_msc_artifact_id)["size"]
            if not 0 < image_size <= esp32sim.MAX_USB_MSC_BYTES or image_size % esp32sim.USB_MSC_SECTOR_BYTES:
                raise ServiceError("invalid_usb_msc_image", "USB image must contain whole 512-byte sectors, up to 64 MiB", 400)
        if monitor_config and monitor_config["fixture"] == "raw":
            require_sticks3_raw_backend(spec.qemu)
        worker_snapshot = self.worker_status()
        if not worker_snapshot["accepting_leases"]:
            raise ServiceError(
                "worker_not_accepting",
                (
                    f"worker is not accepting leases "
                    f"(state={worker_snapshot['state']}, "
                    f"stale={worker_snapshot['stale']})"
                ),
                503,
                worker=worker_snapshot,
            )
        cloud_reference = None
        if use_esp32sim:
            network_config, default_native_station = self._native_session_network(
                spec, native_board, native_features, payload, uiflow_startup
            )
            if network_config.get("profile") == PAPERCOLOR_UNIFIED_PROFILE and payload.get("ready_marker") is None:
                payload = {**payload, "ready_marker": UNIFIED_READY_MARKERS[PAPERCOLOR_UNIFIED_PROFILE]}
        else:
            network_config, default_native_station = monitor_config, False
        if uiflow_startup:
            cloud_reference = verified_cloud_reference(spec, uiflow_startup["reference_sha256"],
                                                       flash_size=native_board.flash)
        if program_mode:
            # Keep idempotency bound to the original caller request above.
            # Initialization uses the established immutable source/Flash path
            # once; subsequent /program requests only use the live guest UART.
            files = live_bootstrap_files(device_id, native=use_esp32sim)
            if explicit_program_base:
                # A cached reference and an uploaded manifest can contain
                # identical Flash bytes. Keep their bootstraps distinct while
                # retaining the immutable source/provenance comparison.
                files["boot.py"] = f'# Device Service base {payload["base_firmware_id"]}\n' + files["boot.py"]
            bootstrap = self.create_uiflow_firmware({"device_id": device_id, "files": files,
                **({"base_firmware_id": payload["base_firmware_id"], "expected_base_sha256": payload["expected_base_sha256"]}
                   if explicit_program_base else
                   {"expected_base_sha256": _management_binding["expected_reference_sha256"]} if _management_binding is not None else {})})
            payload = {**payload, "firmware_id": bootstrap["firmware_id"],
                       "uiflow_source_sha256": bootstrap["source"]["metadata"]["source_sha256"],
                       "ready_marker": LIVE_READY_MARKER}
            program_transport = "uart-repl"
        firmware_id = payload.get("firmware_id")
        firmware = None
        manifest_psram = None
        if firmware_id:
            firmware = self.firmware.get(str(firmware_id))
            if firmware["device_id"] != device_id:
                raise ServiceError(
                    "firmware_device_mismatch",
                    f"firmware belongs to {firmware['device_id']}",
                    409,
                )
            firmware_path = self.firmware.path(str(firmware_id))
            # Older service versions could persist incompatible layouts.
            with firmware_path.open("rb") as stream:
                boot_region = stream.read(PARTITION_TABLE_OFFSET + PARTITION_TABLE_SIZE)
            bootloader = find_flash_bootloader(boot_region, expected_chip_id(spec.soc))
            offset_error = bootloader_offset_error(bootloader)
            if offset_error:
                raise ServiceError("bootloader_offset_mismatch", offset_error, 422)
            partition_table = parse_partition_table(boot_region, enforce_size=False)
            validate_firmware_flash_capacity(spec, bootloader, partition_table)
            firmware_sha = firmware["sha256"]
            source = "uploaded"
            firmware_source = firmware.get("source", {})
            if firmware.get("kind") == "manifest":
                manifest_psram = (
                    (firmware.get("manifest") or {})
                    .get("target", {})
                    .get("psram_size")
                )
            elif firmware.get("kind") == "uiflow" and "base_manifest" in firmware:
                # Source composition changes only VFS. The explicit base's
                # security/capability and PSRAM requirements still apply to
                # the resulting runtime; changing kind must not erase them.
                base_manifest = firmware["base_manifest"]
                try:
                    structure_errors = validate_manifest_structure(base_manifest)
                except (TypeError, ValueError) as error:
                    raise ServiceError("invalid_firmware_manifest", "composed firmware base manifest is invalid", 409) from error
                if structure_errors or base_manifest["target"].get("psram_size") is not None and (type(base_manifest["target"]["psram_size"]) is not int or base_manifest["target"]["psram_size"] < 0):
                    raise ServiceError("invalid_firmware_manifest", "composed firmware base manifest is invalid", 409)
                base_id = canonical_json_sha256(manifest_identity_payload(base_manifest))
                metadata = firmware_source.get("metadata")
                provenance = metadata.get("base_provenance") if isinstance(metadata, dict) else None
                if not isinstance(provenance, dict) or base_manifest.get("manifest_id") != base_id or provenance.get("manifest_id") != base_id:
                    raise ServiceError("firmware_manifest_id_mismatch", "composed firmware base manifest identity differs", 409)
                profile = load_device_profile(device_id)
                compatibility = validate_capabilities(base_manifest, profile) if profile is not None else None
                if compatibility is None or compatibility["status"] != "PASS" or base_manifest.get("validation", {}).get("status") != "PASS":
                    raise ServiceError("unsupported_firmware_capability", "composed firmware retains unsupported base requirements", 409,
                                       issues=(compatibility or {}).get("errors", []))
                manifest_psram = base_manifest["target"].get("psram_size")
            source_artifacts = (
                [firmware_source["artifact_id"]]
                if firmware_source.get("kind") in {"merged", "manifest", "uiflow"}
                and firmware_source.get("artifact_id")
                else [
                    segment["artifact_id"]
                    for segment in firmware_source.get("segments", [])
                    if segment.get("artifact_id")
                ]
            )
        else:
            reference = cloud_reference or self.reference_info(spec)
            firmware_id = reference["firmware_id"]
            firmware_path = reference["path"]
            firmware_sha = reference["sha256"]
            source = "reference"
            source_artifacts = []

        source_pin = payload.get("uiflow_source_sha256")
        is_uiflow_source = source == "uploaded" and firmware_source.get("kind") == "uiflow"
        if is_uiflow_source and source_pin is None:
            raise ServiceError(
                "uiflow_source_binding_required",
                "UIFlow sessions require the composed uiflow_source_sha256",
                400,
            )
        if source_pin is not None:
            if not isinstance(source_pin, str) or len(source_pin) != 64 or any(
                char not in "0123456789abcdef" for char in source_pin
            ):
                raise ServiceError("invalid_uiflow_source_binding", "uiflow_source_sha256 must be a lowercase SHA256", 400)
            if (
                not is_uiflow_source
                or source_pin != firmware_source.get("artifact_id")
                or source_pin != firmware_source.get("metadata", {}).get("source_sha256")
            ):
                raise ServiceError(
                    "uiflow_source_binding_mismatch",
                    "firmware source changed or does not match the requested UIFlow source",
                    409,
                )

        if program_transport and (
            not repl_runtime
            or device_id not in LIVE_PROGRAM_DEVICES
            or (source == "uploaded" and not is_uiflow_source)
        ):
            raise ServiceError("unsupported_program_transport", "UART REPL requires an admitted UIFlow2 session", 409)
        for unit in units:
            media = unit.get("media_wav_artifact_ids")
            if not media:
                continue
            if not spec.has_unit_audio_pcm:
                raise ServiceError("runtime_model_gap", "Configured Dial runtime does not support AudioPlayer PCM", 409)
            for artifact_id in dict.fromkeys(media):
                read_wave_artifact(self.artifacts.path(artifact_id), artifact_id)
                if artifact_id not in source_artifacts:
                    source_artifacts.append(artifact_id)
        if (
            runtime != QEMU_WIFI_RUNTIME and isinstance(requested_network, dict)
            and isinstance(requested_network.get("profile"), str)
            and requested_network["profile"] in UNIX_WIFI_PEER_PROFILES
            and not (use_esp32sim and requested_network["profile"] in ESP32SIM_CAPTURE_PROFILES)
        ):
            raise ServiceError("invalid_network", "native Wi-Fi fixture requires runtime=qemu-wifi", 400)
        if (
            runtime != QEMU_WIFI_RUNTIME
            and isinstance(requested_network, dict)
            and requested_network.get("udp_fixture") is not None
        ):
            raise ServiceError("invalid_network", "UDP fixture requires runtime=qemu-wifi", 400)
        if (runtime != QEMU_WIFI_RUNTIME and isinstance(requested_network, dict)
                and any(key in requested_network for key in STA_STREAM_PORTS)):
            raise ServiceError("invalid_network", "local STA stream fixtures require runtime=qemu-wifi", 400)
        if runtime == "network":
            network_config = parse_network_execution(
                spec,
                payload.get("network"),
            )
            elf_artifact_id = network_config.get("elf_artifact_id")
            if elf_artifact_id:
                self.artifacts.get(str(elf_artifact_id))
        elif runtime == QEMU_WIFI_RUNTIME:
            network_config = parse_qemu_wifi_execution(
                spec,
                payload.get("network"),
            )
            if network_config["profile"] in UNIX_WIFI_PEER_PROFILES:
                profile = network_config["profile"]
                operation = UNIX_WIFI_PEER_OPERATIONS[profile]
                try:
                    self.runtime_acl.check(spec.id, operation)
                except RuntimeACLError as error:
                    raise ServiceError(
                        error.code, str(error), error.status,
                        operation=error.operation, reason=error.reason, policy_id=error.policy_id,
                    ) from error
                if identity_request is not None:
                    if profile == STA_TIME_PROFILE:
                        raise ServiceError("invalid_network", "the local time fixture uses generated device identity", 400)
                    if profile in {STICKS3_PROVISION_PROFILE, STOPWATCH_PROVISION_PROFILE}:
                        raise ServiceError("invalid_network", "the provisioning fixture uses generated device identity", 400)
                if profile == S3_WATCH_PROFILE:
                    if firmware_sha != S3_WATCH_FIRMWARE_SHA256:
                        raise ServiceError("firmware_mismatch", "S3-watch peer requires the pinned original image", 409)
                    require_s3_watch_backend(spec.qemu)
                elif profile not in {STA_TIME_PROFILE, REVIEW_STA_PROFILE}:
                    require_softap_backend(
                        spec.qemu, portal=profile == STICKS3_PORTAL_PROFILE,
                        station=profile == STICKS3_PROVISION_PROFILE,
                        stopwatch=profile == STOPWATCH_PROVISION_PROFILE,
                    )
        elif runtime in {QEMU_BLE_RUNTIME, QEMU_UNIFIED_RUNTIME}:
            network_config = parse_qemu_ble_execution(
                spec,
                payload.get("network"),
                runtime=runtime,
            )
            if (
                network_config.get("profile") == CORE2_HCI_GATT_PROFILE
                and payload.get("ready_marker") is None
            ):
                payload = dict(payload)
                payload["ready_marker"] = "CORE2_HCI_BLE_ACK_SENT"
            elif (
                network_config.get("profile") == NANOC6_HCI_BLE_PROFILE
                and payload.get("ready_marker") is None
            ):
                payload = dict(payload)
                payload["ready_marker"] = "NANOC6_HCI_BLE_ACK_SENT"
            elif (
                network_config.get("profile") == NESSO_UNIFIED_PROFILE
                and payload.get("ready_marker") is None
            ):
                payload = dict(payload)
                payload["ready_marker"] = "UNIFIED_NESSO_BLE_ACK_SENT"
            elif (
                network_config.get("profile") in UNIFIED_READY_MARKERS
                and payload.get("ready_marker") is None
            ):
                payload = dict(payload)
                payload["ready_marker"] = UNIFIED_READY_MARKERS[
                    network_config["profile"]
                ]
        if (network_config or {}).get("profile") == STICKS3_NATIVE_HID_PROFILE:
            require_airmouse_image(firmware_source if source == "uploaded" else {}, firmware_sha)
            if payload.get("nvs") is not None:
                raise ServiceError(
                    "sticks3_native_hid_image_mismatch",
                    "NVS fixtures are unavailable for the pinned native HID image",
                    409,
                )
            require_native_hid_backend(spec.qemu)
        if network_config:
            elf_artifact_id = network_config.get("elf_artifact_id")
            if elf_artifact_id:
                self.artifacts.get(str(elf_artifact_id))
                if elf_artifact_id not in source_artifacts:
                    source_artifacts.append(str(elf_artifact_id))
        if use_esp32sim and native_board.flash != spec.flash_size:
            # Merged uploads are stored at the legacy Flash size. Use the
            # immutable upload for a smaller board and validate it below.
            if (native_board.flash < spec.flash_size and firmware
                    and firmware.get("kind") == "merged" and firmware_source.get("artifact_id")):
                firmware_sha = firmware_source["artifact_id"]
                firmware_path = self.artifacts.path(firmware_sha)
            spec = replace(spec, flash_size=native_board.flash)
        if (network_config or {}).get("profile") == REVIEW_STA_PROFILE:
            payload = self._apply_review_sta_presets(spec, payload, network_config, firmware_path,
                                                     native=use_esp32sim)
        storage_payload = payload.get("storage")
        filesystem_request = {}
        if isinstance(storage_payload, dict) and "filesystem" in storage_payload:
            if storage_payload["filesystem"] is None:
                raise ServiceError("invalid_fs_fixture", "storage.filesystem must be an object", 400)
            filesystem_request = parse_fs_fixture(storage_payload["filesystem"])
            storage_payload = {name: value for name, value in storage_payload.items() if name != "filesystem"} or None
        tab5_storage = spec.service_kind == "tab5"
        tab5_sd_admitted = False
        if "storage" not in payload:
            if use_esp32sim:
                attach_blank_sd = device_id in esp32sim.SD_DEVICES and "sd-media" in native_identity.get(
                    "service_features", ()
                )
            elif tab5_storage:
                try:
                    self._admit_tab5_sd(spec, source, firmware_path, firmware_sha, runtime)
                except ServiceError as exc:
                    if exc.code != "storage_not_supported":
                        raise
                else:
                    tab5_sd_admitted = True
                attach_blank_sd = tab5_sd_admitted
            else:
                attach_blank_sd = (spec.has_sd_card and spec.service_kind == "qemu"
                                   and runtime in QEMU_QMP_RUNTIMES)
            if attach_blank_sd:
                storage_payload = {"sd_image_artifact_id": self._blank_sd()["artifact_id"]}
        storage_config = parse_storage_execution(
            spec, storage_payload, has_sd_card=(device_id in esp32sim.SD_DEVICES if use_esp32sim else
                                                True if tab5_storage else None),
        )
        if storage_config:
            native_eject = use_esp32sim and "sd-initially-ejected" in native_identity.get("service_features", ())
            if storage_config.get("sd_initially_ejected") and runtime != "qemu" and not native_eject:
                raise ServiceError("sd_hotplug_not_supported",
                                   "storage.sd_initially_ejected requires a runtime with SD preboot ejection", 409)
            if tab5_storage and not use_esp32sim:
                if not tab5_sd_admitted:
                    self._admit_tab5_sd(spec, source, firmware_path, firmware_sha, runtime)
            elif not use_esp32sim and (spec.service_kind != "qemu" or runtime not in QEMU_QMP_RUNTIMES):
                raise ServiceError(
                    "storage_not_supported",
                    f"{spec.id}/{runtime} cannot attach a session-owned SD image",
                    409,
                )
            if use_esp32sim:
                storage_config["interface"] = "sdmmc" if tab5_storage else "spi"
            storage_artifact = self.artifacts.get(
                storage_config["sd_image_artifact_id"]
            )
            size = int(storage_artifact.get("size") or 0)
            if size <= 0 or size % 512:
                raise ServiceError(
                    "invalid_storage_image",
                    "SD image must be non-empty and a multiple of 512 bytes",
                    400,
                )
            if tab5_storage:
                if size % _TAB5_SD_CAPACITY_UNIT:
                    raise ServiceError(
                        "invalid_storage_image", "Tab5 SD image capacity must be a multiple of 512 KiB", 400
                    )
            elif storage_config["interface"] == "sdmmc" and size & (size - 1):
                raise ServiceError(
                    "invalid_storage_image",
                    "The QEMU SDMMC backend requires an SD image with a power-of-two byte size",
                    400,
                )
            artifact_id = storage_config["sd_image_artifact_id"]
            if artifact_id not in source_artifacts:
                source_artifacts.append(artifact_id)
        filesystem_config = {}
        if filesystem_request:
            native_filesystem_readback = use_esp32sim and "flash-snapshot" in native_identity.get("service_features", ())
            if spec.service_kind != "qemu" or not (runtime in QEMU_QMP_RUNTIMES or native_filesystem_readback):
                raise ServiceError(
                    "filesystem_fixture_not_supported",
                    "filesystem fixtures require session-isolated flash with retained readback",
                    409,
                )
            if filesystem_request["partition_label"] == "vfs" and (is_uiflow_source or program_mode):
                raise ServiceError(
                    "filesystem_fixture_program_conflict",
                    "a vfs fixture cannot replace an admitted UIFlow source or program bootstrap",
                    409,
                )
            if (network_config or {}).get("profile") == STICKS3_NATIVE_HID_PROFILE:
                raise ServiceError("filesystem_fixture_not_supported", "filesystem fixtures cannot modify the pinned native HID image", 409)
            chip_id = expected_chip_id(spec.soc)
            if chip_id is None:
                raise ServiceError("filesystem_fixture_not_supported", "filesystem fixture boot layout is unavailable for this target", 409)
            source_image = firmware_path.read_bytes()
            if hashlib.sha256(source_image).hexdigest() != firmware_sha:
                raise ServiceError("firmware_hash_mismatch", "firmware changed before filesystem fixture admission", 409)
            canonical_image = _padded(source_image, spec.flash_size)
            artifact_id = filesystem_request["image_artifact_id"]
            meta = self.artifacts.get(artifact_id)
            size = int(meta.get("size") or 0)
            if not 0 < size <= MAX_FS_FIXTURE_BYTES:
                raise ServiceError("invalid_fs_fixture", "filesystem fixture size is outside the supported bound", 400)
            manifest = firmware and (firmware.get("manifest") or firmware.get("base_manifest"))
            filesystem_config = plan_fs_fixture(
                canonical_image,
                self.artifacts.read(artifact_id),
                filesystem_request,
                firmware_sha256=hashlib.sha256(canonical_image).hexdigest(),
                expected_chip_id=chip_id,
                bootloader_offset=0x1000 if chip_id == 0 else 0,
                security=manifest.get("security") if manifest else None,
            )
            if artifact_id not in source_artifacts:
                source_artifacts.append(artifact_id)
        nvs_config = parse_nvs_execution(payload.get("nvs"))
        if nvs_config:
            saved_station = ((network_config or {}).get("preset_applied") or {}).get("saved_station")
            native_generated_preset = use_esp32sim and isinstance(saved_station, dict)
            native_saved_stopwatch = (
                use_esp32sim
                and device_id == "stopwatch"
                and (network_config or {}).get("profile") == REVIEW_STA_PROFILE
                and firmware_sha == "f735f999d2fe6217f129fcc974edd08b0c5f9c8dca960dbadaa7b8669cf4474b"
                and nvs_config == STOPWATCH_SAVED_NVS_FIXTURE
            )
            if not (native_generated_preset or native_saved_stopwatch) and (
                spec.service_kind != "qemu" or runtime not in QEMU_QMP_RUNTIMES
            ):
                raise ServiceError("nvs_not_supported", "nvs is unavailable for this runtime and firmware",
                                   409, field="nvs")
            artifact_id = nvs_config["image_artifact_id"]
            artifact = self.artifacts.get(artifact_id)
            partition = resolve_nvs_partition(
                firmware_path,
                flash_size=spec.flash_size,
                partition_label=nvs_config["partition_label"],
            )
            expected_size = int(partition["size"])
            actual_size = int(artifact.get("size") or 0)
            if actual_size != expected_size:
                raise ServiceError(
                    "invalid_nvs_image",
                    (
                        f"NVS fixture has {actual_size} bytes; partition "
                        f"{partition['label']!r} requires {expected_size}"
                    ),
                    400,
                )
            nvs_config.update(
                {
                    "offset": int(partition["offset"]),
                    "size": expected_size,
                }
            )
            if artifact_id not in source_artifacts:
                source_artifacts.append(artifact_id)
        if use_esp32sim:
            image_bytes = firmware_path.read_bytes()
            esp32sim.validate_memory(native_board, image_bytes, manifest_psram)
            if hashlib.sha256(image_bytes).hexdigest() != firmware_sha:
                raise ServiceError("firmware_hash_mismatch", "esp32sim source firmware digest changed", 409)
            padded = _padded(image_bytes, spec.flash_size)
            padded_sha = hashlib.sha256(padded).hexdigest()
            validate_complete_flash_image(
                padded, flash_size=spec.flash_size,
                firmware_sha=padded_sha,
                expected_chip_id_value=expected_chip_id(spec.soc),
                partition_offset=esp32sim.partition_table_offset(spec.id, firmware_sha),
            )
            partition_offset = esp32sim.partition_table_offset(spec.id, firmware_sha)
            table = parse_partition_table(padded, partition_offset)
            if network_config:
                network_config.setdefault("cloud_egress", {"state": "disabled"})
            if default_native_station:
                executable = esp32sim.cloud_flash_measurements(padded, table)
                recognized = bool(executable) and esp32sim.recognizes_cloud_image(device_id, firmware_sha, padded_sha)
                if executable and is_uiflow_source:
                    metadata = firmware_source["metadata"]
                    base_sha = metadata["base_sha256"]
                    # A composed image must match the same official base in every protected sector.
                    # Bind the recorded base hash back to bytes, including for existing compositions.
                    base_id = metadata.get("base_firmware_id")
                    base_path = self.firmware._data(base_id) if base_id else spec.reference_path
                    recognized = False
                    if base_path and esp32sim.recognizes_cloud_image(device_id, base_sha):
                        try:
                            base = base_path.read_bytes()
                        except OSError:
                            base = b""
                        if hashlib.sha256(base).hexdigest() == base_sha:
                            base = _padded(base, spec.flash_size)
                            base_table = parse_partition_table(base, partition_offset)
                            recognized = executable == esp32sim.cloud_flash_measurements(base, base_table)
                if not recognized:
                    network_config["cloud_egress"] = {"state": "denied", "reason": "unrecognized_image"}
                elif esp32sim.CLOUD_EGRESS_FEATURE not in native_features:
                    network_config["cloud_egress"] = {"state": "denied", "reason": "runtime_unsupported"}
                elif not esp32sim.cloud_egress_enabled(native_features):
                    network_config["cloud_egress"] = {"state": "disabled", "reason": "operator_disabled"}
                elif endpoints := esp32sim.cloud_egress_endpoints(padded, table["partitions"], features=native_features):
                    network_config.update(
                        mode="allowlist", cloud_egress={"state": "pending"},
                        cloud_flash_measurements=executable,
                        policy={"isolation": "emulator", "egress": "allowlist", "dns": "pinned-ipv4",
                                "endpoints": endpoints, "grants": [], "unresolved_names": []},
                    )
                else:
                    network_config["cloud_egress"] = {"state": "denied", "reason": "no_cloud_endpoints"}
            if uiflow_startup:
                if network_config["cloud_egress"]["state"] != "pending":
                    raise ServiceError("uiflow_startup_unavailable", "uiflow_startup has no admitted cloud egress",
                                       409, field="uiflow_startup")
                partition = resolve_nvs_partition(firmware_path, flash_size=spec.flash_size, partition_label="nvs")
                size = int(partition["size"])
                cloud_reference = prepare_cloud_reference(self, spec, cloud_reference, pad_image=padded_image)
                firmware_id, firmware_path, firmware_sha = (
                    cloud_reference["firmware_id"], cloud_reference["path"], cloud_reference["sha256"]
                )
                source_artifacts.extend(cloud_reference["source_artifacts"])
                fixture = self.upload_artifact(cloud_nvs_image(size), name="uiflow-cloud-startup.nvs.bin")
                nvs_config = {"partition_label": "nvs", "offset": int(partition["offset"]), "size": size,
                              "image_artifact_id": fixture["artifact_id"]}
                source_artifacts.append(fixture["artifact_id"])
            elif native_board.uiflow2 and network_config.get("profile") == "esp32sim-sta" and (
                network_config.get("mode") in {"allowlist", "restricted"}
            ):
                uiflow_apps = table["valid"] and self.firmware._has_uiflow_applications(padded, table["partitions"])
                partition = next((row for row in table["partitions"]
                                  if row["type"] == 1 and row["subtype"] == 2
                                  and row["label"] == "nvs" and row["flags"] == 0), None)
                if partition and uiflow_apps and not nvs_config:
                    offset, size = partition["offset"], partition["size"]
                    station = provision_uiflow_factory_station(
                        padded[offset:offset + size], network_config["ssid"], network_config["psk"],
                        network_only_boot=(_UIFLOW_NETWORK_ONLY_STOCK.get(device_id) == padded_sha),
                    )
                    if station is not None:
                        artifact = self.upload_artifact(station, name="uiflow-factory-station.nvs.bin")
                        nvs_config = {"partition_label": "nvs", "offset": offset, "size": size,
                                      "image_artifact_id": artifact["artifact_id"]}
                        source_artifacts.append(artifact["artifact_id"])
        elif runtime != "network":
            profile = (
                network_config.get("profile")
                if isinstance(network_config, dict)
                else None
            )
            memory_issue = runtime_psram_mismatch(
                spec.memory,
                profile,
                manifest_psram,
                spec.id,
            )
            if memory_issue is not None:
                raise ServiceError(
                    "unsupported_firmware_capability",
                    (
                        "firmware PSRAM requirement exceeds the selected "
                        "QEMU runtime memory policy"
                    ),
                    409,
                    issues=[memory_issue],
                )

        if identity_request is not None:
            validate_identity_runtime(spec, runtime, monitor=bool(monitor_config))
        if usb_msc_artifact_id and usb_msc_artifact_id not in source_artifacts:
            source_artifacts.append(usb_msc_artifact_id)
        microphone_bytes = 0
        camera_artifact_id = payload.get("camera_image_artifact_id")
        if "camera_image_artifact_id" in payload:
            if not isinstance(camera_artifact_id, str) or not _is_sha256(camera_artifact_id):
                raise ServiceError("invalid_camera_fixture", "Provide a SHA-256 camera_image_artifact_id", 400)
            if not use_esp32sim or device_id not in esp32sim.CAMERA_DEVICES:
                raise ServiceError("not_supported_on_runtime", "This runtime has no camera fixture input", 409)
            camera_size = self.artifacts.get(camera_artifact_id)["size"]
            if not 0 < camera_size <= 8 << 20:
                raise ServiceError("invalid_camera_fixture", "Camera image must be at most 8 MiB", 400)
            if camera_artifact_id not in source_artifacts:
                source_artifacts.append(camera_artifact_id)
        if microphone_artifact_id:
            if (
                not use_esp32sim and (runtime != "qemu" or spec.service_kind != "tab5" or firmware_sha != TAB5_USERDEMO_FLASH_SHA256
                or not self.tab5_userdemo_codec_part)
            ):
                raise ServiceError(
                    "audio_unsupported", "microphone_wav_artifact_id requires the admitted native Tab5 UserDemo", 409,
                )
            try:
                self.runtime_acl.check(spec.id, "audio.inject")
            except RuntimeACLError as error:
                raise ServiceError(
                    error.code, str(error), error.status,
                    operation=error.operation, reason=error.reason, policy_id=error.policy_id,
                ) from error
            if use_esp32sim:
                path = self.artifacts.path(microphone_artifact_id)
                if native_board.is_tab5 and "tab5-tdm-microphone" in native_identity.get("service_features", ()):
                    try:
                        wav, _ = read_tab5_microphone_artifact(path, microphone_artifact_id)
                        microphone_bytes = len(wav)
                    except ServiceError as error:
                        if error.code != "invalid_audio_fixture":
                            raise
                        # Retain support for the existing mono fixture on Tab5.
                        try:
                            read_wave_artifact(path, microphone_artifact_id)
                        except ServiceError:
                            raise error from None
                        microphone_bytes = self.artifacts.get(microphone_artifact_id)["size"]
                else:
                    read_wave_artifact(path, microphone_artifact_id)
                    microphone_bytes = self.artifacts.get(microphone_artifact_id)["size"]
            else:
                wav, _ = read_tab5_microphone_artifact(
                    self.artifacts.path(microphone_artifact_id), microphone_artifact_id,
                )
                microphone_bytes = len(wav)
            if microphone_artifact_id not in source_artifacts:
                source_artifacts.append(microphone_artifact_id)
        self._ensure_storage_capacity(spec.flash_size + microphone_bytes)
        with self._lock:
            if self._stop.is_set():
                raise ServiceError("service_stopping", "device service is shutting down", 503)
            if browser_create:
                idempotency_key_hash, review_expires_at, create_journal = self._workbench_create_identity_locked(
                    create_key, _session_owner)
            replayed = self._session_idempotency_replay_locked(
                idempotency_key_hash,
                idempotency_request_hash,
                review_expires_at,
                workbench=create_journal,
                session_owner=_session_owner,
            )
            if replayed is not None:
                self._require_session_binding(replayed, _management_binding)
                snapshot = replayed.snapshot()
                snapshot["idempotent_replay"] = True
                return snapshot
            device_identity = (self.device_identities.lookup(identity_request, device_id)
                               if identity_request is not None else None)
            if device_identity is not None:
                self._require_identity_available_locked(device_identity["mac"])
            active = [
                session
                for session in self._sessions.values()
                if session.state in OCCUPIED_STATES
            ]
            if len(active) >= self.max_sessions:
                raise ServiceError(
                    "capacity_exhausted",
                    f"maximum active sessions is {self.max_sessions}",
                    429,
                )
            same_device = [session for session in active if session.spec.id == device_id]
            if len(same_device) >= self.max_per_device:
                raise ServiceError(
                    "device_capacity_exhausted",
                    f"maximum active sessions for {device_id} is {self.max_per_device}",
                    429,
                )
            if speaker_capture and not use_esp32sim and (
                runtime != "qemu" or spec.service_kind != "tab5" or firmware_sha != TAB5_USERDEMO_FLASH_SHA256
                or not self.tab5_userdemo_codec_part
            ):
                raise ServiceError("audio_unsupported", "speaker_capture requires the admitted native Tab5 UserDemo", 409)
            if speaker_capture and use_esp32sim and device_id == "tab5" and (
                "tab5-stereo-capture" not in native_features
                or (firmware_sha != TAB5_USERDEMO_FLASH_SHA256 and (
                    firmware_sha not in TAB5_ESP32SIM_I2S0_FLASH_SHA256S
                    or "tab5-stereo-i2s0" not in native_features
                ))
            ):
                raise ServiceError("audio_unsupported", "speaker_capture requires an admitted Tab5 firmware SHA and stereo runtime", 409)
            tab5_speaker = speaker_capture and device_id == "tab5"
            default_ttl = min(self.default_ttl, TAB5_AUDIO_MAX_LEASE_SECONDS) if tab5_speaker else self.default_ttl
            ttl = int(payload.get("ttl_seconds", default_ttl))
            if ttl < 30:
                raise ServiceError("invalid_ttl", "ttl_seconds must be >= 30", 400)
            if tab5_speaker and ttl > TAB5_AUDIO_MAX_LEASE_SECONDS:
                raise ServiceError("invalid_ttl", "Tab5 speaker capture requires ttl_seconds <= 180", 400)
            ready_marker = payload.get("ready_marker")
            if ready_marker is not None and not isinstance(ready_marker, str):
                raise ServiceError("invalid_request", "ready_marker must be a string", 400)
            ready_conditions = payload.get("ready")
            if ready_conditions is not None and not isinstance(
                ready_conditions, dict
            ):
                raise ServiceError("invalid_ready", "ready must be an object", 400)
            worker_owner = payload.get("owner")
            if worker_owner is not None and (
                not isinstance(worker_owner, str)
                or len(worker_owner) > 128
                or any(ord(char) < 32 for char in worker_owner)
            ):
                raise ServiceError(
                    "invalid_worker_owner",
                    "owner must be at most 128 printable characters",
                    400,
                )
            runtime_env = payload.get("runtime_env", {})
            if runtime_env is None:
                runtime_env = {}
            if not isinstance(runtime_env, dict):
                raise ServiceError(
                    "invalid_runtime_env", "runtime_env must be an object", 400
                )
            invalid_env = [
                key
                for key, value in runtime_env.items()
                if key not in ALLOWED_RUNTIME_ENV
                or not isinstance(value, str)
                or "\x00" in value
                or (key in BOOLEAN_RUNTIME_TRACES and value != "1")
            ]
            if invalid_env:
                raise ServiceError(
                    "invalid_runtime_env",
                    "unsupported runtime_env keys or values: "
                    + ", ".join(str(key) for key in invalid_env),
                    400,
                )
            if (
                STICKS3_USB_SERIAL_JTAG_CAPTURE_ENV in runtime_env
                and (spec.id != "sticks3" or runtime != "qemu")
            ):
                raise ServiceError(
                    "invalid_runtime_env",
                    "USB Serial/JTAG capture requires the StickS3 qemu profile",
                    400,
                )
            espnow_local_port = runtime_env.get("M5SW_ESPNOW_PEER_LOCAL_PORT")
            espnow_remote_port = runtime_env.get("M5SW_ESPNOW_PEER_REMOTE_PORT")
            if (espnow_local_port is None) != (espnow_remote_port is None):
                raise ServiceError(
                    "invalid_runtime_env",
                    "M5SW_ESPNOW_PEER_LOCAL_PORT and "
                    "M5SW_ESPNOW_PEER_REMOTE_PORT must be set together",
                    400,
                )
            if espnow_local_port is not None:
                if not (
                    espnow_local_port.isascii()
                    and espnow_local_port.isdigit()
                    and espnow_remote_port.isascii()
                    and espnow_remote_port.isdigit()
                ):
                    raise ServiceError(
                        "invalid_runtime_env",
                        "ESP-NOW peer ports must be decimal integers",
                        400,
                    )
                try:
                    local_port = int(espnow_local_port)
                    remote_port = int(espnow_remote_port)
                except ValueError as error:
                    raise ServiceError(
                        "invalid_runtime_env",
                        "ESP-NOW peer ports must be decimal integers",
                        400,
                    ) from error
                if (
                    not 1024 <= local_port <= 65535
                    or not 1024 <= remote_port <= 65535
                    or local_port == remote_port
                ):
                    raise ServiceError(
                        "invalid_runtime_env",
                        "ESP-NOW peer ports must be distinct values "
                        "between 1024 and 65535",
                        400,
                    )
                if runtime_env.get("M5SW_ESPNOW_LOOPBACK") is not None:
                    raise ServiceError(
                        "invalid_runtime_env",
                        "M5SW_ESPNOW_LOOPBACK cannot be combined with the "
                        "external ESP-NOW peer bridge",
                        400,
                    )
            espnow_channel = runtime_env.get("M5SW_ESPNOW_PEER_CHANNEL")
            if espnow_channel is not None:
                if (
                    espnow_local_port is None
                    or len(espnow_channel) > 2
                    or not espnow_channel.isascii()
                    or not espnow_channel.isdigit()
                    or not 1 <= int(espnow_channel) <= 14
                ):
                    raise ServiceError(
                        "invalid_runtime_env",
                        "M5SW_ESPNOW_PEER_CHANNEL requires the external "
                        "ESP-NOW peer bridge and an integer from 1 to 14",
                        400,
                    )
            espnow_tx_rate = runtime_env.get(
                "M5SW_ESPNOW_PEER_TX_RATE"
            )
            if espnow_tx_rate is not None:
                if (
                    espnow_local_port is None
                    or len(espnow_tx_rate) > 2
                    or not espnow_tx_rate.isascii()
                    or not espnow_tx_rate.isdigit()
                    or int(espnow_tx_rate) not in ESPNOW_PEER_TX_RATES
                ):
                    raise ServiceError(
                        "invalid_runtime_env",
                        "M5SW_ESPNOW_PEER_TX_RATE requires the external "
                        "ESP-NOW peer bridge and a supported 802.11 Mbps "
                        "rate",
                        400,
                    )
            if (
                runtime_env.get("M5SW_ESPNOW_PEER_FABRIC") is not None
                and espnow_local_port is None
            ):
                raise ServiceError(
                    "invalid_runtime_env",
                    "M5SW_ESPNOW_PEER_FABRIC requires the external "
                    "ESP-NOW peer bridge",
                    400,
                )
            espnow_public_mac = runtime_env.get(
                "M5SW_ESPNOW_PEER_PUBLIC_MAC"
            )
            if espnow_public_mac is not None:
                if (
                    espnow_local_port is None
                    or runtime_env.get("M5SW_ESPNOW_PEER_FABRIC") is None
                    or len(espnow_public_mac) != 12
                    or not espnow_public_mac.isascii()
                    or not all(
                        character in "0123456789abcdefABCDEF"
                        for character in espnow_public_mac
                    )
                ):
                    raise ServiceError(
                        "invalid_runtime_env",
                        "M5SW_ESPNOW_PEER_PUBLIC_MAC requires the "
                        "ESP-NOW peer fabric and exactly 12 hexadecimal "
                        "characters",
                        400,
                    )
            espnow_tx_pn_start = runtime_env.get(
                "M5SW_ESPNOW_PEER_TX_PN_START"
            )
            if espnow_tx_pn_start is not None:
                if (
                    espnow_local_port is None
                    or len(espnow_tx_pn_start) > 15
                    or not espnow_tx_pn_start.isascii()
                    or not espnow_tx_pn_start.isdigit()
                ):
                    raise ServiceError(
                        "invalid_runtime_env",
                        "M5SW_ESPNOW_PEER_TX_PN_START requires the "
                        "external ESP-NOW peer bridge and a decimal CCMP PN",
                        400,
                    )
                if int(espnow_tx_pn_start) > 0xffffffffffff:
                    raise ServiceError(
                        "invalid_runtime_env",
                        "M5SW_ESPNOW_PEER_TX_PN_START must fit in 48 bits",
                        400,
                    )
            espnow_pmk = runtime_env.get("M5SW_ESPNOW_PEER_PMK")
            espnow_lmk = runtime_env.get("M5SW_ESPNOW_PEER_LMK")
            if (espnow_pmk is None) != (espnow_lmk is None):
                raise ServiceError(
                    "invalid_runtime_env",
                    "M5SW_ESPNOW_PEER_PMK and "
                    "M5SW_ESPNOW_PEER_LMK must be set together",
                    400,
                )
            if espnow_pmk is not None:
                if runtime_env.get("M5SW_ESPNOW_PEER_FABRIC") is not None:
                    raise ServiceError(
                        "invalid_runtime_env",
                        "M5SW_ESPNOW_PEER_PMK and "
                        "M5SW_ESPNOW_PEER_LMK cannot be combined with "
                        "M5SW_ESPNOW_PEER_FABRIC",
                        400,
                    )
                if espnow_local_port is None:
                    raise ServiceError(
                        "invalid_runtime_env",
                        "ESP-NOW peer keys require the external peer bridge",
                        400,
                    )
                for key_name, key_value in (
                    ("M5SW_ESPNOW_PEER_PMK", espnow_pmk),
                    ("M5SW_ESPNOW_PEER_LMK", espnow_lmk),
                ):
                    if not (
                        len(key_value) == 32
                        and key_value.isascii()
                        and all(
                            character in "0123456789abcdefABCDEF"
                            for character in key_value
                        )
                    ):
                        raise ServiceError(
                            "invalid_runtime_env",
                            f"{key_name} must contain exactly 32 hexadecimal "
                            "characters",
                            400,
                        )
            atoms3_gc9107 = runtime_env.get(ATOMS3_GC9107_ENV)
            if atoms3_gc9107 is not None and (
                device_id != "atoms3"
                or runtime not in QEMU_QMP_RUNTIMES
                or atoms3_gc9107 != "1"
            ):
                raise ServiceError(
                    "invalid_runtime_env",
                    "M5SW_ATOMS3_GC9107 requires the atoms3 qemu profile",
                    400,
                )
            core2_pmic = runtime_env.get("M5SW_CORE2_PMIC")
            if core2_pmic is not None:
                if device_id != "core2":
                    raise ServiceError(
                        "invalid_runtime_env",
                        "M5SW_CORE2_PMIC is only valid for the core2 device",
                        400,
                    )
                if core2_pmic not in CORE2_PMIC_VARIANTS:
                    raise ServiceError(
                        "invalid_runtime_env",
                        "M5SW_CORE2_PMIC must be axp192 or axp2101",
                        400,
                    )
            cardputer_cap = runtime_env.get(CARDPUTER_ADV_CAP_CC1101_ENV)
            if cardputer_cap is not None and (
                device_id != "cardputer-adv"
                or runtime not in QEMU_QMP_RUNTIMES
                or cardputer_cap != "1"
            ):
                raise ServiceError(
                    "invalid_runtime_env",
                    f'{CARDPUTER_ADV_CAP_CC1101_ENV} must be "1" on a Cardputer ADV QEMU session',
                    400,
                )
            ready_timeout = effective_session_ready_timeout(
                network_config,
                payload.get("ready_timeout_seconds"),
            )
            if runtime == esp32sim.RUNTIME:
                session_class = Esp32SimDeviceSession
            elif runtime == "network":
                session_class = NetworkDeviceSession
            elif spec.service_kind == "tab5":
                session_class = Tab5DeviceSession
            else:
                session_class = DeviceSession
            if identity_request is not None and device_identity is None:
                device_identity = self.device_identities.resolve(identity_request, device_id)
                self._require_identity_available_locked(device_identity["mac"])
            session_id = uuid.uuid4().hex
            try:
                self.worker.reserve_lease(
                    session_id,
                    owner=worker_owner,
                )
            except WorkerRegistryError as error:
                raise ServiceError(
                    error.code,
                    error.message,
                    error.status,
                ) from error
            try:
                session = session_class(
                    self,
                    session_id=session_id,
                    spec=spec,
                    firmware_id=firmware_id,
                    firmware_path=firmware_path,
                    firmware_sha=firmware_sha,
                    firmware_source=source,
                    program_transport=program_transport,
                    program_bootstrap=program_mode == "uiflow-live",
                    uiflow_startup=uiflow_startup,
                    device_identity=device_identity,
                    management_binding=_management_binding,
                    session_owner_digest=session_owner_digest,
                    source_artifacts=source_artifacts,
                    firmware_provenance=(cloud_reference["provenance"] if uiflow_startup else
                        (firmware_source if firmware_source.get("kind") == "uiflow" else None)
                        if source == "uploaded" else None),
                    ttl_seconds=ttl,
                    workbench_lease_deadline_ms=(
                        int((time.time() + ttl) * 1000) if browser_create else None
                    ),
                    ready_marker=ready_marker,
                    ready_timeout=ready_timeout,
                    ready_conditions=ready_conditions,
                    runtime_env=runtime_env,
                    units=units,
                    unit_contract=unit_contract,
                    runtime=runtime,
                    network_config=network_config,
                    storage_config=storage_config,
                    filesystem_config=filesystem_config,
                    nvs_config=nvs_config,
                    worker_id=self.worker.worker_id,
                    worker_generation=self.worker.generation,
                    worker_lease_active=True,
                    **({
                        "speaker_capture": speaker_capture,
                        "microphone_wav_artifact_id": microphone_artifact_id,
                    } if session_class in {Tab5DeviceSession, Esp32SimDeviceSession} else {}),
                    **({"camera_image_artifact_id": camera_artifact_id, "board": native_board,
                        "radio_slot": _radio_slot, "ble_config": ble_config,
                        "usb_msc_image_artifact_id": usb_msc_artifact_id} if use_esp32sim else {}),
                )
            except Exception:
                self.worker.release_lease(
                    session_id,
                    result={
                        "device_id": device_id,
                        "state": "failed",
                        "runtime": runtime,
                        "firmware_sha256": firmware_sha,
                        "error": "session construction failed",
                    },
                )
                raise
            session._record_event(
                "worker_lease_reserved",
                worker_id=self.worker.worker_id,
                generation=self.worker.generation,
            )
            self._sessions[session.id] = session
            try:
                self._remember_session_idempotency_locked(
                    idempotency_key_hash,
                    idempotency_request_hash,
                    session.id,
                    review_expires_at,
                    workbench=create_journal,
                )
            except Exception:
                self._sessions.pop(session.id, None)
                self.worker.release_lease(
                    session.id,
                    result={
                        "device_id": device_id,
                        "state": "failed",
                        "runtime": runtime,
                        "firmware_sha256": firmware_sha,
                        "error": "session idempotency persistence failed",
                    },
                )
                raise
        session._observation_registered = True
        self._observe_session(session)
        try:
            if _radio_slot is None:
                session.start()
        except Exception:
            session.stop(purge=False)
            raise
        snapshot = session.snapshot()
        snapshot["idempotent_replay"] = False
        return snapshot

    def _require_identity_available_locked(self, mac: str) -> None:
        # Admission holds the service lock. Include stopping/failed cleanup and
        # a surviving verified process, not only sessions labelled running.
        for session in self._sessions.values():
            identity = session.device_identity or session.efuse_identity
            existing = identity.get("mac") or qemu_station_mac(session.id)
            if existing != mac:
                continue
            occupied = (session.state in OCCUPIED_STATES or session._worker_lease_active
                        or session._proc is not None and session._proc.poll() is None
                        or session._process_identity_matches())
            if occupied:
                raise ServiceError("device_identity_in_use", "device identity is already in use by an unfinished session", 409)

    @staticmethod
    def _require_session_owner(session: DeviceSession, session_owner: str | None) -> None:
        if session_owner is not None and not session.matches_session_owner(session_owner):
            raise ServiceError("unknown_session", f"unknown session: {session.id}", 404)

    def get_session(self, session_id: str, *, session_owner: str | None = None) -> DeviceSession:
        with self._lock:
            session = self._sessions.get(session_id)
        if session is None:
            raise ServiceError("unknown_session", f"unknown session: {session_id}", 404)
        self._require_session_owner(session, session_owner)
        return session

    @staticmethod
    def _observation_projection(session: DeviceSession, *, purged: bool = False) -> dict:
        # No snapshot(), QMP, UART ownership or guest request on this path.
        # snapshot() also polls process state, which is inappropriate inside a
        # metadata persistence callback.
        with session._lock:
            try:
                serial_bytes = session.serial0.stat().st_size
            except OSError:
                serial_bytes = 0
            frame_meta = {}
            try:
                frame_meta = json.loads(session.last_frame_meta_path.read_text())
            except (OSError, ValueError):
                pass
            return {
                "session_id": session.id, "device_id": session.spec.id,
                "state": session.state, "created_at": session.created_at,
                "completed_at": session.completed_at, "firmware_id": session.firmware_id,
                "firmware_sha256": session.firmware_sha, "runtime": session.runtime,
                "units": session.units, "display": session.spec.display,
                "serial_bytes": serial_bytes, "serial_channels": session.serial_channels(), "last_frame_available": session.last_frame_path.is_file() and not purged,
                "last_frame_captured_at": frame_meta.get("captured_at") if isinstance(frame_meta, dict) else None,
                "device_state_supported": session.supports_device_state(),
                **({"management_binding": dict(session.management_binding)} if session.management_binding is not None else {}),
                "interrupted": session.interrupted, "restored": session.restored,
                "purged": purged or session._purged_snapshot is not None,
            }

    def _observe_session(self, session: DeviceSession, *, purged: bool = False) -> None:
        store = getattr(self, "_observations", None)
        if store is None:
            return
        try:
            store.record(self._observation_projection(session, purged=purged))
        except Exception:
            # Observation failure must never turn a completed guest stop into
            # stop_cleanup_pending, or prevent release of its processes/lease.
            store._failure()

    def _observe_orphan(self, path: Path) -> None:
        store = getattr(self, "_observations", None)
        if store is None:
            return
        if not (path / "session.json").is_file():
            return
        try:
            record = json.loads((path / "session.json").read_text())
            if not isinstance(record, dict) or record.get("session_id") != path.name:
                return
            record["purged"] = True
            if record.get("state") in OCCUPIED_STATES:
                record.update(state="unknown", interrupted=True)
            record["serial_bytes"] = (path / "serial.log").stat().st_size if (path / "serial.log").is_file() else 0
            spec = self.specs.get(record.get("device_id"))
            if spec is not None:
                record["display"] = spec.display
            store.record(record)
        except (OSError, ValueError, TypeError):
            # Malformed orphan contents are not a trustworthy display record.
            store._failure()

    def observatory_snapshot(self) -> dict:
        with self._lock:
            sessions = list(self._sessions.values())
        for session in sessions:
            self._observe_session(session)
        result = self._observations.snapshot()
        if not result["status"]["available"]:
            # Keep live devices visible, while explicitly denying complete
            # journal coverage. No stale journal row becomes runtime authority.
            result["active"] = []
            result["recent"] = []
            for session in sessions:
                projection = self._observation_projection(session)
                result["active" if session.state in OCCUPIED_STATES else "recent"].append(projection)
        try:
            queue = self.worker_queue.list_jobs(limit=1)
            jobs = {"available": True, "counts": {**queue["counts"], "running": queue["counts"].get("leased", 0)}, "job_count": queue["job_count"]}
        except (WorkerQueueError, OSError, ValueError):
            jobs = {"available": False, "counts": {}, "job_count": None}
        return {**result, "server_time": iso_now(), "capacity": self.capacity(), "jobs": jobs}

    def observatory_events(self, *, journal_id: str, after: int, limit: int = 200) -> dict:
        try:
            return {**self._observations.events(journal_id=journal_id, after=after, limit=limit), "server_time": iso_now()}
        except ValueError as error:
            raise ServiceError("invalid_observation_cursor", str(error), 400) from error

    def list_sessions(self, include_stopped: bool = True, *, session_owner: str | None = None) -> dict:
        with self._lock:
            sessions = [
                session
                for session in self._sessions.values()
                if (include_stopped or session.state in OCCUPIED_STATES)
                and (session_owner is None or session.matches_session_owner(session_owner))
            ]
        return {"sessions": [session.owner_session_view(session.snapshot(), session_owner) for session in sessions]}

    def delete_session(
        self,
        session_id: str,
        purge: bool = False,
        *,
        retain_flash: bool | None = None,
        session_owner: str | None = None,
    ) -> dict:
        session = self.get_session(session_id, session_owner=session_owner)
        if purge:
            with self._retention().session_deletion(
                session.id, managed=getattr(session, "management_binding", None) is not None,
            ) as decision:
                if decision.protected:
                    raise ServiceError(
                        "retained_preview_history", "retained Preview history cannot be purged", 409,
                        retention_reason=decision.reason,
                    )
        result = session.stop(purge=purge, retain_flash=retain_flash)
        if purge and result["state"] in {"stopped", "failed"}:
            with self._lock:
                self._sessions.pop(session_id, None)
        return result

    def clear_stopped(
        self,
        purge: bool = True,
        *,
        retain_flash: bool | None = None,
        session_owner: str | None = None,
    ) -> dict:
        with self._lock:
            sessions = [
                session
                for session in self._sessions.values()
                if session.state in {"stopped", "failed"}
                and (session_owner is None or session.matches_session_owner(session_owner))
            ]
            known_ids = set(self._sessions)
        protected_sessions = []
        skipped_sessions = []
        cleared_sessions = []
        for session in sessions:
            if purge:
                with self._retention().session_deletion(
                    session.id, managed=getattr(session, "management_binding", None) is not None,
                ) as decision:
                    if decision.protected:
                        target = protected_sessions if decision.reason == "retained_managed_history" else skipped_sessions
                        target.append(session.id)
                        continue
            session.stop(
                purge=purge,
                retain_flash=(
                    True
                    if not purge and retain_flash is None
                    else retain_flash
                ),
            )
            if purge:
                with self._lock:
                    self._sessions.pop(session.id, None)
            cleared_sessions.append(session.id)
        orphaned = []
        orphaned_protected = []
        orphaned_skipped = []
        if purge and session_owner is None:
            sessions_root = self.state_dir / "sessions"
            try:
                candidates = list(sessions_root.iterdir()) if sessions_root.is_dir() else []
            except OSError:
                candidates = []
                orphaned_skipped.append("sessions_scan_unavailable")
            for path in candidates:
                if path.name in known_ids or not path.is_dir():
                    continue
                with self._lock:
                    if path.name in self._sessions:
                        continue
                with self._retention().session_deletion(path.name, orphan=True) as decision:
                    if decision.protected or path.is_symlink():
                        target = orphaned_protected if decision.reason == "retained_managed_history" else orphaned_skipped
                        target.append(path.name)
                        continue
                    try:
                        self._observe_orphan(path)
                        shutil.rmtree(path)
                    except OSError:
                        orphaned_skipped.append(path.name)
                    else:
                        orphaned.append(path.name)
        return {
            "cleared": len(cleared_sessions),
            "orphaned_cleared": len(orphaned),
            "purged": purge,
            "protected_sessions": protected_sessions,
            "skipped_sessions": skipped_sessions,
            "orphaned_protected": orphaned_protected,
            "orphaned_skipped": orphaned_skipped,
        }

    def _preview_live_roots(self) -> RetentionRoots:
        with self._lock:
            sessions = tuple(self._sessions.values())
        roots = RetentionRoots()
        for session in sessions:
            managed = getattr(session, "management_binding", None)
            add_session_roots(roots, {
                **({"session_id": session.id} if managed is not None else {}),
                "firmware_id": getattr(session, "firmware_id", None),
                "firmware_sha256": getattr(session, "firmware_sha", None),
                "source_artifacts": list(getattr(session, "source_artifacts", [])),
                "management_binding": managed,
                "firmware_provenance": getattr(session, "firmware_provenance", None),
            })
        return roots

    def _retention(self) -> PreviewRetention:
        # Some internal adapters construct a lightweight service without __init__.
        # Initialization does not perform disk/DB I/O or initialize Preview workers.
        with self._lock:
            retention = getattr(self, "_preview_retention", None)
            if retention is None:
                retention = self._preview_retention = PreviewRetention(
                    self.state_dir, live_roots=self._preview_live_roots,
                )
        return retention

    def _evidence(self) -> EvidenceStore:
        # Lightweight retention tests construct DeviceService without __init__.
        with self._lock:
            store = getattr(self, "evidence_store", None)
            if store is None:
                store = self.evidence_store = EvidenceStore(
                    self.state_dir / "evidence",
                    retention_seconds=float(
                        os.environ.get(
                            "M5_EVIDENCE_RETENTION_SECONDS",
                            str(DEFAULT_EVIDENCE_RETENTION_SECONDS),
                        )
                    ),
                )
            return store

    def preview_allocation_guard(self):
        return self._retention().allocation()

    def delete_artifact(self, artifact_id: str) -> dict:
        with self._retention().cache_deletion("artifact", artifact_id) as decision:
            if decision.protected:
                raise ServiceError(
                    "retained_preview_artifact", "artifact is protected by retained Preview state", 409,
                    retention_reason=decision.reason,
                )
            return self.artifacts.delete(artifact_id)

    def _ensure_storage_capacity(self, additional_bytes: int = 0) -> None:
        reserve = max(0, self.storage_policy.min_free_bytes)
        required = reserve + max(0, int(additional_bytes))
        usage = shutil.disk_usage(self.state_dir)
        if usage.free < required:
            raise ServiceError(
                "storage_exhausted",
                (
                    f"insufficient free space: {usage.free} bytes available, "
                    f"{required} bytes required including the reserve"
                ),
                507,
                available_bytes=usage.free,
                required_bytes=required,
                reserve_bytes=reserve,
            )

    def storage_stats(self) -> dict:
        with self._lock:
            sessions = list(self._sessions.values())
            active = [
                session for session in sessions if session.state in OCCUPIED_STATES
            ]
            history = [
                session
                for session in sessions
                if session.state in {"stopped", "failed"}
            ]
        sessions_root = self.state_dir / "sessions"
        artifacts_root = self.state_dir / "artifacts"
        firmware_root = self.state_dir / "firmware"
        flash_cache_root = self.state_dir / "flash-cache"
        sessions_bytes = directory_size_bytes(sessions_root)
        artifacts_bytes = directory_size_bytes(artifacts_root)
        firmware_bytes = directory_size_bytes(firmware_root)
        flash_cache_bytes = directory_size_bytes(flash_cache_root)
        disk = shutil.disk_usage(self.state_dir)
        return {
            "bytes": directory_size_bytes(self.state_dir),
            "disk": {
                "total_bytes": disk.total,
                "used_bytes": disk.used,
                "free_bytes": disk.free,
                "reserve_bytes": self.storage_policy.min_free_bytes,
            },
            "sessions": {
                "active": len(active),
                "retained": len(history),
                "directories": len(
                    [path for path in sessions_root.glob("*") if path.is_dir()]
                )
                if sessions_root.is_dir()
                else 0,
                "bytes": sessions_bytes,
                "flash_retained": sum(
                    1
                    for session in sessions
                    if session.virtual_flash is not None
                    and session.virtual_flash.is_file()
                ),
            },
            "artifacts": {
                "entries": len(self.artifacts.list()),
                "bytes": artifacts_bytes,
            },
            "firmware": {
                "entries": len(self.firmware.list()),
                "bytes": firmware_bytes,
            },
            "evidence": self._evidence().stats(),
            "flash_cache": {
                "entries": (
                    len([path for path in flash_cache_root.rglob("*.bin") if path.is_file()])
                    if flash_cache_root.is_dir()
                    else 0
                ),
                "bytes": flash_cache_bytes,
            },
            "policy": self.storage_policy.as_dict(),
            "last_prune_at": (
                datetime.fromtimestamp(
                    self._last_storage_prune_at,
                    timezone.utc,
                ).isoformat()
                if self._last_storage_prune_at is not None
                else None
            ),
            "last_prune": dict(self._last_storage_prune),
        }

    def prune_storage(
        self,
        *,
        include_cache: bool = True,
        now: float | None = None,
    ) -> dict:
        now = time.time() if now is None else float(now)
        policy = self.storage_policy
        with self._lock:
            history = [
                session
                for session in self._sessions.values()
                if session.state in {"stopped", "failed"}
            ]
        rows = []
        protected_sessions = []
        skipped_sessions = []
        protected_bytes = 0
        for session in history:
            with self._retention().session_deletion(
                session.id, managed=getattr(session, "management_binding", None) is not None,
            ) as decision:
                if decision.protected:
                    target = protected_sessions if decision.reason == "retained_managed_history" else skipped_sessions
                    target.append(session.id)
                    protected_bytes += directory_size_bytes(session.dir)
                    continue
            rows.append(
                {
                    "session": session,
                    "sort_at": session.completed_at or session.created_at,
                    "age": _timestamp_age_seconds(
                        session.completed_at or session.created_at,
                        now=now,
                    ),
                    "bytes": directory_size_bytes(session.dir),
                }
            )
        rows.sort(key=lambda row: row["sort_at"])
        selected: list[dict] = []
        selected_ids: set[str] = set()

        def select(row: dict) -> None:
            session_id = row["session"].id
            if session_id not in selected_ids:
                selected.append(row)
                selected_ids.add(session_id)

        if policy.history_ttl_seconds > 0:
            for row in rows:
                if (
                    row["age"] is not None
                    and row["age"] > policy.history_ttl_seconds
                ):
                    select(row)
        remaining = [row for row in rows if row["session"].id not in selected_ids]
        if (
            policy.max_history_sessions > 0
            and len(remaining) + len(protected_sessions) + len(skipped_sessions) > policy.max_history_sessions
        ):
            excess = len(remaining) + len(protected_sessions) + len(skipped_sessions) - policy.max_history_sessions
            for row in remaining[:excess]:
                select(row)
        remaining = [row for row in rows if row["session"].id not in selected_ids]
        retained_bytes = protected_bytes + sum(row["bytes"] for row in remaining)
        if policy.max_history_bytes > 0:
            for row in remaining:
                if retained_bytes <= policy.max_history_bytes:
                    break
                select(row)
                retained_bytes -= row["bytes"]

        removed_sessions = []
        freed_session_bytes = 0
        for row in selected:
            session = row["session"]
            if session.state not in {"stopped", "failed"}:
                continue
            bytes_before = directory_size_bytes(session.dir)
            try:
                self.delete_session(session.id, purge=True)
            except ServiceError as error:
                if error.code != "retained_preview_history":
                    raise
                target = protected_sessions if error.extra.get("retention_reason") == "retained_managed_history" else skipped_sessions
                target.append(session.id)
                continue
            removed_sessions.append(session.id)
            freed_session_bytes += bytes_before

        cache_result = {
            "artifacts_removed": 0,
            "firmware_removed": 0,
            "flash_cache_removed": 0,
            "uploads_removed": 0,
            "freed_bytes": 0,
        }
        if include_cache:
            cache_result = self._prune_firmware_caches(now=now)
        evidence_result = self._evidence().prune(now=now)

        result = {
            "pruned_sessions": len(removed_sessions),
            "session_ids": removed_sessions,
            "protected_sessions": protected_sessions,
            "skipped_sessions": skipped_sessions,
            "freed_session_bytes": freed_session_bytes,
            "cache": cache_result,
            "evidence": evidence_result,
            "freed_bytes": (
                freed_session_bytes
                + cache_result["freed_bytes"]
                + evidence_result["bytes_removed"]
            ),
            "policy": policy.as_dict(),
        }
        self._last_storage_prune_at = now
        self._last_storage_prune = result
        return result

    def _prune_firmware_caches(self, *, now: float) -> dict:
        policy = self.storage_policy
        grace = max(0, policy.cache_grace_seconds)
        retention = self._retention()
        retention_protected = {"firmware": set(), "artifact": set(), "flash": set(), "upload": set()}
        retention_barrier = False

        def delete_cache(kind, identity, delete):
            nonlocal retention_barrier
            with retention.cache_deletion(kind, identity) as decision:
                if decision.protected:
                    retention_protected[kind].add(identity)
                    retention_barrier |= decision.reason == "retention_barrier"
                    return False
                delete()
                return True

        with self._lock:
            sessions = list(self._sessions.values())
        session_firmware_ids = {
            session.firmware_id for session in sessions if session.firmware_id
        }
        session_firmware_shas = {
            session.firmware_sha for session in sessions if session.firmware_sha
        }
        session_artifact_ids = {
            artifact_id
            for session in sessions
            for artifact_id in session.source_artifacts
        }
        cache_roots = (
            self.state_dir / "artifacts",
            self.state_dir / "firmware",
            self.state_dir / "flash-cache",
        )
        cache_bytes_before = sum(
            directory_size_bytes(root) for root in cache_roots
        )
        upload_prune = {"files_removed": 0, "bytes_removed": 0}
        def prune_uploads():
            upload_prune.update(self.artifacts.prune_uploads(now=now, grace_seconds=grace))
        delete_cache("upload", "staging", prune_uploads)

        firmware_records = self.firmware.list()
        kept_firmware = []
        removed_firmware_ids = []
        for record in firmware_records:
            firmware_id = str(record.get("firmware_id") or "")
            latest = max(filter(None, (self.firmware.cache_used_at(firmware_id),
                                       record.get("created_at"))), default=None)
            age = _timestamp_age_seconds(latest, now=now)
            if (
                firmware_id
                and firmware_id not in session_firmware_ids
                and not self.firmware.is_pinned(firmware_id)
                and age is not None
                and age >= grace
            ):
                if delete_cache("firmware", firmware_id, lambda: self.firmware.delete(firmware_id)):
                    removed_firmware_ids.append(firmware_id)
                else:
                    kept_firmware.append(record)
            else:
                kept_firmware.append(record)

        artifacts_kept_by_firmware = set()
        for record in kept_firmware:
            source = record.get("source")
            if not isinstance(source, dict):
                continue
            artifact_id = source.get("artifact_id")
            if isinstance(artifact_id, str):
                artifacts_kept_by_firmware.add(artifact_id)
            for segment in source.get("segments", []):
                if isinstance(segment, dict) and isinstance(
                    segment.get("artifact_id"), str
                ):
                    artifacts_kept_by_firmware.add(segment["artifact_id"])

        kept_firmware_ids = {
            str(record.get("firmware_id"))
            for record in kept_firmware
            if record.get("firmware_id")
        }
        removed_artifacts = []
        for record in self.artifacts.list():
            artifact_id = str(record.get("artifact_id") or "")
            age = _timestamp_age_seconds(record.get("created_at"), now=now)
            if (
                artifact_id
                and artifact_id not in session_artifact_ids
                and artifact_id not in artifacts_kept_by_firmware
                and age is not None
                and age >= grace
            ):
                if delete_cache("artifact", artifact_id, lambda: self.artifacts.delete(artifact_id)):
                    removed_artifacts.append(artifact_id)

        flash_cache_root = self.state_dir / "flash-cache"
        protected_hashes = session_firmware_shas | kept_firmware_ids
        removed_flash_cache = []
        if flash_cache_root.is_dir():
            for path in sorted(flash_cache_root.rglob("*.bin")):
                if path.stem in protected_hashes:
                    continue
                age = max(0.0, now - path.stat().st_mtime)
                if age >= grace:
                    if delete_cache("flash", path.stem, lambda: path.unlink(missing_ok=True)):
                        removed_flash_cache.append(path)
            for directory in sorted(
                [path for path in flash_cache_root.rglob("*") if path.is_dir()],
                key=lambda path: len(path.parts),
                reverse=True,
            ):
                try:
                    delete_cache("upload", "empty-directory", directory.rmdir)
                except OSError:
                    pass

        cache_bytes_after = sum(
            directory_size_bytes(root) for root in cache_roots
        )
        if policy.max_cache_bytes > 0 and cache_bytes_after > policy.max_cache_bytes:
            eviction_grace = min(grace, 60)
            for record in sorted(
                self.firmware.list(),
                key=lambda item: max(filter(None, (
                    self.firmware.cache_used_at(str(item.get("firmware_id") or "")),
                    item.get("created_at")))),
            ):
                if cache_bytes_after <= policy.max_cache_bytes:
                    break
                firmware_id = str(record.get("firmware_id") or "")
                latest = max(filter(None, (self.firmware.cache_used_at(firmware_id),
                                           record.get("created_at"))), default=None)
                age = _timestamp_age_seconds(latest, now=now)
                if (
                    not firmware_id
                    or firmware_id in session_firmware_ids
                    or self.firmware.is_pinned(firmware_id)
                    or (age is not None and age < eviction_grace)
                ):
                    continue
                if not delete_cache("firmware", firmware_id, lambda: self.firmware.delete(firmware_id)):
                    continue
                removed_firmware_ids.append(firmware_id)
                for cached in flash_cache_root.rglob(f"{firmware_id}.bin"):
                    if delete_cache("flash", cached.stem, lambda: cached.unlink(missing_ok=True)):
                        removed_flash_cache.append(cached)
                cache_bytes_after = sum(
                    directory_size_bytes(root) for root in cache_roots
                )

            protected_artifacts = set(session_artifact_ids)
            for record in self.firmware.list():
                source = record.get("source")
                if not isinstance(source, dict):
                    continue
                artifact_id = source.get("artifact_id")
                if isinstance(artifact_id, str):
                    protected_artifacts.add(artifact_id)
                for segment in source.get("segments", []):
                    if isinstance(segment, dict) and isinstance(
                        segment.get("artifact_id"), str
                    ):
                        protected_artifacts.add(segment["artifact_id"])
            for record in sorted(
                self.artifacts.list(),
                key=lambda item: item.get("created_at", ""),
            ):
                if cache_bytes_after <= policy.max_cache_bytes:
                    break
                artifact_id = str(record.get("artifact_id") or "")
                age = _timestamp_age_seconds(record.get("created_at"), now=now)
                if (
                    not artifact_id
                    or artifact_id in protected_artifacts
                    or (age is not None and age < eviction_grace)
                ):
                    continue
                if not delete_cache("artifact", artifact_id, lambda: self.artifacts.delete(artifact_id)):
                    continue
                removed_artifacts.append(artifact_id)
                cache_bytes_after = sum(
                    directory_size_bytes(root) for root in cache_roots
                )

            cached_files = sorted(
                [
                    path
                    for path in flash_cache_root.rglob("*.bin")
                    if path.stem not in session_firmware_shas
                    and path.stem not in protected_hashes
                ],
                key=lambda path: path.stat().st_mtime,
            )
            for path in cached_files:
                if cache_bytes_after <= policy.max_cache_bytes:
                    break
                age = max(0.0, now - path.stat().st_mtime)
                if age < eviction_grace:
                    continue
                if not delete_cache("flash", path.stem, lambda: path.unlink(missing_ok=True)):
                    continue
                removed_flash_cache.append(path)
                cache_bytes_after = sum(
                    directory_size_bytes(root) for root in cache_roots
                )

        cache_bytes_after = sum(
            directory_size_bytes(root) for root in cache_roots
        )
        return {
            "artifacts_removed": len(removed_artifacts),
            "firmware_removed": len(removed_firmware_ids),
            "flash_cache_removed": len(removed_flash_cache),
            "uploads_removed": upload_prune["files_removed"],
            "freed_bytes": max(0, cache_bytes_before - cache_bytes_after),
            "retention_barrier": retention_barrier,
            "protected": {kind: sorted(values) for kind, values in retention_protected.items()},
        }

    def session_events(self, session_id: str) -> dict:
        session = self.get_session(session_id)
        return {
            "session_id": session.id,
            "events": session.visible_events(),
        }

    def capacity(self) -> dict:
        with self._lock:
            active = [
                session for session in self._sessions.values()
                if session.state in OCCUPIED_STATES
            ]
            by_device: dict[str, int] = {}
            for session in active:
                by_device[session.spec.id] = by_device.get(session.spec.id, 0) + 1
        worker = self._worker_summary()
        runtime_acl = getattr(self, "runtime_acl", None)
        return {
            "max_sessions": self.max_sessions,
            "active_sessions": len(active),
            "available_sessions": (
                max(0, self.max_sessions - len(active))
                if worker["accepting_leases"]
                else 0
            ),
            "max_per_device": self.max_per_device,
            "by_device": by_device,
            "worker": worker,
            "runtime_acl": (
                runtime_acl.policy_summary()
                if runtime_acl is not None
                else RuntimeACL.unconfigured().policy_summary()
            ),
            "modes": {
                "esp32sim": "enabled",
                "tab5": "enabled-partial",
                "flash": "session-local copy + exact artifact",
            },
        }

    def _worker_summary(self) -> dict:
        snapshot = self.worker_status()
        return {
            key: snapshot.get(key)
            for key in (
                "worker_id",
                "instance_id",
                "generation",
                "state",
                "pid",
                "started_at",
                "heartbeat_at",
                "heartbeat_age_seconds",
                "stale",
                "accepting_leases",
                "active_lease_count",
                "active_lease_ids",
                "drained_at",
            )
        }

    def worker_status(self) -> dict:
        try:
            snapshot = self.worker.snapshot()
            if self.api_tokens:
                # Advertise the implemented protocol during journal failures as
                # well so upstream Reviewers cannot fall back to ordinary creates.
                snapshot["session_create_recovery"] = REVIEW_CREATE_PROTOCOL
            return snapshot
        except WorkerRegistryError as error:
            raise ServiceError(
                error.code,
                error.message,
                error.status,
            ) from error

    def drain_worker(self) -> dict:
        try:
            worker = self.worker.drain()
        except WorkerRegistryError as error:
            raise ServiceError(
                error.code,
                error.message,
                error.status,
            ) from error
        with self._lock:
            active = [
                {
                    "session_id": session.id,
                    "device_id": session.spec.id,
                    "state": session.state,
                    "expires_at": datetime.fromtimestamp(
                        session.expires_at,
                        timezone.utc,
                    ).isoformat(),
                }
                for session in self._sessions.values()
                if session.state in OCCUPIED_STATES
            ]
        return {"worker": worker, "active_sessions": active}

    def resume_worker(self) -> dict:
        try:
            return {"worker": self.worker.resume()}
        except WorkerRegistryError as error:
            raise ServiceError(
                error.code,
                error.message,
                error.status,
            ) from error

    def list_remote_workers(self) -> dict:
        return self.worker_directory.list_workers()

    def verify_worker_request(
        self,
        headers: Any,
        method: str,
        path: str,
        body: bytes,
    ) -> dict:
        try:
            return self.worker_auth.verify(headers, method, path, body)
        except WorkerAuthError as error:
            raise ServiceError(
                error.code,
                error.message,
                error.status,
            ) from error

    def set_api_token(self, token: str | None) -> None:
        self.set_api_tokens(token)

    def set_api_tokens(
        self,
        token: str | None,
        previous_token: str | None = None,
    ) -> None:
        with self._lock:
            self.api_token = token or None
            self.previous_api_token = previous_token or None
            self.api_tokens = tuple(
                dict.fromkeys(
                    value
                    for value in (self.api_token, self.previous_api_token)
                    if value
                )
            )
            self.worker_auth = WorkerAuthVerifier(
                self.api_token,
                previous_master_token=self.previous_api_token,
            )

    def register_remote_worker(self, payload: dict) -> dict:
        try:
            return {
                "worker": self.worker_directory.register(payload)
            }
        except WorkerDirectoryError as error:
            raise ServiceError(
                error.code,
                error.message,
                error.status,
            ) from error

    def heartbeat_remote_worker(
        self,
        worker_id: str,
        payload: dict,
    ) -> dict:
        try:
            return {
                "worker": self.worker_directory.heartbeat(
                    worker_id, payload
                )
            }
        except WorkerDirectoryError as error:
            raise ServiceError(
                error.code,
                error.message,
                error.status,
            ) from error

    def drain_remote_worker(
        self,
        worker_id: str,
        payload: dict,
    ) -> dict:
        try:
            return {
                "worker": self.worker_directory.drain(
                    worker_id, payload
                )
            }
        except WorkerDirectoryError as error:
            raise ServiceError(
                error.code,
                error.message,
                error.status,
            ) from error

    def stop_remote_worker(
        self,
        worker_id: str,
        payload: dict,
    ) -> dict:
        try:
            return {
                "worker": self.worker_directory.stop(
                    worker_id, payload
                )
            }
        except WorkerDirectoryError as error:
            raise ServiceError(
                error.code,
                error.message,
                error.status,
            ) from error

    def record_remote_worker_result(
        self,
        worker_id: str,
        payload: dict,
    ) -> dict:
        try:
            return {
                "result": self.worker_directory.record_result(
                    worker_id, payload
                )
            }
        except WorkerDirectoryError as error:
            raise ServiceError(
                error.code,
                error.message,
                error.status,
            ) from error

    def list_remote_jobs(
        self,
        *,
        status: str | None = None,
        limit: int = 100,
    ) -> dict:
        try:
            return self.worker_queue.list_jobs(
                status=status,
                limit=limit,
            )
        except WorkerQueueError as error:
            raise ServiceError(
                error.code,
                error.message,
                error.status,
            ) from error

    def submit_remote_job(self, payload: dict) -> dict:
        try:
            return {"job": self.worker_queue.submit(payload)}
        except WorkerQueueError as error:
            raise ServiceError(
                error.code,
                error.message,
                error.status,
            ) from error

    def get_remote_job(self, job_id: str) -> dict:
        try:
            return {"job": self.worker_queue.get_job(job_id)}
        except WorkerQueueError as error:
            raise ServiceError(
                error.code,
                error.message,
                error.status,
            ) from error

    def store_remote_evidence(
        self,
        *,
        job_id: str,
        lease_id: str,
        identity: dict[str, Any],
        data: bytes,
        content_type: str,
    ) -> dict:
        try:
            ownership = self.worker_queue.validate_lease(
                job_id,
                {
                    **identity,
                    "lease_id": lease_id,
                },
            )
            record = self._evidence().put(
                job_id=job_id,
                lease_id=ownership["lease_id"],
                identity=ownership["worker"],
                data=data,
                content_type=content_type,
            )
            return {"evidence": record}
        except WorkerQueueError as error:
            raise ServiceError(
                error.code,
                error.message,
                error.status,
            ) from error
        except EvidenceStoreError as error:
            raise ServiceError(
                error.code,
                error.message,
                error.status,
                **error.details,
            ) from error

    def get_remote_evidence(self, evidence_id: str) -> dict:
        try:
            return {"evidence": self._evidence().get(evidence_id)}
        except EvidenceStoreError as error:
            raise ServiceError(
                error.code,
                error.message,
                error.status,
                **error.details,
            ) from error

    def get_remote_evidence_content(
        self,
        evidence_id: str,
    ) -> tuple[bytes, dict]:
        try:
            return self._evidence().content(evidence_id)
        except EvidenceStoreError as error:
            raise ServiceError(
                error.code,
                error.message,
                error.status,
                **error.details,
            ) from error

    def delete_remote_evidence(self, evidence_id: str) -> dict:
        try:
            return self._evidence().delete(evidence_id)
        except EvidenceStoreError as error:
            raise ServiceError(
                error.code,
                error.message,
                error.status,
                **error.details,
            ) from error

    def claim_remote_job(self, payload: dict) -> dict:
        try:
            workers = self.worker_directory.list_workers()["workers"]
            return {
                "job": self.worker_queue.claim(payload, workers)
            }
        except WorkerQueueError as error:
            raise ServiceError(
                error.code,
                error.message,
                error.status,
            ) from error

    def heartbeat_remote_job(
        self,
        job_id: str,
        payload: dict,
    ) -> dict:
        try:
            return {
                "job": self.worker_queue.heartbeat(job_id, payload)
            }
        except WorkerQueueError as error:
            raise ServiceError(
                error.code,
                error.message,
                error.status,
            ) from error

    def record_remote_job_result(
        self,
        job_id: str,
        payload: dict,
    ) -> dict:
        try:
            evidence_id = payload.get("evidence_id")
            evidence_sha256 = payload.get("evidence_sha256")
            if isinstance(evidence_id, str):
                if not isinstance(evidence_sha256, str):
                    raise EvidenceStoreError(
                        "invalid_job_result",
                        "evidence_id requires evidence_sha256",
                    )
                ownership = self.worker_queue.validate_lease(
                    job_id,
                    payload,
                )
                evidence = self._evidence().require_for_result(
                    job_id=job_id,
                    lease_id=ownership["lease_id"],
                    identity=ownership["worker"],
                    evidence_sha256=evidence_sha256,
                )
                if evidence.get("evidence_id") != evidence_id:
                    raise EvidenceStoreError(
                        "evidence_id_mismatch",
                        "job result evidence_id does not match its lease",
                        409,
                    )
            return {
                "job": self.worker_queue.result(job_id, payload)
            }
        except WorkerQueueError as error:
            raise ServiceError(
                error.code,
                error.message,
                error.status,
            ) from error
        except EvidenceStoreError as error:
            raise ServiceError(
                error.code,
                error.message,
                error.status,
                **error.details,
            ) from error

    def cancel_remote_job(
        self,
        job_id: str,
        payload: dict,
    ) -> dict:
        try:
            return {
                "job": self.worker_queue.cancel(job_id, payload)
            }
        except WorkerQueueError as error:
            raise ServiceError(
                error.code,
                error.message,
                error.status,
            ) from error

    def _janitor_loop(self) -> None:
        last_storage_prune = 0.0
        while not self._stop.wait(2):
            now = time.time()
            with self._lock:
                sessions = list(self._sessions.values())
            # No service-wide lock while process/companion teardown or a
            # bounded pending-stop retry may wait on a session transaction.
            for session in sessions:
                if session._purged_snapshot is not None:
                    with self._lock:
                        if self._sessions.get(session.id) is session:
                            self._sessions.pop(session.id, None)
                    continue
                try:
                    session._observe_guest_poweroff()
                    if session.state in ACTIVE_STATES and session._proc is not None and session._proc.poll() is not None:
                        session._handle_process_exit(session._proc.returncode)
                    elif (
                        session.state in ACTIVE_STATES
                        and session._reattached_process
                        and not session._process_identity_matches()
                    ):
                        session._handle_process_exit(
                            None,
                            reason=(
                                "re-attached QEMU process disappeared "
                                "or changed identity"
                            ),
                        )
                    if session._stop_event.is_set() and not session._stop_complete.is_set():
                        session.stop()
                    elif session.state in ACTIVE_STATES and session.expires_at <= now:
                        session.stop(retain_flash=False)
                except Exception:
                    pass
            try:
                self.worker_queue.reconcile(
                    self.worker_directory.list_workers()["workers"]
                )
            except Exception:
                pass
            if (
                now - last_storage_prune
                >= self.storage_policy.prune_interval_seconds
            ):
                last_storage_prune = now
                try:
                    self.prune_storage()
                except Exception:
                    pass

    def _close_state(self) -> None:
        self.worker.close()
        observations = getattr(self, "_observations", None)
        if observations is not None:
            observations.close()
        state_dir_lock = getattr(self, "_state_dir_lock", None)
        if state_dir_lock is not None:
            state_dir_lock.close()
        self._worker_closed = True

    def _finish_shutdown(self, sessions: list[DeviceSession]) -> None:
        # Cache pruning can already be in flight when _stop is set. Keep the
        # registry ownership until the old janitor can no longer mutate state.
        self._janitor.join()
        pending = list(sessions)
        while pending or self.worker.snapshot().get("active_lease_count", 0):
            remaining = []
            for session in pending:
                try:
                    result = session.stop()
                    if result.get("stop_pending") or session._worker_lease_active:
                        remaining.append(session)
                except Exception:
                    remaining.append(session)
            pending = remaining
            if pending or self.worker.snapshot().get("active_lease_count", 0):
                time.sleep(0.05)
        with self._shutdown_lock:
            if not self._worker_closed:
                self._close_state()

    def close_all(self) -> dict:
        self._stop.set()
        control_lock = getattr(self, "_preview_control_lock", None)
        if control_lock is not None:
            with control_lock:
                control = self._preview_control
            if control is not None:
                control.shutdown()
        if not self.worker.started:
            # A crash/restart handoff may already have released this registry
            # lock. Do not mutate resources or records adopted by its successor.
            return {"state": "ownership_released", "pending_sessions": []}
        if self._janitor is not threading.current_thread():
            self._janitor.join(timeout=SESSION_STOP_WAIT_SECONDS)
        with self._lock:
            sessions = list(self._sessions.values())
        pending = []
        for session in sessions:
            try:
                result = session.stop(
                    retain_flash=True if session.state in {"stopped", "failed"} else None,
                )
                if result.get("stop_pending") or session._worker_lease_active:
                    pending.append(session)
            except Exception:
                pending.append(session)
        with self._shutdown_lock:
            if not pending and not self._janitor.is_alive() and not self.worker.snapshot().get("active_lease_count", 0):
                if not self._worker_closed:
                    self._close_state()
                return {"state": "stopped", "pending_sessions": []}
            if self._shutdown_thread is None:
                # Interpreter shutdown must wait for the transaction owner.
                # Keep the worker registry lock/heartbeat until cleanup is real.
                self.worker.drain()
                self._shutdown_thread = threading.Thread(
                    target=self._finish_shutdown,
                    args=(pending,),
                    name="m5-service-shutdown",
                    daemon=False,
                )
                self._shutdown_thread.start()
        return {"state": "draining", "pending_sessions": [s.id for s in pending]}


def _padded(data: bytes, size: int) -> bytes:
    if len(data) > size:
        raise ServiceError(
            "firmware_too_large",
            f"firmware is {len(data)} bytes; flash is {size}",
            413,
        )
    return data + b"\xff" * (size - len(data))


def validate_complete_flash_image(
    data: bytes,
    *,
    flash_size: int,
    firmware_sha: str,
    expected_chip_id_value: int | None,
    partition_offset: int = PARTITION_TABLE_OFFSET,
) -> dict:
    """Validate a complete flash image without rewriting it.

    The qemu radio lanes accept images that are already merged for direct use
    as an MTD drive. They must not invoke esptool or silently pad a partial
    image: doing either would make the resulting boot behavior differ from the
    exact bytes the caller submitted.
    """

    if len(data) != flash_size:
        raise ServiceError(
            "complete_flash_image_required",
            f"qemu radio requires a complete {flash_size}-byte flash image; "
            f"received {len(data)} bytes",
            400,
        )
    actual_sha = hashlib.sha256(data).hexdigest()
    if actual_sha != firmware_sha:
        raise ServiceError(
            "firmware_sha256_mismatch",
            "firmware bytes do not match the expected SHA256",
            409,
        )

    bootloader = find_flash_bootloader(data, expected_chip_id_value)
    bootloader_offset = bootloader["offset"]
    if not bootloader["valid"]:
        raise ServiceError(
            "direct_flash_layout_invalid",
            "bootloader image is invalid: "
            + "; ".join(bootloader.get("errors", [])),
            422,
        )
    if (
        expected_chip_id_value is not None
        and bootloader.get("chip_id") != expected_chip_id_value
    ):
        raise ServiceError(
            "firmware_chip_mismatch",
            f"bootloader chip {bootloader.get('chip')} does not match "
            f"expected chip id 0x{expected_chip_id_value:04x}",
            422,
        )

    offset_error = bootloader_offset_error(bootloader)
    if offset_error:
        raise ServiceError("bootloader_offset_mismatch", offset_error, 422)

    partition_table = parse_partition_table(data, partition_offset)
    if not partition_table["valid"]:
        raise ServiceError(
            "direct_flash_layout_invalid",
            "partition table is invalid: "
            + "; ".join(partition_table.get("errors", [])),
            422,
        )
    app_images = []
    erased_app_partitions = []
    for partition in partition_table["partitions"]:
        if partition["type"] != 0:
            continue
        image = analyze_esp_image(data, partition["offset"])
        if not image["valid"]:
            slot = data[
                partition["offset"] : partition["offset"] + partition["size"]
            ]
            if (
                0x10 <= partition["subtype"] <= 0x1F
                and slot
                and all(value == 0xFF for value in slot)
            ):
                erased_app_partitions.append(
                    {
                        "label": partition["label"],
                        "offset": partition["offset"],
                        "size": partition["size"],
                    }
                )
                continue
            raise ServiceError(
                "direct_flash_layout_invalid",
                f"app partition {partition['label']!r} is invalid: "
                + "; ".join(image.get("errors", [])),
                422,
            )
        if (
            expected_chip_id_value is not None
            and image.get("chip_id") != expected_chip_id_value
        ):
            raise ServiceError(
                "firmware_chip_mismatch",
                f"app partition {partition['label']!r} chip "
                f"{image.get('chip')} does not match expected chip id "
                f"0x{expected_chip_id_value:04x}",
                422,
            )
        app_images.append(
            {
                "label": partition["label"],
                "offset": partition["offset"],
                "size": partition["size"],
                "chip": image.get("chip"),
            }
        )
    if not app_images:
        raise ServiceError(
            "direct_flash_layout_invalid",
            "partition table contains no valid app image",
            422,
        )
    return {
        "transport": "direct-complete-flash-image",
        "verified": True,
        "flash_size": flash_size,
        "firmware_sha256": actual_sha,
        "bootloader_offset": bootloader_offset,
        "bootloader_chip": bootloader.get("chip"),
        "app_partitions": app_images,
        "erased_app_partitions": erased_app_partitions,
    }


def _public_flash_info(info: dict) -> dict:
    return {
        key: value
        for key, value in info.items()
        if key not in {"image", "virtual_flash", "qemu", "rom_dir"}
    }
