"""Terminal and Teletype (TTY) I/O emulation for DTSS.

Supports standard interactive shells, non-interactive piped I/O (for testing and
scripting), optional Model 33 Teletype mode (uppercase normalization, overprinted
password mask), and optional baud-rate output pacing (e.g. 110 or 300 baud).
"""

from __future__ import annotations

import codecs
import getpass
import os
import signal
import sys
import threading
import time
from dataclasses import dataclass
from typing import Callable, List, Optional, Sequence, TextIO, Union

try:
    import termios
    import tty as posix_tty
except ImportError:  # pragma: no cover (non-POSIX)
    termios = None  # type: ignore[assignment]
    posix_tty = None  # type: ignore[assignment]


@dataclass
class CompletionResult:
    """Result returned by a context-aware Tab completer."""

    replace_start: int
    matches: List[str]
    append_space: bool = False
    display_matches: Optional[List[str]] = None


Completer = Callable[[str], Optional[CompletionResult]]


def longest_common_prefix(items: Sequence[str]) -> str:
    """Return the longest common prefix of a non-empty sequence of strings."""
    if not items:
        return ""
    prefix = items[0]
    for item in items[1:]:
        limit = min(len(prefix), len(item))
        i = 0
        while i < limit and prefix[i] == item[i]:
            i += 1
        prefix = prefix[:i]
        if not prefix:
            break
    return prefix


def format_completion_columns(items: Sequence[str], max_width: int = 72) -> str:
    """Format completion candidates in columns fitting within max_width."""
    if not items:
        return ""
    col_width = max(len(x) for x in items) + 2
    cols = max(1, max_width // col_width)
    rows = (len(items) + cols - 1) // cols
    lines: List[str] = []
    for r in range(rows):
        row_parts: List[str] = []
        for c in range(cols):
            idx = c * rows + r
            if idx >= len(items):
                continue
            item = items[idx]
            if c < cols - 1 and (c + 1) * rows + r < len(items):
                row_parts.append(item.ljust(col_width))
            else:
                row_parts.append(item)
        lines.append("".join(row_parts).rstrip())
    return "\n".join(lines)


def _apply_inline_replacement(
    stdout: TextIO,
    buf: List[str],
    replace_start: int,
    new_tail: str,
) -> None:
    """Replace buf[replace_start:] with new_tail using minimal \\b \\b + plain text."""
    old_tail = "".join(buf[replace_start:])
    common = 0
    limit = min(len(old_tail), len(new_tail))
    while common < limit and old_tail[common] == new_tail[common]:
        common += 1
    erase_count = len(old_tail) - common
    if erase_count > 0:
        stdout.write("\b \b" * erase_count)
    suffix = new_tail[common:]
    if suffix:
        stdout.write(suffix)
    stdout.flush()
    buf[replace_start:] = list(new_tail)


def _handle_tab_completion(
    stdout: TextIO,
    buf: List[str],
    redraw_prompt: str,
    completer: Completer,
    last_was_tab: bool,
) -> bool:
    """Execute bash/zsh-style Tab completion; returns updated last_was_tab."""
    line = "".join(buf)
    try:
        res = completer(line)
    except Exception:
        res = None

    if res is None or not res.matches:
        stdout.write("\a")
        stdout.flush()
        return False

    matches = res.matches
    replace_start = max(0, min(len(buf), res.replace_start))
    old_tail = "".join(buf[replace_start:])

    if len(matches) == 1:
        target = matches[0]
        if res.append_space and not target.endswith((":", "[", ",", "(", "/", " ")):
            target += " "
        _apply_inline_replacement(stdout, buf, replace_start, target)
        return False

    lcp = longest_common_prefix(matches)
    if len(lcp) > len(old_tail) or (lcp != old_tail and len(lcp) == len(old_tail) and not last_was_tab):
        _apply_inline_replacement(stdout, buf, replace_start, lcp)
        stdout.write("\a")
        stdout.flush()
        return True

    if not last_was_tab:
        stdout.write("\a")
        stdout.flush()
        return True

    items = res.display_matches if res.display_matches else matches
    listing = format_completion_columns(items, max_width=72)
    stdout.write("\n" + listing + "\n" + redraw_prompt + "".join(buf))
    stdout.flush()
    return False


def _read_byte_retry(fd: int) -> bytes:
    """Read a single byte from fd, retrying if interrupted by a signal."""
    while True:
        try:
            return os.read(fd, 1)
        except InterruptedError:
            continue


def read_interactive_line(
    stdin: TextIO,
    stdout: TextIO,
    *,
    uppercase: bool = True,
    redraw_prompt: str = "",
    completer: Optional[Completer] = None,
    autocomplete_enabled: Union[bool, Callable[[], bool]] = False,
) -> str:
    """Read a line from an interactive POSIX TTY with optional uppercase echo & Tab completion."""
    if termios is None or posix_tty is None:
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
        line = line.rstrip("\r\n")
        return line.upper() if uppercase else line

    buf: List[str] = []
    decoder = codecs.getincrementaldecoder("utf-8")(errors="ignore")
    last_was_tab = False
    try:
        new_settings = termios.tcgetattr(fd)
        # cbreak mode with local ECHO disabled so we control echo & Tab completion live
        new_settings[3] &= ~(termios.ICANON | termios.ECHO)
        new_settings[6][termios.VMIN] = 1
        new_settings[6][termios.VTIME] = 0
        termios.tcsetattr(fd, termios.TCSADRAIN, new_settings)

        while True:
            raw_b = _read_byte_retry(fd)
            if not raw_b:
                raise EOFError()
            decoded = decoder.decode(raw_b, final=False)
            if not decoded:
                continue

            for ch in decoded:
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
                    last_was_tab = False
                    continue
                if code == 9:  # Tab
                    enabled = (
                        autocomplete_enabled()
                        if callable(autocomplete_enabled)
                        else bool(autocomplete_enabled)
                    )
                    if enabled and completer is not None:
                        last_was_tab = _handle_tab_completion(
                            stdout, buf, redraw_prompt, completer, last_was_tab
                        )
                    else:
                        last_was_tab = False
                    continue
                if code in (8, 127):  # Backspace / Delete
                    last_was_tab = False
                    if buf:
                        buf.pop()
                        stdout.write("\b \b")
                        stdout.flush()
                    continue
                if code == 21:  # Ctrl-U: clear line
                    last_was_tab = False
                    if buf:
                        stdout.write("\b \b" * len(buf))
                        stdout.flush()
                        buf.clear()
                    continue
                if code == 23:  # Ctrl-W: delete previous word
                    last_was_tab = False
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
                    last_was_tab = False
                    try:
                        nxt = _read_byte_retry(fd)
                        if nxt == b"[":
                            while True:
                                seq = _read_byte_retry(fd)
                                if not seq or (0x40 <= seq[0] <= 0x7E):
                                    break
                    except Exception:
                        pass
                    continue
                if code < 32:
                    last_was_tab = False
                    continue

                last_was_tab = False
                out_ch = ch.upper() if uppercase else ch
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
        autocomplete: bool = False,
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
        self.autocomplete = autocomplete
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
        self.install_autocomplete_signals()

    def install_autocomplete_signals(self) -> None:
        """Install SIGUSR1/SIGUSR2 handlers to toggle Tab autocomplete live."""
        if (
            hasattr(signal, "SIGUSR1")
            and hasattr(signal, "SIGUSR2")
            and threading.current_thread() is threading.main_thread()
        ):
            def _enable(_signum: int, _frame: object) -> None:
                self.autocomplete = True

            def _disable(_signum: int, _frame: object) -> None:
                self.autocomplete = False

            signal.signal(signal.SIGUSR1, _enable)
            signal.signal(signal.SIGUSR2, _disable)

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

    def readline(
        self,
        prompt: str = "",
        *,
        force_tty: bool = False,
        completer: Optional[Completer] = None,
    ) -> str:
        """Read a line from the terminal, raising DTSSInterrupt on Ctrl-C or DTSSDisconnect on EOF."""
        if prompt:
            self.write(prompt, force_tty=force_tty)
        try:
            if self.interactive and self.stdin is sys.stdin:
                line = read_interactive_line(
                    self.stdin,
                    self.stdout,
                    uppercase=self.uppercase_input,
                    redraw_prompt=self._format_out(prompt),
                    completer=completer,
                    autocomplete_enabled=lambda: self.autocomplete,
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
            if not (self.interactive and self.stdin is sys.stdin):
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
