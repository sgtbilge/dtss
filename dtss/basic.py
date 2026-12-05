"""Dartmouth BASIC (4th-6th Edition) and SBASIC Interpreter for DTSS.

Supports:
- Classic Dartmouth BASIC statements (LET, PRINT with 15-char zones & USING,
  INPUT, LINPUT, READ/DATA/RESTORE, DIM, IF/THEN/ELSE, ON..GOTO/GOSUB,
  GOTO, GOSUB/RETURN, FOR/TO/STEP/NEXT, DEF FN/FNEND, CHANGE, RANDOMIZE, STOP, END)
- Dartmouth MAT matrix algebra (MAT READ, MAT PRINT, MAT INPUT, +, -, *, scalar *,
  TRN, INV with DET, ZER, CON, IDN)
- DTSS File I/O (FILE #n:, PRINT #n:, INPUT #n:, LINPUT #n:, RESET #n, SCRATCH #n,
  MARGIN #n:, MORE #n, END #n, scratch files "*")
- DTSS LIBRARY / SUB / CALL subprograms (e.g. LIBRARY "BASICLIB***:DATESUBS")
- SBASIC structured constructs (DO WHILE/UNTIL..LOOP, multi-line IF/THEN/ELSE/CONTINUE,
  DEFINE <name>..DEFEND and PERFORM <name>)
- Compilation to serialized object form for COMPILE command.
"""

from __future__ import annotations

import datetime
import math
import random
import re
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

from dtss.fs import DTSSFile, DTSSFileSystem, UserAccount, validate_filename
from dtss.tty import DTSSInterrupt, Terminal


class BasicError(Exception):
    """Runtime or compile-time error in Dartmouth BASIC."""

    def __init__(self, message: str, line_no: Optional[int] = None) -> None:
        self.line_no = line_no
        if line_no is not None:
            super().__init__(f"{message} IN LINE {line_no}")
        else:
            super().__init__(message)


# Named ASCII control codes used in Dartmouth BASIC ASC(xx) (e.g. ASC(FF) on p. 49 of DTSS 1980)
ASCII_NAMES: Dict[str, int] = {
    "NUL": 0, "SOH": 1, "STX": 2, "ETX": 3, "EOT": 4, "ENQ": 5, "ACK": 6,
    "BEL": 7, "BS": 8, "HT": 9, "LF": 10, "VT": 11, "FF": 12, "CR": 13,
    "SO": 14, "SI": 15, "ESC": 27, "SP": 32, "DEL": 127,
}


# ----------------------------------------------------------------------
# Tokenizer
# ----------------------------------------------------------------------

@dataclass
class Token:
    kind: str  # NUMBER, STRING, IDENT, OP, LPAREN, RPAREN, COMMA, SEMI, COLON, HASH, EOF
    value: Any
    raw: str = ""


TOKEN_SPEC = re.compile(
    r"""
    (?P<WS>[ \t]+)
    |(?P<STRING>"(?:[^"]|"")*")
    |(?P<NUMBER>(?:\d+(?:\.\d*)?|\.\d+)(?:[Ee][+-]?\d+)?)
    |(?P<OP><=|>=|<>|!=|\*\*|[+\-*/^↑=<>&#])
    |(?P<LPAREN>\()
    |(?P<RPAREN>\))
    |(?P<COMMA>,)
    |(?P<SEMI>;)
    |(?P<COLON>:)
    |(?P<IDENT>[A-Za-z][A-Za-z0-9_]*\$?)
    |(?P<QUOTE>')
    """,
    re.VERBOSE,
)


def strip_inline_comment(code: str) -> str:
    """Strip Dartmouth ' inline comments (and REM) outside of string literals."""
    in_str = False
    i = 0
    n = len(code)
    while i < n:
        ch = code[i]
        if ch == '"':
            in_str = not in_str
        elif ch == "'" and not in_str:
            return code[:i].rstrip()
        i += 1
    return code.rstrip()


def tokenize(expr: str) -> List[Token]:
    tokens: List[Token] = []
    pos = 0
    n = len(expr)
    while pos < n:
        m = TOKEN_SPEC.match(expr, pos)
        if not m:
            raise BasicError(f"ILLEGAL CHARACTER '{expr[pos]}'")
        kind = m.lastgroup
        raw = m.group(0)
        pos = m.end()
        if kind == "WS":
            continue
        if kind == "QUOTE":
            # Inline comment
            break
        if kind == "STRING":
            val = raw[1:-1].replace('""', '"')
            tokens.append(Token("STRING", val, raw))
        elif kind == "NUMBER":
            tokens.append(Token("NUMBER", float(raw), raw))
        elif kind == "IDENT":
            up = raw.upper()
            if up in ("AND", "OR", "NOT", "MOD", "MORE", "END"):
                tokens.append(Token("IDENT", up, raw))
            else:
                tokens.append(Token("IDENT", up, raw))
        elif kind == "OP":
            op = "^" if raw in ("↑", "**") else ("<>" if raw == "!=" else raw)
            if op == "#":
                tokens.append(Token("HASH", "#", raw))
            else:
                tokens.append(Token("OP", op, raw))
        else:
            assert kind is not None
            tokens.append(Token(kind, raw, raw))
    tokens.append(Token("EOF", None, ""))
    return tokens


# ----------------------------------------------------------------------
# Array & Matrix representation (Dartmouth 0..N, MAT uses 1..M x 1..N)
# ----------------------------------------------------------------------

@dataclass
class BasicArray:
    name: str
    is_string: bool
    dims: Tuple[int, ...]  # (rows,) or (rows, cols) — max index (0..rows)
    data: Dict[Tuple[int, ...], Union[float, str]] = field(default_factory=dict)

    @property
    def default_val(self) -> Union[float, str]:
        return "" if self.is_string else 0.0

    def get(self, idx: Tuple[int, ...]) -> Union[float, str]:
        if len(idx) != len(self.dims):
            raise BasicError(f"WRONG NUMBER OF SUBSCRIPTS FOR {self.name}")
        for k, lim in zip(idx, self.dims):
            if k < 0 or k > lim:
                raise BasicError(f"SUBSCRIPT OUT OF BOUNDS FOR {self.name}")
        return self.data.get(idx, self.default_val)

    def set(self, idx: Tuple[int, ...], val: Union[float, str]) -> None:
        if len(idx) != len(self.dims):
            raise BasicError(f"WRONG NUMBER OF SUBSCRIPTS FOR {self.name}")
        for k, lim in zip(idx, self.dims):
            if k < 0 or k > lim:
                raise BasicError(f"SUBSCRIPT OUT OF BOUNDS FOR {self.name}")
        self.data[idx] = val


@dataclass
class OpenFileChannel:
    """Represents a BASIC FILE #n: channel."""

    channel: int
    spec: str
    is_scratch: bool
    saved_file: Optional[DTSSFile] = None
    lines: List[str] = field(default_factory=list)
    read_pos: int = 0
    token_buf: List[str] = field(default_factory=list)
    dirty: bool = False
    margin: int = 75
    col: int = 0
    _newline_pending: bool = True

    def has_more(self) -> bool:
        return bool(self.token_buf) or self.read_pos < len(self.lines)

    def reset(self) -> None:
        self.read_pos = 0
        self.token_buf.clear()

    def scratch(self) -> None:
        self.lines.clear()
        self.read_pos = 0
        self.token_buf.clear()
        self.dirty = True
        self.col = 0
        self._newline_pending = True

    def read_line(self) -> str:
        if self.read_pos >= len(self.lines):
            raise BasicError(f"END OF FILE ON #{self.channel}")
        ln = self.lines[self.read_pos]
        self.read_pos += 1
        return ln

    def read_item(self) -> str:
        while not self.token_buf:
            if self.read_pos >= len(self.lines):
                raise BasicError(f"END OF FILE ON #{self.channel}")
            ln = self.lines[self.read_pos]
            self.read_pos += 1
            items = split_csv_items(ln)
            self.token_buf.extend(items)
        return self.token_buf.pop(0)

    def write_text(self, text: str) -> None:
        self.dirty = True
        for ch in text:
            if ch == "\n":
                if self._newline_pending:
                    self.lines.append("")
                self._newline_pending = True
                self.col = 0
            else:
                if self._newline_pending or not self.lines:
                    self.lines.append(ch)
                    self._newline_pending = False
                else:
                    self.lines[-1] += ch
                self.col += 1


def split_csv_items(line: str) -> List[str]:
    """Split a BASIC DATA / INPUT / FILE line respecting quoted strings."""
    items: List[str] = []
    cur: List[str] = []
    in_str = False
    i = 0
    n = len(line)
    while i < n:
        ch = line[i]
        if ch == '"':
            if in_str and i + 1 < n and line[i + 1] == '"':
                cur.append('"')
                i += 2
                continue
            in_str = not in_str
            i += 1
            continue
        if ch == "," and not in_str:
            items.append("".join(cur).strip())
            cur = []
            i += 1
            continue
        cur.append(ch)
        i += 1
    tail = "".join(cur).strip()
    if tail or items:
        items.append(tail)
    return items


def format_basic_number(val: float) -> str:
    """Format a number in classic Dartmouth BASIC style (leading space for >=0, trailing space)."""
    if abs(val) < 1e-12:
        val = 0.0
    if val == int(val) and abs(val) < 1e9:
        s = str(int(val))
    else:
        s = f"{val:.6g}"
    if val >= 0:
        return f" {s} "
    return f"{s} "


def format_print_using(fmt: str, values: List[Any]) -> str:
    """Format values with a Dartmouth BASIC PRINT USING image string (e.g. '###.##', '####')."""
    out: List[str] = []
    val_idx = 0
    i = 0
    n = len(fmt)
    while i < n:
        ch = fmt[i]
        if ch in ("#", "%", "+", "-"):
            # Parse numeric or string field
            m = re.match(r"^[+-]?[#%]+(?:\.[#%]+)?(?:\^\^\^\^)?", fmt[i:])
            if m and val_idx < len(values):
                spec = m.group(0)
                val = values[val_idx]
                val_idx += 1
                if isinstance(val, str):
                    out.append(val[: len(spec)].ljust(len(spec)))
                else:
                    num = float(val)
                    if "^^^^" in spec:
                        body = spec.replace("^^^^", "")
                        dec = len(body.split(".")[1]) if "." in body else 0
                        s = f"{num:{len(spec)}.{dec}E}"
                        out.append(s)
                    elif "." in spec:
                        dec = len(spec.split(".")[1])
                        s = f"{num:{len(spec)}.{dec}f}"
                        out.append(s)
                    else:
                        s = f"{int(round(num)):{len(spec)}d}"
                        out.append(s)
                i += len(spec)
                continue
        if ch == "'":
            # String field 'LLLLL or 'CCCCC or 'RRRRR
            m = re.match(r"^'[LCR]+", fmt[i:])
            if m and val_idx < len(values):
                spec = m.group(0)
                w = len(spec)
                s = str(values[val_idx])
                val_idx += 1
                if spec[1] == "R":
                    out.append(s[:w].rjust(w))
                elif spec[1] == "C":
                    out.append(s[:w].center(w))
                else:
                    out.append(s[:w].ljust(w))
                i += w
                continue
        out.append(ch)
        i += 1
    return "".join(out)


# ----------------------------------------------------------------------
# Source parsing & Compilation
# ----------------------------------------------------------------------

def parse_basic_program(source: str) -> Dict[str, Any]:
    """Parse line-numbered Dartmouth BASIC/SBASIC source into a structured program dict."""
    lines_map: Dict[int, str] = {}
    for raw in source.splitlines():
        s = raw.strip()
        if not s:
            continue
        m = re.match(r"^(\d{1,5})(?:\s+(.*)|)$", s)
        if not m:
            raise BasicError(f"MISSING LINE NUMBER: {s[:40]}")
        ln = int(m.group(1))
        body = m.group(2) if m.group(2) is not None else ""
        lines_map[ln] = body

    ordered_nums = sorted(lines_map)
    program_lines: List[Tuple[int, str]] = [(n, lines_map[n]) for n in ordered_nums]

    # Collect DATA items & validate basic syntax
    data_items: List[str] = []
    for ln, body in program_lines:
        clean = strip_inline_comment(body).strip()
        if not clean:
            continue
        m = re.match(r"(?i)^DATA\b(.*)$", clean)
        if m:
            data_items.extend(split_csv_items(m.group(1)))

    return {
        "lines": program_lines,
        "data": data_items,
    }


def compile_basic(source: str) -> Dict[str, Any]:
    """Validate and compile BASIC source into a serializable object dict."""
    prog = parse_basic_program(source)
    if not prog["lines"]:
        raise BasicError("EMPTY PROGRAM")
    # Quick syntax validation on expressions/delimiters
    for ln, body in prog["lines"]:
        clean = strip_inline_comment(body).strip()
        if not clean or clean.upper().startswith("REM"):
            continue
        # Ensure balanced quotes
        if clean.count('"') % 2 != 0:
            raise BasicError("UNTERMINATED STRING", ln)
    return prog


# ----------------------------------------------------------------------
# Interpreter
# ----------------------------------------------------------------------

class BasicInterpreter:
    """Executes Dartmouth BASIC & SBASIC programs."""

    MAX_STEPS = 500_000

    def __init__(
        self,
        term: Terminal,
        fs: Optional[DTSSFileSystem] = None,
        user: Optional[UserAccount] = None,
        current_catalog: Optional[DTSSFile] = None,
        current_catalog_path: str = "",
        input_fn: Optional[Callable[[str], str]] = None,
    ) -> None:
        self.term = term
        self.fs = fs
        self.user = user
        self.current_catalog = current_catalog
        self.current_catalog_path = current_catalog_path
        self.input_fn = input_fn if input_fn is not None else (lambda p="? ": term.readline(p))

        self.lines: List[Tuple[int, str]] = []
        self.line_index: Dict[int, int] = {}
        self.data_items: List[str] = []
        self.data_ptr: int = 0

        self.vars_num: Dict[str, float] = {}
        self.vars_str: Dict[str, str] = {}
        self.arrays: Dict[str, BasicArray] = {}
        self.user_funcs: Dict[str, Tuple[List[str], Union[str, Tuple[int, int]]]] = {}
        self.subs: Dict[str, Tuple[List[str], int, int, List[Tuple[int, str]], Dict[int, int]]] = {}
        self.defines: Dict[str, Tuple[int, int]] = {}  # SBASIC DEFINE name -> (start_idx, end_idx)

        self.for_stack: List[Dict[str, Any]] = []
        self.gosub_stack: List[int] = []
        self.do_stack: List[Dict[str, Any]] = []
        self.channels: Dict[int, OpenFileChannel] = {}

        self.last_det: float = 0.0
        self.last_num: int = 0
        self.start_time: float = 0.0
        self.cur_line: int = 0
        self.pc: int = 0
        self.halted: bool = False
        self.steps: int = 0

    def run(self, source: str, precompiled: Optional[Dict[str, Any]] = None) -> None:
        prog = precompiled if precompiled is not None else parse_basic_program(source)
        self.lines = [(int(n), str(b)) for n, b in prog["lines"]]
        self.line_index = {n: idx for idx, (n, _) in enumerate(self.lines)}
        self.data_items = list(prog["data"])
        self.data_ptr = 0
        self.start_time = datetime.datetime.now().timestamp()

        self._prescan_definitions()

        try:
            self._exec_loop(0, len(self.lines))
        finally:
            self._close_all_channels()

    def _prescan_definitions(self) -> None:
        """Scan for single/multi-line DEF FN, SUB..SUB END, DEFINE..DEFEND, and LIBRARY."""
        i = 0
        n = len(self.lines)
        while i < n:
            ln, raw = self.lines[i]
            clean = strip_inline_comment(raw).strip()
            up = clean.upper()

            # LIBRARY "SPEC"
            m_lib = re.match(r'(?i)^LIBRARY\s+"([^"]+)"', clean)
            if m_lib:
                self._load_library(m_lib.group(1), ln)
                i += 1
                continue

            # Single-line or multi-line DEF FNx(args)
            m_def = re.match(r"(?i)^DEF\s+(FN[A-Z0-9_]*\$?)\s*(?:\(([^)]*)\))?\s*(?:=(.*))?$", clean)
            if m_def:
                fname = m_def.group(1).upper()
                params = [p.strip().upper() for p in (m_def.group(2) or "").split(",") if p.strip()]
                rhs = m_def.group(3)
                if rhs is not None and rhs.strip():
                    self.user_funcs[fname] = (params, rhs.strip())
                else:
                    # Multi-line DEF .. FNEND
                    end_i = i + 1
                    while end_i < n:
                        eb = strip_inline_comment(self.lines[end_i][1]).strip().upper()
                        if eb == "FNEND":
                            break
                        end_i += 1
                    if end_i >= n:
                        raise BasicError(f"MISSING FNEND FOR {fname}", ln)
                    self.user_funcs[fname] = (params, (i + 1, end_i))
                    i = end_i + 1
                    continue

            # SUB "NAME": p1, p2 ... SUB END
            m_sub = re.match(r'(?i)^SUB\s+"([^"]+)"\s*(?::\s*(.*))?$', clean)
            if m_sub:
                sname = m_sub.group(1).upper()
                params = [p.strip().upper() for p in (m_sub.group(2) or "").split(",") if p.strip()]
                end_i = i + 1
                while end_i < n:
                    eb = strip_inline_comment(self.lines[end_i][1]).strip().upper()
                    if eb in ("SUB END", "SUBEND"):
                        break
                    end_i += 1
                if end_i >= n:
                    raise BasicError(f'MISSING SUB END FOR "{sname}"', ln)
                self.subs[sname] = (params, i + 1, end_i, self.lines, self.line_index)
                i = end_i + 1
                continue

            # SBASIC DEFINE name ... DEFEND
            m_sdef = re.match(r"(?i)^DEFINE\s+([A-Za-z][A-Za-z0-9_ ]*)$", clean)
            if m_sdef:
                dname = re.sub(r"\s+", " ", m_sdef.group(1).strip().upper())
                end_i = i + 1
                while end_i < n:
                    eb = strip_inline_comment(self.lines[end_i][1]).strip().upper()
                    if eb == "DEFEND":
                        break
                    end_i += 1
                if end_i >= n:
                    raise BasicError(f"MISSING DEFEND FOR {dname}", ln)
                self.defines[dname] = (i + 1, end_i)
                i = end_i + 1
                continue

            i += 1

    def _load_library(self, spec: str, line_no: int) -> None:
        if self.fs is None or self.user is None or self.current_catalog is None:
            raise BasicError(f'LIBRARY "{spec}" NOT AVAILABLE', line_no)
        res = self.fs.resolve_treename(self.user, self.current_catalog, self.current_catalog_path, spec)
        if res is None or res.file is None:
            raise BasicError(f'LIBRARY "{spec}" NOT FOUND', line_no)
        allowed, _, err = self.fs.check_file_access(self.user, res, "OLD")
        if not allowed:
            raise BasicError(err, line_no)
        lib_prog = (
            res.file.compiled_data
            if (res.file.compiled and res.file.compiled_data)
            else parse_basic_program(res.file.content)
        )
        lib_lines = [(int(n), str(b)) for n, b in lib_prog["lines"]]
        lib_idx = {n: idx for idx, (n, _) in enumerate(lib_lines)}
        i = 0
        while i < len(lib_lines):
            clean = strip_inline_comment(lib_lines[i][1]).strip()
            m_sub = re.match(r'(?i)^SUB\s+"([^"]+)"\s*(?::\s*(.*))?$', clean)
            if m_sub:
                sname = m_sub.group(1).upper()
                params = [p.strip().upper() for p in (m_sub.group(2) or "").split(",") if p.strip()]
                end_i = i + 1
                while end_i < len(lib_lines):
                    eb = strip_inline_comment(lib_lines[end_i][1]).strip().upper()
                    if eb in ("SUB END", "SUBEND"):
                        break
                    end_i += 1
                self.subs[sname] = (params, i + 1, end_i, lib_lines, lib_idx)
                i = end_i + 1
                continue
            i += 1

    def _close_all_channels(self) -> None:
        dirty_saved = False
        for ch in self.channels.values():
            if not ch.is_scratch and ch.dirty and ch.saved_file is not None:
                text = "\n".join(ch.lines)
                if text and not text.endswith("\n"):
                    text += "\n"
                ch.saved_file.content = text
                ch.saved_file.touch_modified()
                dirty_saved = True
        if dirty_saved and self.fs is not None:
            self.fs.save_disk()
        self.channels.clear()

    def _exec_loop(self, start_pc: int, end_pc: int) -> None:
        self.pc = start_pc
        while self.pc < end_pc and not self.halted:
            self.steps += 1
            if self.steps > self.MAX_STEPS:
                raise BasicError("EXECUTION STEP LIMIT EXCEEDED (CRU LIMIT)", self.cur_line)
            ln, raw = self.lines[self.pc]
            self.cur_line = ln
            clean = strip_inline_comment(raw).strip()
            next_pc = self.pc + 1
            if not clean:
                self.pc = next_pc
                continue
            jumped = self._exec_statement(clean, ln, end_pc)
            if jumped is not None:
                self.pc = jumped
            else:
                self.pc = next_pc

    # ------------------------------------------------------------------
    # Statement Execution
    # ------------------------------------------------------------------

    def _find_matching_loop(self, start_pc: int, end_pc: int) -> int:
        depth = 0
        for idx in range(start_pc, end_pc):
            st = strip_inline_comment(self.lines[idx][1]).strip().upper()
            if re.match(r"^DO\b", st):
                depth += 1
            elif re.match(r"^LOOP\b", st):
                if depth == 0:
                    return idx
                depth -= 1
        raise BasicError("DO WITHOUT MATCHING LOOP", self.cur_line)

    def _find_matching_if_branch(self, start_pc: int, end_pc: int) -> Tuple[Optional[int], int]:
        """For multi-line SBASIC IF..THEN..ELSE..CONTINUE (or END IF), find ELSE and CONTINUE."""
        depth = 0
        else_idx: Optional[int] = None
        for idx in range(start_pc, end_pc):
            st = strip_inline_comment(self.lines[idx][1]).strip().upper()
            if st == "THEN":
                depth += 1
            elif re.match(r"^IF\b.*\bTHEN\s*$", st):
                depth += 1
            elif st == "ELSE" and depth == 0:
                else_idx = idx
            elif st in ("CONTINUE", "END IF", "ENDIF"):
                if depth == 0:
                    return else_idx, idx
                depth -= 1
        raise BasicError("IF..THEN WITHOUT MATCHING CONTINUE", self.cur_line)

    def _exec_statement(self, stmt: str, ln: int, end_pc: int) -> Optional[int]:
        up = stmt.upper()

        # Skip block definitions when reached in linear flow
        if up.startswith("REM") or up.startswith("DATA") or up.startswith("LIBRARY"):
            return None
        if up.startswith("DEF "):
            # Skip multi-line DEF body
            if "=" not in stmt:
                idx = self.pc + 1
                while idx < end_pc and strip_inline_comment(self.lines[idx][1]).strip().upper() != "FNEND":
                    idx += 1
                return idx + 1
            return None
        if up.startswith("SUB "):
            idx = self.pc + 1
            while idx < end_pc and strip_inline_comment(self.lines[idx][1]).strip().upper() not in ("SUB END", "SUBEND"):
                idx += 1
            return idx + 1
        if up.startswith("DEFINE "):
            idx = self.pc + 1
            while idx < end_pc and strip_inline_comment(self.lines[idx][1]).strip().upper() != "DEFEND":
                idx += 1
            return idx + 1
        if up in ("FNEND", "SUB END", "SUBEND", "SUBEXIT", "EXIT SUB", "DEFEND"):
            return end_pc
        if up in ("END", "STOP"):
            if up == "STOP":
                self.term.writeln("STOP")
            self.halted = True
            return end_pc
        if up in ("CONTINUE", "END IF", "ENDIF"):
            return None
        if up == "ELSE":
            # Reached ELSE at end of a true multi-line IF branch -> skip to CONTINUE
            _, cont_idx = self._find_matching_if_branch(self.pc + 1, end_pc)
            return cont_idx + 1
        if up == "THEN":
            return None

        # RANDOMIZE
        if up.startswith("RANDOMIZE") or up == "RANDOM":
            random.seed()
            return None

        # RESTORE
        if up == "RESTORE":
            self.data_ptr = 0
            return None

        # DIM
        if re.match(r"^DIM\b", up):
            self._stmt_dim(stmt[3:].strip(), ln)
            return None

        # GOTO / GO TO
        m_goto = re.match(r"(?i)^GO\s*TO\s+(\d+)$", stmt)
        if m_goto:
            target = int(m_goto.group(1))
            if target not in self.line_index:
                raise BasicError(f"UNDEFINED LINE {target}", ln)
            return self.line_index[target]

        # GOSUB / GO SUB
        m_gosub = re.match(r"(?i)^GO\s*SUB\s+(\d+)$", stmt)
        if m_gosub:
            target = int(m_gosub.group(1))
            if target not in self.line_index:
                raise BasicError(f"UNDEFINED LINE {target}", ln)
            self.gosub_stack.append(self.pc + 1)
            return self.line_index[target]

        # RETURN
        if up == "RETURN":
            if not self.gosub_stack:
                raise BasicError("RETURN WITHOUT GOSUB", ln)
            return self.gosub_stack.pop()

        # ON expr GOTO / GOSUB l1, l2, ...
        m_on = re.match(r"(?i)^ON\s+(.+?)\s+(GO\s*TO|GO\s*SUB)\s+(.+)$", stmt)
        if m_on:
            idx_val = int(self._eval_num(m_on.group(1), ln))
            is_sub = "SUB" in m_on.group(2).upper()
            targets = [int(x.strip()) for x in m_on.group(3).split(",") if x.strip()]
            if 1 <= idx_val <= len(targets):
                t = targets[idx_val - 1]
                if t not in self.line_index:
                    raise BasicError(f"UNDEFINED LINE {t}", ln)
                if is_sub:
                    self.gosub_stack.append(self.pc + 1)
                return self.line_index[t]
            return None

        # IF ... THEN ... [ELSE ...] (both classic BASIC and SBASIC multi-line!)
        if re.match(r"^IF\b", up):
            return self._stmt_if(stmt[2:].strip(), ln, end_pc)

        # FOR var = start TO end [STEP step]
        if re.match(r"^FOR\b", up):
            return self._stmt_for(stmt[3:].strip(), ln, end_pc)

        # NEXT var
        if re.match(r"^NEXT\b", up):
            return self._stmt_next(stmt[4:].strip(), ln)

        # SBASIC DO / LOOP / EXIT DO
        if re.match(r"^DO\b", up):
            return self._stmt_do(stmt[2:].strip(), ln, end_pc)
        if re.match(r"^LOOP\b", up):
            return self._stmt_loop(stmt[4:].strip(), ln)
        if up == "EXIT DO":
            if not self.do_stack:
                raise BasicError("EXIT DO OUTSIDE DO LOOP", ln)
            frame = self.do_stack.pop()
            return frame["loop_pc"] + 1

        # SBASIC PERFORM <define_name>
        m_perf = re.match(r"(?i)^PERFORM\s+([A-Za-z][A-Za-z0-9_ ]*)$", stmt)
        if m_perf:
            dname = re.sub(r"\s+", " ", m_perf.group(1).strip().upper())
            if dname not in self.defines:
                raise BasicError(f"UNDEFINED DEFINE '{dname}'", ln)
            s_idx, e_idx = self.defines[dname]
            saved_pc = self.pc
            self._exec_loop(s_idx, e_idx)
            self.pc = saved_pc
            return None

        # CALL "SUBNAME": arg1, arg2
        m_call = re.match(r'(?i)^CALL\s+"([^"]+)"(?:\s*:\s*(.*))?$', stmt)
        if m_call:
            self._stmt_call(m_call.group(1).upper(), (m_call.group(2) or "").strip(), ln)
            return None

        # FILE #n: expr
        if re.match(r"^FILE\b", up):
            self._stmt_file(stmt[4:].strip(), ln)
            return None
        if re.match(r"^RESET\b", up):
            ch = self._parse_channel_num(stmt[5:].strip(), ln)
            self._get_channel(ch, ln).reset()
            return None
        if re.match(r"^SCRATCH\b", up):
            ch = self._parse_channel_num(stmt[7:].strip(), ln)
            self._get_channel(ch, ln).scratch()
            return None
        if re.match(r"^MARGIN\b", up):
            m_mg = re.match(r"(?i)^MARGIN\s*(?:#\s*(\d+)\s*:)?\s*(.+)$", stmt)
            if m_mg:
                val = int(self._eval_num(m_mg.group(2), ln))
                if m_mg.group(1):
                    self._get_channel(int(m_mg.group(1)), ln).margin = val
                else:
                    self.term.margin = val
            return None

        # MAT statements
        if re.match(r"^MAT\b", up):
            self._stmt_mat(stmt[3:].strip(), ln)
            return None

        # CHANGE s$ TO v  /  CHANGE v TO s$
        m_chg = re.match(r"(?i)^CHANGE\s+([A-Za-z][A-Za-z0-9_]*\$?)\s+TO\s+([A-Za-z][A-Za-z0-9_]*\$?)$", stmt)
        if m_chg:
            self._stmt_change(m_chg.group(1).upper(), m_chg.group(2).upper(), ln)
            return None

        # PRINT / PRINT #n:
        if re.match(r"^PRINT\b", up) or stmt.startswith("?"):
            rest = stmt[5:].strip() if up.startswith("PRINT") else stmt[1:].strip()
            self._stmt_print(rest, ln)
            return None

        # LINPUT / LINPUT #n:
        if re.match(r"^LINPUT\b", up):
            self._stmt_linput(stmt[6:].strip(), ln)
            return None

        # INPUT / INPUT #n:
        if re.match(r"^INPUT\b", up):
            self._stmt_input(stmt[5:].strip(), ln)
            return None

        # READ
        if re.match(r"^READ\b", up):
            self._stmt_read(stmt[4:].strip(), ln)
            return None

        # LET or implicit assignment
        if re.match(r"^LET\b", up):
            self._stmt_let(stmt[3:].strip(), ln)
            return None

        if "=" in stmt:
            self._stmt_let(stmt, ln)
            return None

        raise BasicError(f"UNRECOGNIZED STATEMENT: {stmt}", ln)

    # ------------------------------------------------------------------
    # Specific Statements
    # ------------------------------------------------------------------

    def _split_top_level(self, text: str, sep: str = ",") -> List[str]:
        parts: List[str] = []
        cur: List[str] = []
        depth = 0
        in_str = False
        for ch in text:
            if ch == '"':
                in_str = not in_str
            elif not in_str:
                if ch == "(":
                    depth += 1
                elif ch == ")":
                    depth = max(0, depth - 1)
                elif ch == sep and depth == 0:
                    parts.append("".join(cur).strip())
                    cur = []
                    continue
            cur.append(ch)
        tail = "".join(cur).strip()
        if tail or parts:
            parts.append(tail)
        return parts

    def _stmt_dim(self, rest: str, ln: int) -> None:
        for item in self._split_top_level(rest, ","):
            m = re.match(r"^([A-Za-z][A-Za-z0-9_]*\$?)\s*\((.+)\)$", item)
            if not m:
                raise BasicError(f"ILLEGAL DIM SPECIFICATION '{item}'", ln)
            name = m.group(1).upper()
            dims = tuple(int(self._eval_num(d, ln)) for d in self._split_top_level(m.group(2), ","))
            self.arrays[name] = BasicArray(name=name, is_string=name.endswith("$"), dims=dims)

    def _get_or_create_array(self, name: str, ndims: int) -> BasicArray:
        if name not in self.arrays:
            dims = (10,) if ndims == 1 else (10, 10)
            self.arrays[name] = BasicArray(name=name, is_string=name.endswith("$"), dims=dims)
        return self.arrays[name]

    def _assign_lvalue(self, lhs: str, val: Any, ln: int) -> None:
        lhs = lhs.strip()
        m_arr = re.match(r"^([A-Za-z][A-Za-z0-9_]*\$?)\s*\((.+)\)$", lhs)
        if m_arr:
            name = m_arr.group(1).upper()
            idxs = tuple(int(self._eval_num(x, ln)) for x in self._split_top_level(m_arr.group(2), ","))
            arr = self._get_or_create_array(name, len(idxs))
            if arr.is_string:
                arr.set(idxs, str(val))
            else:
                arr.set(idxs, float(val))
            return
        name = lhs.upper()
        if name.endswith("$"):
            self.vars_str[name] = str(val)
        else:
            self.vars_num[name] = float(val)

    def _stmt_let(self, rest: str, ln: int) -> None:
        # Support multi-assignment LET A = B = 0 as well as A(I) = expr
        eq_pos = -1
        depth = 0
        in_str = False
        for i, ch in enumerate(rest):
            if ch == '"':
                in_str = not in_str
            elif not in_str:
                if ch == "(":
                    depth += 1
                elif ch == ")":
                    depth -= 1
                elif ch == "=" and depth == 0:
                    eq_pos = i
                    break
        if eq_pos == -1:
            raise BasicError("MISSING '=' IN LET STATEMENT", ln)
        lhs = rest[:eq_pos].strip()
        rhs = rest[eq_pos + 1 :].strip()
        val = self._eval_expr(rhs, ln)
        self._assign_lvalue(lhs, val, ln)

    def _find_keyword_outside_quotes(self, text: str, kw: str) -> Optional[Tuple[int, int]]:
        """Find whole-word keyword outside string literals and parentheses."""
        in_str = False
        depth = 0
        n = len(text)
        klen = len(kw)
        kw_up = kw.upper()
        i = 0
        while i < n:
            ch = text[i]
            if ch == '"':
                in_str = not in_str
                i += 1
                continue
            if not in_str:
                if ch == "(":
                    depth += 1
                elif ch == ")":
                    depth = max(0, depth - 1)
                elif depth == 0 and text[i : i + klen].upper() == kw_up:
                    before_ok = (i == 0) or not (text[i - 1].isalnum() or text[i - 1] in "_$")
                    after_ok = (i + klen >= n) or not (text[i + klen].isalnum() or text[i + klen] in "_$")
                    if before_ok and after_ok:
                        return (i, i + klen)
            i += 1
        return None

    def _stmt_if(self, rest: str, ln: int, end_pc: int) -> Optional[int]:
        # Find top-level THEN outside string literals
        then_span = self._find_keyword_outside_quotes(rest, "THEN")
        if then_span is not None:
            cond_str = rest[: then_span[0]].strip()
            after_then = rest[then_span[1] :].strip()
        else:
            # SBASIC form where THEN is on the next line (see p. 49 of DTSS 1980!)
            cond_str = rest.strip()
            after_then = ""

        cond_val = bool(self._eval_num(cond_str, ln))

        # Multi-line SBASIC IF: THEN is empty or on the next line
        if not after_then:
            start_body = self.pc + 1
            if start_body < end_pc and strip_inline_comment(self.lines[start_body][1]).strip().upper() == "THEN":
                start_body += 1
            else_idx, cont_idx = self._find_matching_if_branch(start_body, end_pc)
            if cond_val:
                return start_body
            if else_idx is not None:
                return else_idx + 1
            return cont_idx + 1

        # Single-line IF .. THEN <then_part> [ELSE <else_part>] (outside quotes!)
        else_span = self._find_keyword_outside_quotes(after_then, "ELSE")
        if else_span is not None:
            then_part = after_then[: else_span[0]].strip()
            else_part = after_then[else_span[1] :].strip()
        else:
            then_part = after_then
            else_part = ""

        chosen = then_part if cond_val else else_part
        if not chosen:
            return None
        if chosen.isdigit():
            target = int(chosen)
            if target not in self.line_index:
                raise BasicError(f"UNDEFINED LINE {target}", ln)
            return self.line_index[target]
        return self._exec_statement(chosen, ln, end_pc)

    def _stmt_for(self, rest: str, ln: int, end_pc: int) -> Optional[int]:
        m = re.match(
            r"(?i)^([A-Za-z][A-Za-z0-9_]*)\s*=\s*(.+?)\s+TO\s+(.+?)(?:\s+STEP\s+(.+))?$",
            rest,
        )
        if not m:
            raise BasicError("ILLEGAL FOR STATEMENT", ln)
        var = m.group(1).upper()
        start_v = self._eval_num(m.group(2), ln)
        end_v = self._eval_num(m.group(3), ln)
        step_v = self._eval_num(m.group(4), ln) if m.group(4) else 1.0
        self.vars_num[var] = start_v

        # Remove any stale loop on same variable
        self.for_stack = [f for f in self.for_stack if f["var"] != var]

        # Check if zero-trip (Dartmouth BASIC checks before entering!)
        if (step_v >= 0 and start_v > end_v + 1e-12) or (step_v < 0 and start_v < end_v - 1e-12):
            # Skip to matching NEXT var
            depth = 0
            for idx in range(self.pc + 1, end_pc):
                st = strip_inline_comment(self.lines[idx][1]).strip().upper()
                if re.match(r"^FOR\b", st):
                    depth += 1
                elif re.match(r"^NEXT\b", st):
                    if depth == 0:
                        return idx + 1
                    depth -= 1
            raise BasicError(f"FOR {var} WITHOUT MATCHING NEXT", ln)

        self.for_stack.append(
            {"var": var, "end": end_v, "step": step_v, "body_pc": self.pc + 1}
        )
        return None

    def _stmt_next(self, rest: str, ln: int) -> Optional[int]:
        vars_list = [v.strip().upper() for v in rest.split(",") if v.strip()]
        if not vars_list:
            vars_list = [self.for_stack[-1]["var"]] if self.for_stack else []
        for var in vars_list:
            if not self.for_stack:
                raise BasicError(f"NEXT {var} WITHOUT FOR", ln)
            # Find matching frame (top of stack)
            while self.for_stack and self.for_stack[-1]["var"] != var:
                self.for_stack.pop()
            if not self.for_stack:
                raise BasicError(f"NEXT {var} WITHOUT FOR", ln)
            frame = self.for_stack[-1]
            cur = self.vars_num.get(var, 0.0) + frame["step"]
            self.vars_num[var] = cur
            step_v = frame["step"]
            end_v = frame["end"]
            if (step_v >= 0 and cur <= end_v + 1e-12) or (step_v < 0 and cur >= end_v - 1e-12):
                return frame["body_pc"]
            self.for_stack.pop()
        return None

    def _stmt_do(self, rest: str, ln: int, end_pc: int) -> Optional[int]:
        loop_pc = self._find_matching_loop(self.pc + 1, end_pc)
        r_up = rest.upper()
        cond_type: Optional[str] = None
        cond_expr = ""
        if r_up.startswith("WHILE "):
            cond_type = "WHILE"
            cond_expr = rest[6:].strip()
        elif r_up.startswith("UNTIL "):
            cond_type = "UNTIL"
            cond_expr = rest[6:].strip()

        if cond_type == "WHILE" and not bool(self._eval_num(cond_expr, ln)):
            return loop_pc + 1
        if cond_type == "UNTIL" and bool(self._eval_num(cond_expr, ln)):
            return loop_pc + 1

        self.do_stack.append(
            {
                "do_pc": self.pc,
                "loop_pc": loop_pc,
                "cond_type": cond_type,
                "cond_expr": cond_expr,
            }
        )
        return None

    def _stmt_loop(self, rest: str, ln: int) -> Optional[int]:
        if not self.do_stack:
            raise BasicError("LOOP WITHOUT DO", ln)
        frame = self.do_stack[-1]
        r_up = rest.upper()
        if r_up.startswith("WHILE "):
            if bool(self._eval_num(rest[6:].strip(), ln)):
                return frame["do_pc"] + 1
            self.do_stack.pop()
            return None
        if r_up.startswith("UNTIL "):
            if not bool(self._eval_num(rest[6:].strip(), ln)):
                return frame["do_pc"] + 1
            self.do_stack.pop()
            return None
        if frame["cond_type"] == "WHILE":
            if bool(self._eval_num(frame["cond_expr"], ln)):
                return frame["do_pc"] + 1
            self.do_stack.pop()
            return None
        if frame["cond_type"] == "UNTIL":
            if not bool(self._eval_num(frame["cond_expr"], ln)):
                return frame["do_pc"] + 1
            self.do_stack.pop()
            return None
        return frame["do_pc"] + 1

    def _stmt_call(self, sname: str, args_str: str, ln: int) -> None:
        if sname not in self.subs:
            raise BasicError(f'UNDEFINED SUBPROGRAM "{sname}"', ln)
        params, start_i, end_i, sub_lines, sub_idx = self.subs[sname]
        arg_exprs = self._split_top_level(args_str, ",") if args_str else []
        if len(arg_exprs) != len(params):
            raise BasicError(f'WRONG NUMBER OF ARGUMENTS IN CALL "{sname}"', ln)

        # Evaluate arguments and remember variable bindings for pass-by-reference writeback!
        arg_vals: List[Any] = []
        writebacks: List[Tuple[str, Optional[str]]] = []
        for p, ae in zip(params, arg_exprs):
            val = self._eval_expr(ae, ln)
            arg_vals.append(val)
            if re.match(r"^[A-Za-z][A-Za-z0-9_]*\$?(?:\s*\(.+\))?$", ae.strip()):
                writebacks.append((p, ae.strip()))
            else:
                writebacks.append((p, None))

        # Execute subprogram in a child scope (isolated local variables, shared channels & subs)
        sub_interp = BasicInterpreter(
            term=self.term,
            fs=self.fs,
            user=self.user,
            current_catalog=self.current_catalog,
            current_catalog_path=self.current_catalog_path,
            input_fn=self.input_fn,
        )
        sub_interp.lines = sub_lines
        sub_interp.line_index = sub_idx
        sub_interp.subs = self.subs
        sub_interp.channels = self.channels
        for p, val in zip(params, arg_vals):
            if p.endswith("$"):
                sub_interp.vars_str[p] = str(val)
            else:
                sub_interp.vars_num[p] = float(val)
        sub_interp._exec_loop(start_i, end_i)

        # Copy back pass-by-reference outputs
        for p, caller_lhs in writebacks:
            if caller_lhs is not None:
                out_val = sub_interp.vars_str.get(p, "") if p.endswith("$") else sub_interp.vars_num.get(p, 0.0)
                self._assign_lvalue(caller_lhs, out_val, ln)

    # ------------------------------------------------------------------
    # PRINT, INPUT, LINPUT, READ, CHANGE, FILE
    # ------------------------------------------------------------------

    def _parse_channel_prefix(self, rest: str, ln: int) -> Tuple[Optional[int], str]:
        m = re.match(r"^#\s*(\d+)\s*[: ,]\s*(.*)$", rest)
        if m:
            return int(m.group(1)), m.group(2).strip()
        m2 = re.match(r"^#\s*(\d+)\s*$", rest)
        if m2:
            return int(m2.group(1)), ""
        return None, rest

    def _parse_channel_num(self, rest: str, ln: int) -> int:
        m = re.match(r"^#?\s*(\d+)$", rest.strip())
        if not m:
            raise BasicError("ILLEGAL FILE CHANNEL NUMBER", ln)
        return int(m.group(1))

    def _get_channel(self, ch_num: int, ln: int) -> OpenFileChannel:
        if ch_num not in self.channels:
            raise BasicError(f"FILE #{ch_num} IS NOT OPEN", ln)
        return self.channels[ch_num]

    def _stmt_file(self, rest: str, ln: int) -> None:
        # FILE #1: "MYDATA"  or  FILE #2: "*"
        # Can also open multiple separated by commas: FILE #1:"A", #2:"B"
        parts = self._split_top_level(rest, ",")
        for part in parts:
            m = re.match(r"^#?\s*(\d+)\s*[:=]\s*(.+)$", part)
            if not m:
                raise BasicError(f"ILLEGAL FILE STATEMENT: {part}", ln)
            ch_num = int(m.group(1))
            spec = str(self._eval_expr(m.group(2), ln)).strip()
            if spec == "*":
                self.channels[ch_num] = OpenFileChannel(channel=ch_num, spec="*", is_scratch=True)
                continue
            if self.fs is None or self.user is None or self.current_catalog is None:
                raise BasicError(f'CANNOT OPEN FILE "{spec}"', ln)
            res = self.fs.resolve_treename(self.user, self.current_catalog, self.current_catalog_path, spec)
            if res is None:
                raise BasicError(f'FILE "{spec}" NOT AVAILABLE', ln)
            if res.file is None:
                # Auto-create new file in user's own catalog if allowed
                if res.same_owner_catalog and validate_filename(res.target_name):
                    new_f = DTSSFile(
                        name=res.target_name,
                        content="",
                        system="DATA",
                        unprotected="RWAL",
                        protected="RWAL",
                        owner_user=self.user.user_number,
                    )
                    res.parent_catalog.entries[res.target_name] = new_f
                    self.fs.save_disk()
                    self.channels[ch_num] = OpenFileChannel(
                        channel=ch_num, spec=spec, is_scratch=False, saved_file=new_f, lines=[]
                    )
                    continue
                raise BasicError(f'FILE "{spec}" NOT SAVED', ln)
            allowed, _, err = self.fs.check_file_access(self.user, res, "FILE_READ")
            if not allowed:
                raise BasicError(err, ln)
            lines = res.file.content.splitlines()
            self.channels[ch_num] = OpenFileChannel(
                channel=ch_num, spec=spec, is_scratch=False, saved_file=res.file, lines=lines
            )

    def _stmt_print(self, rest: str, ln: int) -> None:
        ch_num, body = self._parse_channel_prefix(rest, ln)
        ch = self._get_channel(ch_num, ln) if ch_num is not None else None

        def emit(s: str) -> None:
            if ch is not None:
                ch.write_text(s)
            else:
                self.term.write(s)

        def cur_col() -> int:
            return ch.col if ch is not None else self.term.column

        if not body:
            emit("\n")
            return

        # PRINT USING fmt_expr, v1, v2 ...
        m_using = re.match(r"(?i)^USING\s+(.+)$", body)
        if m_using:
            u_rest = m_using.group(1).strip()
            # Split format from values (comma or semicolon)
            items = self._split_print_items(u_rest)
            expr_items = [val for kind, val in items if kind == "EXPR"]
            trailing_sep = items[-1][0] if items and items[-1][0] in (",", ";") else None
            if not expr_items:
                raise BasicError("MISSING FORMAT IN PRINT USING", ln)
            fmt = str(self._eval_expr(expr_items[0], ln))
            vals = [self._eval_expr(e, ln) for e in expr_items[1:]]
            emit(format_print_using(fmt, vals))
            if trailing_sep is None:
                emit("\n")
            return

        items = self._split_print_items(body)
        trailing_sep = False
        for kind, piece in items:
            if kind == ";":
                trailing_sep = True
                continue
            if kind == ",":
                trailing_sep = True
                # Advance to next 15-character Dartmouth print zone
                col = cur_col()
                next_zone = ((col // 15) + 1) * 15
                margin = ch.margin if ch is not None else self.term.margin
                if next_zone >= margin:
                    emit("\n")
                else:
                    emit(" " * (next_zone - col))
                continue
            trailing_sep = False
            # Handle TAB(n)
            m_tab = re.match(r"(?i)^TAB\s*\((.+)\)$", piece)
            if m_tab:
                target = int(self._eval_num(m_tab.group(1), ln))
                col = cur_col()
                if target > col:
                    emit(" " * (target - col))
                continue
            val = self._eval_expr(piece, ln)
            if isinstance(val, str):
                emit(val)
            else:
                emit(format_basic_number(val))
        if not trailing_sep:
            emit("\n")

    def _split_print_items(self, body: str) -> List[Tuple[str, str]]:
        items: List[Tuple[str, str]] = []
        cur: List[str] = []
        depth = 0
        in_str = False
        for ch in body:
            if ch == '"':
                in_str = not in_str
                cur.append(ch)
            elif not in_str:
                if ch == "(":
                    depth += 1
                    cur.append(ch)
                elif ch == ")":
                    depth = max(0, depth - 1)
                    cur.append(ch)
                elif ch in (",", ";") and depth == 0:
                    expr = "".join(cur).strip()
                    if expr:
                        items.append(("EXPR", expr))
                    items.append((ch, ch))
                    cur = []
                else:
                    cur.append(ch)
            else:
                cur.append(ch)
        tail = "".join(cur).strip()
        if tail:
            items.append(("EXPR", tail))
        return items

    def _stmt_input(self, rest: str, ln: int) -> None:
        ch_num, body = self._parse_channel_prefix(rest, ln)
        if ch_num is not None:
            ch = self._get_channel(ch_num, ln)
            targets = self._split_top_level(body, ",")
            for t in targets:
                raw = ch.read_item()
                if t.strip().upper().endswith("$") or re.match(r"^[A-Za-z0-9_]+\$\s*\(", t.strip()):
                    self._assign_lvalue(t, raw, ln)
                else:
                    try:
                        self._assign_lvalue(t, float(raw), ln)
                    except ValueError:
                        raise BasicError(f"ILLEGAL NUMBER IN FILE #{ch_num}: '{raw}'", ln)
            return

        # Optional prompt string: INPUT "ENTER X"; X
        prompt = "? "
        m_p = re.match(r'^"((?:[^"]|"")*)"\s*[;,]\s*(.+)$', body)
        if m_p:
            prompt = m_p.group(1).replace('""', '"') + "? "
            body = m_p.group(2).strip()

        targets = self._split_top_level(body, ",")
        while True:
            raw_line = self.input_fn(prompt)
            items = split_csv_items(raw_line)
            if len(items) < len(targets):
                self.term.writeln("NOT ENOUGH INPUT--RETYPE")
                continue
            try:
                for t, raw in zip(targets, items):
                    is_str = t.strip().upper().endswith("$") or bool(re.match(r"^[A-Za-z0-9_]+\$\s*\(", t.strip()))
                    if is_str:
                        self._assign_lvalue(t, raw, ln)
                    else:
                        self._assign_lvalue(t, float(raw), ln)
                return
            except ValueError:
                self.term.writeln("ILLEGAL NUMBER--RETYPE")

    def _stmt_linput(self, rest: str, ln: int) -> None:
        ch_num, body = self._parse_channel_prefix(rest, ln)
        target = body.strip()
        if ch_num is not None:
            ch = self._get_channel(ch_num, ln)
            self._assign_lvalue(target, ch.read_line(), ln)
            return
        line = self.input_fn("? ")
        self._assign_lvalue(target, line, ln)

    def _stmt_read(self, rest: str, ln: int) -> None:
        targets = self._split_top_level(rest, ",")
        for t in targets:
            if self.data_ptr >= len(self.data_items):
                raise BasicError("OUT OF DATA", ln)
            raw = self.data_items[self.data_ptr]
            self.data_ptr += 1
            is_str = t.strip().upper().endswith("$") or bool(re.match(r"^[A-Za-z0-9_]+\$\s*\(", t.strip()))
            if is_str:
                self._assign_lvalue(t, raw, ln)
            else:
                try:
                    self._assign_lvalue(t, float(raw), ln)
                except ValueError:
                    raise BasicError(f"ILLEGAL DATA VALUE '{raw}'", ln)

    def _stmt_change(self, src: str, dst: str, ln: int) -> None:
        """Dartmouth BASIC CHANGE s$ TO v  or  CHANGE v TO s$."""
        if src.endswith("$") and not dst.endswith("$"):
            s = self.vars_str.get(src, "")
            arr = self.arrays.get(dst)
            if arr is None or len(arr.dims) != 1 or arr.dims[0] < len(s):
                arr = BasicArray(name=dst, is_string=False, dims=(max(len(s), 10),))
                self.arrays[dst] = arr
            arr.set((0,), float(len(s)))
            for idx, ch in enumerate(s, 1):
                arr.set((idx,), float(ord(ch)))
        elif not src.endswith("$") and dst.endswith("$"):
            arr = self._get_or_create_array(src, 1)
            length = int(arr.get((0,)))
            chars = [chr(int(arr.get((i,))) & 0x7F) for i in range(1, length + 1)]
            self.vars_str[dst] = "".join(chars)
        else:
            raise BasicError("ILLEGAL CHANGE STATEMENT", ln)

    # ------------------------------------------------------------------
    # Dartmouth MAT Matrix Statements
    # ------------------------------------------------------------------

    def _mat_parse_target(self, spec: str, ln: int) -> Tuple[str, Optional[Tuple[int, ...]]]:
        m = re.match(r"^([A-Za-z][A-Za-z0-9_]*\$?)(?:\s*\((.+)\))?$", spec.strip())
        if not m:
            raise BasicError(f"ILLEGAL MATRIX '{spec}'", ln)
        name = m.group(1).upper()
        dims = (
            tuple(int(self._eval_num(d, ln)) for d in self._split_top_level(m.group(2), ","))
            if m.group(2)
            else None
        )
        return name, dims

    def _mat_to_2d(self, name: str, ln: int) -> List[List[float]]:
        if name not in self.arrays:
            raise BasicError(f"UNDIMENSIONED MATRIX {name}", ln)
        arr = self.arrays[name]
        if len(arr.dims) == 1:
            return [[float(arr.get((i,))) for i in range(1, arr.dims[0] + 1)]]
        r, c = arr.dims
        return [[float(arr.get((i, j))) for j in range(1, c + 1)] for i in range(1, r + 1)]

    def _mat_from_2d(self, name: str, mat: List[List[float]]) -> None:
        r = len(mat)
        c = len(mat[0]) if r else 0
        arr = BasicArray(name=name, is_string=False, dims=(r, c))
        for i in range(1, r + 1):
            for j in range(1, c + 1):
                arr.set((i, j), mat[i - 1][j - 1])
        self.arrays[name] = arr

    def _invert_matrix(self, mat: List[List[float]], ln: int) -> Tuple[List[List[float]], float]:
        n = len(mat)
        if n == 0 or any(len(row) != n for row in mat):
            raise BasicError("INV REQUIRES A SQUARE MATRIX", ln)
        aug = [row[:] + [1.0 if i == j else 0.0 for j in range(n)] for i, row in enumerate(mat)]
        det = 1.0
        for col in range(n):
            piv = max(range(col, n), key=lambda r: abs(aug[r][col]))
            if abs(aug[piv][col]) < 1e-12:
                self.last_det = 0.0
                raise BasicError("SINGULAR MATRIX IN INV", ln)
            if piv != col:
                aug[col], aug[piv] = aug[piv], aug[col]
                det = -det
            pv = aug[col][col]
            det *= pv
            for j in range(2 * n):
                aug[col][j] /= pv
            for r in range(n):
                if r != col:
                    factor = aug[r][col]
                    for j in range(2 * n):
                        aug[r][j] -= factor * aug[col][j]
        inv = [row[n:] for row in aug]
        return inv, det

    def _stmt_mat(self, rest: str, ln: int) -> None:
        up = rest.upper()
        # MAT READ A[(r,c)], ...
        if re.match(r"^READ\b", up):
            for item in self._split_top_level(rest[4:].strip(), ","):
                name, dims = self._mat_parse_target(item, ln)
                if dims is not None:
                    self.arrays[name] = BasicArray(name=name, is_string=name.endswith("$"), dims=dims)
                arr = self._get_or_create_array(name, 2)
                if len(arr.dims) == 1:
                    for i in range(1, arr.dims[0] + 1):
                        if self.data_ptr >= len(self.data_items):
                            raise BasicError("OUT OF DATA IN MAT READ", ln)
                        raw = self.data_items[self.data_ptr]
                        self.data_ptr += 1
                        arr.set((i,), raw if arr.is_string else float(raw))
                else:
                    for i in range(1, arr.dims[0] + 1):
                        for j in range(1, arr.dims[1] + 1):
                            if self.data_ptr >= len(self.data_items):
                                raise BasicError("OUT OF DATA IN MAT READ", ln)
                            raw = self.data_items[self.data_ptr]
                            self.data_ptr += 1
                            arr.set((i, j), raw if arr.is_string else float(raw))
            return

        # MAT PRINT A[;|,]
        if re.match(r"^PRINT\b", up):
            body = rest[5:].strip()
            items = self._split_print_items(body)
            idx = 0
            while idx < len(items):
                kind, piece = items[idx]
                if kind in (",", ";"):
                    idx += 1
                    continue
                sep = ","
                if idx + 1 < len(items) and items[idx + 1][0] in (",", ";"):
                    sep = items[idx + 1][0]
                    idx += 2
                else:
                    idx += 1
                name = piece.strip().upper()
                arr = self._get_or_create_array(name, 2)
                if len(arr.dims) == 1:
                    for i in range(1, arr.dims[0] + 1):
                        val = arr.get((i,))
                        s = val if isinstance(val, str) else format_basic_number(val)
                        if sep == ";":
                            self.term.write(s)
                        else:
                            self.term.write(f"{s:<15}")
                    self.term.writeln("")
                else:
                    for i in range(1, arr.dims[0] + 1):
                        for j in range(1, arr.dims[1] + 1):
                            val = arr.get((i, j))
                            s = val if isinstance(val, str) else format_basic_number(val)
                            if sep == ";":
                                self.term.write(s)
                            else:
                                self.term.write(f"{s:<15}")
                        self.term.writeln("")
                    self.term.writeln("")
            return

        # MAT INPUT A
        if re.match(r"^INPUT\b", up):
            name = rest[5:].strip().upper()
            raw = self.input_fn("? ")
            vals = split_csv_items(raw)
            self.last_num = len(vals)
            arr = BasicArray(name=name, is_string=name.endswith("$"), dims=(len(vals),))
            for i, v in enumerate(vals, 1):
                arr.set((i,), v if arr.is_string else float(v))
            self.arrays[name] = arr
            return

        # MAT assignment: MAT C = ...
        if "=" not in rest:
            raise BasicError(f"ILLEGAL MAT STATEMENT: {rest}", ln)
        lhs_s, rhs_s = rest.split("=", 1)
        dst_name, dst_dims = self._mat_parse_target(lhs_s.strip(), ln)
        rhs = rhs_s.strip()
        rhs_up = rhs.upper()

        # ZER / CON / IDN
        m_spec = re.match(r"(?i)^(ZER|CON|IDN)(?:\s*\((.+)\))?$", rhs)
        if m_spec:
            kind = m_spec.group(1).upper()
            dims = (
                tuple(int(self._eval_num(d, ln)) for d in self._split_top_level(m_spec.group(2), ","))
                if m_spec.group(2)
                else (dst_dims or (self.arrays[dst_name].dims if dst_name in self.arrays else (10, 10)))
            )
            arr = BasicArray(name=dst_name, is_string=False, dims=dims)
            if len(dims) == 1:
                fill = 1.0 if kind == "CON" else 0.0
                for i in range(1, dims[0] + 1):
                    arr.set((i,), fill)
            else:
                r, c = dims
                for i in range(1, r + 1):
                    for j in range(1, c + 1):
                        if kind == "ZER":
                            v = 0.0
                        elif kind == "CON":
                            v = 1.0
                        else:
                            v = 1.0 if i == j else 0.0
                        arr.set((i, j), v)
            self.arrays[dst_name] = arr
            return

        # TRN(A)
        m_trn = re.match(r"(?i)^TRN\s*\(\s*([A-Za-z][A-Za-z0-9_]*)\s*\)$", rhs)
        if m_trn:
            a = self._mat_to_2d(m_trn.group(1).upper(), ln)
            r, c = len(a), len(a[0])
            res = [[a[i][j] for i in range(r)] for j in range(c)]
            self._mat_from_2d(dst_name, res)
            return

        # INV(A)
        m_inv = re.match(r"(?i)^INV\s*\(\s*([A-Za-z][A-Za-z0-9_]*)\s*\)$", rhs)
        if m_inv:
            a = self._mat_to_2d(m_inv.group(1).upper(), ln)
            inv, det = self._invert_matrix(a, ln)
            self.last_det = det
            self._mat_from_2d(dst_name, inv)
            return

        # Scalar multiply: (expr) * A
        m_scal = re.match(r"^\((.+)\)\s*\*\s*([A-Za-z][A-Za-z0-9_]*)$", rhs)
        if m_scal:
            k = self._eval_num(m_scal.group(1), ln)
            a = self._mat_to_2d(m_scal.group(2).upper(), ln)
            res = [[k * x for x in row] for row in a]
            self._mat_from_2d(dst_name, res)
            return

        # Binary ops: A + B, A - B, A * B
        m_bin = re.match(r"^([A-Za-z][A-Za-z0-9_]*)\s*([+\-*])\s*([A-Za-z][A-Za-z0-9_]*)$", rhs)
        if m_bin:
            a = self._mat_to_2d(m_bin.group(1).upper(), ln)
            op = m_bin.group(2)
            b = self._mat_to_2d(m_bin.group(3).upper(), ln)
            ra, ca = len(a), len(a[0])
            rb, cb = len(b), len(b[0])
            if op in ("+", "-"):
                if (ra, ca) != (rb, cb):
                    raise BasicError("MATRIX DIMENSIONS DO NOT MATCH", ln)
                if op == "+":
                    res = [[a[i][j] + b[i][j] for j in range(ca)] for i in range(ra)]
                else:
                    res = [[a[i][j] - b[i][j] for j in range(ca)] for i in range(ra)]
                self._mat_from_2d(dst_name, res)
                return
            if op == "*":
                if ca != rb:
                    raise BasicError("MATRIX DIMENSIONS INCOMPATIBLE FOR MULTIPLY", ln)
                res = [
                    [sum(a[i][k] * b[k][j] for k in range(ca)) for j in range(cb)]
                    for i in range(ra)
                ]
                self._mat_from_2d(dst_name, res)
                return

        # Matrix copy: MAT B = A
        if re.match(r"^[A-Za-z][A-Za-z0-9_]*$", rhs):
            a = self._mat_to_2d(rhs_up, ln)
            self._mat_from_2d(dst_name, [row[:] for row in a])
            return

        raise BasicError(f"ILLEGAL MAT EXPRESSION: {rhs}", ln)

    # ------------------------------------------------------------------
    # Recursive-Descent Expression Evaluator
    # ------------------------------------------------------------------

    def _eval_num(self, expr: str, ln: int) -> float:
        val = self._eval_expr(expr, ln)
        if isinstance(val, str):
            raise BasicError(f"TYPE MISMATCH (STRING WHERE NUMBER EXPECTED)", ln)
        return float(val)

    def _eval_expr(self, expr: str, ln: int) -> Union[float, str]:
        tokens = tokenize(expr)
        self._toks = tokens
        self._tpos = 0
        self._expr_ln = ln
        val = self._parse_or()
        if self._peek().kind != "EOF":
            raise BasicError(f"UNEXPECTED TOKEN '{self._peek().raw}' IN EXPRESSION", ln)
        return val

    def _peek(self) -> Token:
        return self._toks[self._tpos]

    def _consume(self) -> Token:
        t = self._toks[self._tpos]
        self._tpos += 1
        return t

    def _parse_or(self) -> Union[float, str]:
        left = self._parse_and()
        while self._peek().kind == "IDENT" and self._peek().value == "OR":
            self._consume()
            right = self._parse_and()
            left = 1.0 if (bool(left) or bool(right)) else 0.0
        return left

    def _parse_and(self) -> Union[float, str]:
        left = self._parse_not()
        while self._peek().kind == "IDENT" and self._peek().value == "AND":
            self._consume()
            right = self._parse_not()
            left = 1.0 if (bool(left) and bool(right)) else 0.0
        return left

    def _parse_not(self) -> Union[float, str]:
        if self._peek().kind == "IDENT" and self._peek().value == "NOT":
            self._consume()
            return 0.0 if bool(self._parse_not()) else 1.0
        return self._parse_rel()

    def _parse_rel(self) -> Union[float, str]:
        left = self._parse_concat()
        if self._peek().kind == "OP" and self._peek().value in ("=", "<>", "<", "<=", ">", ">="):
            op = self._consume().value
            right = self._parse_concat()
            if isinstance(left, str) or isinstance(right, str):
                ls, rs = str(left), str(right)
                cmp_res = {
                    "=": ls == rs,
                    "<>": ls != rs,
                    "<": ls < rs,
                    "<=": ls <= rs,
                    ">": ls > rs,
                    ">=": ls >= rs,
                }[op]
            else:
                lf, rf = float(left), float(right)
                cmp_res = {
                    "=": abs(lf - rf) < 1e-12,
                    "<>": abs(lf - rf) >= 1e-12,
                    "<": lf < rf,
                    "<=": lf <= rf + 1e-12,
                    ">": lf > rf,
                    ">=": lf >= rf - 1e-12,
                }[op]
            return 1.0 if cmp_res else 0.0
        return left

    def _parse_concat(self) -> Union[float, str]:
        left = self._parse_add()
        while self._peek().kind == "OP" and self._peek().value == "&":
            self._consume()
            right = self._parse_add()
            left = str(left) + str(right)
        return left

    def _parse_add(self) -> Union[float, str]:
        left = self._parse_mul()
        while self._peek().kind == "OP" and self._peek().value in ("+", "-"):
            op = self._consume().value
            right = self._parse_mul()
            if op == "+" and (isinstance(left, str) or isinstance(right, str)):
                left = str(left) + str(right)
            elif op == "+":
                left = float(left) + float(right)
            else:
                left = float(left) - float(right)
        return left

    def _parse_mul(self) -> Union[float, str]:
        left = self._parse_unary()
        while (self._peek().kind == "OP" and self._peek().value in ("*", "/")) or (
            self._peek().kind == "IDENT" and self._peek().value == "MOD"
        ):
            tok = self._consume()
            right = self._parse_unary()
            if tok.value == "*":
                left = float(left) * float(right)
            elif tok.value == "/":
                r = float(right)
                if r == 0.0:
                    raise BasicError("DIVISION BY ZERO", self._expr_ln)
                left = float(left) / r
            else:
                left = float(left) % float(right)
        return left

    def _parse_unary(self) -> Union[float, str]:
        if self._peek().kind == "OP" and self._peek().value in ("+", "-"):
            op = self._consume().value
            val = self._parse_unary()
            return -float(val) if op == "-" else float(val)
        return self._parse_pow()

    def _parse_pow(self) -> Union[float, str]:
        base = self._parse_primary()
        if self._peek().kind == "OP" and self._peek().value == "^":
            self._consume()
            exp = self._parse_unary()
            try:
                return float(base) ** float(exp)
            except Exception:
                raise BasicError("ILLEGAL EXPONENTIATION", self._expr_ln)
        return base

    def _parse_primary(self) -> Union[float, str]:
        tok = self._peek()
        if tok.kind == "NUMBER":
            self._consume()
            return float(tok.value)
        if tok.kind == "STRING":
            self._consume()
            return str(tok.value)
        if tok.kind == "LPAREN":
            self._consume()
            val = self._parse_or()
            if self._peek().kind != "RPAREN":
                raise BasicError("MISSING ')'", self._expr_ln)
            self._consume()
            return val
        if tok.kind == "IDENT":
            name = self._consume().value

            # MORE #n / END #n file predicates (Sec. 3.8.1 p. 48)
            if name in ("MORE", "END") and self._peek().kind == "HASH":
                self._consume()
                ch_tok = self._consume()
                ch_num = int(ch_tok.value)
                ch = self._get_channel(ch_num, self._expr_ln)
                has_m = ch.has_more()
                return (1.0 if has_m else 0.0) if name == "MORE" else (0.0 if has_m else 1.0)

            # Zero-arg built-ins
            if name == "RND" and self._peek().kind != "LPAREN":
                return random.random()
            if name == "DET":
                return self.last_det
            if name == "NUM":
                return float(self.last_num)
            if name == "TIM":
                return datetime.datetime.now().timestamp() - self.start_time
            if name == "DAT$":
                return datetime.datetime.now().strftime("%m/%d/%y")
            if name == "CLK$":
                return datetime.datetime.now().strftime("%H:%M:%S")
            if name == "PI":
                return math.pi

            # Function call or array element
            if self._peek().kind == "LPAREN":
                self._consume()
                # Special Dartmouth ASC(FF) / ASC(CR) unquoted control name support!
                if name == "ASC" and self._peek().kind == "IDENT" and self._peek().value in ASCII_NAMES:
                    cname = self._consume().value
                    if self._peek().kind != "RPAREN":
                        raise BasicError("MISSING ')' IN ASC", self._expr_ln)
                    self._consume()
                    return float(ASCII_NAMES[cname])
                args: List[Union[float, str]] = []
                if self._peek().kind != "RPAREN":
                    while True:
                        args.append(self._parse_or())
                        if self._peek().kind == "COMMA":
                            self._consume()
                            continue
                        break
                if self._peek().kind != "RPAREN":
                    raise BasicError(f"MISSING ')' AFTER {name}", self._expr_ln)
                self._consume()
                return self._call_func_or_array(name, args, self._expr_ln)

            # Plain variable
            if name.endswith("$"):
                return self.vars_str.get(name, "")
            return self.vars_num.get(name, 0.0)

        raise BasicError(f"UNEXPECTED TOKEN '{tok.raw}'", self._expr_ln)

    def _call_func_or_array(
        self, name: str, args: List[Union[float, str]], ln: int
    ) -> Union[float, str]:
        # User-defined DEF FN
        if name in self.user_funcs:
            params, body = self.user_funcs[name]
            if len(args) != len(params):
                raise BasicError(f"WRONG NUMBER OF ARGUMENTS FOR {name}", ln)
            # Save & bind parameters
            saved_num = {p: self.vars_num.get(p) for p in params if not p.endswith("$")}
            saved_str = {p: self.vars_str.get(p) for p in params if p.endswith("$")}
            saved_ret_num = self.vars_num.get(name)
            saved_ret_str = self.vars_str.get(name)
            for p, a in zip(params, args):
                if p.endswith("$"):
                    self.vars_str[p] = str(a)
                else:
                    self.vars_num[p] = float(a)
            try:
                if isinstance(body, str):
                    # Save tokenizer state before nested eval!
                    st_toks, st_pos, st_ln = self._toks, self._tpos, self._expr_ln
                    try:
                        res = self._eval_expr(body, ln)
                    finally:
                        self._toks, self._tpos, self._expr_ln = st_toks, st_pos, st_ln
                    return res
                else:
                    s_idx, e_idx = body
                    saved_pc = self.pc
                    st_toks, st_pos, st_ln = self._toks, self._tpos, self._expr_ln
                    try:
                        self._exec_loop(s_idx, e_idx)
                        res = self.vars_str.get(name, "") if name.endswith("$") else self.vars_num.get(name, 0.0)
                    finally:
                        self.pc = saved_pc
                        self._toks, self._tpos, self._expr_ln = st_toks, st_pos, st_ln
                    return res
            finally:
                for p, v in saved_num.items():
                    if v is None:
                        self.vars_num.pop(p, None)
                    else:
                        self.vars_num[p] = v
                for p, v in saved_str.items():
                    if v is None:
                        self.vars_str.pop(p, None)
                    else:
                        self.vars_str[p] = v
                if name.endswith("$"):
                    if saved_ret_str is None:
                        self.vars_str.pop(name, None)
                    else:
                        self.vars_str[name] = saved_ret_str
                else:
                    if saved_ret_num is None:
                        self.vars_num.pop(name, None)
                    else:
                        self.vars_num[name] = saved_ret_num

        # Built-in functions
        if name == "SIN":
            return math.sin(float(args[0]))
        if name == "COS":
            return math.cos(float(args[0]))
        if name == "TAN":
            return math.tan(float(args[0]))
        if name == "ATN":
            return math.atan(float(args[0]))
        if name == "EXP":
            return math.exp(float(args[0]))
        if name == "LOG":
            x = float(args[0])
            if x <= 0:
                raise BasicError("LOG OF NON-POSITIVE NUMBER", ln)
            return math.log(x)
        if name == "LOG10":
            x = float(args[0])
            if x <= 0:
                raise BasicError("LOG10 OF NON-POSITIVE NUMBER", ln)
            return math.log10(x)
        if name == "ABS":
            return abs(float(args[0]))
        if name == "SQR":
            x = float(args[0])
            if x < 0:
                raise BasicError("SQUARE ROOT OF NEGATIVE NUMBER", ln)
            return math.sqrt(x)
        if name == "INT":
            return float(math.floor(float(args[0])))
        if name == "SGN":
            x = float(args[0])
            return 1.0 if x > 0 else (-1.0 if x < 0 else 0.0)
        if name == "RND":
            return random.random()
        if name == "MAX":
            return float(max(float(a) for a in args))
        if name == "MIN":
            return float(min(float(a) for a in args))
        if name == "LEN":
            return float(len(str(args[0])))
        if name == "ASC":
            s = str(args[0])
            return float(ord(s[0])) if s else 0.0
        if name == "VAL":
            try:
                return float(str(args[0]).strip())
            except ValueError:
                return 0.0
        if name == "POS":
            hay = str(args[0])
            needle = str(args[1])
            start = int(float(args[2])) - 1 if len(args) >= 3 else 0
            idx = hay.find(needle, max(0, start))
            return float(idx + 1) if idx >= 0 else 0.0
        if name == "CHR$":
            return chr(int(float(args[0])) & 0xFF)
        if name == "STR$":
            x = float(args[0])
            return str(int(x)) if x == int(x) and abs(x) < 1e12 else f"{x:g}"
        if name in ("SEG$", "SEG"):
            # Dartmouth SEG$(S$, I, J): 1-based inclusive substring [I..J]
            s = str(args[0])
            i = max(1, int(float(args[1])))
            j = int(float(args[2]))
            if j < i or i > len(s):
                return ""
            return s[i - 1 : j]
        if name == "MID$":
            s = str(args[0])
            i = max(1, int(float(args[1])))
            length = int(float(args[2])) if len(args) >= 3 else len(s)
            return s[i - 1 : i - 1 + max(0, length)]
        if name == "LEFT$":
            return str(args[0])[: max(0, int(float(args[1])))]
        if name == "RIGHT$":
            n = max(0, int(float(args[1])))
            s = str(args[0])
            return s[-n:] if n > 0 else ""
        if name == "SPACE$":
            return " " * max(0, int(float(args[0])))
        if name == "UCASE$":
            return str(args[0]).upper()
        if name == "LCASE$":
            return str(args[0]).lower()

        # Otherwise array indexing!
        idxs = tuple(int(float(a)) for a in args)
        arr = self._get_or_create_array(name, len(idxs))
        return arr.get(idxs)
