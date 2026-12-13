"""Download static 32-bit ARMv7 curl + Mozilla CA bundle for Kindle PW3 (fw 5.16.2.1.1)."""

from __future__ import annotations

import argparse
import io
import os
import stat
import struct
import tarfile
from pathlib import Path

import requests

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_BIN_DIR = REPO_ROOT / "kindle" / "extensions" / "desk-dashboard" / "bin"
CACERT_URL = "https://curl.se/ca/cacert.pem"


def verify_armv7_elf(data: bytes) -> bool:
    """Return True if data starts with a 32-bit little-endian ARM ELF header."""
    if len(data) < 20 or data[:4] != b"\x7fELF":
        return False
    ei_class = data[4]  # 1 = ELFCLASS32
    ei_data = data[5]   # 1 = ELFDATA2LSB
    e_machine = struct.unpack("<H", data[18:20])[0]  # 40 = EM_ARM
    return ei_class == 1 and ei_data == 1 and e_machine == 40


def _extract_curl_from_tar_xz(archive_bytes: bytes) -> bytes:
    with tarfile.open(fileobj=io.BytesIO(archive_bytes), mode="r:xz") as tf:
        for member in tf.getmembers():
            if member.isfile() and Path(member.name).name == "curl":
                f = tf.extractfile(member)
                if f is not None:
                    return f.read()
    raise RuntimeError("Could not find 'curl' binary inside tar.xz archive")


def download_stunnel_armv7_curl() -> tuple[bytes, str]:
    """Fetch latest armv7 musl static curl release from stunnel/static-curl."""
    resp = requests.get(
        "https://api.github.com/repos/stunnel/static-curl/releases/latest",
        timeout=20,
        headers={"Accept": "application/vnd.github+json"},
    )
    resp.raise_for_status()
    release = resp.json()
    tag = release.get("tag_name", "unknown")
    assets = release.get("assets", [])

    # Prefer musl armv7 tar.xz or binary
    candidates = [
        a for a in assets
        if "armv7" in a.get("name", "").lower() and "musl" in a.get("name", "").lower()
    ]
    if not candidates:
        candidates = [
            a for a in assets
            if "armv7" in a.get("name", "").lower()
        ]
    candidates.sort(key=lambda a: (0 if a["name"].endswith(".tar.xz") else 1, len(a["name"])))

    for asset in candidates:
        name = asset["name"]
        if name.endswith((".sha256", ".asc", ".sig")):
            continue
        url = asset["browser_download_url"]
        dl = requests.get(url, timeout=60)
        dl.raise_for_status()
        raw = dl.content
        if name.endswith(".tar.xz"):
            raw = _extract_curl_from_tar_xz(raw)
        if verify_armv7_elf(raw):
            return raw, f"stunnel/static-curl {tag} ({name})"

    raise RuntimeError("No valid 32-bit ARM ELF binary found in stunnel/static-curl")


def download_moparisthebest_curl() -> tuple[bytes, str]:
    """Fallback to moparisthebest/static-curl armv7 build."""
    resp = requests.get(
        "https://api.github.com/repos/moparisthebest/static-curl/releases/latest",
        timeout=20,
        headers={"Accept": "application/vnd.github+json"},
    )
    resp.raise_for_status()
    release = resp.json()
    tag = release.get("tag_name", "unknown")
    for asset in release.get("assets", []):
        name = asset.get("name", "")
        if "armv7" in name.lower() and not name.endswith((".sha256", ".asc")):
            dl = requests.get(asset["browser_download_url"], timeout=60)
            dl.raise_for_status()
            if verify_armv7_elf(dl.content):
                return dl.content, f"moparisthebest/static-curl {tag} ({name})"
    raise RuntimeError("No valid armv7 ELF binary found in moparisthebest/static-curl")


def fetch_binaries(bin_dir: Path) -> dict[str, str]:
    bin_dir.mkdir(parents=True, exist_ok=True)

    try:
        curl_bytes, curl_src = download_stunnel_armv7_curl()
    except Exception:
        curl_bytes, curl_src = download_moparisthebest_curl()

    curl_path = bin_dir / "curl"
    curl_path.write_bytes(curl_bytes)
    try:
        os.chmod(curl_path, os.stat(curl_path).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    except OSError:
        pass

    ca_resp = requests.get(CACERT_URL, timeout=30)
    ca_resp.raise_for_status()
    ca_path = bin_dir / "cacert.pem"
    ca_path.write_bytes(ca_resp.content)

    return {
        "curl_path": str(curl_path),
        "curl_source": curl_src,
        "curl_bytes": str(len(curl_bytes)),
        "cacert_path": str(ca_path),
        "cacert_bytes": str(len(ca_resp.content)),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch Kindle ARMv7 static curl + CA bundle.")
    parser.add_argument("--bin-dir", type=Path, default=DEFAULT_BIN_DIR)
    args = parser.parse_args()
    info = fetch_binaries(args.bin_dir)
    print(
        f"Fetched {info['curl_source']} -> {info['curl_path']} ({info['curl_bytes']} bytes)\n"
        f"Fetched Mozilla cacert.pem -> {info['cacert_path']} ({info['cacert_bytes']} bytes)"
    )


if __name__ == "__main__":
    main()
