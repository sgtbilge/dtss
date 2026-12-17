"""DTSS Simple Monitor (SIMON) & LOGIN Executive Shell.

Faithfully implements the 1979/1980 DTSS user interface from Chapter 3 & 4 of
Gordon M. Bull, "The Dartmouth Time-Sharing System" (1980) and the 1972 User's Guide.
"""

from __future__ import annotations

import datetime
import math
import re
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Set, Tuple

from dtss.complete import (
    make_calculate_completer,
    make_login_user_completer,
    make_new_or_old_completer,
    make_old_file_completer,
    make_simon_completer,
)
from dtss.explain import lookup_explain
from dtss.fs import (
    DEFAULT_PASSWORD,
    DTSSFile,
    DTSSFileSystem,
    SYSTEM_CODES,
    UserAccount,
    canonical_perms,
    dtss_date_header,
    dtss_time_header,
    format_octal_access,
    validate_filename,
    word_length,
)
from dtss.tty import DTSSDisconnect, DTSSInterrupt, Terminal

LINE_NUM_RE = re.compile(r"^\s*(\d{1,5})(?:\s(.*)|)$")
SUPPORTED_SYSTEMS = {"BASIC", "SBASIC", "ALGOL", "DXPL", "DATA"}


@dataclass
class CurrentFile:
    """In-memory working file + alter file maintained by SIMON (Sec. 3.1)."""

    name: str = "NONAME"
    system: str = "BASIC"
    numbered: bool = True
    lines: Dict[int, str] = field(default_factory=dict)
    raw_lines: List[str] = field(default_factory=list)
    alters: List[Tuple[int, Optional[str]]] = field(default_factory=list)
    permissions: Set[str] = field(default_factory=lambda: {"R", "W", "A", "L"})
    compiled: bool = False
    compiled_data: Optional[Dict[str, Any]] = None

    def clear(self) -> None:
        self.lines.clear()
        self.raw_lines.clear()
        self.alters.clear()
        self.compiled = False
        self.compiled_data = None
        self.numbered = True

    def add_alter(self, line_no: int, text: Optional[str]) -> None:
        """Record a line-numbered edit in the alter file (sorted on merge)."""
        if self.compiled:
            # Editing a compiled file turns it back into source text? In DTSS, compiled files cannot be altered directly.
            self.compiled = False
            self.compiled_data = None
        self.alters.append((line_no, text))

    def merge_alters(self) -> None:
        """Sort and merge the alter file into the current file (Sec. 3.1)."""
        if not self.alters:
            return
        if not self.numbered and self.raw_lines:
            # Convert existing raw lines? Keep numbered mode for line-numbered entries
            self.numbered = True
        for line_no, text in self.alters:
            if text is None:
                self.lines.pop(line_no, None)
            else:
                self.lines[line_no] = text
        self.alters.clear()

    def load_text(self, text: str) -> None:
        """Load file content, automatically detecting line-numbered vs unnumbered."""
        self.lines.clear()
        self.raw_lines.clear()
        self.alters.clear()
        if not text:
            self.numbered = True
            return
        raw = text.splitlines()
        parsed: Dict[int, str] = {}
        all_numbered = True
        for ln in raw:
            if not ln.strip():
                continue
            m = LINE_NUM_RE.match(ln)
            if m:
                lnum = int(m.group(1))
                body = m.group(2) if m.group(2) is not None else ""
                parsed[lnum] = body
            else:
                all_numbered = False
                break
        if all_numbered and parsed:
            self.numbered = True
            self.lines = parsed
        else:
            self.numbered = False
            self.raw_lines = raw

    def to_text(self, *, merge: bool = True) -> str:
        if merge:
            self.merge_alters()
        if self.numbered:
            if not self.lines:
                return ""
            out = []
            for num in sorted(self.lines):
                body = self.lines[num]
                if body:
                    out.append(f"{num} {body}")
                else:
                    out.append(f"{num}")
            return "\n".join(out) + "\n"
        if not self.raw_lines:
            return ""
        return "\n".join(self.raw_lines) + "\n"

    def length_words(self) -> int:
        return word_length(self.to_text(merge=True))


class SIMON:
    """DTSS Simple Monitor interactive session controller."""

    # Canonical command names (any unique >=3-char prefix matches, plus exact 2/3-char shortcuts)
    COMMANDS = [
        "BACK",
        "BAKER",
        "BRIEF",
        "BUILD",
        "BYE",
        "CALCULATE",
        "CATALOG",
        "COMPILE",
        "CREATE",
        "DCIS",
        "DDS",
        "EDIT",
        "ENTER",
        "EXECUTE",
        "EXIT",
        "EXPLAIN",
        "FULL",
        "GOODBYE",
        "HALF",
        "HELLO",
        "HELP",
        "IGNORE",
        "JOIN",
        "LENGTH",
        "LIBRARY",
        "LINK",
        "LIST",
        "LISTNH",
        "MAIL",
        "MUSIC",
        "NBRIEF",
        "NEW",
        "OLD",
        "OPAC",
        "PERFORM",
        "PERMIT",
        "QUIT",
        "RENAME",
        "REPLACE",
        "RUN",
        "RUNNH",
        "SAVE",
        "SCRATCH",
        "SCRIPT",
        "STATUS",
        "STOP",
        "SYNTH",
        "SYSTEM",
        "TIME",
        "TTY",
        "UNSAVE",
        "USERS",
        "VALIDATE",
        "XCALIBER",
        "XCALIBUR",
    ]

    def __init__(
        self,
        fs: DTSSFileSystem,
        term: Terminal,
        *,
        live_catalog: bool = False,
    ) -> None:
        self.fs = fs
        self.term = term
        self.live_catalog = live_catalog
        self.user: Optional[UserAccount] = None
        self.current_catalog: Optional[DTSSFile] = None
        self.current_catalog_path: str = ""
        self.current_file = CurrentFile()
        self.session_start: float = time.monotonic()
        self.session_cru: float = 0.0
        self.accumulated_brief_cru: float = 0.0
        self._perform_input_queue: List[str] = []
        self._perform_depth: int = 0
        self._cmd_prefix: str = ""  # e.g., "2) " during command sequences

    # ------------------------------------------------------------------
    # Sign-on / Session lifecycle (LOGIN module, Sec. 2.2.3)
    # ------------------------------------------------------------------

    def print_signon_banner(self) -> None:
        now = datetime.datetime.now()
        hhmm = now.strftime("%H:%M")
        date_s = now.strftime("%d %b %y").upper()
        n_users = 70 + (now.minute % 15)
        self.term.writeln("")
        self.term.writeln("DARTMOUTH TIME-SHARING")
        self.term.writeln(
            f"LINE {self.term.line_number:03d} ON AT {hhmm} {date_s}, {n_users:03d} USERS."
        )
        self.term.writeln("DTSS TILL 24:00.  LIST CCNEWS*** 10/31/79.")
        self.term.writeln("COMMUNICATIONS GAP???  RUN SUGGEST***.")
        self.term.writeln("")

    def login(self, auto_user: Optional[str] = None, auto_pass: Optional[str] = None) -> bool:
        """Perform DTSS LOGIN authentication and initial NEW OR OLD prompt."""
        self.session_start = time.monotonic()
        self.session_cru = 0.0
        self.accumulated_brief_cru = 0.0
        self.term.brief = False

        if auto_user is not None:
            acct = self.fs.authenticate(auto_user, auto_pass or "")
            if acct is None:
                self.term.writeln("ILLEGAL USER NUMBER OR PASSWORD")
                return False
            self._finish_login(acct, prompt_new_or_old=False)
            return True

        attempts = 0
        while attempts < 5:
            attempts += 1
            try:
                raw_user = self.term.readline(
                    "USER NUMBER--",
                    force_tty=True,
                    completer=make_login_user_completer(self.fs),
                ).strip()
            except DTSSInterrupt:
                self.term.writeln("STOP", force_tty=True)
                continue
            if not raw_user:
                continue
            if raw_user.upper() in ("BYE", "GOODBYE", "EXIT", "QUIT"):
                raise DTSSDisconnect()

            # Support USER,PASSWORD on one line (Sec. 2 of 1972 User's Guide)
            if "," in raw_user:
                uid, pw = raw_user.split(",", 1)
                uid = uid.strip()
                pw = pw.strip()
            else:
                uid = raw_user
                try:
                    pw = self.term.read_password("PASSWORD--")
                except DTSSInterrupt:
                    self.term.writeln("STOP", force_tty=True)
                    continue

            acct = self.fs.authenticate(uid, pw)
            if acct is None:
                self.term.writeln("ILLEGAL USER NUMBER OR PASSWORD")
                continue

            self._finish_login(acct, prompt_new_or_old=True)
            return True

        self.term.writeln("TOO MANY SIGN-ON ATTEMPTS.")
        return False

    def _finish_login(self, acct: UserAccount, *, prompt_new_or_old: bool) -> None:
        self.user = acct
        self.current_catalog = self.fs.user_catalogs[acct.user_number]
        self.current_catalog_path = f"*{acct.user_number}"
        self.current_file = CurrentFile(name="NONAME", system="BASIC")

        # Check for unread mail (Sec. 3.3.7 of 1980 manual)
        unread = sum(1 for m in acct.mail if not m.read)
        if unread > 0:
            self.term.writeln(
                f"YOU HAVE {unread} MAIL MESSAGE{'S' if unread != 1 else ''}. TYPE 'MAIL' TO READ."
            )

        # Auto-perform .SIGNON. if saved in user's catalog (Sec. 3.7 of 1980 manual!)
        if ".SIGNON." in self.current_catalog.entries:
            self._cmd_perform(".SIGNON.")
            return

        if not prompt_new_or_old:
            self.term.ready()
            return

        # Authentic NEW OR OLD-- prompt
        while True:
            try:
                resp = self.term.readline(
                    "NEW OR OLD--",
                    force_tty=True,
                    completer=make_new_or_old_completer(),
                ).strip()
            except DTSSInterrupt:
                self.term.writeln("STOP")
                self.term.ready()
                return
            if not resp:
                self.term.ready()
                return
            parts = resp.split(None, 1)
            head = parts[0].upper()
            rest = parts[1].strip() if len(parts) > 1 else ""
            if head == "NEW":
                if not rest:
                    rest = self.term.readline("NEW FILE NAME--", force_tty=True).strip()
                if self._cmd_new(rest):
                    self.term.ready()
                    return
            elif head == "OLD":
                if not rest:
                    rest = self.term.readline(
                        "OLD FILE NAME--",
                        force_tty=True,
                        completer=make_old_file_completer(self),
                    ).strip()
                if self._cmd_old(rest):
                    self.term.ready()
                    return
            else:
                # Allow any SIMON command directly at NEW OR OLD-- (like real DTSS!)
                sig = self.handle_line(resp)
                if sig == "BYE":
                    raise DTSSDisconnect()
                return

    def run_session(self, auto_user: Optional[str] = None, auto_pass: Optional[str] = None) -> None:
        """Main interactive loop for a DTSS terminal session."""
        self.print_signon_banner()
        while True:
            try:
                if not self.login(auto_user=auto_user, auto_pass=auto_pass):
                    return
                auto_user = None
                auto_pass = None
                # Command loop until HELLO (re-login) or BYE/EOF (disconnect)
                relogin = self._command_loop()
                if not relogin:
                    return
            except DTSSDisconnect:
                self._signoff(say_off=True)
                return

    def _command_loop(self) -> bool:
        """Read and dispatch lines until HELLO (returns True) or BYE/EOF (returns False)."""
        simon_completer = make_simon_completer(self)
        while True:
            try:
                line = self.term.readline(completer=simon_completer)
            except DTSSInterrupt:
                self.term.writeln("STOP")
                self.term.ready()
                continue
            except DTSSDisconnect:
                self._signoff(say_off=True)
                return False

            res = self.handle_line(line)
            if res == "BYE":
                self._signoff(say_off=True)
                return False
            if res == "HELLO":
                self._signoff(say_off=False)
                self.term.writeln("")
                return True

    def _signoff(self, *, say_off: bool) -> None:
        if self.user is None:
            return
        elapsed = max(0.0, time.monotonic() - self.session_start)
        self.user.total_connect_sec += elapsed
        self.user.total_cru += self.session_cru
        self.fs.save_disk()
        if say_off:
            hhmm = dtss_time_header()
            mins = int(elapsed // 60)
            secs = int(elapsed % 60)
            self.term.writeln(
                f"OFF AT {hhmm}  ELAPSED TERMINAL TIME {mins:02d}:{secs:02d}  "
                f"CRU {self.session_cru:.3f} SEC."
            )
        self.user = None

    # ------------------------------------------------------------------
    # Line & Command Sequence Dispatcher (Sec. 3.2 & 3.3)
    # ------------------------------------------------------------------

    def handle_line(self, line: str) -> Optional[str]:
        """Process one line entered in SIMON ready-state.

        Returns 'BYE', 'HELLO', or None.
        """
        stripped = line.strip()
        if not stripped:
            return None

        # 1. Line-numbered input -> append to alter file (NO READY printed!)
        m = LINE_NUM_RE.match(line)
        if m:
            line_no = int(m.group(1))
            body = m.group(2)
            # If solely a line number followed by CR, delete that line (Sec. 3.1)
            if body is None or body == "":
                self.current_file.add_alter(line_no, None)
            else:
                self.current_file.add_alter(line_no, body)
            return None

        # 2. Command sequence starting with a non-alphanumeric delimiter (Sec. 3.3)
        #    e.g., /OLD BATNUM***/RUN
        if not stripped[0].isalnum():
            delim = stripped[0]
            cmds = [c.strip() for c in stripped[1:].split(delim) if c.strip()]
            if not cmds:
                self.term.ready()
                return None
            completed = 0
            for idx, cmd_str in enumerate(cmds, 1):
                self._cmd_prefix = f"{idx}) "
                try:
                    m_ln = LINE_NUM_RE.match(cmd_str)
                    if m_ln:
                        line_no = int(m_ln.group(1))
                        body = m_ln.group(2)
                        self.current_file.add_alter(line_no, None if (body is None or body == "") else body)
                        ok, signal = True, None
                    else:
                        ok, signal = self._dispatch_single_command(cmd_str)
                except DTSSInterrupt:
                    self.term.writeln("STOP")
                    self._cmd_prefix = ""
                    self.term.writeln(f"{completed}) READY")
                    return None
                self._cmd_prefix = ""
                if signal in ("BYE", "HELLO"):
                    return signal
                if not ok:
                    return None
                completed = idx
            if self.term.brief:
                self.term.writeln(f"{completed}) *")
            else:
                self.term.writeln(f"{completed}) READY")
            return None

        # 3. Single command
        try:
            ok, signal = self._dispatch_single_command(stripped)
        except DTSSInterrupt:
            self.term.writeln("STOP")
            self.term.ready()
            return None

        if signal in ("BYE", "HELLO"):
            return signal
        self.term.ready()
        return None

    def _emit_error(self, msg: str) -> None:
        self.term.writeln(f"{self._cmd_prefix}{msg}")

    def _resolve_command_name(self, word: str) -> Optional[str]:
        w = word.upper()
        if w in self.COMMANDS:
            return w
        if w in ("LISN", "LISTNH"):
            return "LISTNH"
        if w in ("RUNN", "RUNNH"):
            return "RUNNH"
        if w == "CAT":
            return "CATALOG"
        if w == "EXP":
            return "EXPLAIN"
        if w == "EDI":
            return "EDIT"
        if w == "SYS":
            return "SYSTEM"
        if w == "SAV":
            return "SAVE"
        if w == "REP":
            return "REPLACE"
        if w == "UNS":
            return "UNSAVE"
        if w == "SCR":
            return "SCRATCH"
        if w == "REN":
            return "RENAME"
        if w == "PER":
            return "PERFORM"
        if w == "COM":
            return "COMPILE"
        if w == "EXE":
            return "EXECUTE"
        if w == "CAL":
            return "CALCULATE"
        if w == "BAC":
            return "BACK"
        if w == "BUI":
            return "BUILD"
        if w == "ENT":
            return "ENTER"
        if w == "BRI":
            return "BRIEF"
        if w == "NBR":
            return "NBRIEF"
        if w == "GOO":
            return "GOODBYE"
        if w == "HEL":
            return "HELLO"
        if w == "LEN":
            return "LENGTH"
        if w == "USE":
            return "USERS"
        if w == "IGN":
            return "IGNORE"
        if w == "MAI":
            return "MAIL"
        if w == "CRE":
            return "CREATE"
        if w == "STA":
            return "STATUS"
        if w == "VAL":
            return "VALIDATE"
        if w in ("EXI", "EXIT"):
            return "EXIT"
        if w in ("QUI", "QUIT"):
            return "QUIT"
        if w in ("JOI", "JOIN"):
            return "JOIN"
        if w in ("LIN", "LINK"):
            return "LINK"
        if w in ("XCA", "XCAL", "XCALIBER"):
            return "XCALIBER"
        if w == "XCALIBUR":
            return "XCALIBUR"
        if w in ("BAK", "BAKER"):
            return "BAKER"
        if w in ("LIB", "LIBRARY"):
            return "LIBRARY"
        if w in ("DCI", "DCIS"):
            return "DCIS"
        if w in ("OPA", "OPAC"):
            return "OPAC"
        if len(w) >= 3:
            matches = [c for c in self.COMMANDS if c.startswith(w)]
            if len(matches) == 1:
                return matches[0]
        return None

    def _dispatch_single_command(self, cmd_line: str) -> Tuple[bool, Optional[str]]:
        """Execute a single SIMON command. Returns (success, signal)."""
        # Handle forms like SAVE,PASS or SAVE;P where punctuation immediately follows command
        m = re.match(r"^([A-Za-z]+)(.*)$", cmd_line.strip())
        if not m:
            self._emit_error(f'ILLEGAL COMMAND "{cmd_line}"')
            return False, None

        verb_raw = m.group(1)
        rest = m.group(2).strip()
        cmd = self._resolve_command_name(verb_raw)
        if cmd is None:
            self._emit_error(f'WHAT? ("{verb_raw.upper()}" IS NOT A COMMAND; TYPE \'EXPLAIN COMMANDS\')')
            return False, None

        if cmd in ("BYE", "GOODBYE", "EXIT", "QUIT"):
            return True, "BYE"
        if cmd == "HELLO":
            return True, "HELLO"
        if cmd == "STOP":
            return True, None
        if cmd == "NEW":
            return self._cmd_new(rest), None
        if cmd == "OLD":
            return self._cmd_old(rest), None
        if cmd == "LIST":
            return self._cmd_list(rest, header=not self.term.brief), None
        if cmd == "LISTNH":
            return self._cmd_list(rest, header=False), None
        if cmd == "SAVE":
            return self._cmd_save(rest, is_replace=False), None
        if cmd == "REPLACE":
            return self._cmd_save(rest, is_replace=True), None
        if cmd == "UNSAVE":
            return self._cmd_unsave(rest), None
        if cmd == "SCRATCH":
            return self._cmd_scratch(rest), None
        if cmd == "RENAME":
            return self._cmd_rename(rest), None
        if cmd == "BUILD":
            return self._cmd_build(), None
        if cmd == "IGNORE":
            self.current_file.alters.clear()
            return True, None
        if cmd == "LENGTH":
            w = self.current_file.length_words()
            self.term.writeln(f"{w} WORDS ({w * 4} CHARACTERS)")
            return True, None
        if cmd == "SYSTEM":
            return self._cmd_system(rest), None
        if cmd == "RUN":
            return self._cmd_run(rest, header=not self.term.brief), None
        if cmd == "RUNNH":
            return self._cmd_run(rest, header=False), None
        if cmd == "COMPILE":
            return self._cmd_compile(), None
        if cmd == "EXECUTE":
            return self._cmd_execute(rest), None
        if cmd in ("JOIN", "LINK", "XCALIBER", "XCALIBUR"):
            return self._cmd_conference(cmd, rest), None
        if cmd in ("BAKER", "LIBRARY", "DCIS", "OPAC"):
            return self._cmd_baker_catalog(rest), None
        if cmd in ("DDS", "MUSIC", "SCRIPT", "SYNTH"):
            return self._cmd_synth(cmd, rest), None
        if cmd == "CATALOG":
            return self._cmd_catalog(rest), None
        if cmd == "ENTER":
            return self._cmd_enter(rest), None
        if cmd == "CREATE":
            return self._cmd_create(rest), None
        if cmd == "PERMIT":
            return self._cmd_permit(rest), None
        if cmd == "EDIT":
            return self._cmd_edit(rest), None
        if cmd == "PERFORM":
            return self._cmd_perform(rest), None
        if cmd in ("EXPLAIN", "HELP"):
            args = rest.split() if rest else (["COMMANDS"] if cmd == "HELP" else [])
            self.term.writeln(lookup_explain(args))
            return True, None
        if cmd == "CALCULATE":
            return self._cmd_calculate(rest), None
        if cmd == "MAIL":
            return self._cmd_mail(rest), None
        if cmd == "BACK":
            return self._cmd_back(rest), None
        if cmd == "STATUS":
            return self._cmd_status(), None
        if cmd == "BRIEF":
            self.term.brief = True
            return True, None
        if cmd == "NBRIEF":
            was_brief = self.term.brief
            self.term.brief = False
            if was_brief and self.accumulated_brief_cru > 0:
                self.term.writeln(f"BRIEF MODE CRU: {self.accumulated_brief_cru:.3f} SEC.")
                self.accumulated_brief_cru = 0.0
            return True, None
        if cmd == "FULL":
            self.term.full_duplex = True
            return True, None
        if cmd == "HALF":
            self.term.full_duplex = False
            return True, None
        if cmd == "TTY":
            assert self.user is not None
            duplex = "FULL" if self.term.full_duplex else "HALF"
            mode = "MODEL 33" if self.term.model33 else "ASCII"
            self.term.writeln(
                f"LINE {self.term.line_number:03d}  SYSTEM {self.current_file.system}  "
                f"USER {self.user.user_number}  CATALOG {self.current_catalog_path}  "
                f"FILE {self.current_file.name}  ({duplex} DUPLEX, {mode})"
            )
            return True, None
        if cmd == "TIME":
            elapsed = max(0.0, time.monotonic() - self.session_start)
            self.term.writeln(
                f"{dtss_date_header()}  {dtss_time_header()}  "
                f"CONNECT {int(elapsed)} SEC.  CRU {self.session_cru:.3f} SEC."
            )
            return True, None
        if cmd == "USERS":
            n_users = 70 + (datetime.datetime.now().minute % 15)
            self.term.writeln(f"{n_users} USERS CURRENTLY ON DTSS ({len(self.fs.users)} VALIDATED LOCAL ACCOUNTS).")
            return True, None
        if cmd == "VALIDATE":
            return self._cmd_validate(rest), None

        return False, None

    # ------------------------------------------------------------------
    # Elementary File Commands (Sec. 3.2 & 3.3.1)
    # ------------------------------------------------------------------

    def _cmd_new(self, rest: str) -> bool:
        name = rest.strip().upper()
        if not name:
            name = self.term.readline("NEW FILE NAME--", force_tty=True).strip().upper()
        if not validate_filename(name):
            self._emit_error(f'ILLEGAL FILE NAME "{name}" (1-8 CHARS: A-Z, 0-9, -, .)')
            return False
        self.current_file = CurrentFile(
            name=name,
            system=self.current_file.system if self.current_file.system != "DATA" else "BASIC",
            permissions={"R", "W", "A", "L"},
        )
        return True

    def _cmd_old(self, rest: str) -> bool:
        assert self.user is not None and self.current_catalog is not None
        spec = rest.strip()
        if not spec:
            spec = self.term.readline(
                "OLD FILE NAME--",
                force_tty=True,
                completer=make_old_file_completer(self),
            ).strip()
        res = self.fs.resolve_treename(self.user, self.current_catalog, self.current_catalog_path, spec)
        if res is None:
            self._emit_error(f'"{spec.upper()}" IS NOT AVAILABLE; TYPE \'EXPLAIN NOTAVAIL\'')
            return False
        if res.file is not None and res.file.is_catalog:
            self._emit_error(f'"{res.target_name}" IS A CATALOG; USE \'ENTER\' OR \'CATALOG OF\'')
            return False
        allowed, perms, err = self.fs.check_file_access(self.user, res, "OLD")
        if not allowed:
            self._emit_error(err)
            return False
        assert res.file is not None
        f = res.file
        f.touch_used()
        self.fs.save_disk()

        old_sys = self.current_file.system
        cf = CurrentFile(
            name=f.name,
            system=f.system,
            permissions=set(perms),
            compiled=f.compiled,
            compiled_data=f.compiled_data,
        )
        cf.load_text(f.content)
        self.current_file = cf
        if f.system != old_sys and not self.term.brief:
            self.term.writeln(f"***SYSTEM CHANGED TO {f.system}")
        return True

    def _cmd_list(self, rest: str, *, header: bool) -> bool:
        if self.current_file.compiled or ("L" not in self.current_file.permissions):
            if header:
                self.term.writeln(
                    f"\n{self.current_file.name:<16}{dtss_date_header():<14}{dtss_time_header()}\n"
                )
            self._emit_error(
                f'"{self.current_file.name}" MAY NOT BE LISTED; TYPE \'EXPLAIN LISTPERM\'.'
            )
            return False

        args = rest.strip().upper().split()
        mode = "NORMAL"
        start_line: Optional[int] = None
        end_line: Optional[int] = None

        for a in args:
            if a in ("CURRENT", "CUR"):
                mode = "CURRENT"
            elif a in ("ALTERS", "ALT"):
                mode = "ALTERS"
            elif "-" in a:
                p1, p2 = a.split("-", 1)
                if p1.isdigit():
                    start_line = int(p1)
                if p2.isdigit():
                    end_line = int(p2)
            elif a.isdigit():
                start_line = int(a)

        if header:
            self.term.writeln(
                f"\n{self.current_file.name:<16}{dtss_date_header():<14}{dtss_time_header()}\n"
            )

        if mode == "ALTERS":
            if not self.current_file.alters:
                return True
            for ln, txt in sorted(self.current_file.alters, key=lambda x: x[0]):
                if start_line is not None and ln < start_line:
                    continue
                if end_line is not None and ln > end_line:
                    continue
                if txt is None:
                    self.term.writeln(f"{ln}")
                else:
                    self.term.writeln(f"{ln} {txt}")
            return True

        if mode == "NORMAL":
            self.current_file.merge_alters()

        if self.current_file.numbered:
            nums = sorted(self.current_file.lines)
            if not nums:
                return True
            if start_line is not None and start_line > nums[-1]:
                # Per 1972 User's Guide p. 26: if start > max, print last line
                nums = [nums[-1]]
            else:
                if start_line is not None:
                    nums = [n for n in nums if n >= start_line]
                if end_line is not None:
                    nums = [n for n in nums if n <= end_line]
            for n in nums:
                body = self.current_file.lines[n]
                self.term.writeln(f"{n} {body}" if body else f"{n}")
        else:
            for ln in self.current_file.raw_lines:
                self.term.writeln(ln)
        return True

    def _parse_save_args(self, rest: str) -> Tuple[Optional[str], Optional[str], Optional[str]]:
        """Parse [<filename>][,<password>][;<accesses>] per Sec. 4.5.3."""
        access_spec: Optional[str] = None
        if ";" in rest:
            left, access_spec = rest.split(";", 1)
            access_spec = access_spec.strip()
        else:
            left = rest

        password: Optional[str] = None
        if "," in left:
            fname_part, password = left.split(",", 1)
            password = password.strip().upper()
        else:
            fname_part = left

        fname = fname_part.strip().upper() or None
        return fname, password, access_spec

    def _cmd_save(self, rest: str, *, is_replace: bool) -> bool:
        assert self.user is not None and self.current_catalog is not None
        fname_arg, pw_arg, acc_arg = self._parse_save_args(rest)
        target_spec = fname_arg if fname_arg else self.current_file.name

        if "R" not in self.current_file.permissions and not self.current_file.compiled:
            self._emit_error("INSUFFICIENT ACCESS ON CURRENT FILE")
            return False

        # Resolve target catalog & filename
        res = self.fs.resolve_treename(
            self.user, self.current_catalog, self.current_catalog_path, target_spec
        )
        if res is None:
            self._emit_error(f'ILLEGAL FILE SPECIFICATION "{target_spec}"')
            return False
        if not validate_filename(res.target_name):
            self._emit_error(f'ILLEGAL FILE NAME "{res.target_name}"')
            return False
        if res.is_library and not self.user.is_librarian:
            self._emit_error("SAVE DENIED--NO APPEND ACCESS ON PUBLIC LIBRARY")
            return False
        if not res.same_owner_catalog and not is_replace:
            self._emit_error("SAVE DENIED--NO APPEND ACCESS ON TARGET CATALOG")
            return False

        existing = res.file
        if not is_replace:
            if existing is not None:
                self._emit_error(
                    f'SAVE DENIED--DUPLICATE FILENAME "{res.target_name}"; TYPE \'EXPLAIN SAVREP\''
                )
                return False
        else:
            if existing is None:
                self._emit_error(f'"{res.target_name}" IS NOT SAVED')
                return False
            # Verify permission to replace existing file
            check_res = res
            if pw_arg is not None:
                check_res.supplied_password = pw_arg
            elif existing.password != DEFAULT_PASSWORD and not ({"R", "W", "A"} <= set(existing.unprotected)):
                # Prompt for password if needed
                supplied = self.term.read_password("FILE PASSWORD--").upper()
                check_res.supplied_password = supplied
                pw_arg = supplied
            allowed, _, err = self.fs.check_file_access(self.user, check_res, "REPLACE")
            if not allowed:
                self._emit_error(err)
                return False

        try:
            unprot, prot = self.fs.parse_save_accesses(
                acc_arg,
                password_supplied=(pw_arg is not None),
                compiled=self.current_file.compiled,
                is_replace=is_replace,
                existing=existing,
                is_owner_override=self.user.is_operator,
            )
        except ValueError as exc:
            self._emit_error(str(exc))
            return False

        text = self.current_file.to_text(merge=True)
        # Quota check
        used_words = self.fs.catalog_storage_words(self.fs.user_catalogs[self.user.user_number])
        new_words = word_length(text)
        if not res.is_library and (used_words + new_words) > self.user.catalog_quota_words:
            self._emit_error("CATALOG STORAGE QUOTA EXCEEDED")
            return False

        stored_pw = pw_arg if pw_arg is not None else (
            existing.password if (is_replace and existing is not None) else DEFAULT_PASSWORD
        )
        saved = DTSSFile(
            name=res.target_name,
            content=text,
            system=self.current_file.system,
            password=stored_pw,
            unprotected=unprot,
            protected=prot,
            compiled=self.current_file.compiled,
            compiled_data=self.current_file.compiled_data,
            owner_user=res.owner_user or self.user.user_number,
            is_library=res.is_library,
            use_count=(existing.use_count if existing is not None else 1),
        )
        saved.touch_modified()
        res.parent_catalog.entries[res.target_name] = saved
        self.fs.save_disk()
        return True

    def _cmd_unsave(self, rest: str) -> bool:
        assert self.user is not None and self.current_catalog is not None
        spec = rest.strip() or self.current_file.name
        res = self.fs.resolve_treename(self.user, self.current_catalog, self.current_catalog_path, spec)
        if res is None or res.file is None:
            name_disp = spec.split(",")[0].upper()
            self._emit_error(f'"{name_disp}" IS NOT SAVED')
            return False
        if res.file.is_catalog and res.file.entries:
            self._emit_error(f'CATALOG "{res.target_name}" IS NOT EMPTY')
            return False
        if (
            res.supplied_password is None
            and res.file.password != DEFAULT_PASSWORD
            and not ({"R", "W", "A"} <= set(res.file.unprotected))
        ):
            res.supplied_password = self.term.read_password("FILE PASSWORD--").upper()
        allowed, _, err = self.fs.check_file_access(self.user, res, "UNSAVE")
        if not allowed:
            self._emit_error(err)
            return False
        del res.parent_catalog.entries[res.target_name]
        self.fs.save_disk()
        return True

    def _cmd_scratch(self, rest: str) -> bool:
        assert self.user is not None and self.current_catalog is not None
        spec = rest.strip()
        if not spec:
            self.current_file.clear()
            return True
        res = self.fs.resolve_treename(self.user, self.current_catalog, self.current_catalog_path, spec)
        if res is None or res.file is None:
            self._emit_error(f'"{spec.split(",")[0].upper()}" IS NOT SAVED')
            return False
        if res.file.is_catalog:
            self._emit_error(f'MAY NOT SCRATCH CATALOG "{res.target_name}"')
            return False
        if (
            res.supplied_password is None
            and res.file.password != DEFAULT_PASSWORD
            and not ({"R", "W", "A"} <= set(res.file.unprotected))
        ):
            res.supplied_password = self.term.read_password("FILE PASSWORD--").upper()
        allowed, _, err = self.fs.check_file_access(self.user, res, "SCRATCH")
        if not allowed:
            self._emit_error(err)
            return False
        res.file.content = ""
        res.file.compiled = False
        res.file.compiled_data = None
        res.file.touch_modified()
        self.fs.save_disk()
        return True

    def _cmd_rename(self, rest: str) -> bool:
        name = rest.strip().upper()
        if not name:
            name = self.term.readline("NEW FILE NAME--", force_tty=True).strip().upper()
        if not validate_filename(name):
            self._emit_error(f'ILLEGAL FILE NAME "{name}"')
            return False
        self.current_file.name = name
        return True

    def _cmd_build(self) -> bool:
        """BUILD mode: append unnumbered lines until two consecutive blank lines (Sec. 3.3.1)."""
        self.current_file.merge_alters()
        if self.current_file.numbered and self.current_file.lines:
            # Convert existing numbered lines into raw lines
            self.current_file.raw_lines = [
                f"{n} {self.current_file.lines[n]}" if self.current_file.lines[n] else f"{n}"
                for n in sorted(self.current_file.lines)
            ]
            self.current_file.lines.clear()
        self.current_file.numbered = False

        blank_streak = 0
        while True:
            if self._perform_input_queue:
                ln = self._perform_input_queue.pop(0)
                if ln == "":
                    break
                self.current_file.raw_lines.append(ln)
                continue
            try:
                ln = self.term.readline()
            except DTSSInterrupt:
                self.term.writeln("STOP")
                return True
            if ln == "":
                blank_streak += 1
                if blank_streak >= 2:
                    # Drop the first trailing blank line that started the exit sequence
                    if self.current_file.raw_lines and self.current_file.raw_lines[-1] == "":
                        self.current_file.raw_lines.pop()
                    break
                self.current_file.raw_lines.append("")
            else:
                blank_streak = 0
                self.current_file.raw_lines.append(ln)
        return True

    # ------------------------------------------------------------------
    # Language Execution & Compilation (Sec. 3.2.6 & 3.3.2)
    # ------------------------------------------------------------------

    def _cmd_system(self, rest: str) -> bool:
        sys_name = rest.strip().upper()
        if sys_name == "XPL":
            sys_name = "DXPL"
        if not sys_name:
            self.term.writeln(f"CURRENT SYSTEM IS {self.current_file.system}")
            return True
        if sys_name not in SUPPORTED_SYSTEMS:
            # Check prefix
            matches = [s for s in SUPPORTED_SYSTEMS if s.startswith(sys_name)]
            if len(matches) == 1:
                sys_name = matches[0]
            else:
                self._emit_error(
                    f'SYSTEM "{sys_name}" NOT AVAILABLE. AVAILABLE: {", ".join(sorted(SUPPORTED_SYSTEMS))}'
                )
                return False
        self.current_file.system = sys_name
        return True

    def _program_input_reader(self) -> Callable[[str], str]:
        """Returns an input reader that honors PERFORM ?-lines before reading TTY."""
        def reader(prompt: str = "? ") -> str:
            if self._perform_input_queue:
                val = self._perform_input_queue.pop(0)
                self.term.writeln(f"{prompt}{val}")
                return val
            if self.term.is_output_suppressed():
                self.term.writeln("***SUPPLY INPUT", force_tty=True)
            return self.term.readline(prompt, force_tty=True)
        return reader

    def _execute_code(
        self,
        name: str,
        system: str,
        source: str,
        *,
        compiled: bool,
        compiled_data: Optional[Dict[str, Any]],
        header: bool,
    ) -> bool:
        assert self.user is not None and self.current_catalog is not None

        if system == "DATA":
            self._emit_error('CANNOT RUN A "DATA" FILE; USE \'SYSTEM BASIC\', \'SYSTEM ALGOL\', OR \'SYSTEM DXPL\'')
            return False

        if header:
            tag = " (COMPILED)" if compiled else ""
            self.term.writeln(
                f"\n{name + tag:<24}{dtss_date_header():<14}{dtss_time_header()}\n"
            )

        t0 = time.monotonic()
        try:
            if system in ("BASIC", "SBASIC"):
                from dtss.basic import BasicError, BasicInterpreter

                interp = BasicInterpreter(
                    term=self.term,
                    fs=self.fs,
                    user=self.user,
                    current_catalog=self.current_catalog,
                    current_catalog_path=self.current_catalog_path,
                    input_fn=self._program_input_reader(),
                )
                interp.run(source, precompiled=compiled_data if compiled else None)
            elif system == "ALGOL":
                from dtss.algol import AlgolError, AlgolInterpreter

                interp = AlgolInterpreter(
                    term=self.term,
                    input_fn=self._program_input_reader(),
                )
                interp.run(source)
            elif system == "DXPL":
                from dtss.xpl import XplInterpreter

                xpl_source = (
                    compiled_data["source"]
                    if (compiled and compiled_data and "source" in compiled_data)
                    else source
                )
                interp = XplInterpreter(
                    term=self.term,
                    input_fn=self._program_input_reader(),
                    fs=self.fs,
                    user=self.user,
                    current_catalog=self.current_catalog,
                    current_catalog_path=self.current_catalog_path,
                )
                interp.run(xpl_source)
            else:
                self._emit_error(f'SYSTEM "{system}" IS NOT EXECUTABLE')
                return False
        except DTSSInterrupt:
            self.term.writeln("\nSTOP")
            return False
        except Exception as exc:
            self.term.writeln(f"\n{exc}")
            return False
        finally:
            dt = max(0.001, time.monotonic() - t0)
            self.session_cru += dt
            if self.term.brief:
                self.accumulated_brief_cru += dt

        if not self.term.brief and header:
            self.term.writeln(f"\n{dt:.3f} SEC.")
        return True

    def _cmd_run(self, rest: str, *, header: bool) -> bool:
        if not self.current_file.compiled and "R" not in self.current_file.permissions:
            self._emit_error("INSUFFICIENT ACCESS TO RUN CURRENT FILE")
            return False
        sys_override = rest.strip().upper().split()[0] if rest.strip() else None
        if sys_override == "XPL":
            sys_override = "DXPL"
        system = self.current_file.system
        if sys_override and sys_override in SUPPORTED_SYSTEMS:
            system = sys_override
        source = self.current_file.to_text(merge=True)
        if not source.strip() and not self.current_file.compiled:
            self._emit_error("CURRENT FILE IS EMPTY")
            return False
        return self._execute_code(
            self.current_file.name,
            system,
            source,
            compiled=self.current_file.compiled,
            compiled_data=self.current_file.compiled_data,
            header=header,
        )

    def _cmd_compile(self) -> bool:
        """COMPILE current file into OBJECT with RWAXC access (Sec. 3.3.2 & 4.5.5)."""
        source = self.current_file.to_text(merge=True)
        system = self.current_file.system
        if not self.term.brief:
            self.term.writeln(
                f"\n{self.current_file.name:<16}{dtss_date_header():<14}{dtss_time_header()}\n"
            )
        try:
            if system in ("BASIC", "SBASIC"):
                from dtss.basic import compile_basic

                compiled_obj = compile_basic(source)
            elif system == "ALGOL":
                from dtss.algol import compile_algol

                compiled_obj = compile_algol(source)
            elif system == "DXPL":
                from dtss.xpl import compile_xpl

                compiled_obj = compile_xpl(source)
            else:
                self._emit_error(f'CANNOT COMPILE UNDER SYSTEM "{system}"')
                return False
        except Exception as exc:
            self.term.writeln(str(exc))
            self.term.writeln("COMPILATION FAILED")
            return False

        self.current_file.name = "OBJECT"
        self.current_file.compiled = True
        self.current_file.compiled_data = compiled_obj
        self.current_file.permissions = {"R", "W", "A", "X", "C"}
        self.term.writeln("COMPILATION SUCCESSFUL")
        return True

    def _cmd_execute(self, rest: str) -> bool:
        """EXECUTE <treename>: run a saved/library file without altering current file (Sec. 3.3.2)."""
        assert self.user is not None and self.current_catalog is not None
        spec = rest.strip()
        if not spec:
            self._emit_error("EXECUTE REQUIRES A FILE NAME")
            return False
        res = self.fs.resolve_treename(self.user, self.current_catalog, self.current_catalog_path, spec)
        if res is None or res.file is None:
            self._emit_error(f'"{spec.upper()}" IS NOT AVAILABLE; TYPE \'EXPLAIN NOTAVAIL\'')
            return False
        allowed, _, err = self.fs.check_file_access(self.user, res, "OLD")
        if not allowed:
            self._emit_error(err)
            return False
        f = res.file
        f.touch_used()
        self.fs.save_disk()
        return self._execute_code(
            f.name,
            f.system,
            f.content,
            compiled=f.compiled,
            compiled_data=f.compiled_data,
            header=not self.term.brief,
        )

    def _cmd_conference(self, cmd: str, rest: str) -> bool:
        """Launch XCaliber (X$C) / Conference XYZ via XCALIBER, JOIN, or LIN <conf> * X$C."""
        assert self.user is not None and self.current_catalog is not None
        from dtss.library_70s80s import _build_xcaliber_src

        room = "XYZ"
        tokens = [t.upper() for t in rest.replace("*", " ").split() if t.strip()]
        valid_rooms = {
            "XYZ": "XYZ",
            "CON": "XYZ",
            "THECON": "XYZ",
            "CAMELOT": "CAMELOT",
            "ROUNDTABLE": "CAMELOT",
            "KIEWIT": "KIEWIT",
            "FANTASIE": "FANTASIE",
            "SPECTRE": "SPECTRE",
        }
        if tokens:
            first = tokens[0]
            if first in valid_rooms:
                room = valid_rooms[first]
            elif first not in ("X$C", "XCALIBER", "XCALIBUR"):
                self._emit_error(
                    f'CONFERENCE "{first}" NOT FOUND. AVAILABLE: XYZ, CAMELOT, KIEWIT, FANTASIE, SPECTRE'
                )
                return False

        if room == "XYZ":
            return self._cmd_execute("XCALIBER***")
        if room == "FANTASIE":
            return self._cmd_execute("CONFLIB***:FANTASIE")
        if room == "SPECTRE":
            return self._cmd_execute("CONFLIB***:SPECTRE")

        # CAMELOT or KIEWIT direct join via X$C
        src = _build_xcaliber_src(room, f"XCALIBER ({room})")
        return self._execute_code(
            "XCALIBER",
            "BASIC",
            src,
            compiled=False,
            compiled_data=None,
            header=not self.term.brief,
        )

    def _cmd_baker_catalog(self, rest: str) -> bool:
        """Launch the 1979-1982 Baker Library Online Catalog (BRS/DTSS Pilot)."""
        from dtss.baker_catalog import BakerCatalogSession

        live = self.live_catalog
        query = rest.strip()
        parts = query.split(None, 1)
        if parts and parts[0].upper() in ("LIVE", "ONLINE"):
            live = True
            query = parts[1].strip() if len(parts) > 1 else ""
        elif parts and parts[0].upper() == "OFFLINE":
            live = False
            query = parts[1].strip() if len(parts) > 1 else ""

        t0 = time.monotonic()
        session = BakerCatalogSession(self.term, live_mode=live, era_cap=1982)
        session.run(initial_query=query)
        cru = max(0.012, (time.monotonic() - t0) * 0.05)
        self.session_cru += cru
        return True

    def _cmd_synth(self, cmd: str, rest: str) -> bool:
        """Launch the Bregman Electronic Music Studio / Dartmouth Digital Synthesizer."""
        from dtss.music import DartmouthSynthSession

        t0 = time.monotonic()
        session = DartmouthSynthSession(
            self.term,
            fs=self.fs,
            user=self.user,
            current_catalog=self.current_catalog,
            current_catalog_path=self.current_catalog_path,
            initial_arg=rest,
        )
        session.run()
        cru = max(0.010, (time.monotonic() - t0) * 0.05)
        self.session_cru += cru
        return True

    # ------------------------------------------------------------------
    # CATALOG, ENTER, CREATE, PERMIT (Sec. 3.3.4, 3.3.6, 3.8.3, 4.5)
    # ------------------------------------------------------------------

    def _cmd_enter(self, rest: str) -> bool:
        assert self.user is not None
        target = rest.strip() or "*MYCAT"
        found = self.fs.get_catalog_by_path(self.user, target)
        if found is None:
            self._emit_error(f'CATALOG "{target.upper()}" NOT FOUND')
            return False
        cat, path = found
        # Check access to another user's catalog
        if cat.owner_user and cat.owner_user != self.user.user_number and not self.user.is_operator:
            if "S" not in cat.unprotected and "R" not in cat.unprotected:
                self._emit_error(f'ACCESS DENIED TO CATALOG "{path}"')
                return False
        self.current_catalog = cat
        self.current_catalog_path = path
        return True

    def _cmd_create(self, rest: str) -> bool:
        """Create a subcatalog in the user's current catalog."""
        assert self.user is not None and self.current_catalog is not None
        name = rest.strip().upper()
        if not validate_filename(name):
            self._emit_error(f'ILLEGAL CATALOG NAME "{name}"')
            return False
        if self.current_catalog.is_library and not self.user.is_librarian:
            self._emit_error("ACCESS DENIED--CANNOT CREATE IN PUBLIC LIBRARY")
            return False
        if name in self.current_catalog.entries:
            self._emit_error(f'DUPLICATE ENTRY "{name}"')
            return False
        self.current_catalog.entries[name] = DTSSFile(
            name=name,
            is_catalog=True,
            unprotected="COSRWA",
            protected="COSRWA",
            owner_user=self.user.user_number,
        )
        self.fs.save_disk()
        return True

    def _cmd_permit(self, rest: str) -> bool:
        """Convenience command to inspect or alter access permissions on a saved file.
        Format: PERMIT <file>[,<pw>];<accesses>
        """
        assert self.user is not None and self.current_catalog is not None
        if not rest.strip():
            self._emit_error("USAGE: PERMIT <FILENAME>[,<PASSWORD>];<ACCESSES>")
            return False
        fname, pw, acc = self._parse_save_args(rest)
        if not fname:
            fname = self.current_file.name
        res = self.fs.resolve_treename(self.user, self.current_catalog, self.current_catalog_path, fname)
        if res is None or res.file is None:
            self._emit_error(f'"{fname}" IS NOT SAVED')
            return False
        if not res.same_owner_catalog and not self.user.is_operator:
            self._emit_error(f'INSUFFICIENT ACCESS TO ALTER "{fname}"')
            return False
        if acc is None:
            f = res.file
            oct_acc = format_octal_access(f.unprotected, f.protected, f.system, is_catalog=f.is_catalog)
            self.term.writeln(
                f"{f.name:<10} ACCESS: {f.unprotected or '-':<8},{f.protected or '-':<8} "
                f"OCTAL: {oct_acc}  SYSTEM: {f.system}"
            )
            return True
        try:
            unprot, prot = self.fs.parse_save_accesses(
                acc,
                password_supplied=(pw is not None),
                compiled=res.file.compiled,
                is_owner_override=self.user.is_operator,
            )
        except ValueError as exc:
            self._emit_error(str(exc))
            return False
        res.file.unprotected = unprot
        res.file.protected = prot
        if pw is not None:
            res.file.password = pw
        res.file.touch_modified()
        self.fs.save_disk()
        return True

    def _cmd_catalog(self, rest: str) -> bool:
        """Full DTSS CATALOG command with authentic options (Sec. 3.8.3 p. 58-60)."""
        assert self.user is not None and self.current_catalog is not None

        # Split optional '; file1 file2 ...' filter
        filter_names: Optional[Set[str]] = None
        if ";" in rest:
            opt_part, files_part = rest.split(";", 1)
            filter_names = {x.strip().upper() for x in re.split(r"[\s,]+", files_part) if x.strip()}
        else:
            opt_part = rest

        tokens = [t.strip().upper() for t in re.split(r"[\s,]+", opt_part) if t.strip()]

        target_cat = self.current_catalog
        target_path = self.current_catalog_path
        cols: List[str] = []
        sort_key = "NAME"
        sort_rev = False
        no_sort = False
        no_header = False
        to_current = False
        show_storage = False
        explain_opts = False

        valid_opts = {
            "ACCESS", "ALL", "CURRENT", "DATES", "DLM", "DLU", "EVERYTHING",
            "EXPLAIN", "LENGTH", "NAME", "NHEADER", "NSORT", "OACCESSES",
            "OF", "OLENGTH", "RATIO", "RSORT", "SORT", "STORAGE", "SYSTEM", "USE",
        }

        i = 0
        while i < len(tokens):
            tok = tokens[i]
            # Prefix-match option (min 3 chars, or exact 2-char OF)
            matched: Optional[str] = None
            if tok in valid_opts:
                matched = tok
            elif len(tok) >= 3:
                cands = [o for o in valid_opts if o.startswith(tok)]
                if len(cands) == 1:
                    matched = cands[0]
            if matched is None:
                self._emit_error(f"Illegal option: {tok}")
                self.term.writeln("STOP")
                return False

            if matched == "EXPLAIN":
                explain_opts = True
            elif matched == "OF":
                if i + 1 >= len(tokens):
                    self._emit_error("MISSING CATALOG NAME AFTER 'OF'")
                    return False
                i += 1
                cat_spec = tokens[i]
                # Support OF SUBLIB***:FILE shorthand
                if ":" in cat_spec and not cat_spec.startswith("*"):
                    cpart, fpart = cat_spec.split(":", 1)
                    found = self.fs.get_catalog_by_path(self.user, cpart)
                    if filter_names is None:
                        filter_names = {fpart}
                    else:
                        filter_names.add(fpart)
                else:
                    found = self.fs.get_catalog_by_path(self.user, cat_spec)
                if found is None:
                    self._emit_error(f'CATALOG "{cat_spec}" NOT FOUND')
                    return False
                target_cat, target_path = found
            elif matched in ("SORT", "RSORT"):
                sort_rev = matched == "RSORT"
                if i + 1 < len(tokens) and tokens[i + 1] in ("NAME", "LENGTH", "DLM", "DLU", "USE", "SYSTEM"):
                    i += 1
                    sort_key = tokens[i]
                else:
                    sort_key = "NAME"
            elif matched == "NSORT":
                no_sort = True
            elif matched == "NHEADER":
                no_header = True
            elif matched == "CURRENT":
                to_current = True
            elif matched == "STORAGE":
                show_storage = True
            elif matched == "ALL":
                for c in ("NAME", "LENGTH", "ACCESS", "DLM", "DLU", "USE"):
                    if c not in cols:
                        cols.append(c)
            elif matched == "EVERYTHING":
                for c in ("NAME", "LENGTH", "OLENGTH", "ACCESS", "OACCESSES", "DLM", "DLU", "USE", "SYSTEM"):
                    if c not in cols:
                        cols.append(c)
                show_storage = True
            elif matched == "DATES":
                for c in ("DLM", "DLU"):
                    if c not in cols:
                        cols.append(c)
            else:
                if matched not in cols:
                    cols.append(matched)
            i += 1

        if explain_opts:
            self.term.writeln(lookup_explain(["CATALOG", "COMMAND"]))
            return True

        if not cols:
            cols = ["NAME"]
        elif "NAME" not in cols:
            cols.insert(0, "NAME")

        entries = list(target_cat.entries.values())
        if filter_names is not None:
            entries = [e for e in entries if e.name.upper() in filter_names]

        if not no_sort:
            key_fns: Dict[str, Callable[[DTSSFile], Any]] = {
                "NAME": lambda e: e.name,
                "LENGTH": lambda e: e.length_words,
                "DLM": lambda e: e.dlm,
                "DLU": lambda e: e.dlu,
                "USE": lambda e: e.use_count,
                "SYSTEM": lambda e: e.system,
            }
            entries.sort(key=key_fns.get(sort_key, lambda e: e.name), reverse=sort_rev)

        out_lines: List[str] = []
        if not no_header and not self.term.brief:
            total_w = self.fs.catalog_storage_words(target_cat)
            hdr = f"CATALOG OF {target_path}   {dtss_date_header()}   {dtss_time_header()}"
            out_lines.append(hdr)
            if show_storage or len(cols) > 1:
                out_lines.append(f"FILES: {len(entries)}   TOTAL STORAGE: {total_w} WORDS")
            out_lines.append("")

        if cols == ["NAME"]:
            # Compact multi-column listing (5 columns across 75 chars, authentic DTSS!)
            row: List[str] = []
            for e in entries:
                disp = f"({e.name})" if e.migrated else (f"{e.name}:" if e.is_catalog else e.name)
                row.append(f"{disp:<14}")
                if len(row) == 5:
                    out_lines.append("".join(row).rstrip())
                    row = []
            if row:
                out_lines.append("".join(row).rstrip())
            if not entries:
                out_lines.append("(CATALOG IS EMPTY)")
        else:
            # Tabular listing
            headers_map = {
                "NAME": ("NAME", 12),
                "LENGTH": ("LENGTH", 8),
                "OLENGTH": ("OLEN", 9),
                "ACCESS": ("ACCESS", 17),
                "OACCESSES": ("OCTAL-ACCESS", 14),
                "DLM": ("DLM", 10),
                "DLU": ("DLU", 10),
                "USE": ("USE", 5),
                "RATIO": ("RATIO", 7),
                "SYSTEM": ("SYSTEM", 8),
            }
            hdr_line = "".join(f"{headers_map[c][0]:<{headers_map[c][1]}}" for c in cols if c in headers_map)
            out_lines.append(hdr_line.rstrip())
            out_lines.append("-" * len(hdr_line.rstrip()))
            for e in entries:
                parts: List[str] = []
                for c in cols:
                    if c == "NAME":
                        disp = f"{e.name}:" if e.is_catalog else e.name
                        parts.append(f"{disp:<12}")
                    elif c == "LENGTH":
                        parts.append(f"{e.length_words:<8}")
                    elif c == "OLENGTH":
                        parts.append(f"{e.length_words:06o}   ")
                    elif c == "ACCESS":
                        acc_s = f"{e.unprotected or '-'},{e.protected or '-'}"
                        parts.append(f"{acc_s:<17}")
                    elif c == "OACCESSES":
                        oct_s = format_octal_access(e.unprotected, e.protected, e.system, is_catalog=e.is_catalog)
                        parts.append(f"{oct_s:<14}")
                    elif c == "DLM":
                        parts.append(f"{e.dlm:<10}")
                    elif c == "DLU":
                        parts.append(f"{e.dlu:<10}")
                    elif c == "USE":
                        parts.append(f"{e.use_count:<5}")
                    elif c == "RATIO":
                        parts.append(f"{min(100, e.use_count * 10):>3}%   ")
                    elif c == "SYSTEM":
                        sys_disp = "CAT" if e.is_catalog else (e.system if e.system != "DATA" else "****")
                        parts.append(f"{sys_disp:<8}")
                out_lines.append("".join(parts).rstrip())

        if to_current:
            # Sec. 3.5 p. 41: CURRENT writes output into current file renamed .RESULT.
            self.current_file = CurrentFile(name=".RESULT.", system="DATA", numbered=False)
            self.current_file.raw_lines = out_lines
        else:
            for ln in out_lines:
                self.term.writeln(ln)
        return True

    # ------------------------------------------------------------------
    # Dartmouth EDIT Utility (Sec. 3.8.2 & 3.8.3 p. 55, 57)
    # ------------------------------------------------------------------

    def _cmd_edit(self, rest: str) -> bool:
        assert self.user is not None and self.current_catalog is not None
        if not rest.strip():
            self.term.writeln(
                "Available functions are: APPEND, DELETE, DESEQUENCE, EXTRACT,\n"
                "INSERT, JOIN, LIST, LOCATE, MOVE, PAGE, RESEQUENCE, PRINT,\n"
                "SEQUENCE, DUPLICATE, MERGE, EXPLAIN, HELP AND STRING."
            )
            return True

        parts = rest.strip().split(None, 1)
        func_raw = parts[0].upper()
        arg = parts[1].strip() if len(parts) > 1 else ""

        funcs = [
            "APPEND", "DELETE", "DESEQUENCE", "DUPLICATE", "EXPLAIN", "EXTRACT",
            "HELP", "INSERT", "JOIN", "LIST", "LOCATE", "MERGE", "MOVE",
            "PAGE", "PRINT", "RESEQUENCE", "SEQUENCE", "STRING",
        ]
        func: Optional[str] = None
        if func_raw in funcs:
            func = func_raw
        elif len(func_raw) >= 3:
            m = [f for f in funcs if f.startswith(func_raw)]
            if len(m) == 1:
                func = m[0]

        if func is None:
            self._emit_error("Function not available. Type: EDIT HELP")
            self.term.writeln("STOP")
            return False

        if func == "HELP":
            self.term.writeln(
                "Available functions are: APPEND, DELETE, DESEQUENCE, EXTRACT,\n"
                "INSERT, JOIN, LIST, LOCATE, MOVE, PAGE, RESEQUENCE, PRINT,\n"
                "SEQUENCE, DUPLICATE, MERGE, EXPLAIN, HELP AND STRING.\n"
                "For an explanation of a function, type:\n"
                "  EXPLAIN EDIT NAME\n"
                'where "NAME" is the name of an EDIT function.'
            )
            return True

        if func == "EXPLAIN":
            self.term.writeln(lookup_explain(["EDIT", arg or "HELP"]))
            return True

        self.current_file.merge_alters()

        if func == "LIST":
            # Authentic DTSS EDIT LIST: prints lines in descending line-number order (p. 55!)
            if self.current_file.numbered:
                for n in sorted(self.current_file.lines, reverse=True):
                    b = self.current_file.lines[n]
                    self.term.writeln(f"{n} {b}" if b else f"{n}")
            else:
                for ln in reversed(self.current_file.raw_lines):
                    self.term.writeln(ln)
            return True

        if func in ("PRINT", "PAGE"):
            return self._cmd_list(arg, header=False)

        if func == "LOCATE":
            if not arg:
                self._emit_error("EDIT LOCATE REQUIRES A SEARCH STRING")
                return False
            found = 0
            if self.current_file.numbered:
                for n in sorted(self.current_file.lines):
                    b = self.current_file.lines[n]
                    if arg.upper() in b.upper():
                        self.term.writeln(f"{n} {b}")
                        found += 1
            else:
                for idx, ln in enumerate(self.current_file.raw_lines, 1):
                    if arg.upper() in ln.upper():
                        self.term.writeln(f"{idx}: {ln}")
                        found += 1
            if found == 0:
                self.term.writeln("NOT FOUND")
            return True

        if func == "DELETE":
            if not self.current_file.numbered:
                self._emit_error("EDIT DELETE REQUIRES A LINE-NUMBERED FILE")
                return False
            lo, hi = self._parse_line_range(arg)
            if lo is None:
                self._emit_error("USAGE: EDIT DELETE <LINE1>[-<LINE2>]")
                return False
            for n in [k for k in self.current_file.lines if lo <= k <= hi]:
                del self.current_file.lines[n]
            return True

        if func == "EXTRACT":
            if not self.current_file.numbered:
                self._emit_error("EDIT EXTRACT REQUIRES A LINE-NUMBERED FILE")
                return False
            lo, hi = self._parse_line_range(arg)
            if lo is None:
                self._emit_error("USAGE: EDIT EXTRACT <LINE1>-<LINE2>")
                return False
            self.current_file.lines = {
                k: v for k, v in self.current_file.lines.items() if lo <= k <= hi
            }
            return True

        if func == "DESEQUENCE":
            if self.current_file.numbered:
                self.current_file.raw_lines = [
                    self.current_file.lines[n] for n in sorted(self.current_file.lines)
                ]
                self.current_file.lines.clear()
                self.current_file.numbered = False
            return True

        if func == "SEQUENCE":
            start, step = self._parse_start_step(arg, default_start=100, default_step=10)
            if not self.current_file.numbered:
                new_lines: Dict[int, str] = {}
                cur = start
                for ln in self.current_file.raw_lines:
                    new_lines[cur] = ln
                    cur += step
                self.current_file.lines = new_lines
                self.current_file.raw_lines.clear()
                self.current_file.numbered = True
            return True

        if func == "RESEQUENCE":
            if not self.current_file.numbered:
                return self._cmd_edit(f"SEQUENCE {arg}")
            start, step = self._parse_start_step(arg, default_start=100, default_step=10)
            old_nums = sorted(self.current_file.lines)
            mapping: Dict[int, int] = {}
            cur = start
            for old_n in old_nums:
                mapping[old_n] = cur
                cur += step

            # Update GOTO / GOSUB / THEN line references if BASIC/SBASIC
            def _remap_refs(code: str) -> str:
                if self.current_file.system not in ("BASIC", "SBASIC"):
                    return code
                def repl(m: re.Match[str]) -> str:
                    kw = m.group(1)
                    num_list = m.group(2)
                    nums = [p.strip() for p in num_list.split(",")]
                    mapped = [str(mapping.get(int(p), int(p))) if p.isdigit() else p for p in nums]
                    return f"{kw}{', '.join(mapped)}"
                return re.sub(
                    r"(?i)\b(GOTO\s+|GO\s+TO\s+|GOSUB\s+|THEN\s+)(\d+(?:\s*,\s*\d+)*)",
                    repl,
                    code,
                )

            new_lines = {mapping[old_n]: _remap_refs(self.current_file.lines[old_n]) for old_n in old_nums}
            self.current_file.lines = new_lines
            return True

        if func == "STRING":
            # Format: /old/new/[lo-hi]
            if not arg or len(arg) < 3:
                self._emit_error("USAGE: EDIT STRING /OLD/NEW/[START-END]")
                return False
            delim = arg[0]
            pieces = arg[1:].split(delim)
            if len(pieces) < 2:
                self._emit_error("USAGE: EDIT STRING /OLD/NEW/[START-END]")
                return False
            old_s, new_s = pieces[0], pieces[1]
            rng = pieces[2].strip() if len(pieces) > 2 else ""
            lo, hi = (0, 99999) if not rng else self._parse_line_range(rng)
            if lo is None:
                lo, hi = 0, 99999
            count = 0
            if self.current_file.numbered:
                for n in sorted(self.current_file.lines):
                    if lo <= n <= hi and old_s in self.current_file.lines[n]:
                        self.current_file.lines[n] = self.current_file.lines[n].replace(old_s, new_s)
                        count += 1
            else:
                for idx, ln in enumerate(self.current_file.raw_lines):
                    if old_s in ln:
                        self.current_file.raw_lines[idx] = ln.replace(old_s, new_s)
                        count += 1
            self.term.writeln(f"{count} LINE(S) MODIFIED")
            return True

        if func in ("MERGE", "APPEND", "JOIN"):
            if not arg:
                self._emit_error(f"EDIT {func} REQUIRES A FILE NAME")
                return False
            res = self.fs.resolve_treename(self.user, self.current_catalog, self.current_catalog_path, arg)
            if res is None or res.file is None:
                self._emit_error(f'"{arg.upper()}" IS NOT AVAILABLE')
                return False
            allowed, _, err = self.fs.check_file_access(self.user, res, "OLD")
            if not allowed:
                self._emit_error(err)
                return False
            other = CurrentFile()
            other.load_text(res.file.content)
            if self.current_file.numbered and other.numbered:
                if func == "MERGE":
                    self.current_file.lines.update(other.lines)
                else:
                    max_n = max(self.current_file.lines, default=0)
                    cur = ((max_n // 10) + 1) * 10
                    for n in sorted(other.lines):
                        self.current_file.lines[cur] = other.lines[n]
                        cur += 10
            else:
                cur_text = self.current_file.to_text(merge=True).splitlines()
                oth_text = res.file.content.splitlines()
                self.current_file.numbered = False
                self.current_file.lines.clear()
                self.current_file.raw_lines = cur_text + oth_text
            return True

        if func in ("MOVE", "DUPLICATE"):
            # EDIT MOVE 100-150,500
            if "," not in arg or not self.current_file.numbered:
                self._emit_error(f"USAGE: EDIT {func} <START>-<END>,<DEST>")
                return False
            rng_s, dest_s = arg.split(",", 1)
            lo, hi = self._parse_line_range(rng_s.strip())
            if lo is None or not dest_s.strip().isdigit():
                self._emit_error(f"USAGE: EDIT {func} <START>-<END>,<DEST>")
                return False
            dest = int(dest_s.strip())
            selected = [(n, self.current_file.lines[n]) for n in sorted(self.current_file.lines) if lo <= n <= hi]
            if func == "MOVE":
                for n, _ in selected:
                    del self.current_file.lines[n]
            cur = dest
            for _, body in selected:
                self.current_file.lines[cur] = body
                cur += 10
            return True

        if func == "INSERT":
            self.term.writeln("ENTER NUMBERED LINES DIRECTLY AT READY, OR USE 'BUILD' FOR UNNUMBERED TEXT.")
            return True

        return True

    def _parse_line_range(self, s: str) -> Tuple[Optional[int], int]:
        s = s.strip()
        if "-" in s:
            a, b = s.split("-", 1)
            if a.strip().isdigit() and b.strip().isdigit():
                return int(a.strip()), int(b.strip())
            return None, 0
        if s.isdigit():
            n = int(s)
            return n, n
        return None, 0

    def _parse_start_step(self, s: str, *, default_start: int, default_step: int) -> Tuple[int, int]:
        if not s.strip():
            return default_start, default_step
        parts = re.split(r"[\s,]+", s.strip())
        start = int(parts[0]) if parts[0].isdigit() else default_start
        step = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else default_step
        return start, max(1, step)

    # ------------------------------------------------------------------
    # PERFORM Command Files (Sec. 3.7 of DTSS 1980)
    # ------------------------------------------------------------------

    def _cmd_perform(self, rest: str) -> bool:
        assert self.user is not None and self.current_catalog is not None
        if self._perform_depth >= 8:
            self._emit_error("PERFORM NESTING DEPTH EXCEEDED")
            return False

        pieces = rest.split(";")
        fname = pieces[0].strip()
        args = [p.strip() for p in pieces[1:]]

        if fname:
            res = self.fs.resolve_treename(self.user, self.current_catalog, self.current_catalog_path, fname)
            if res is None or res.file is None:
                self._emit_error(f'"{fname.upper()}" IS NOT SAVED')
                return False
            allowed, _, err = self.fs.check_file_access(self.user, res, "OLD")
            if not allowed:
                self._emit_error(err)
                return False
            content = res.file.content
        else:
            content = self.current_file.to_text(merge=True)

        lines = content.splitlines()
        self._perform_depth += 1
        divert_target: Optional[str] = None
        divert_buf: Optional[List[str]] = None

        def flush_divert() -> None:
            nonlocal divert_target, divert_buf
            if divert_target and divert_buf is not None:
                assert self.user is not None and self.current_catalog is not None
                out_text = "".join(divert_buf)
                self.current_catalog.entries[divert_target] = DTSSFile(
                    name=divert_target,
                    content=out_text,
                    system="DATA",
                    unprotected="RWAL",
                    protected="RWAL",
                    owner_user=self.user.user_number,
                )
                self.fs.save_disk()
            divert_target = None
            divert_buf = None
            self.term.set_divert(None)

        def subst_args(s: str) -> str:
            # Replace $$ with sentinel, substitute $1..$9, restore $
            s = s.replace("$$", "\x00")
            for idx in range(1, 10):
                val = args[idx - 1] if idx - 1 < len(args) else ""
                s = s.replace(f"${idx}", val)
            return s.replace("\x00", "$")

        t0 = time.monotonic()
        try:
            i = 0
            while i < len(lines):
                raw = lines[i]
                i += 1
                expanded = subst_args(raw)
                st = expanded.strip()
                if not st:
                    continue
                if st.startswith("$"):
                    pcmd = st[1:].strip()
                    p_up = pcmd.upper()
                    if p_up.startswith("REM"):
                        continue
                    if p_up.startswith("PRI"):
                        msg = pcmd.split(None, 1)[1] if len(pcmd.split(None, 1)) > 1 else ""
                        self.term.writeln(msg, force_tty=True)
                        continue
                    if p_up.startswith("NO OUT") or p_up.startswith("NOOUT"):
                        flush_divert()
                        self.term.set_suppress(True)
                        continue
                    if p_up.startswith("OUT"):
                        tgt = pcmd.split(None, 1)[1].strip().upper() if len(pcmd.split(None, 1)) > 1 else ""
                        flush_divert()
                        self.term.set_suppress(False)
                        if tgt and tgt != "*TTY":
                            if validate_filename(tgt):
                                divert_target = tgt
                                divert_buf = []
                                self.term.set_divert(divert_buf)
                        continue
                    continue

                # Gather any subsequent '?' lines as program input for this command!
                while i < len(lines) and lines[i].lstrip().startswith("?"):
                    q_line = subst_args(lines[i].lstrip()[1:])
                    if q_line.startswith(" "):
                        q_line = q_line[1:]
                    self._perform_input_queue.append(q_line)
                    i += 1

                # Echo SIMON command unless it's a numbered line
                if not LINE_NUM_RE.match(expanded):
                    self.term.writeln(expanded)
                sig = self.handle_line(expanded)
                self._perform_input_queue.clear()
                if sig in ("BYE", "HELLO"):
                    break
        finally:
            flush_divert()
            self.term.set_suppress(False)
            self._perform_input_queue.clear()
            self._perform_depth -= 1

        if not self.term.brief:
            self.term.writeln(f"PERFORM TOTAL TIME: {time.monotonic() - t0:.3f} SEC.")
        return True

    # ------------------------------------------------------------------
    # CALCULATE, MAIL, BACK, STATUS, VALIDATE
    # ------------------------------------------------------------------

    def _eval_calc_expr(self, expr: str) -> float:
        e = expr.strip().upper().replace("^", "**")
        env = {
            "__builtins__": {},
            "SIN": math.sin,
            "COS": math.cos,
            "TAN": math.tan,
            "ATN": math.atan,
            "EXP": math.exp,
            "LOG": math.log,
            "SQR": math.sqrt,
            "SQRT": math.sqrt,
            "ABS": abs,
            "INT": math.floor,
            "PI": math.pi,
            "E": math.e,
        }
        return float(eval(e, env, {}))

    def _cmd_calculate(self, rest: str) -> bool:
        if rest.strip():
            try:
                val = self._eval_calc_expr(rest)
                self.term.writeln(f" {val:g}")
                return True
            except Exception as exc:
                self._emit_error(f"CALCULATION ERROR: {exc}")
                return False

        self.term.writeln("CALCULATE (ENTER EXPRESSIONS; BLANK LINE OR STOP TO EXIT)")
        calc_completer = make_calculate_completer()
        while True:
            try:
                line = self.term.readline("? ", completer=calc_completer).strip()
            except DTSSInterrupt:
                self.term.writeln("STOP")
                return True
            if not line or line.upper() == "STOP":
                return True
            try:
                val = self._eval_calc_expr(line)
                self.term.writeln(f" {val:g}")
            except Exception as exc:
                self.term.writeln(f"ERROR: {exc}")

    def _cmd_mail(self, rest: str) -> bool:
        assert self.user is not None
        recip = rest.strip().upper()
        if not recip:
            # Read mailbox
            if not self.user.mail:
                self.term.writeln("NO MAIL.")
                return True
            for idx, m in enumerate(self.user.mail, 1):
                tag = " (NEW)" if not m.read else ""
                self.term.writeln(f"--- MESSAGE {idx} FROM {m.sender}  {m.date} {m.time}{tag} ---")
                self.term.writeln(m.body)
                m.read = True
            self.fs.save_disk()
            return True

        # Compose mail to recip
        if recip not in self.fs.users:
            self._emit_error(f'USER NUMBER "{recip}" IS NOT VALIDATED')
            return False
        self.term.writeln(f"ENTER MAIL FOR {recip} (END WITH BLANK LINE OR '.'):")
        body_lines: List[str] = []
        while True:
            try:
                ln = self.term.readline()
            except DTSSInterrupt:
                self.term.writeln("MAIL CANCELLED")
                return True
            if ln.strip() == "." or (ln == "" and body_lines):
                break
            if ln == "" and not body_lines:
                self.term.writeln("MAIL CANCELLED")
                return True
            body_lines.append(ln)
        ok, msg = self.fs.send_mail(self.user.user_number, recip, "\n".join(body_lines))
        self.term.writeln(msg)
        return ok

    def _cmd_back(self, rest: str) -> bool:
        """Submit a background job to BAKMON (Sec. 3.8.2 p. 55 & 3.9)."""
        assert self.user is not None
        job_name = rest.strip().upper() or self.current_file.name
        job_id = len(self.fs.background_jobs) + 101
        self.fs.background_jobs.append(
            {
                "id": f"BAK{job_id}",
                "user": self.user.user_number,
                "file": job_name,
                "submitted": f"{dtss_date_header()} {dtss_time_header()}",
                "status": "COMPLETED",
            }
        )
        self.fs.save_disk()
        self.term.writeln("***JOB ACCEPTED")
        return True

    def _cmd_status(self) -> bool:
        assert self.user is not None
        mine = [j for j in self.fs.background_jobs if j["user"] == self.user.user_number or self.user.is_operator]
        if not mine:
            self.term.writeln("NO BACKGROUND JOBS.")
            return True
        self.term.writeln(f"{'JOB ID':<10}{'USER':<10}{'FILE':<12}{'SUBMITTED':<20}{'STATUS'}")
        for j in mine[-15:]:
            self.term.writeln(
                f"{j['id']:<10}{j['user']:<10}{j['file']:<12}{j['submitted']:<20}{j['status']}"
            )
        return True

    def _cmd_validate(self, rest: str) -> bool:
        """Create/validate a new DTSS user number in :MUD."""
        parts = rest.strip().split(None, 2)
        if len(parts) < 2:
            self._emit_error("USAGE: VALIDATE <USERNUM> <PASSWORD> [FULL NAME]")
            return False
        uid, pw = parts[0].upper(), parts[1].upper()
        name = parts[2] if len(parts) > 2 else ""
        try:
            self.fs.create_user(uid, pw, name)
        except ValueError as exc:
            self._emit_error(str(exc))
            return False
        self.term.writeln(f"USER {uid} VALIDATED IN :MUD.")
        return True
