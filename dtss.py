#!/usr/bin/env python3
"""DTSS (Dartmouth Time-Sharing System, 1979/1980) Shell Emulator.

Usage:
  python3 dtss.py                  # Interactive login (try 431887/KEM or 123456/STU)
  python3 dtss.py --demo           # Auto-login as 123456/STU
  python3 dtss.py --model33        # Model 33 Teletype mode (uppercase + overprint mask)
  python3 dtss.py --baud 110       # Authentic 110-baud (10 cps) Teletype output pacing
  python3 dtss.py --user 431887 --pass KEM
"""

from __future__ import annotations

import argparse
import sys

from dtss.fs import DTSSFileSystem
from dtss.simon import SIMON
from dtss.tty import Terminal


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="dtss",
        description="Dartmouth Time-Sharing System (DTSS 1979/1980) Emulator",
    )
    p.add_argument(
        "--data-dir",
        default=None,
        help="Directory for persistent DTSS disk storage (default: ~/.dtss)",
    )
    p.add_argument(
        "--model33",
        "--tty",
        action="store_true",
        dest="model33",
        help="Model 33 Teletype mode (uppercase-only output & overprinted password mask)",
    )
    p.add_argument(
        "--baud",
        type=int,
        default=0,
        help="Simulate Teletype baud rate (e.g., 110 for Model 33, 300 for Terminet; 0 = instant)",
    )
    p.add_argument(
        "--line",
        type=int,
        default=110,
        help="Terminal line number shown in banner (default: 110)",
    )
    p.add_argument(
        "--user",
        default=None,
        help="Automatically sign on with this user number",
    )
    p.add_argument(
        "--pass",
        dest="password",
        default=None,
        help="Password for automatic sign-on",
    )
    p.add_argument(
        "--demo",
        action="store_true",
        help="Skip login prompt and sign on directly as student 123456/STU",
    )
    p.add_argument(
        "--live-catalog",
        action="store_true",
        help="Default Baker Library Online Catalog (BAKER/LIBRARY) to live Dartmouth Alma SRU (<=1982)",
    )
    p.add_argument(
        "--mixed-case",
        action="store_true",
        help="Allow lowercase keyboard input (by default all keyboard input is forced to UPPERCASE)",
    )
    p.add_argument(
        "--autocomplete",
        action="store_true",
        help="Enable bash-style Tab autocomplete (off by default)",
    )
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    fs = DTSSFileSystem(data_dir=args.data_dir)
    term = Terminal(
        model33=args.model33,
        baud=args.baud,
        line_number=args.line,
        uppercase_input=not args.mixed_case,
        autocomplete=args.autocomplete,
    )
    simon = SIMON(fs=fs, term=term, live_catalog=args.live_catalog)
    auto_user = "123456" if args.demo and not args.user else args.user
    auto_pass = "STU" if args.demo and not args.user else args.password
    try:
        simon.run_session(auto_user=auto_user, auto_pass=auto_pass)
    except KeyboardInterrupt:
        print("\nOFF")
    return 0


if __name__ == "__main__":
    sys.exit(main())
