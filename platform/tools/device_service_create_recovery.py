"""Durable session create recovery, serialized by the service lock."""
from __future__ import annotations

from contextlib import suppress
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import tempfile
import time
from uuid import uuid4
from typing import Any

from device_service_errors import ServiceError


PROTOCOL = "review-v1"
WORKBENCH_PROTOCOL = "workbench-v2"
MAX_FUTURE_SECONDS = 600
MAX_ENTRIES = 4096
KEY = re.compile(r"review-v1:([1-9][0-9]{0,9}):([0-9a-f]{32})")
WORKBENCH_KEY = re.compile(r"workbench-v1:([1-9][0-9]{0,9}):[0-9a-f]{32}")
WORKBENCH_TICKET = re.compile(r"workbench-v2:[0-9a-f]{32}")
NONCE = re.compile(r"[0-9a-f]{32}")
DIGEST = re.compile(r"[0-9a-f]{64}")


def review_expiration(key: str | None) -> int | None:
    if not isinstance(key, str) or not key.startswith(PROTOCOL + ":"):
        return None
    match = KEY.fullmatch(key)
    if not match:
        raise ServiceError("invalid_idempotency_key", "invalid review-v1 session create key", 400)
    return int(match[1])


def workbench_key(key: Any) -> bool:
    return isinstance(key, str) and key.startswith(("workbench-v1:", "workbench-v2:"))


def workbench_digest(value: str) -> str:
    return sha256(value.encode()).hexdigest()


def workbench_identity(key: Any, owner: str | None) -> tuple[str, int] | None:
    if not isinstance(key, str) or not key.startswith("workbench-v1:"):
        return None
    match = WORKBENCH_KEY.fullmatch(key)
    if match is None:
        raise ServiceError("invalid_idempotency_key", "invalid workbench session create key", 400)
    if owner is None:
        raise ServiceError("session_create_recovery_auth_required", "workbench recovery requires an HTTP control owner", 403)
    # The unguessable key is the per-attempt capability on tokenless services.
    # Configured services additionally bind the attempt to the actual bearer.
    return sha256(f"{owner}:{key}".encode()).hexdigest(), int(match[1])


def workbench_instance_id(path: Path) -> str:
    """Read or initialize the ID while the service holds the state-directory lock."""
    temporary = None
    try:
        if path.is_symlink():
            raise ValueError("instance id cannot be a symlink")
        prefix = f".{path.name}."
        # Limit cleanup to the eight-character suffix used by NamedTemporaryFile.
        for stale in path.parent.glob(prefix + "????????"):
            suffix = stale.name.removeprefix(prefix)
            if re.fullmatch(r"[a-z0-9_]{8}", suffix) and not stale.is_symlink() and stale.is_file():
                stale.unlink(missing_ok=True)
        try:
            value = path.read_text(encoding="ascii").strip()
        except (FileNotFoundError, UnicodeDecodeError):
            value = ""
        if NONCE.fullmatch(value) is not None:
            return value
        value = uuid4().hex
        with tempfile.NamedTemporaryFile(mode="w", encoding="ascii", dir=path.parent,
                                         prefix=prefix, delete=False) as target:
            temporary = Path(target.name)
            target.write(value + "\n")
            target.flush()
            os.fsync(target.fileno())
        os.replace(temporary, path)
        directory_fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory_fd)
        finally:
            os.close(directory_fd)
        return value
    except (OSError, ValueError) as error:
        raise ServiceError("session_create_recovery_unavailable", "workbench instance identity unavailable", 503) from error
    finally:
        if temporary is not None:
            with suppress(OSError):
                temporary.unlink(missing_ok=True)


def _is_digest(value: Any) -> bool:
    return isinstance(value, str) and DIGEST.fullmatch(value) is not None


def _is_expiration(value: Any) -> bool:
    return type(value) is int and 1 <= value <= 9_999_999_999


def parse_reconcile(payload: dict) -> tuple[str, str, int]:
    if not isinstance(payload, dict) or set(payload) != {"key_sha256", "request_sha256", "expires_at", "nonce"}:
        raise ServiceError("invalid_request", "expected key_sha256, request_sha256, expires_at and nonce", 400)
    key_hash, request_hash = payload["key_sha256"], payload["request_sha256"]
    expires_at, nonce = payload["expires_at"], payload["nonce"]
    if (not _is_digest(key_hash) or not _is_digest(request_hash) or not _is_expiration(expires_at)
            or not isinstance(nonce, str) or NONCE.fullmatch(nonce) is None):
        raise ServiceError("invalid_request", "invalid review-v1 request identity", 400)
    if sha256(f"{PROTOCOL}:{expires_at}:{nonce}".encode()).hexdigest() != key_hash:
        raise ServiceError("session_idempotency_conflict", "review key identity differs", 409)
    return key_hash, request_hash, expires_at


class SessionCreateRecovery:
    """Persist only correlation digests. All operations run under DeviceService._lock."""

    def __init__(self, path: Path):
        self.path = path
        try:
            self._entries = self._load()
        except (OSError, ValueError):
            # Ordinary session idempotency uses a separate store. A corrupt
            # recovery journal must never be interpreted as empty or replaced.
            self._entries = None

    def _load(self) -> dict[str, dict]:
        if self.path.is_symlink():
            raise ValueError("recovery journal cannot be a symlink")
        try:
            data = json.loads(self.path.read_bytes())
        except FileNotFoundError:
            return {}
        if not isinstance(data, dict) or data.get("schema_version") != 1:
            raise ValueError("invalid recovery journal")
        entries = data.get("entries")
        if not isinstance(entries, dict) or len(entries) > MAX_ENTRIES:
            raise ValueError("invalid recovery entries")
        for key_hash, entry in entries.items():
            if not _is_digest(key_hash) or not isinstance(entry, dict) or not self._valid_entry(entry):
                raise ValueError("invalid recovery entry")
        return entries

    def _valid_entry(self, entry: dict) -> bool:
        sid = entry.get("session_id")
        return (set(entry) == {"request_sha256", "expires_at", "session_id", "sealed"}
                and _is_digest(entry.get("request_sha256")) and _is_expiration(entry.get("expires_at"))
                and type(entry.get("sealed")) is bool
                and (entry["sealed"] if sid is None else isinstance(sid, str) and NONCE.fullmatch(sid) is not None))

    def entries(self) -> dict:
        if self._entries is None:
            raise ServiceError("session_create_recovery_unavailable", "session create journal unavailable", 503)
        return self._entries

    def _matched(self, key_hash: str, request_hash: str | None, expires_at: int) -> dict | None:
        entries = self.entries()
        if expires_at > time.time() + MAX_FUTURE_SECONDS:
            raise ServiceError("invalid_request", "review-v1 expiry must be at most 600 seconds ahead", 400)
        entry = entries.get(key_hash)
        if entry is not None and (entry["expires_at"] != expires_at or
                                  (request_hash is not None and entry["request_sha256"] != request_hash)):
            raise ServiceError("session_idempotency_conflict", "review key was used with a different request", 409)
        return entry

    @staticmethod
    def _require_unexpired(expires_at: int) -> None:
        if expires_at <= time.time():
            raise ServiceError("session_create_expired", "review-v1 session create key has expired", 410)

    def replay(self, key_hash: str, request_hash: str, expires_at: int) -> str | None:
        entry = self._matched(key_hash, None, expires_at)
        if entry is not None and entry["request_sha256"] != "0" * 64:
            self._matched(key_hash, request_hash, expires_at)
        self._require_unexpired(expires_at)
        if entry is None:
            return None
        if entry["sealed"]:
            raise ServiceError("session_create_reconciled", "review-v1 session create is sealed", 409)
        return entry["session_id"]

    def _save(self, key_hash: str, entry: dict, live_ids: set[str]) -> None:
        assert self._entries is not None
        entries = dict(self._entries)
        if key_hash not in entries and len(entries) >= MAX_ENTRIES:
            now = time.time()
            entries = {key: value for key, value in entries.items()
                       if value["expires_at"] > now or value["session_id"] in live_ids}
            if len(entries) >= MAX_ENTRIES:
                raise ServiceError("session_create_recovery_full", "session create journal has no free entries", 503)
        entries[key_hash] = entry
        temporary = None
        try:
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=self.path.parent,
                                             prefix=f".{self.path.name}.", delete=False) as target:
                temporary = Path(target.name)
                json.dump({"schema_version": 1, "entries": entries}, target)
                target.flush()
                os.fsync(target.fileno())
            os.replace(temporary, self.path)
        except OSError as error:
            raise ServiceError("session_create_recovery_unavailable", "unable to persist session create recovery", 503) from error
        finally:
            if temporary is not None:
                with suppress(OSError):
                    temporary.unlink(missing_ok=True)
        self._entries = entries

    def bind(self, key_hash: str, request_hash: str, expires_at: int, session_id: str,
             live_ids: set[str]) -> None:
        self._save(key_hash, {"request_sha256": request_hash, "expires_at": expires_at,
                             "session_id": session_id, "sealed": False}, live_ids)

    def seal(self, key_hash: str, entry: dict, live_ids: set[str]) -> None:
        if not entry["sealed"]:
            self._save(key_hash, {**entry, "sealed": True}, live_ids)

    def reconcile(self, key_hash: str, request_hash: str | None, expires_at: int, live_ids: set[str]) -> str | None:
        entry = self._matched(key_hash, request_hash, expires_at)
        if entry is None:
            # An expired workbench key cannot allocate. A binding for any
            # still-active session is retained even after the key has expired.
            if request_hash is None and expires_at <= time.time():
                return None
            self._require_unexpired(expires_at)
            entry = {"request_sha256": request_hash or "0" * 64, "expires_at": expires_at,
                     "session_id": None, "sealed": False}
        self.seal(key_hash, entry, live_ids)
        return entry["session_id"]


class WorkbenchCreateRecovery(SessionCreateRecovery):
    """Server-issued tickets carry owner and deadline in the durable journal."""

    def _valid_entry(self, entry: dict) -> bool:
        fields = {key: value for key, value in entry.items() if key != "owner_sha256"}
        if fields.get("session_id") is None:
            # Unbound reservations need not be sealed.
            if type(fields.get("sealed")) is not bool:
                return False
            fields["sealed"] = True
        return _is_digest(entry.get("owner_sha256")) and super()._valid_entry(fields)

    def reserve(self, owner: str, live_ids: set[str]) -> tuple[str, int]:
        self.entries()
        key = f"{WORKBENCH_PROTOCOL}:{uuid4().hex}"
        expires_at = int(time.time()) + 120
        self._save(workbench_digest(key), self._unbound(owner, expires_at), live_ids)
        return key, expires_at

    @staticmethod
    def _unbound(owner: str, expires_at: int) -> dict:
        return {"owner_sha256": workbench_digest(owner), "request_sha256": "0" * 64,
                "expires_at": expires_at, "session_id": None, "sealed": False}

    def seal_legacy(self, key: str, expires_at: int, live_ids: set[str]) -> None:
        # Old clients could submit a key with a future timestamp. Fence its
        # entire lifetime, even if the request never passed the time check.
        key_hash = workbench_digest(key)
        if key_hash not in self.entries():
            self.seal(key_hash, self._unbound("", max(expires_at, int(time.time()) + 120)), live_ids)

    def authorize(self, key: str, owner: str) -> tuple[str, int]:
        key_hash = workbench_digest(key)
        entry = self.entries().get(key_hash)
        if entry is None:
            raise ServiceError("session_create_not_reserved", "workbench ticket was not reserved on this service", 409)
        if entry["owner_sha256"] != workbench_digest(owner):
            raise ServiceError("session_create_owner_mismatch", "workbench ticket belongs to another credential", 403)
        return key_hash, entry["expires_at"]

    def bind(self, key_hash: str, request_hash: str, expires_at: int, session_id: str,
             live_ids: set[str]) -> None:
        entry = self.entries()[key_hash]
        self._save(key_hash, {**entry, "request_sha256": request_hash, "session_id": session_id}, live_ids)
