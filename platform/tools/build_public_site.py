#!/usr/bin/env python3
"""Export the public workbench as a deterministic GitHub Pages artifact.

This does not publish, start a service, fetch firmware, or package native QEMU.
Only reviewed browser assets and public device/Unit metadata enter the export.
"""
from __future__ import annotations

import argparse
import gzip
import hashlib
import json
from pathlib import Path, PureWindowsPath
import re
import shutil
import tempfile
from urllib.parse import urlsplit, urlunsplit


ROOT = Path(__file__).resolve().parents[2]
TEXT_SUFFIXES = {".js", ".mjs", ".css", ".html", ".json", ".txt", ".md", ".svg"}
ASSET_SUFFIXES = TEXT_SUFFIXES | {".png", ".webp", ".jpg", ".jpeg", ".avif", ".gif", ".woff", ".woff2"}
MANIFEST_NAME = "public-site-manifest.json"
MANIFEST_KIND = "m5stack-public-site"
PREFIX_PATH = re.compile(r"(?<=[\"'`(])/(platform|devices|data)/")
QEMU_SD_MEDIA_DEVICES = {"cores3", "cardputer-adv"}
QEMU_SD_MEDIA_MAX_BYTES = 64 * 1024 * 1024


def normalize_base_path(value: str) -> str:
    if not isinstance(value, str) or not value.startswith("/"):
        raise ValueError("base path must start with /")
    value = value.rstrip("/") + "/"
    if not re.fullmatch(r"/(?:[A-Za-z0-9._~-]+/)*", value):
        raise ValueError("base path must be a URL path such as /m5stack-esp-emulator/")
    if any(part in {".", ".."} for part in value.split("/")):
        raise ValueError("base path cannot contain dot segments")
    return value


def normalize_service_url(value: str) -> str:
    if not value:
        return ""
    if any(ord(character) < 32 for character in value) or "\\" in value:
        raise ValueError("service URL contains invalid characters")
    parsed = urlsplit(value)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("public service URL must use HTTPS without credentials")
    if parsed.query or parsed.fragment:
        raise ValueError("public service URL cannot contain query parameters or a fragment")
    path = parsed.path.rstrip("/")
    if path.endswith("/api/v1"):
        path = path[:-7]
    return urlunsplit((parsed.scheme, parsed.netloc, path, "", ""))


def encode_json(value: object) -> bytes:
    return (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")


def rewrite_paths(content: bytes, base_path: str) -> bytes:
    text = content.decode("utf-8")
    return PREFIX_PATH.sub(lambda match: base_path + match.group(1) + "/", text).encode("utf-8")


def export_sources(root: Path) -> dict[str, Path]:
    files: dict[str, Path] = {}
    web = root / "platform/web"
    for path in sorted(web.rglob("*")):
        # The Device Service observatory consumes local lifecycle APIs. It is
        # deliberately absent from the separately hosted browser workbench.
        if path.relative_to(web).parts[0].startswith("observatory"):
            continue
        if path.is_symlink():
            raise ValueError(f"browser asset cannot be a symlink: {path.relative_to(root)}")
        if not path.is_file() or any(part.startswith(".") or part == "node_modules" for part in path.relative_to(web).parts):
            continue
        if path.suffix.lower() in ASSET_SUFFIXES or path.name in {"LICENSE", "NOTICE"}:
            files[path.relative_to(root).as_posix()] = path
    for path in sorted((root / "devices").rglob("device.json")):
        if path.is_symlink():
            raise ValueError("device manifest cannot be a symlink")
        files[path.relative_to(root).as_posix()] = path
    for name in ("devices/catalog.json", "platform/units/catalog.json",
                 "platform/units/host-ports.json", "platform/units/runtime-profiles.json"):
        files[name] = root / name
    # Existing pinned runtime, preserved for diagnostic consumers only. There is
    # deliberately no board-WASM capability assertion or bundled firmware here.
    for name in ("esp_emu.js", "esp_emu_bg.wasm", "LICENSE"):
        path = root / "platform/runtime/wasm" / name
        if path.is_file():
            files[path.relative_to(root).as_posix()] = path
    for name, path in files.items():
        if path.is_symlink() or not path.is_file():
            raise ValueError(f"required public asset is missing or a symlink: {name}")
    if "platform/web/index.html" not in files:
        raise ValueError("public workbench entry point is missing")
    return files


def browser_runtime_files(directory: Path, *, allow_diagnostic: bool = False) -> tuple[dict, dict[str, bytes]]:
    from bootstrap_browser_runtime import (SOURCE_COMMIT, SOURCE_PROFILES, LEGACY_SOURCE_COMMIT,
                                           LEGACY_PROFILES, ROM_SHA256, DIAGNOSTIC_WASM_SHA256,
                                           EXTRA_ROMS, ROM_LOCK, S3_ROM)
    directory = directory.resolve()
    manifest = json.loads((directory / "runtime.json").read_text())
    commit = manifest.get("source", {}).get("commit")
    profiles = {SOURCE_COMMIT: SOURCE_PROFILES, LEGACY_SOURCE_COMMIT: LEGACY_PROFILES}.get(commit)
    if manifest.get("schema_version") != 1 or profiles is None:
        raise ValueError("browser runtime source does not match the reviewed commit")
    kind = manifest.get("build", {}).get("kind")
    diagnostic = (allow_diagnostic and commit == LEGACY_SOURCE_COMMIT and kind == "downloaded-diagnostic"
                  and manifest.get("wasm", {}).get("sha256") == DIAGNOSTIC_WASM_SHA256)
    if kind != "source-build" and not diagnostic:
        raise ValueError("public export requires a source build; diagnostic export needs explicit opt-in")
    if manifest.get("profiles") != profiles or manifest.get("rom", {}).get("sha256") != ROM_SHA256:
        raise ValueError("browser runtime board profiles or S3 ROM do not match")
    extra = manifest.get("extra_roms", {})
    expected = EXTRA_ROMS if commit == SOURCE_COMMIT else {}
    if extra.keys() != expected.keys() or any(extra[chip].get("sha256") != ROM_LOCK[name] for chip, name in expected.items()):
        raise ValueError("browser runtime additional ROMs do not match")
    files = {"runtime.json": encode_json(manifest)}
    assets = [(manifest["wasm"], "esp32sim.wasm"), (manifest["rom"], S3_ROM),
              *((extra[chip], name) for chip, name in expected.items())]
    for row, name in assets:
        if row.get("path") != name or (directory / name).is_symlink():
            raise ValueError("browser runtime path is invalid")
        data = (directory / name).read_bytes()
        if len(data) != row.get("bytes") or hashlib.sha256(data).hexdigest() != row.get("sha256"):
            raise ValueError("browser runtime asset SHA-256 or size mismatch")
        files[name] = data
    if not files["esp32sim.wasm"].startswith(b"\0asm\x01\0\0\0"):
        raise ValueError("browser runtime is not a WebAssembly module")
    for name in ("LICENSE", "ROM_LICENSE", "NOTICE"):
        if (directory / name).is_file():
            files[name] = (directory / name).read_bytes()
    return manifest, files


def qemu_runtime_files(directory: Path, *, allow_diagnostic: bool = False, target: str = "xtensa-softmmu") -> tuple[dict, dict[str, bytes]]:
    from bootstrap_qemu_browser_runtime import runtime_files
    return runtime_files(directory, allow_incremental=allow_diagnostic, target=target)


def qemu_site_profiles(root: Path, runtime_manifest: dict, candidates: tuple[str, ...] = (), *,
                       c61_manifest: dict | None = None) -> tuple[dict, dict]:
    """Export only individually admitted boards, or explicit preview candidates.

    The engine manifest describes compiled availability. It is deliberately
    insufficient to turn every machine into a public browser capability.
    """
    registry = json.loads((root / "platform/web/qemu-browser-profiles.json").read_text(encoding="utf-8"))
    if (registry.get("schema_version") != 1 or registry.get("engine") != "qemu-wasm"
            or registry.get("target") != "xtensa-softmmu"
            or registry.get("source", {}).get("commit") != runtime_manifest.get("source", {}).get("commit")):
        raise ValueError("QEMU browser profile source/target mismatch")
    rows = registry.get("profiles", [])
    by_id = {row["deviceId"]: row for row in rows}
    if len(by_id) != len(rows) or len(set(candidates)) != len(candidates):
        raise ValueError("duplicate QEMU browser profile")
    available = {
        "xtensa-softmmu": set(runtime_manifest.get("compiled_profiles", runtime_manifest.get("profiles", []))),
        "riscv32-softmmu": set(c61_manifest["compiled_profiles"]) if c61_manifest else set(),
    }
    for device_id in candidates:
        if device_id not in by_id or by_id[device_id].get("admission") != "candidate":
            raise ValueError("unknown or non-candidate QEMU preview profile")
        if device_id not in available.get(by_id[device_id]["target"], ()):
            raise ValueError("QEMU preview profile is not available in this runtime")
    selected = [row for row in rows if (row.get("admission") == "public"
                and row["deviceId"] in available.get(row["target"], ()))
                or row["deviceId"] in candidates]
    registry["profiles"] = selected
    browser = {"schema_version": 1, "scope": "C/QEMU per-board browser admission; native coverage is not inherited",
               "source": registry["source"], "devices": []}
    for row in selected:
        browser["devices"].append({"id": row["deviceId"], "browser": {
            "board": row["board"], "status": "experimental" if row["admission"] == "public" else "candidate",
            "description": f"C/QEMU / {row['deviceId']} / vm-div{row['clockDivisor']}"
                           + (f" / {row['accelerator']['kind']} shift{row['accelerator']['icountShift']}" if row.get("accelerator") else ""),
            "limitations": row["limitations"], "reference": {
                "name": row["reference"]["name"], "url": row["reference"]["url"],
                "sha256": row["reference"]["sha256"],
            },
        }})
    return registry, browser


def stage_qemu_sd_media(directory: Path, runtime_directory: Path, registry: dict) -> list[dict]:
    """Stage content-addressed media for exact publicly admitted firmware inputs."""
    def unique_fields(pairs: list[tuple[str, object]]) -> dict:
        fields = dict(pairs)
        if len(fields) != len(pairs):
            raise ValueError("duplicate JSON field in QEMU SD media manifest")
        return fields

    manifest_path = directory / "manifest.json"
    if directory.is_symlink() or manifest_path.is_symlink():
        raise ValueError("QEMU SD media directory and manifest cannot be symlinks")
    if not directory.is_dir() or not manifest_path.is_file():
        raise ValueError("QEMU SD media requires a directory with manifest.json")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
    if (not isinstance(manifest, dict) or set(manifest) != {"schema_version", "examples"}
            or type(manifest["schema_version"]) is not int or manifest["schema_version"] != 1
            or not isinstance(manifest["examples"], list) or not manifest["examples"]):
        raise ValueError("invalid QEMU SD media manifest or empty examples")
    admitted = {row["deviceId"] for row in registry["profiles"] if row["admission"] == "public"}
    staged = {}
    bindings = {}
    output = runtime_directory / "sd-media"
    output.mkdir()
    for example in manifest["examples"]:
        if (not isinstance(example, dict)
                or set(example) != {"device", "firmware_sha256", "image", "bytes", "sha256"}):
            raise ValueError("invalid QEMU SD media example fields")
        device, firmware_sha, image, size, raw_sha = (
            example[field] for field in ("device", "firmware_sha256", "image", "bytes", "sha256")
        )
        if not isinstance(device, str) or device not in QEMU_SD_MEDIA_DEVICES or device not in admitted:
            raise ValueError("QEMU SD media example device must be publicly admitted")
        if any(not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)
               for digest in (firmware_sha, raw_sha)):
            raise ValueError("invalid QEMU SD media SHA-256")
        if (not isinstance(image, str) or not image.endswith(".img") or len(image) <= 4
                or Path(image).name != image or PureWindowsPath(image).name != image
                or any(ord(character) < 32 for character in image)):
            raise ValueError("QEMU SD media image must be a bare .img filename")
        if type(size) is not int or not 512 <= size <= QEMU_SD_MEDIA_MAX_BYTES or size % 512:
            raise ValueError("QEMU SD media size must be a multiple of 512 bytes, up to 64 MiB")
        binding = (device, firmware_sha)
        if binding in bindings:
            raise ValueError("duplicate device and firmware binding in QEMU SD media manifest")
        source = directory / image
        if source.is_symlink() or not source.is_file():
            raise ValueError("QEMU SD media image is missing or a symlink")
        with source.open("rb") as handle:
            raw = handle.read(size + 1)
        if len(raw) != size or hashlib.sha256(raw).hexdigest() != raw_sha:
            raise ValueError("QEMU SD media image SHA-256 or size mismatch")
        if raw_sha not in staged:
            target = output / f"{raw_sha}.img.gz"
            with target.open("wb") as handle, gzip.GzipFile(
                filename="", mode="wb", fileobj=handle, mtime=0
            ) as writer:
                writer.write(raw)
            compressed_size = target.stat().st_size
            if compressed_size > QEMU_SD_MEDIA_MAX_BYTES:
                raise ValueError("QEMU SD media gzip exceeds the 64 MiB browser asset limit")
            with target.open("rb") as handle:
                staged[raw_sha] = {
                    "gzip_bytes": compressed_size,
                    "gzip_sha256": hashlib.file_digest(handle, "sha256").hexdigest(),
                }
        bindings[binding] = {
            "device": device, "firmware_sha256": firmware_sha, "bytes": size, "sha256": raw_sha,
            **staged[raw_sha],
        }
    return [bindings[key] for key in sorted(bindings)]


def stage_uiflow_workbench_examples(root: Path, output: Path, workbench: dict,
                                  selected_devices: set[str]) -> None:
    if "examples" not in workbench:
        return
    examples = workbench["examples"]
    if not isinstance(examples, list) or len(examples) > 1:
        raise ValueError("invalid UIFlow workbench examples")
    if not examples:
        return
    example = examples[0]
    source = Path("tests/browser-qemu/uiflow_workbench/cores3_display_example.py")
    if (not isinstance(example, dict) or example.get("id") != "cores3-display"
            or example.get("deviceId") != "cores3" or example.get("version") != "2.5.5"):
        raise ValueError("unknown UIFlow workbench example")
    identity = example.get("source")
    if (not isinstance(identity, dict) or set(identity) != {"path", "bytes", "sha256"}
            or identity["path"] != source.as_posix() or type(identity["bytes"]) is not int
            or not isinstance(identity["sha256"], str)
            or not re.fullmatch(r"[0-9a-f]{64}", identity["sha256"])):
        raise ValueError("invalid UIFlow workbench example source")
    if example["deviceId"] not in selected_devices:
        workbench["examples"] = []
        return
    source_file = root / source
    if source_file.resolve() != source_file or not source_file.is_file():
        raise ValueError("UIFlow workbench example source is missing or a symlink")
    content = source_file.read_bytes()
    if len(content) != identity["bytes"] or hashlib.sha256(content).hexdigest() != identity["sha256"]:
        raise ValueError("UIFlow workbench example source identity mismatch")
    destination = output / "platform/runtime/qemu-probe/fixture" / source.name
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_bytes(content)


def stage_qemu_cc1101_examples(root: Path, output: Path, runtime: dict,
                                workbench: dict) -> dict[str, dict]:
    return stage_qemu_workbench_sources(root, output, runtime, workbench, {
        "path": "patches/qemu-wasm-probe/0045-cardputer-adv-cc1101-peer.patch",
        "sha256": "feeae444d6f29dce4780b366759d66a727a850f22daf12012e37c31ba80381a2",
    }, "CC1101", (
        ("tx", "cc1101_cap_rf_tx_example.py", 3425, "12d62591b8400f84dce2560601b4fe7939785ef6be1f9b574c1b419a58b2ce40"),
        ("rx", "cc1101_cap_rf_rx_example.py", 3930, "725c082f699a054b1b5983cdac62981b3287d24675ee3002efbd5b8058512744"),
    ))


def stage_qemu_sx1262_examples(root: Path, output: Path, runtime: dict,
                               workbench: dict) -> dict[str, dict]:
    return stage_qemu_workbench_sources(root, output, runtime, workbench, {
        "path": "patches/qemu-wasm-probe/0046-cardputer-adv-sx1262-cap-peer.patch",
        "sha256": "0c7b037ed3e95102c8d588d042767a0d61591946323f21a9f87a8e02f0c90238",
    }, "SX1262", (
        ("lora1262-rf-tx", "cardputer_adv_lora1262_cap_sender_example.py", 1699, "08bb6c92c945c25354dde44133711ccf51fc47320a7e079653f84351ac936f51"),
        ("lora1262-rf-rx", "cardputer_adv_lora1262_cap_receiver_example.py", 1866, "6c3765e32fd6d2b730f164fc1aea478d150738f918f25509216325d23678abe9"),
        ("lora868-rf-tx", "cardputer_adv_lora868_cap_sender_example.py", 1662, "d5bb7f05ccab053c41e83dc6d85ea6ee9cf1e5036f91614975f07df474c3d626"),
        ("lora868-rf-rx", "cardputer_adv_lora868_cap_receiver_example.py", 1811, "174c834489590531f2271229b5b5c0093ea12f1c941826b6d6873fd683778df0"),
    ))


def stage_qemu_dual_kmeter_example(root: Path, output: Path, runtime: dict,
                                 workbench: dict) -> dict:
    examples = stage_qemu_workbench_sources(root, output, runtime, workbench, {
        "path": "patches/qemu-wasm-probe/0050-cores3-dual-kmeter-example.patch",
        "sha256": "e412ebb45fb7fc171f5059d57a04b443f3d014e6441297c3583cb621001dfdd1",
    }, "DualKmeter", (
        ("temperature", "cores3_dual_kmeter_example.py", 774, "6765c65ac5e3a6219d762fe2cbc4639301714719646a79b115cc794e2b44fb37"),
    ), device_id="cores3", firmware_sha256="b9fe8334023c1b1f95e7c51b3a63724e621a6789812083848ed3ea7eaa332d49")
    return examples.get("temperature", {})


def stage_qemu_workbench_sources(root: Path, output: Path, runtime: dict, workbench: dict,
                                 required_patch: dict, title: str,
                                 inputs: tuple[tuple[str, str, int, str], ...], *,
                                 device_id: str = "cardputer-adv",
                                 firmware_sha256: str = "b6255f6af5ad10236380eae09a76b44ca174b5c4de391aef16413bdc590952bd") -> dict[str, dict]:
    matching = [row for row in runtime.get("source", {}).get("patches", [])
                if row.get("path") == required_patch["path"]]
    if matching != [required_patch] or not any(
        row["deviceId"] == device_id and row["firmwareSHA256"] == firmware_sha256
        for row in workbench["profiles"]
    ):
        return {}
    examples = {}
    for role, name, size, digest in inputs:
        source = root / "tests/browser-qemu/uiflow_workbench" / name
        if source.resolve() != source or not source.is_file():
            raise ValueError(f"{title} original example source is missing or a symlink")
        content = source.read_bytes()
        if len(content) != size or hashlib.sha256(content).hexdigest() != digest:
            raise ValueError(f"{title} original example source identity mismatch")
        path = f"platform/runtime/qemu-probe/fixture/{name}"
        destination = output / path
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)
        examples[role] = {"path": path, "bytes": size, "sha256": digest}
    return examples


def littlefs_runtime_files(directory: Path, *, require_sized_mount: bool = False) -> dict[str, bytes]:
    directory = directory.resolve()
    manifest = json.loads((directory / "manifest.json").read_text())
    if (manifest.get("schema_version") != 1 or manifest.get("kind") != "m5stack-browser-littlefs"
            or manifest.get("source", {}).get("commit") != "6cb4e86540eca0d9ba62500a298385c9d863c8be"
            or manifest.get("build", {}).get("kind") != "source-build"
            or manifest.get("firmware_bundled") is not False or manifest.get("rom_bundled") is not False):
        raise ValueError("LittleFS runtime manifest mismatch")
    if require_sized_mount and manifest.get("partition_mount", {}).get("export") != "_m5_lfs_mount_sized":
        raise ValueError("Per-board probes require a rebuilt LittleFS sized-partition composer")
    files = {"manifest.json": encode_json(manifest)}
    rows = manifest["assets"]
    if isinstance(rows, dict):
        rows = list(rows.values())
    allowed = {"littlefs.mjs", "littlefs.wasm", "LICENSE.littlefs", "LICENSE.composer", "LICENSE.emscripten", "LICENSE.musl", "fixture/boot.py", "fixture/main.py", "source.zip"}
    variants = manifest.get("fixtures", {})
    if not isinstance(variants, dict) or set(variants) - {"cores3-wasm-lvgl-wallclock-v1"}:
        raise ValueError("unknown LittleFS fixture variant")
    if variants:
        fixture_id = "cores3-wasm-lvgl-wallclock-v1"
        fixture = variants[fixture_id]
        contract = json.loads((ROOT / "tests/browser-qemu/cores3_lvgl_wallclock/contract.json").read_text(encoding="utf-8"))
        identity = contract["identity"]
        names = {"boot.py", "candidate_lvgl_loop.py", "main.py"}
        source_assets = {name: "wallclock." + name for name in names}
        if (not isinstance(manifest["assets"], dict) or fixture.get("id") != fixture_id
                or fixture.get("clock_divisor") != 1 or fixture.get("scheduler_candidate") != "sdk-python-single-schedule-v1"
                or fixture.get("source_sha256") != identity["source_sha256"]
                or fixture.get("source_files") != identity["files"] or set(fixture["source_files"]) != names
                or fixture.get("source_assets") != source_assets
                or fixture.get("vfs") != {"offset": 11141120, "size": 4980736}
                or any(fixture.get(key) != {name: identity[key][name] for name in ("size", "sha256")}
                       for key in ("raw_base", "normalized_base", "composed_firmware"))):
            raise ValueError("LittleFS fixture variant identity mismatch")
        for name, key in source_assets.items():
            row = manifest["assets"].get(key, {})
            path = f"fixtures/cores3-lvgl-wallclock/{name}"
            if row.get("path") != path or row.get("sha256") != identity["files"][name]:
                raise ValueError("LittleFS fixture variant source asset mismatch")
            allowed.add(path)
    for row in rows:
        name = row["path"]
        if name not in allowed or (directory / name).is_symlink():
            raise ValueError("invalid LittleFS asset path")
        data = (directory / name).read_bytes()
        if len(data) != row["bytes"] or hashlib.sha256(data).hexdigest() != row["sha256"]:
            raise ValueError("LittleFS asset hash or size mismatch")
        files[name] = data
    if set(files) != allowed | {"manifest.json"}:
        raise ValueError("LittleFS runtime is incomplete")
    return files


def build_site(root: Path, output: Path, *, base_path: str = "/", service_url: str = "", browser_runtime: Path | None = None, legacy_browser_runtime: Path | None = None, qemu_runtime: Path | None = None, qemu_c61_runtime: Path | None = None, littlefs_runtime: Path | None = None, allow_diagnostic_runtime: bool = False, qemu_candidate_profiles: tuple[str, ...] = (), qemu_sd_media: Path | None = None, qemu_cores3_audio: bool = False, workbench_tls: Path | None = None) -> dict:
    root, output = root.resolve(), output.resolve()
    base_path = normalize_base_path(base_path)
    service_url = normalize_service_url(service_url)
    if (qemu_candidate_profiles or qemu_c61_runtime) and not qemu_runtime:
        raise ValueError("QEMU candidate profiles and the C61 runtime require the primary QEMU runtime")
    if qemu_cores3_audio and not qemu_runtime:
        raise ValueError("CoreS3 audio preview requires the primary QEMU runtime")
    if qemu_sd_media is not None and not qemu_runtime:
        raise ValueError("QEMU SD media requires the primary QEMU runtime")
    # Never overwrite a source tree or an arbitrary existing user directory.
    in_sources = any(path == output or path in output.parents for path in (root / "platform", root / "devices", root / ".git"))
    if output == root or output in root.parents or in_sources or any((output / name).exists() for name in (".git", "platform", "devices")) and not (output / MANIFEST_NAME).is_file():
        raise ValueError("output must be a separate export directory")
    if output.exists() and any(output.iterdir()):
        try:
            previous = json.loads((output / MANIFEST_NAME).read_text())
        except (OSError, ValueError) as error:
            raise ValueError("refusing to overwrite a directory not owned by this exporter") from error
        if previous.get("kind") != MANIFEST_KIND or previous.get("schema_version") != 1:
            raise ValueError("refusing to overwrite a directory not owned by this exporter")
    sources = export_sources(root)
    output.parent.mkdir(parents=True, exist_ok=True)
    temporary = Path(tempfile.mkdtemp(prefix=".public-site-", dir=output.parent))
    try:
        for name, path in sources.items():
            content = path.read_bytes()
            if path.suffix in TEXT_SUFFIXES:
                content = rewrite_paths(content, base_path)
            destination = temporary / name
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(content)
        (temporary / "index.html").write_bytes((temporary / "platform/web/index.html").read_bytes())
        (temporary / ".nojekyll").write_bytes(b"")
        isolation_worker = temporary / "platform/web/public-coi-serviceworker.js"
        if isolation_worker.is_file():
            (temporary / "coi-serviceworker.js").write_bytes(isolation_worker.read_bytes())
        runtime_manifest = None
        esp32sim_profiles = {}
        esp32sim_diagnostic = False
        from bootstrap_browser_runtime import SOURCE_COMMIT
        sd_examples = None
        cc1101_examples = {}
        sx1262_examples = {}
        dual_kmeter_example = {}
        for bundle in filter(None, (browser_runtime, legacy_browser_runtime)):
            runtime_manifest, runtime_files = browser_runtime_files(bundle, allow_diagnostic=allow_diagnostic_runtime)
            current = runtime_manifest["source"]["commit"] == SOURCE_COMMIT
            name = "esp32sim" if current else "esp32sim-legacy"
            if name in esp32sim_profiles:
                raise ValueError("duplicate esp32sim runtime bundle")
            esp32sim_profiles[name] = runtime_manifest["profiles"]
            esp32sim_diagnostic |= runtime_manifest["build"]["kind"] != "source-build"
            runtime_directory = temporary / f"platform/runtime/{name}"
            runtime_directory.mkdir(parents=True, exist_ok=True)
            for filename, content in runtime_files.items():
                (runtime_directory / filename).write_bytes(content)
        esp32sim_present = bool(esp32sim_profiles)
        if esp32sim_present:
            esp32sim_build = runtime_manifest["build"]["kind"]
        if qemu_runtime:
            runtime_manifest, runtime_files = qemu_runtime_files(qemu_runtime, allow_diagnostic=allow_diagnostic_runtime)
            if qemu_cores3_audio:
                audio_patches = ("cores3-i2s-tx-descriptor-pacing", "cores3-i2s-web-pcm-stream")
                patches = runtime_manifest["source"]["patches"]
                if not all(any(re.fullmatch(r"patches/qemu-wasm-probe/\d{4}-" + name + r"\.patch", row["path"])
                               and re.fullmatch(r"[0-9a-f]{64}", row["sha256"]) for row in patches)
                           for name in audio_patches):
                    raise ValueError("CoreS3 audio preview requires I2S pacing and streaming patches")
            runtime_directory = temporary / "platform/runtime/qemu"
            runtime_directory.mkdir(parents=True, exist_ok=True)
            for name, content in runtime_files.items():
                (runtime_directory / name).write_bytes(content)
            c61_manifest = None
            if qemu_c61_runtime:
                c61_manifest, c61_files = qemu_runtime_files(qemu_c61_runtime, target="riscv32-softmmu")
                c61_directory = temporary / "platform/runtime/qemu-c61"
                c61_directory.mkdir()
                for name, content in c61_files.items():
                    (c61_directory / name).write_bytes(content)
            registry, browser_profiles = qemu_site_profiles(root, runtime_manifest, qemu_candidate_profiles,
                                                           c61_manifest=c61_manifest)
            if qemu_sd_media is not None:
                sd_examples = stage_qemu_sd_media(qemu_sd_media, runtime_directory, registry)
            if c61_manifest and not any(row["target"] == "riscv32-softmmu" for row in registry["profiles"]):
                raise ValueError("the C61 runtime has no selected browser profile")
            (temporary / "platform/web/qemu-browser-profiles.json").write_bytes(encode_json(registry))
            if "esp32sim-legacy" in esp32sim_profiles:
                old = json.loads((root / "platform/web/browser-profiles.json").read_text())
                old_by_id = {row["id"]: row for row in old["devices"]}
                for row in browser_profiles["devices"]:
                    if row["id"] in old_by_id:
                        row["browser"] = old_by_id[row["id"]]["browser"]
                included = {row["id"] for row in browser_profiles["devices"]}
                browser_profiles["devices"].extend(row for device, row in old_by_id.items() if device not in included)
            (temporary / "platform/web/browser-profiles.json").write_bytes(encode_json(browser_profiles))
            workbench_path = Path("platform/web/uiflow-workbench-profiles.json")
            workbench = json.loads((root / workbench_path).read_text(encoding="utf-8"))
            selected_devices = {row["deviceId"] for row in registry["profiles"]}
            workbench["profiles"] = [row for row in workbench["profiles"]
                                     if row["deviceId"] in selected_devices]
            stage_uiflow_workbench_examples(root, temporary, workbench, selected_devices)
            cc1101_examples = stage_qemu_cc1101_examples(root, temporary, runtime_manifest, workbench)
            sx1262_examples = stage_qemu_sx1262_examples(root, temporary, runtime_manifest, workbench)
            dual_kmeter_example = stage_qemu_dual_kmeter_example(root, temporary, runtime_manifest, workbench)
            (temporary / workbench_path).write_bytes(encode_json(workbench))
            # Probe sources are text, not prebuilt or derived firmware. Copy
            # only sources selected by an explicit per-board fixture identity.
            for profile in registry["profiles"]:
                for name, row in profile.get("fixture", {}).get("sources", {}).items():
                    source_names = {
                        "atom-lite": {'boot.py': 'core2_boot.py', 'main.py': 'atom_lite_main.py'},
                        "atom-matrix": {'boot.py': 'core2_boot.py', 'main.py': 'atom_matrix_main.py'},
                        "atom-matrix-v11": {'boot.py': 'core2_boot.py', 'main.py': 'atom_matrix_main.py'},
                        "stickc-plus": {'boot.py': 'core2_boot.py'},

                        "stackchan": {"main.py": "main_stackchan.py"},
                        "atoms3": {"boot.py": "core2_boot.py"},
                        "atoms3-lite": {"main.py": "atoms3_lite_main.py"},
                        "core2": {"boot.py": "core2_boot.py"},
                        "stickc-plus2": {"boot.py": "core2_boot.py", "main.py": "stickc_plus2_main.py"},
                        "stickc": {"boot.py": "core2_boot.py"},
                        "stickc-plus-se": {"boot.py": "core2_boot.py"},
                        "dial": {"boot.py": "core2_boot.py"},
                        "stopwatch": {"main.py": "stopwatch_main.py"},
                        "cardputer-adv": {"main.py": "cardputer_adv_main.py"},
                        "papercolor": {"main.py": "papercolor_main.py"},
                        "papermono": {"main.py": "papermono_main.py"},
                        "papers3": {"main.py": "et047tc1_main.py"},
                        "paperdiy": {"main.py": "et047tc1_main.py"},
                        "corematrix": {"boot.py": "core2_boot.py", "main.py": "corematrix_main.py"},
                    }
                    source_name = source_names.get(profile["deviceId"], {}).get(name, name)
                    expected_path = f"platform/runtime/qemu-probe/fixture/{source_name}"
                    if name not in {"boot.py", "main.py"} or row.get("path") != expected_path:
                        raise ValueError("invalid QEMU probe source path")
                    source = root / "tests/browser-qemu/board_display" / source_name
                    if source.is_symlink():
                        raise ValueError("QEMU probe source cannot be a symlink")
                    content = source.read_bytes()
                    if len(content) != row.get("bytes") or hashlib.sha256(content).hexdigest() != row.get("sha256"):
                        raise ValueError("QEMU probe source identity mismatch")
                    destination = temporary / expected_path
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    destination.write_bytes(content)
        wallclock_example = False
        if littlefs_runtime:
            per_board_probes = bool(qemu_runtime and any(
                row.get("fixture", {}).get("id") in {"xtensa-board-display-v1", "riscv-board-display-v1"}
                for row in registry["profiles"]))
            littlefs_files = littlefs_runtime_files(littlefs_runtime, require_sized_mount=per_board_probes)
            wallclock_example = "cores3-wasm-lvgl-wallclock-v1" in json.loads(littlefs_files["manifest.json"]).get("fixtures", {})
            for name, content in littlefs_files.items():
                destination = temporary / "platform/runtime/littlefs" / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(content)
        if workbench_tls is not None:
            if not esp32sim_present:
                raise ValueError("workbench TLS requires the default esp32sim runtime")
            destination = temporary / "platform/runtime/workbench-tls"
            destination.mkdir(parents=True)
            artifacts = {}
            for filename, limit in (("wasm_exec.js", 65536), ("fixture.wasm", 12 * 1024 * 1024),
                                    ("LICENSE.go", 16384)):
                source = workbench_tls / filename
                if source.is_symlink() or not 0 < source.stat().st_size <= limit:
                    raise ValueError("invalid workbench TLS runtime file")
                content = source.read_bytes()
                if filename == "fixture.wasm" and not content.startswith(b"\0asm\x01"):
                    raise ValueError("invalid workbench TLS module")
                (destination / filename).write_bytes(content)
                artifacts[filename] = {"bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}
            (destination / "runtime.json").write_text(json.dumps({"schema_version": 1, "assets": artifacts}) + "\n")
        config = {
            "schema_version": 1, "service_url": service_url,
            "max_firmware_bytes": 64 * 1024 * 1024,
            "browser_board_execution": runtime_manifest is not None,
            "browser_runtime_engine": "esp32sim" if esp32sim_present else "qemu-wasm" if qemu_runtime else None,
            "browser_esp32sim_profiles": [profile for profiles in esp32sim_profiles.values() for profile in profiles],
            "browser_qemu_available": bool(qemu_runtime),
            "browser_esp32sim_workbench": bool(esp32sim_present and littlefs_runtime),
            "browser_firmware_composer": littlefs_runtime is not None,
            "browser_esp32sim_workbench_tls": workbench_tls is not None,
            "browser_runtime_build": esp32sim_build if esp32sim_present else runtime_manifest["build"]["kind"] if runtime_manifest else None,
            "browser_candidate_profiles": list(qemu_candidate_profiles),
            "publication_eligible": not bool(qemu_candidate_profiles or qemu_cores3_audio or esp32sim_diagnostic),
            "browser_wallclock_example": bool(qemu_runtime and wallclock_example),
        }
        if sd_examples is not None:
            config["browser_sd_examples"] = sd_examples
        if cc1101_examples:
            config["browser_cc1101_examples"] = cc1101_examples
        if sx1262_examples:
            config["browser_sx1262_examples"] = sx1262_examples
        if dual_kmeter_example:
            config["browser_dual_kmeter_example"] = dual_kmeter_example
        if qemu_cores3_audio:
            config["browser_cores3_audio"] = True
        (temporary / "platform/web/site-config.json").write_bytes(encode_json(config))
        (temporary / "site-config.json").write_bytes(encode_json(config))
        # Unit visual availability and emulated protocol coverage remain distinct.
        visual_catalog = json.loads((root / "platform/web/vendor/m5stack-models/catalog/products.json").read_text())
        data = temporary / "data"
        data.mkdir()
        (data / "units.json").write_bytes(encode_json({
            "schema_version": 1, "scope": "visual-only",
            "units": [row for row in visual_catalog["products"] if row.get("category") == "unit"],
        }))
        asset_rows = []
        for path in sorted(temporary.rglob("*")):
            if path.is_file():
                content = path.read_bytes()
                asset_rows.append({"path": path.relative_to(temporary).as_posix(), "bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()})
        if qemu_runtime:
            admitted = [row["deviceId"] for row in registry["profiles"] if row["admission"] == "public"]
            previews = [row["deviceId"] for row in registry["profiles"] if row["admission"] == "candidate"]
            execution = ("browser C/QEMU; publicly admitted boards: " + (", ".join(admitted) or "none")
                         + "; explicit preview candidates (not publicly admitted): " + (", ".join(previews) or "none")
                         + "; per-board and exact-firmware execution clocks are defined by the exported qemu-browser-profiles.json")
        else:
            execution = ("browser esp32sim for the exported board profiles; other native boards require Device Service"
                         if runtime_manifest else "native board firmware requires a separately configured Device Service")
        if qemu_runtime and esp32sim_present:
            execution = "esp32sim by default; " + execution + " selectable"
        manifest = {
            "schema_version": 1, "kind": MANIFEST_KIND, "base_path": base_path,
            "entry": "index.html", "service_url": service_url,
            "execution": execution,
            "firmware_bundled": False, "assets": asset_rows,
            "candidate_profiles": list(qemu_candidate_profiles),
            "publication_eligible": not bool(qemu_candidate_profiles or qemu_cores3_audio or esp32sim_diagnostic),
        }
        (temporary / MANIFEST_NAME).write_bytes(encode_json(manifest))
        if output.exists():
            shutil.rmtree(output)
        temporary.rename(output)
        return manifest
    finally:
        if temporary.exists():
            shutil.rmtree(temporary)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=ROOT / ".work/public-site")
    parser.add_argument("--base-path", default="/", help="/ for user Pages; /repository/ for project Pages")
    parser.add_argument("--service-url", default="", help="optional public HTTPS Device Service, without token")
    parser.add_argument("--browser-runtime", type=Path, help="directory from bootstrap_browser_runtime.py")
    parser.add_argument("--workbench-tls", type=Path, help="optional reviewed local workbench TLS fixture runtime")
    parser.add_argument("--legacy-browser-runtime", type=Path, help="optional PaperS3/StopWatch bundle from bootstrap --legacy")
    parser.add_argument("--qemu-runtime", type=Path, help="directory from bootstrap_qemu_browser_runtime.py")
    parser.add_argument("--qemu-c61-runtime", type=Path, help="directory from the RISC-V C61 source build")
    parser.add_argument("--qemu-sd-media", type=Path, metavar="DIRECTORY",
                        help="reviewed demonstration SD images and manifest.json")
    parser.add_argument("--qemu-cores3-audio", action="store_true",
                        help="preview-only opt-in for the exact CoreS3 WAV and virtual microphone examples")
    parser.add_argument("--littlefs-runtime", type=Path, help="source-built browser LittleFS composer")
    parser.add_argument("--allow-diagnostic-runtime", action="store_true", help="explicit preview-only opt-in for the pinned downloaded WASM")
    parser.add_argument("--qemu-candidate-profile", action="append", default=[], help="preview-only board candidate; never supplied by the Pages publication workflow")
    args = parser.parse_args()
    try:
        manifest = build_site(ROOT, args.output, base_path=args.base_path, service_url=args.service_url, browser_runtime=args.browser_runtime, legacy_browser_runtime=args.legacy_browser_runtime, qemu_runtime=args.qemu_runtime, qemu_c61_runtime=args.qemu_c61_runtime, littlefs_runtime=args.littlefs_runtime, allow_diagnostic_runtime=args.allow_diagnostic_runtime, qemu_candidate_profiles=tuple(args.qemu_candidate_profile), qemu_sd_media=args.qemu_sd_media, qemu_cores3_audio=args.qemu_cores3_audio, workbench_tls=args.workbench_tls)
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"public site export failed: {error}\n")
    print(json.dumps({"output": str(args.output), "assets": len(manifest["assets"]), "bytes": sum(row["bytes"] for row in manifest["assets"]), "base_path": manifest["base_path"], "published": False}))


if __name__ == "__main__":
    main()
