#!/usr/bin/env python3
"""Build the restricted browser fixture's socket-free TLS transport."""

from __future__ import annotations

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


GO_VERSION = "go1.27.4"
SOURCE = Path(__file__).resolve().parent / "workbench_tls/main.go"


def build(go: str, output: Path) -> None:
    env = {
        **os.environ,
        "CGO_ENABLED": "0",
        "GO111MODULE": "off",
        "GOARCH": "wasm",
        "GOENV": "off",
        "GOFLAGS": "",
        "GOOS": "js",
        "GOPROXY": "off",
        "GOSUMDB": "off",
        "GOTOOLCHAIN": "local",
        "GOWORK": "off",
    }
    env.pop("GOROOT", None)
    version = subprocess.check_output([go, "version"], env=env, text=True).split()
    if version[:3] != ["go", "version", GO_VERSION]:
        raise ValueError(f"browser TLS fixture requires {GO_VERSION}")
    toolchain = Path(subprocess.check_output([go, "env", "GOROOT"], env=env, text=True).strip())
    output = output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise FileExistsError(output)
    with tempfile.TemporaryDirectory(dir=output.parent, prefix="workbench-tls-") as temp:
        stage = Path(temp) / "runtime"
        stage.mkdir()
        subprocess.run(
            [go, "build", "-trimpath", "-buildvcs=false", "-ldflags=-s -w -buildid=",
             "-o", str(stage / "fixture.wasm"), str(SOURCE)],
            env=env,
            check=True,
        )
        shutil.copyfile(toolchain / "lib/wasm/wasm_exec.js", stage / "wasm_exec.js")
        shutil.copyfile(toolchain / "LICENSE", stage / "LICENSE.go")
        stage.rename(output)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--go", default="go", help="the pinned Go toolchain executable")
    parser.add_argument("--output", required=True, type=Path)
    args = parser.parse_args()
    build(args.go, args.output)


if __name__ == "__main__":
    main()
