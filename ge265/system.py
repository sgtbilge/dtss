"""Full Dual-Processor 1965 GE-265 DTSS System Orchestrator.

Boots the real 1965 Datanet-30 Executive (assembled from ``src1965/D30Exec.txt``)
on the emulated 18-bit Datanet-30 CPU, connected via the emulated CIU-930 DMA
mailbox and shared DSU-204 Dual-Access Disk to the emulated 20-bit GE-235 CPU +
40-bit Auxiliary Arithmetic Unit running the real 1965 Dartmouth BASIC Rev. 1
and Stephen Garland's 1965 Dartmouth ALGOL Compiler + Runtime.
"""

from __future__ import annotations

import os
import signal
import sys
import threading
import time
from typing import Callable, Dict, List, Optional, Set

from .asm_d30 import Datanet30Assembler, D30AsmResult
from .cpu235 import GE235CPU
from .cpu_d30 import Datanet30CPU
from .dsu import DSU204
from .exec235 import GE235Executive

SRC1965_DIR = os.path.join(os.path.dirname(__file__), "src1965")


class GE265System:
    """Complete dual-processor 1965 GE-265 Time-Sharing System."""

    def __init__(
        self,
        *,
        disk_path: Optional[str] = None,
        tty_channel: int = 2,
        baud_cps: float = 0.0,
        date_str: Optional[str] = None,
        on_output: Optional[Callable[[str], None]] = None,
    ) -> None:
        self.tty_channel = tty_channel
        self.baud_cps = baud_cps
        self.on_output = on_output
        self._out_buf: List[str] = []

        # 1. Assemble the real 1965 Datanet-30 Executive from source
        d30_src_path = os.path.join(SRC1965_DIR, "D30Exec.txt")
        with open(d30_src_path, "r", encoding="latin-1") as f:
            d30_src = f.read()
        self.d30_asm: D30AsmResult = Datanet30Assembler().assemble(d30_src, "D30Exec.txt")
        if self.d30_asm.errors:
            raise RuntimeError(f"D30Exec assembly failed: {self.d30_asm.errors[:5]}")
        self.sym: Dict[str, int] = self.d30_asm.symbols

        # 2. Initialize shared Dual-Access DSU-204 disk
        self.dsu = DSU204(persist_path=disk_path)
        lpcw3 = self.sym["LPCW3"]
        self.dsu.register_catalog_bases(
            self.d30_asm.memory.get(lpcw3 + i, 0) for i in range(100)
        )
        lib_dir = os.path.join(SRC1965_DIR, "lib")
        if not (disk_path and self.dsu.load(disk_path)):
            today = date_str or time.strftime("%m/%d/65")
            self.dsu.format_system_disk(date_str=today, lib_dir=lib_dir)

        # 3. Initialize 20-bit GE-235 CPU + 40-bit AAU + GE-235 Executive
        self.cpu235 = GE235CPU()
        self.exec235 = GE235Executive(
            self.cpu235,
            self.dsu,
            tru_dir=os.path.join(SRC1965_DIR, "tru"),
        )

        # 4. Initialize 18-bit Datanet-30 CPU wired to GE-235 CIU-930 & DSU-204
        self.d30 = Datanet30CPU()
        self.d30.load_image(self.d30_asm.memory, entry=self.d30_asm.entry)
        self.d30.ge235_mem = self.cpu235.mem
        self.d30.on_ciu_api = self.exec235.on_api_interrupt
        self.d30.on_dsu_sel = self.dsu.on_d30_sel
        self.d30.on_dsu_csr = self.dsu.on_d30_csr
        self.d30.on_tty_output = self._handle_tty_char

        self.booted: bool = False
        self.autocomplete: bool = False
        self._current_line_out: str = ""
        self.last_prompt_text: str = ""
        self._saved_names: Set[str] = set()
        self._active_prog_name: str = ""

    def _handle_tty_char(self, ch: int, char: str) -> None:
        if ch != self.tty_channel:
            return
        self._out_buf.append(char)
        if char == "\n":
            if self._current_line_out.strip():
                self.last_prompt_text = self._current_line_out
            self._current_line_out = ""
        elif char != "\r":
            self._current_line_out += char
            if self._current_line_out.strip():
                self.last_prompt_text = self._current_line_out
        if self.on_output is not None:
            if char == "\r":
                return  # D30Exec sends CR+LF; omit raw CR for clean Unix terminals
            self.on_output(char)
            if self.baud_cps > 0:
                time.sleep(1.0 / self.baud_cps)

    # ------------------------------------------------------------------
    # Boot, Status, and Programmatic Interaction
    # ------------------------------------------------------------------

    def boot(self, *, dial_in: bool = True) -> None:
        """Cold-boot Datanet-30 Executive from LOAD and answer Teletype line."""
        self.d30.Q = 100
        self.d30.q_armed = True
        if dial_in:
            self.d30.bbu[self.tty_channel].dial_in()
        # Run until D30Exec completes LOAD (sector 0o400) and answers the line (LS2)
        for _ in range(150_000):
            self.d30.step()
            if (not dial_in and self.d30.interrupts_fired >= 20) or (
                dial_in and self.d30.mem[self.sym["$LSTT"] + self.tty_channel] == 2
            ):
                break
        self.booted = True

    def is_tty_idle(self) -> bool:
        """Return True when the Teletype is back in input mode with no pending work."""
        ch = self.tty_channel
        unit = self.d30.bbu[ch]
        if unit.rx_queue:
            return False
        if not unit.echoplex:
            return False
        if self.d30.mem[self.sym["$OUTFF"] + ch] != 0:
            return False
        if self.d30.mem[self.sym["$STAT"] + ch] != 0:
            return False
        if self.d30.mem[self.sym["$CNFL"] + ch] != 0:
            return False
        if (self.d30.mem[self.sym["$SW3"] + ch] & 0o400000) != 0:
            return False
        ttable = self.sym["TTABLE"]
        etable = self.sym["ETABLE"]
        for a in range(ttable, etable, 2):
            if self.d30.mem[a] != 0 and self.d30.mem[a + 1] == ch:
                return False
        return True

    def is_disconnected(self) -> bool:
        """Return True if D30Exec disconnected the Teletype (e.g. after BYE)."""
        ch = self.tty_channel
        lstt = self.d30.mem[self.sym["$LSTT"] + ch]
        return lstt in (0, 4)

    def wait_until_idle(
        self, min_idle_inters: int = 18, max_steps: Optional[int] = 25_000_000
    ) -> bool:
        """Step Datanet-30 (and GE-235 on CIU calls) until the Teletype awaits input."""
        idle_inters = 0
        last_inter = self.d30.interrupts_fired
        steps = 0
        while max_steps is None or steps < max_steps:
            self.d30.step()
            steps += 1
            if self.d30.interrupts_fired != last_inter:
                last_inter = self.d30.interrupts_fired
                if self.is_tty_idle():
                    idle_inters += 1
                    if idle_inters >= min_idle_inters:
                        return True
                else:
                    idle_inters = 0
        return False

    def send_line(self, line: str, *, max_steps: Optional[int] = 25_000_000) -> str:
        """Send one Teletype input line and return all output until next prompt."""
        self._out_buf.clear()
        self.d30.bbu[self.tty_channel].send_ascii(line.upper() + "\r")
        self.wait_until_idle(max_steps=max_steps)
        return "".join(self._out_buf).replace("\r", "")

    def send_stop(self) -> str:
        """Send STOP / BREAK signal to interrupt a running program or output."""
        self._out_buf.clear()
        self.d30.bbu[self.tty_channel].send_break()
        self.wait_until_idle(max_steps=4_000_000)
        return "".join(self._out_buf).replace("\r", "")

    def save_disk(self) -> None:
        if self.dsu.persist_path and self.dsu.dirty:
            self.dsu.save()

    @staticmethod
    def library_names() -> List[str]:
        lib_dir = os.path.join(SRC1965_DIR, "lib")
        if not os.path.isdir(lib_dir):
            return []
        return sorted(
            f.upper()
            for f in os.listdir(lib_dir)
            if os.path.isfile(os.path.join(lib_dir, f)) and not f.startswith(".")
        )

    # ------------------------------------------------------------------
    # Interactive Terminal REPL
    # ------------------------------------------------------------------

    def _track_submitted_line(self, line: str) -> None:
        """Track user-created/saved program names for GE-265 Tab completion."""
        up = line.strip().upper()
        if not up:
            return
        prompt = self.last_prompt_text.upper()
        if "NEW PROBLEM NAME" in prompt or "OLD PROBLEM NAME" in prompt:
            self._active_prog_name = up
            return
        parts = up.split(None, 1)
        cmd = parts[0]
        arg = parts[1].strip() if len(parts) > 1 else ""
        if cmd in ("NEW", "OLD", "RENAME") and arg:
            self._active_prog_name = arg
        elif cmd == "SAVE" and self._active_prog_name:
            self._saved_names.add(self._active_prog_name)
        elif cmd == "UNSAVE":
            target = arg or self._active_prog_name
            if target:
                self._saved_names.discard(target)

    def run_interactive(
        self,
        *,
        auto_hello: bool = True,
        uppercase_input: bool = True,
        autocomplete: bool = False,
    ) -> None:
        """Run an interactive Model 33/35 Teletype session in the terminal."""
        from dtss.complete import make_ge265_completer
        from dtss.tty import read_interactive_line

        self.autocomplete = autocomplete
        is_tty = bool(sys.stdin.isatty() and sys.stdout.isatty())
        ge_completer = make_ge265_completer(self)

        prev_usr1 = None
        prev_usr2 = None
        installed_signals = False
        if (
            hasattr(signal, "SIGUSR1")
            and hasattr(signal, "SIGUSR2")
            and threading.current_thread() is threading.main_thread()
        ):
            def _enable(_signum: int, _frame: object) -> None:
                self.autocomplete = True

            def _disable(_signum: int, _frame: object) -> None:
                self.autocomplete = False

            prev_usr1 = signal.signal(signal.SIGUSR1, _enable)
            prev_usr2 = signal.signal(signal.SIGUSR2, _disable)
            installed_signals = True

        def _write(ch: str) -> None:
            sys.stdout.write(ch)
            sys.stdout.flush()

        self.on_output = _write
        if not self.booted:
            self.boot(dial_in=True)

        if auto_hello:
            self.d30.bbu[self.tty_channel].send_ascii("HELLO\r")
            self.wait_until_idle()

        try:
            while True:
                if self.is_disconnected():
                    # Flush any final EOT / goodbye text
                    self.wait_until_idle(min_idle_inters=10, max_steps=500_000)
                    break

                try:
                    if is_tty and uppercase_input:
                        line = read_interactive_line(
                            sys.stdin,
                            sys.stdout,
                            uppercase=True,
                            redraw_prompt=self._current_line_out,
                            completer=ge_completer,
                            autocomplete_enabled=lambda: self.autocomplete,
                        )
                    else:
                        line = input()
                except EOFError:
                    break
                except KeyboardInterrupt:
                    if not (is_tty and uppercase_input):
                        sys.stdout.write("\n")
                        sys.stdout.flush()
                    self.send_stop()
                    continue

                self._track_submitted_line(line)
                self._current_line_out = ""
                self.d30.bbu[self.tty_channel].send_ascii(line.upper() + "\r")
                try:
                    self.wait_until_idle(max_steps=None)
                except KeyboardInterrupt:
                    sys.stdout.write("\n")
                    sys.stdout.flush()
                    self.send_stop()

                if self.is_disconnected():
                    self.wait_until_idle(min_idle_inters=10, max_steps=500_000)
                    break
        finally:
            if installed_signals:
                signal.signal(signal.SIGUSR1, prev_usr1)
                signal.signal(signal.SIGUSR2, prev_usr2)
            self.save_disk()
