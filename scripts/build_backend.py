"""Build the local sidecar on this host; never cross-compiles or starts a server."""
from __future__ import annotations

import argparse
import importlib.util
import os
from pathlib import Path
import platform
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]


def native_target() -> str:
    machine = platform.machine().lower()
    arch = {'arm64': 'aarch64', 'aarch64': 'aarch64', 'x86_64': 'x86_64', 'amd64': 'x86_64'}.get(machine)
    if arch is None:
        raise RuntimeError(f'Unsupported native architecture: {machine}')
    suffix = {'darwin': 'apple-darwin', 'win32': 'pc-windows-msvc', 'linux': 'unknown-linux-gnu'}.get(sys.platform)
    if suffix is None:
        raise RuntimeError(f'Unsupported native platform: {sys.platform}')
    return f'{arch}-{suffix}'


def build_command(output: Path) -> list[str]:
    return [sys.executable, '-m', 'PyInstaller', '--noconfirm', '--onefile',
            '--name', f'aitradingbot-service-{native_target()}',
            '--paths', str(ROOT), '--distpath', str(output),
            '--workpath', str(output / 'build'), '--specpath', str(output / 'spec'),
            '--hidden-import', 'uvicorn.logging', '--hidden-import', 'uvicorn.loops.auto',
            '--hidden-import', 'uvicorn.protocols.http.h11_impl', '--hidden-import', 'uvicorn.lifespan.on',
            '--hidden-import', 'src.strategy.service', '--hidden-import', 'MetaTrader5',
            '--collect-data', 'exchange_calendars', '--collect-data', 'pandas_market_calendars',
            # Owner limits and event traffic light: without them the risk check would block (fail safe).
            '--add-data', f"{ROOT / 'config' / 'risk_limits.json'}{os.pathsep}config",
            '--add-data', f"{ROOT / 'config' / 'eventi.json'}{os.pathsep}config",
            '--exclude-module', 'streamlit', '--exclude-module', 'matplotlib',
            # Local JSON/OHLC routes do not use image codecs or Arrow serialization.
            '--exclude-module', 'PIL', '--exclude-module', 'pyarrow',
            '--exclude-module', 'setuptools', '--exclude-module', 'pkg_resources',
            '--exclude-module', 'torch', '--exclude-module', 'tensorflow',
            # Test framework reached only through pandas' optional test helpers; never used at runtime.
            '--exclude-module', 'pytest', '--exclude-module', '_pytest',
            # orjson comes only with legacy ccxt (providers/); FastAPI uses it only if present. Kept out of the sidecar
            # (PYSEC-2026-4403..4406, no fixed release on 12 Dec 2026).
            '--exclude-module', 'orjson',
            # MIT requires MetaQuotes' notice in every copy: ship the wheel's own LICENSE.txt.
            *(['--copy-metadata', 'MetaTrader5'] if native_target() == 'x86_64-pc-windows-msvc' else []),
            # Optional keyring (B2): backends are found through entry points, so metadata and submodules are bundled.
            *(['--copy-metadata', 'keyring', '--collect-submodules', 'keyring']
              if native_target() == 'x86_64-pc-windows-msvc' and importlib.util.find_spec('keyring') else []),
            str(ROOT / 'packaging/backend/entrypoint.py')]


def mt5_sdk_missing() -> bool:
    """The Windows x64 installer must bundle the MT5 SDK (owner decision, 25 Nov 2026)."""
    return native_target() == 'x86_64-pc-windows-msvc' and importlib.util.find_spec('MetaTrader5') is None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output-dir', type=Path, default=ROOT / 'dist' / 'backend')
    parser.add_argument('--print-command', action='store_true')
    args = parser.parse_args()
    command = build_command(args.output_dir.resolve())
    if args.print_command:
        import shlex
        print(shlex.join(command))
        return
    if mt5_sdk_missing():
        sys.exit('MetaTrader5 SDK not installed: run pip install -r packaging/backend/requirements-mt5.txt, then rebuild.')
    subprocess.run(command, cwd=ROOT, check=True)


if __name__ == '__main__':
    main()
