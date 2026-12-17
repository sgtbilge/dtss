#!/usr/bin/env python3
"""Bare-Metal 1965 GE-265 Dartmouth Time-Sharing System (DTSS) Shell Emulator.

Assembles and boots the real 1965 Datanet-30 Executive (18-bit) and executes
Kemeny & Kurtz's 1965 Dartmouth BASIC Rev. 1 and Stephen Garland's 1965
Dartmouth ALGOL on an emulated 20-bit GE-235 CPU + 40-bit AAU connected via
CIU-930 DMA and a shared DSU-204 Dual-Access Disk.
"""

from __future__ import annotations

import argparse
import os
import sys

# Ensure repo root is importable when run directly
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from ge265.system import GE265System


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    p = argparse.ArgumentParser(
        prog="ge265.py",
        description=(
            "Bare-metal 1965 GE-265 Dartmouth Time-Sharing System emulator "
            "(18-bit Datanet-30 + 20-bit GE-235 + 40-bit AAU + DSU-204)."
        ),
    )
    p.add_argument(
        "--disk",
        metavar="PATH",
        help="Persist DSU-204 disk image (saved programs & catalogs) to JSON file.",
    )
    p.add_argument(
        "--tty33",
        action="store_true",
        help="Enable authentic Model 33 Teletype pacing (110 baud / 10 chars/sec).",
    )
    p.add_argument(
        "--baud",
        type=float,
        default=0.0,
        metavar="CPS",
        help="Custom output pacing in characters per second (0 = full speed).",
    )
    p.add_argument(
        "--raw",
        action="store_true",
        help="Wait at bare dial-in carrier without auto-sending HELLO.",
    )
    p.add_argument(
        "--no-banner",
        action="store_true",
        help="Suppress emulator startup info banner.",
    )
    p.add_argument(
        "--autocomplete",
        action="store_true",
        help="Enable bash-style Tab autocomplete (off by default).",
    )
    return p.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    baud_cps = 10.0 if args.tty33 and args.baud <= 0 else max(0.0, args.baud)

    sys_em = GE265System(disk_path=args.disk, baud_cps=baud_cps)
    if not args.no_banner:
        lib_names = sys_em.library_names()
        print(
            "GE-265 Bare-Metal Emulator (1965 DTSS: Datanet-30 + GE-235 + 40-bit AAU)\n"
            f"  D30Exec assembled: {len(sys_em.d30_asm.memory)} words (18-bit), entry {sys_em.d30_asm.entry:05o}\n"
            "  Systems: BASIC (1965 Rev. 1), ALGOL (1965 Garland Compiler+Runtime)\n"
            f"  1965 Library ({len(lib_names)} programs — OLD LIBCAT*** then LIST to browse):\n"
            f"    {', '.join(lib_names[:18])}\n"
            f"    {', '.join(lib_names[18:])}\n"
            "  Tip: Any 6-digit user number (e.g. 123456) works. Library names are 6 chars + ***\n"
            "       (e.g. 'PIE   ***', 'LUNAR ***', 'FTBALL***', 'ALGRK4***').\n"
            "       Keyboard input auto-uppercases. Ctrl-C = STOP; BYE (at READY.) or Ctrl-D = exit.\n"
            "------------------------------------------------------------------------",
            flush=True,
        )

    sys_em.run_interactive(auto_hello=not args.raw, autocomplete=args.autocomplete)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
