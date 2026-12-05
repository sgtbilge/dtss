"""Terminal and Teletype (TTY) I/O emulation for DTSS.

Supports standard interactive shells, non-interactive piped I/O (for testing and
scripting), optional Model 33 Teletype mode (uppercase normalization, overprinted
password mask), and optional baud-rate output pacing (e.g. 110 or 300 baud).
"""

from __future__ import annotations

import getpass
import os
import sys
import time
from typing import Callable, Optional, TextIO

try:
    import termios
    import tty as posix_tty
except ImportError:  # pragma: no cover (non-POSIX)
    termios = None  # type: ignore[assignment]
    posix_tty = None  # type: ignore[assignment]


def read_interactive_line(
    stdin: TextIO,
    stdout: TextIO,
    *,
    uppercase: bool = True,
) -> str:
    """Read a line from an interactive POSIX TTY, echoing uppercase live if enabled."""
    if not uppercase or termios is None or posix_tty is None:
        line = stdin.readline()
        if line == "":
            raise EOFError()
        line = line.rstrip("\r\n")
        return line.upper() if uppercase else line

    try:
        fd = stdin.fileno()
        old_settings = termios.tcgetattr(fd)
    except Exception:
        line = stdin.readline()
        if line == "":
            raise EOFError()
        return line.rstrip("\r\n").upper()

    buf: list[str] = []
    try:
        new_settings = termios.tcgetattr(fd)
        # cbreak mode with local ECHO disabled so we echo UPPERCASE live
        new_settings[3] &= ~(termios.ICANON | termios.ECHO)
        new_settings[6][termios.VMIN] = 1
        new_settings[6][termios.VTIME] = 0
        termios.tcsetattr(fd, termios.TCSADRAIN, new_settings)

        while True:
            raw_b = os.read(fd, 1)
            if not raw_b:
                raise EOFError()
            ch = raw_b.decode("utf-8", errors="ignore")
            if not ch:
                continue
            code = ord(ch)

            if ch in ("\r", "\n"):
                stdout.write("\n")
                stdout.flush()
                return "".join(buf)
            if code == 3:  # Ctrl-C
                stdout.write("\n")
                stdout.flush()
                raise KeyboardInterrupt()
            if code == 4:  # Ctrl-D
                if not buf:
                    stdout.write("\n")
                    stdout.flush()
                    raise EOFError()
                continue
            if code in (8, 127):  # Backspace / Delete
                if buf:
                    buf.pop()
                    stdout.write("\b \b")
                    stdout.flush()
                continue
            if code == 21:  # Ctrl-U: clear line
                if buf:
                    stdout.write("\b \b" * len(buf))
                    stdout.flush()
                    buf.clear()
                continue
            if code == 23:  # Ctrl-W: delete previous word
                erased = 0
                while buf and buf[-1] == " ":
                    buf.pop()
                    erased += 1
                while buf and buf[-1] != " ":
                    buf.pop()
                    erased += 1
                if erased:
                    stdout.write("\b \b" * erased)
                    stdout.flush()
                continue
            if code == 27:  # Escape sequence (e.g., arrow keys) — discard cleanly
                try:
                    nxt = os.read(fd, 1)
                    if nxt == b"[":
                        while True:
                            seq = os.read(fd, 1)
                            if not seq or (0x40 <= seq[0] <= 0x7E):
                                break
                except Exception:
                    pass
                continue
            if code < 32:
                continue

            out_ch = ch.upper()
            buf.append(out_ch)
            stdout.write(out_ch)
            stdout.flush()
    except KeyboardInterrupt:
        stdout.write("\n")
        stdout.flush()
        raise
    finally:
        termios.tcsetattr(fd, termios.TCSADRAIN, old_settings)


class DTSSInterrupt(Exception):
    """Raised when the user presses BREAK (Ctrl-C) during output or execution."""


class DTSSDisconnect(Exception):
    """Raised on EOF or BYE/GOODBYE disconnect."""


class Terminal:
    """Emulates a DTSS terminal / Teletype connection (TCFACE interface)."""

    def __init__(
        self,
        stdin: Optional[TextIO] = None,
        stdout: Optional[TextIO] = None,
        *,
        model33: bool = False,
        baud: int = 0,
        line_number: int = 110,
        full_duplex: bool = True,
        interactive: Optional[bool] = None,
        uppercase_input: Optional[bool] = None,
    ) -> None:
        self.stdin = stdin if stdin is not None else sys.stdin
        self.stdout = stdout if stdout is not None else sys.stdout
        self.model33 = model33
        self.baud = baud  # 0 = unlimited; 110 = 10 cps; 300 = 30 cps
        self.line_number = line_number
        self.full_duplex = full_duplex
        self.brief = False
        self.column = 0
        self.margin = 75
        self._divert_buffer: Optional[list[str]] = None
        self._suppress_output = False
        if interactive is None:
            try:
                self.interactive = bool(self.stdin.isatty() and self.stdout.isatty())
            except Exception:
                self.interactive = False
        else:
            self.interactive = interactive
        if uppercase_input is None:
            self.uppercase_input = bool(self.interactive or self.model33)
        else:
            self.uppercase_input = uppercase_input

    def set_divert(self, buf: Optional[list[str]]) -> None:
        """Divert terminal output to a list of strings (used by PERFORM $OUTPUT)."""
        self._divert_buffer = buf

    def set_suppress(self, suppress: bool) -> None:
        """Suppress terminal output (used by PERFORM $NO OUTPUT)."""
        self._suppress_output = suppress

    def is_output_suppressed(self) -> bool:
        return self._suppress_output or self._divert_buffer is not None

    def _format_out(self, text: str) -> str:
        if self.model33:
            return text.upper()
        return text

    def write(self, text: str, *, force_tty: bool = False) -> None:
        """Write text to the terminal (or diverted output buffer)."""
        out = self._format_out(text)
        if not force_tty:
            if self._divert_buffer is not None:
                self._divert_buffer.append(out)
                return
            if self._suppress_output:
                return

        if self.baud > 0 and self.interactive:
            # 110 baud = 10 chars/sec (11 bits/char); 300 baud = 30 chars/sec (10 bits/char)
            cps = max(1.0, self.baud / (11.0 if self.baud <= 110 else 10.0))
            delay = 1.0 / cps
            try:
                for ch in out:
                    self.stdout.write(ch)
                    self.stdout.flush()
                    if ch == "\n":
                        self.column = 0
                    elif ch == "\r":
                        self.column = 0
                    else:
                        self.column += 1
                    time.sleep(delay)
            except KeyboardInterrupt:
                self.stdout.write("\n")
                self.stdout.flush()
                self.column = 0
                raise DTSSInterrupt()
        else:
            self.stdout.write(out)
            self.stdout.flush()
            if "\n" in out:
                self.column = len(out.rsplit("\n", 1)[-1])
            elif "\r" in out:
                self.column = len(out.rsplit("\r", 1)[-1])
            else:
                self.column += len(out)

    def writeln(self, text: str = "", *, force_tty: bool = False) -> None:
        self.write(text + "\n", force_tty=force_tty)

    def readline(self, prompt: str = "", *, force_tty: bool = False) -> str:
        """Read a line from the terminal, raising DTSSInterrupt on Ctrl-C or DTSSDisconnect on EOF."""
        if prompt:
            self.write(prompt, force_tty=force_tty)
        try:
            if self.interactive and self.stdin is sys.stdin:
                line = read_interactive_line(
                    self.stdin,
                    self.stdout,
                    uppercase=self.uppercase_input,
                )
            else:
                raw = self.stdin.readline()
                if raw == "":
                    raise DTSSDisconnect()
                line = raw.rstrip("\r\n")
                if self.uppercase_input:
                    line = line.upper()
        except EOFError:
            raise DTSSDisconnect()
        except KeyboardInterrupt:
            if not (self.interactive and self.stdin is sys.stdin and self.uppercase_input):
                self.writeln("", force_tty=True)
            raise DTSSInterrupt()
        self.column = 0
        return line

    def read_password(self, prompt: str = "PASSWORD--") -> str:
        """Read a password using DTSS overprint mask (Model 33) or masked input."""
        if self.interactive and self.stdin is sys.stdin:
            if self.model33:
                # Authentic DTSS overprinted mask on a paper/TTY terminal:
                # prints M/W/X overprinted area, then reads without echo
                self.write("MMMMMMMM\rWWWWWWWW\rXXXXXXXX\r<-- PASSWORD ", force_tty=True)
                try:
                    pw = getpass.getpass(prompt="")
                except KeyboardInterrupt:
                    self.writeln("", force_tty=True)
                    raise DTSSInterrupt()
                except EOFError:
                    raise DTSSDisconnect()
                self.column = 0
                pw = pw.strip()
                return pw.upper() if self.uppercase_input else pw
            else:
                self.write(prompt, force_tty=True)
                try:
                    pw = getpass.getpass(prompt="")
                except KeyboardInterrupt:
                    self.writeln("", force_tty=True)
                    raise DTSSInterrupt()
                except EOFError:
                    raise DTSSDisconnect()
                self.column = 0
                pw = pw.strip()
                return pw.upper() if self.uppercase_input else pw
        else:
            return self.readline(prompt, force_tty=True).strip()

    def bell(self) -> None:
        if self.interactive:
            self.stdout.write("\a")
            self.stdout.flush()

    def ready(self) -> None:
        """Print the DTSS ready prompt (READY or * in BRIEF mode)."""
        if self.brief:
            self.writeln("*")
        else:
            self.writeln("READY")
