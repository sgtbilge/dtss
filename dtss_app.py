#!/usr/bin/env python3
"""Cross-platform CRT & Model 33 Teletype app launcher for Windows, Linux, and macOS.

Runs a zero-dependency localhost server wrapping both 1979/1980 DTSS (dtss.py)
and 1965 Bare-Metal GE-265 (ge265.py) and opens a standalone desktop window.
"""

from __future__ import annotations

import argparse
import signal
import sys
import threading

from dtss.webapp import DTSSAppServer, EmulatorBridge, open_app_window


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="dtss_app.py",
        description="Launch DTSS / GE-265 CRT & Model 33 Teletype Desktop App",
    )
    p.add_argument(
        "--system",
        choices=["dtss", "ge265"],
        default="dtss",
        help="Initial emulator to boot (default: dtss)",
    )
    p.add_argument(
        "--port",
        type=int,
        default=0,
        help="Local TCP port on 127.0.0.1 (default: ephemeral free port)",
    )
    p.add_argument(
        "--data-dir",
        default=None,
        help="Directory for persistent DTSS/GE-265 disk files (default: ~/.dtss)",
    )
    p.add_argument(
        "--no-demo",
        action="store_true",
        help="Start at interactive LOGIN prompt instead of auto-demo 123456/STU",
    )
    p.add_argument(
        "--no-open",
        action="store_true",
        help="Start server without opening a browser/app window",
    )
    p.add_argument(
        "--pipe",
        action="store_true",
        help="Force pipe transport instead of POSIX PTY (Windows-compatible mode)",
    )
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    bridge = EmulatorBridge(data_dir=args.data_dir, force_pipe=args.pipe)
    server = DTSSAppServer(bridge=bridge, host="127.0.0.1", port=args.port)
    port = server.server_address[1]
    url = f"http://127.0.0.1:{port}/"

    bridge.start(system=args.system, auto_demo=not args.no_demo)
    print(f"DTSS Terminal App listening at {url} (Ctrl-C to stop)", flush=True)

    stop_event = threading.Event()

    def _request_stop(_signum: int, _frame: object) -> None:
        stop_event.set()
        threading.Thread(target=server.shutdown_cleanly, daemon=True).start()

    for sig_name in ("SIGINT", "SIGTERM"):
        sig = getattr(signal, sig_name, None)
        if sig is not None:
            try:
                signal.signal(sig, _request_stop)
            except (ValueError, OSError):
                pass

    if not args.no_open:
        open_app_window(url)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        bridge.close_all_subscribers()
        bridge.stop()
        try:
            server.server_close()
        except Exception:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main())
