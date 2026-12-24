#!/usr/bin/env python3
"""Fetch and verify the FairPlay engine blobs required by on-device unixnu-sapd.

Proprietary binaries are never stored in this repository. This script downloads
Apple Music 7.0.1 (arm64-v8a) from APKPure, verifies the archive SHA-256, extracts
libCoreFP.so and libstoreapi.so with extract-fp-engines.py, fetches Apple's
official OS X 10.9 AOSKit_x86_64 via fetch-aoskit.py, and verifies the staged
SHA-256 digests so CI builds are reproducible.

Output files (under --output):
  libCoreFP.so
  libstoreapi.so
  AOSKit_x86_64.zlib
"""
from __future__ import annotations

import argparse
import hashlib
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SAPD_SCRIPTS = ROOT / 'drivers/AppleAuthStore/sapd/scripts'

APPLE_MUSIC_URL = 'https://d.apkpure.com/b/XAPK/com.apple.android.music?versionCode=1622'
APPLE_MUSIC_XAPK_SHA256 = 'ffa26b2ab54386b37c25ecdd3420c3fc38122a601b9b8089e42373cb42376998'
BROWSER_UA = 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 Chrome/126 Safari/537.36'

EXPECTED_SHA256 = {
    'libCoreFP.so': '5676bd0b67f4451b15949d64688de1c11be72d3ee3a87b69daae8aacadb1420c',
    'libstoreapi.so': '5a1e808ec33fbeb7df9540eecbd1ebc368fc0ac58bdc9396e2d1d48e79d2dddc',
    'AOSKit_x86_64.zlib': 'cfd17bb70655947c14058bfaafa80ae6a16141909199299634e4fb72d1ede3ea',
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as f:
        for chunk in iter(lambda: f.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def file_matches(path: Path, digest: str) -> bool:
    return path.is_file() and sha256_file(path) == digest


def ensure_apple_music_xapk(cache_dir: Path) -> Path:
    cache_dir.mkdir(parents=True, exist_ok=True)
    xapk = cache_dir / 'AppleMusic-7.0.1-1622.xapk'
    if file_matches(xapk, APPLE_MUSIC_XAPK_SHA256):
        print(f'Using cached verified Apple Music XAPK: {xapk}')
        return xapk
    if xapk.exists():
        xapk.unlink()
    tmp = cache_dir / 'AppleMusic-7.0.1-1622.xapk.part'
    tmp.unlink(missing_ok=True)
    print(f'Downloading Apple Music 7.0.1 (1622) XAPK from APKPure...')
    try:
        subprocess.run([
            'curl', '-fL', '--retry', '5', '--retry-delay', '5', '--connect-timeout', '30',
            '--max-time', '900', '-A', BROWSER_UA, '-o', str(tmp), APPLE_MUSIC_URL,
        ], check=True)
    except subprocess.CalledProcessError as exc:
        tmp.unlink(missing_ok=True)
        raise SystemExit(f'Apple Music XAPK download failed: {exc}') from exc
    got = sha256_file(tmp)
    if got != APPLE_MUSIC_XAPK_SHA256:
        tmp.unlink(missing_ok=True)
        raise SystemExit(f'Apple Music XAPK sha256 mismatch: {got} != {APPLE_MUSIC_XAPK_SHA256}')
    tmp.replace(xapk)
    print(f'Verified Apple Music XAPK: {xapk.stat().st_size} bytes sha256={got[:16]}...')
    return xapk


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT / '.cache/fp-engines',
                        help='Output directory for verified fp-engines files')
    parser.add_argument('--cache-dir', type=Path, default=ROOT / '.cache/fp-engines-src',
                        help='Cache directory for the downloaded XAPK and AOSKit cache')
    args = parser.parse_args()

    out = args.output.expanduser().resolve()
    cache = args.cache_dir.expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)

    for script_name in ('extract-fp-engines.py', 'fetch-aoskit.py'):
        path = SAPD_SCRIPTS / script_name
        if not path.is_file():
            raise SystemExit(f'Missing AppleAuthStore helper: {path}')

    libs_ok = all(file_matches(out / name, EXPECTED_SHA256[name]) for name in ('libCoreFP.so', 'libstoreapi.so'))
    if libs_ok:
        print(f'Using cached verified FairPlay SAP libraries in {out}')
    else:
        xapk = ensure_apple_music_xapk(cache)
        subprocess.run([sys.executable, str(SAPD_SCRIPTS / 'extract-fp-engines.py'), str(xapk), str(out)], check=True)

    aoskit = out / 'AOSKit_x86_64.zlib'
    if file_matches(aoskit, EXPECTED_SHA256['AOSKit_x86_64.zlib']):
        print(f'Using cached verified AOSKit_x86_64.zlib in {out}')
    else:
        subprocess.run([
            sys.executable, str(SAPD_SCRIPTS / 'fetch-aoskit.py'),
            '--cache-dir', str(cache / 'aoskit'),
            '--output', str(out),
        ], check=True)

    for name, digest in EXPECTED_SHA256.items():
        path = out / name
        got = sha256_file(path) if path.is_file() else None
        if got != digest:
            raise SystemExit(f'fp-engines verification failed for {path}: sha256={got} expected={digest}')
    print('PASS: FairPlay engines staged in ' + str(out))
    for name in EXPECTED_SHA256:
        path = out / name
        print(f'  {name}: {path.stat().st_size} bytes sha256={EXPECTED_SHA256[name][:16]}...')


if __name__ == '__main__':
    main()
