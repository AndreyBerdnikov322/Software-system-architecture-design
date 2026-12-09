"""Render a PlantUML source file to PNG.

A local PlantUML jar is used when available (offline rendering); otherwise the
script falls back to the public plantuml.com server.

Usage:
    python render_plantuml.py <source.puml> [output.png]

The jar is searched in $PLANTUML_JAR, then in <repo>/.tools/plantuml.jar, then
next to this script.
"""
from __future__ import annotations

import os
import subprocess
import sys
import urllib.request
import zlib
from pathlib import Path

PLANTUML_ALPHABET = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz-_"


def encode6bit(b: int) -> str:
    return PLANTUML_ALPHABET[b & 0x3F]


def append3bytes(b1: int, b2: int, b3: int) -> str:
    c1 = b1 >> 2
    c2 = ((b1 & 0x3) << 4) | (b2 >> 4)
    c3 = ((b2 & 0xF) << 2) | (b3 >> 6)
    c4 = b3 & 0x3F
    return encode6bit(c1) + encode6bit(c2) + encode6bit(c3) + encode6bit(c4)


def plantuml_encode(data: bytes) -> str:
    compressor = zlib.compressobj(9, zlib.DEFLATED, -15)
    compressed = compressor.compress(data) + compressor.flush()
    res = []
    for i in range(0, len(compressed), 3):
        chunk = compressed[i:i + 3]
        if len(chunk) == 3:
            res.append(append3bytes(chunk[0], chunk[1], chunk[2]))
        elif len(chunk) == 2:
            res.append(append3bytes(chunk[0], chunk[1], 0))
        else:
            res.append(append3bytes(chunk[0], 0, 0))
    return "".join(res)


def find_jar() -> Path | None:
    candidates = []
    env_jar = os.environ.get("PLANTUML_JAR")
    if env_jar:
        candidates.append(Path(env_jar))
    script_dir = Path(__file__).resolve().parent
    candidates.append(script_dir.parents[1] / ".tools" / "plantuml.jar")
    candidates.append(script_dir / "plantuml.jar")
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    return None


def render_local(jar: Path, src: Path, out: Path) -> None:
    result = subprocess.run(
        [
            "java",
            "-Dfile.encoding=UTF-8",
            "-jar",
            str(jar),
            "-pipe",
            "-tpng",
            "-charset",
            "UTF-8",
        ],
        input=src.read_bytes(),
        capture_output=True,
        check=True,
    )
    if not result.stdout.startswith(b"\x89PNG"):
        error = result.stderr.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"PlantUML did not return a PNG: {error}")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(result.stdout)


def render_server(src: Path, out: Path) -> None:
    source = src.read_text(encoding="utf-8")
    encoded = plantuml_encode(source.encode("utf-8"))
    url = f"https://www.plantuml.com/plantuml/png/{encoded}"
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=60) as resp:
        data = resp.read()
    if not data.startswith(b"\x89PNG"):
        raise RuntimeError("PlantUML server did not return a PNG")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(data)


def main(argv: list[str]) -> int:
    if len(argv) not in (2, 3):
        print(__doc__.strip())
        return 2

    src = Path(argv[1]).resolve()
    out = Path(argv[2]).resolve() if len(argv) == 3 else src.with_suffix(".png")
    if not src.is_file():
        print(f"ERROR: source not found: {src}", file=sys.stderr)
        return 1

    jar = find_jar()
    try:
        if jar is not None:
            render_local(jar, src, out)
        else:
            render_server(src, out)
    except (OSError, subprocess.CalledProcessError, RuntimeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(f"OK: {out} ({out.stat().st_size} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
