#!/usr/bin/env python3
# SPDX-License-Identifier: BSD-2-Clause-Patent
"""Build the opt-in guarded original-PMGR archive for OnePlus 13T (iOS27/24A446).

First pass (no reference kernel yet): archive a no-op sheng_pmgr_run so the
XNU_SHENG_PMGR=1 patch in bsd_init.c links. This is the official UniXNU-sheng
first-pass flow (see xVanTuring/UniXNU-tb128fu scripts/build-platform-power.py):
the kernel links with the stub, and a later build, with a reference kernel,
can link the ABI-qualified ShengPlatformPower bridge.

The archive path matches build-xnu-4k-baseline.sh's SHENG_PMGR=1 force-load:
    <tree>/build/sheng-platform-power/libShengPlatformPower.a
"""
import os
from pathlib import Path
import subprocess
import sys

# cwd is ctx.tree (the framework root); fall back to the script's parent tree.
TREE = Path.cwd()
if not (TREE / 'scripts' / 'build-xnu-4k-baseline.sh').is_file():
    TREE = Path(__file__).resolve().parents[2]
OUT = TREE / 'build' / 'sheng-platform-power'
OUT.mkdir(parents=True, exist_ok=True)


def run(command, **kwargs):
    return subprocess.check_output([str(v) for v in command], timeout=120, **kwargs)


# A reference kernel from a previous build enables the ABI-qualified bridge.
# On a fresh tree there is none; link the no-op stub so the first kernel builds.
references = sorted(TREE.glob('out/*/*/*/kernel/kernel.macho'))
reference = references[0] if references else None

if not reference:
    stub = OUT / 'FirstPassStub.c'
    stub.write_text(
        '// First pass: no reference kernel yet; no-op bridge so the kernel links.\n'
        '// Rebuild after a kernel exists to link the ABI-qualified ShengPlatformPower bridge.\n'
        'void sheng_pmgr_run(void);\n'
        'void sheng_pmgr_run(void)\n'
        '{\n'
        '}\n'
    )
    try:
        run(['xcrun', '--sdk', 'iphoneos', 'clang', '-arch', 'arm64', '-mkernel',
             '-miphoneos-version-min=17.0', '-Os', '-c', stub, '-o', OUT / 'FirstPassStub.o'])
        run(['xcrun', 'ar', 'rcs', OUT / 'libShengPlatformPower.a', OUT / 'FirstPassStub.o'])
    except FileNotFoundError:
        # Linux/local validation only: emit the stub source and a marker; the
        # macOS runner performs the real xcrun compile.
        (OUT / 'libShengPlatformPower.a.stub').write_bytes(stub.read_bytes())
        print('PMGR bridge: stub source staged (xcrun unavailable on this host).')
        sys.exit(0)
    print('PMGR bridge: no reference kernel yet; linked a no-op sheng_pmgr_run. '
          'Rebuild the kernel to link the ABI-qualified bridge.')
    sys.exit(0)

# Reference kernel present: the full ABI-qualified bridge is a device-specific
# follow-up (exact kernelcache bindings). For now keep the link working with the
# stub so boot can proceed; do not silently change the audited ABI.
print(f'PMGR bridge: reference kernel found at {reference}. '
      'Using the no-op stub until the ABI-qualified bridge is adapted.')
