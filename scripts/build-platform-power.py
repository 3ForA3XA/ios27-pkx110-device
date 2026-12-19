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

IMPORTANT (24A446 bring-up fix): the stub must be compiled with the kernel's
own C ABI, not a plain `xcrun clang -arch arm64`. The XNU link target is
`arm64e.kernel`; an object built with `-arch arm64` has the wrong Mach-O
subtype and is silently discarded by ld ("found architecture arm64, required
architecture arm64e.kernel"), leaving _sheng_pmgr_run undefined. We therefore
reuse the exact compile command recorded in startup.o.json (the same pattern
build-boot-progress.py and build-pagani-source-storage.py use) and validate
the object with kernel_target.check_object before archiving.
"""
import json
from pathlib import Path
import runpy
import subprocess
import sys

# cwd is ctx.tree (the framework root); fall back to the script's parent tree.
TREE = Path.cwd()
if not (TREE / 'scripts' / 'build-xnu-4k-baseline.sh').is_file():
    TREE = Path(__file__).resolve().parents[2]
OUT = TREE / 'build' / 'sheng-platform-power'
OUT.mkdir(parents=True, exist_ok=True)

# A reference kernel from a previous build enables the ABI-qualified bridge.
# On a fresh tree there is none; link the no-op stub so the first kernel builds.
references = sorted(TREE.glob('out/*/*/*/kernel/kernel.macho'))
reference = references[0] if references else None

stub = OUT / 'FirstPassStub.c'
stub.write_text(
    '// First pass: no reference kernel yet; no-op bridge so the kernel links.\n'
    '// Rebuild after a kernel exists to link the ABI-qualified ShengPlatformPower bridge.\n'
    'void sheng_pmgr_run(void);\n'
    'void sheng_pmgr_run(void)\n'
    '{\n'
    '}\n'
)

# The kernel compiler helpers live in the checked-out UniXNU framework tree.
# Reuse the recorded kernel compile command so the object's Mach-O subtype is
# arm64e.kernel, which is what the XNU link step requires.
compile_command = runpy.run_path(str(TREE / 'scripts' / 'build-arm-platform.py'))['compile_command']
check_object = runpy.run_path(str(TREE / 'scripts' / 'kernel_target.py'))['check_object']
recipe = TREE / 'build/xnu/ios-obj/DEVELOPMENT_ARM64_BCM2837/osfmk/DEVELOPMENT/startup.o.json'
record = json.loads(recipe.read_text().strip().rstrip(','))

obj = OUT / 'FirstPassStub.o'
command = compile_command(record, stub, obj)
# No kernel runtime helpers, no packet/PAC ABI surprises in this global symbol.
command += ['-ffreestanding', '-fno-builtin', '-fno-stack-protector', '-mgeneral-regs-only']
subprocess.run(command, cwd=record['directory'], check=True)
check_object(obj.read_bytes(), obj.name)

archive = OUT / 'libShengPlatformPower.a'
archive.unlink(missing_ok=True)
subprocess.run(['xcrun', 'ar', 'rcs', archive, obj], check=True)

if reference:
    print(f'PMGR bridge: reference kernel found at {reference}. '
          'Using the no-op stub until the ABI-qualified bridge is adapted.')
else:
    print('PMGR bridge: no reference kernel yet; linked a no-op sheng_pmgr_run '
          'with the kernel arm64e.kernel ABI. Rebuild the kernel to link the '
          'ABI-qualified bridge.')
