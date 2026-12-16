"""Dartmouth DXPL / XPL / Scientific XPL Compiler & Interpreter.

NOTE: This module is a modern clean-room Python implementation modeled from
published XPL, Scientific XPL, and DTSS documentation. It is NOT a recovered
historical Dartmouth College or New England Digital software artifact.

Implements:
- Standard XPL (McKeeman, Horning & Wortman, "A Compiler Generator", 1970)
- Dartmouth DXPL (DTSS System Code 0o14) with 1-5 digit DTSS line numbers
- New England Digital (NED) Scientific XPL extensions for the 16-bit ABLE
  and Dartmouth Digital Synthesizer (FLOATING, SIN/COS/EXP/LOG/SQRT,
  PRINT/INPUT, WRITE(port)/READ(port) virtual I/O ports)
"""

from __future__ import annotations

import copy
import datetime
import math
import os
import random
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

from dtss.tty import DTSSInterrupt, Terminal


class XplError(Exception):
    """Compile-time or runtime error in DXPL / XPL."""

    def __init__(self, message: str, line_no: Optional[int] = None) -> None:
        self.line_no = line_no
        if line_no is not None:
            super().__init__(f"{message} at line no. {line_no}")
        else:
            super().__init__(message)


class _GotoSignal(Exception):
    def __init__(self, label: str, line_no: int) -> None:
        self.label = label
        self.line_no = line_no


class _ReturnSignal(Exception):
    def __init__(self, value: Any = None) -> None:
        self.value = value


class _StopSignal(Exception):
    pass


KEYWORDS = {
    "DECLARE", "DCL", "LITERALLY", "FIXED", "BIT", "CHARACTER", "FLOATING",
    "LABEL", "INITIAL", "DATA", "PROCEDURE", "RECURSIVE", "END",
    "DO", "WHILE", "TO", "BY", "CASE", "IF", "THEN", "ELSE",
    "CALL", "RETURN", "GOTO", "GO", "STOP", "EXIT", "EOF",
    "MOD", "AND", "OR", "NOT", "XOR",
    "PRINT", "INPUT", "WRITE", "READ", "OUTPUT",
}

LINE_NUM_RE = re.compile(r"^\s*(\d{1,5})(?:\s(.*)|)$")


@dataclass
class Tok:
    kind: str  # KW, IDENT, INT, REAL, STRING, OP, PUNC, EOF
    value: Any
    line: int


def preprocess_dtss_lines(source: str) -> List[Tuple[int, str]]:
    """Strip 1-5 digit DTSS line numbers if present while preserving line numbers."""
    raw_lines = source.splitlines()
    non_empty = [ln for ln in raw_lines if ln.strip()]
    all_numbered = bool(non_empty) and all(LINE_NUM_RE.match(ln) for ln in non_empty)
    out: List[Tuple[int, str]] = []
    for idx, raw in enumerate(raw_lines, 1):
        if all_numbered:
            m = LINE_NUM_RE.match(raw)
            if m:
                out.append((int(m.group(1)), m.group(2) if m.group(2) is not None else ""))
            else:
                out.append((idx, raw))
        else:
            out.append((idx, raw))
    return out


def _parse_bit_string(raw: str, ln: int) -> int:
    """Parse an XPL double-quoted bit string: "1010", "(1)1010", "(2)321", "(3)77", "(4)FF"."""
    s = raw.strip()
    bits_per_digit = 1
    if s.startswith("("):
        close = s.find(")")
        if close < 0:
            raise XplError("malformed bit string base", ln)
        base_str = s[1:close].strip()
        if base_str not in ("1", "2", "3", "4"):
            raise XplError(f"invalid bit string radix ({base_str})", ln)
        bits_per_digit = int(base_str)
        s = s[close + 1:]

    digits = re.sub(r"\s+", "", s)
    if not digits:
        return 0
    radix = 1 << bits_per_digit
    try:
        return int(digits, radix)
    except ValueError as exc:
        raise XplError(f"invalid digit in base-{radix} bit string", ln) from exc


def lex_xpl(source: str, *, allow_eof_kw: bool = True, lines_override: Optional[List[Tuple[int, str]]] = None) -> List[Tok]:
    """Tokenize DXPL / XPL source code."""
    lines = lines_override if lines_override is not None else preprocess_dtss_lines(source)
    chars: List[Tuple[str, int]] = []
    for lnum, text in lines:
        for ch in text:
            chars.append((ch, lnum))
        chars.append(("\n", lnum))

    n = len(chars)
    i = 0
    tokens: List[Tok] = []

    def peek(offset: int = 0) -> str:
        return chars[i + offset][0] if i + offset < n else ""

    def cur_line() -> int:
        return chars[i][1] if i < n else (lines[-1][0] if lines else 1)

    while i < n:
        ch = peek()
        ln = cur_line()

        if ch in " \t\r\n":
            i += 1
            continue

        # /* ... */ comment
        if ch == "/" and peek(1) == "*":
            start_ln = ln
            i += 2
            while i < n and not (peek() == "*" and peek(1) == "/"):
                i += 1
            if i >= n:
                raise XplError("unterminated comment", start_ln)
            i += 2
            continue

        # Single-quoted string literal '...' with '' escaping
        if ch == "'":
            start_ln = ln
            i += 1
            buf: List[str] = []
            while i < n:
                c = peek()
                if c == "'":
                    if peek(1) == "'":
                        buf.append("'")
                        i += 2
                        continue
                    i += 1
                    break
                if c == "\n":
                    buf.append(" ")
                    i += 1
                else:
                    buf.append(c)
                    i += 1
            else:
                raise XplError("unterminated string literal", start_ln)
            tokens.append(Tok("STRING", "".join(buf), start_ln))
            continue

        # Double-quoted bit-string literal "..."
        if ch == '"':
            start_ln = ln
            i += 1
            buf = []
            while i < n and peek() != '"':
                if peek() == "\n":
                    buf.append(" ")
                else:
                    buf.append(peek())
                i += 1
            if i >= n:
                raise XplError("unterminated bit string", start_ln)
            i += 1
            tokens.append(Tok("INT", _parse_bit_string("".join(buf), start_ln), start_ln))
            continue

        # Number: integer or floating point
        if ch.isdigit() or (ch == "." and peek(1).isdigit()):
            buf = []
            is_real = False
            while i < n and peek().isdigit():
                buf.append(peek())
                i += 1
            if peek() == "." and (peek(1).isdigit() or not buf):
                is_real = True
                buf.append(peek())
                i += 1
                while i < n and peek().isdigit():
                    buf.append(peek())
                    i += 1
            if peek().upper() == "E":
                nxt = peek(1)
                if nxt.isdigit() or (nxt in "+-" and peek(2).isdigit()):
                    is_real = True
                    buf.append(peek())
                    i += 1
                    if peek() in "+-":
                        buf.append(peek())
                        i += 1
                    while i < n and peek().isdigit():
                        buf.append(peek())
                        i += 1
            num_str = "".join(buf)
            try:
                if is_real:
                    tokens.append(Tok("REAL", float(num_str), ln))
                else:
                    tokens.append(Tok("INT", int(num_str), ln))
            except ValueError as exc:
                raise XplError(f"invalid number '{num_str}'", ln) from exc
            continue

        # Identifiers / keywords
        if ch.isalpha() or ch in "_$@":
            buf = []
            while i < n and (peek().isalnum() or peek() in "_$@"):
                buf.append(peek())
                i += 1
            word = "".join(buf).upper()
            if word == "EOF" and allow_eof_kw:
                break
            if word in KEYWORDS:
                tokens.append(Tok("KW", word, ln))
            else:
                tokens.append(Tok("IDENT", word, ln))
            continue

        # Two-character operators
        two = ch + peek(1)
        if two in ("||", "~=", "^=", "<>", "<=", ">="):
            norm = "~=" if two in ("~=", "^=", "<>") else two
            tokens.append(Tok("OP", norm, ln))
            i += 2
            continue

        # Single-character operators & punctuation
        if ch in "=<>+-*/&|~^":
            norm = "~" if ch == "^" else ch
            tokens.append(Tok("OP", norm, ln))
            i += 1
            continue

        if ch in "(),;:":
            tokens.append(Tok("PUNC", ch, ln))
            i += 1
            continue

        raise XplError(f"unexpected character '{ch}'", ln)

    end_ln = lines[-1][0] if lines else 1
    tokens.append(Tok("EOF", None, end_ln))
    return tokens


# ----------------------------------------------------------------------
# LITERALLY Macro Preprocessor
# ----------------------------------------------------------------------

def _split_top_level_commas(tokens: List[Tok]) -> List[List[Tok]]:
    """Split tokens by ',' at parenthesis depth 0."""
    clauses: List[List[Tok]] = []
    cur: List[Tok] = []
    depth = 0
    for tok in tokens:
        if tok.kind == "PUNC" and tok.value == "(":
            depth += 1
            cur.append(tok)
        elif tok.kind == "PUNC" and tok.value == ")":
            depth = max(0, depth - 1)
            cur.append(tok)
        elif tok.kind == "PUNC" and tok.value == "," and depth == 0:
            clauses.append(cur)
            cur = []
        else:
            cur.append(tok)
    clauses.append(cur)
    return clauses


def _expand_token_stream(
    tokens: List[Tok],
    macros: Dict[str, List[Tok]],
    depth: int = 0,
) -> List[Tok]:
    """Expand LITERALLY macros recursively with cycle guard."""
    if not macros:
        return tokens
    if depth > 32:
        ln = tokens[0].line if tokens else 1
        raise XplError("LITERALLY macro expansion depth exceeded (possible cycle)", ln)

    out: List[Tok] = []
    for tok in tokens:
        if tok.kind == "IDENT" and tok.value in macros:
            rep = [Tok(t.kind, t.value, tok.line) for t in macros[tok.value]]
            out.extend(_expand_token_stream(rep, macros, depth + 1))
        else:
            out.append(tok)
    return out


def expand_literally(tokens: List[Tok]) -> List[Tok]:
    """Process DECLARE/DCL ... LITERALLY '...' clauses and expand macros."""
    macros: Dict[str, List[Tok]] = {}
    out: List[Tok] = []
    n = len(tokens)
    i = 0

    def is_stmt_boundary(prev: Optional[Tok]) -> bool:
        if prev is None:
            return True
        if prev.kind == "PUNC" and prev.value in (";", ":"):
            return True
        if prev.kind == "KW" and prev.value in ("THEN", "ELSE", "DO"):
            return True
        return False

    while i < n:
        tok = tokens[i]
        if tok.kind == "EOF":
            out.append(tok)
            break

        prev_tok = out[-1] if out else None
        if (
            tok.kind == "KW"
            and tok.value in ("DECLARE", "DCL")
            and is_stmt_boundary(prev_tok)
        ):
            dcl_tok = tok
            i += 1
            stmt_body: List[Tok] = []
            while i < n and tokens[i].kind != "EOF":
                if tokens[i].kind == "PUNC" and tokens[i].value == ";":
                    break
                stmt_body.append(tokens[i])
                i += 1
            if i >= n or tokens[i].kind == "EOF":
                raise XplError("missing ';' in DECLARE", dcl_tok.line)
            semi_tok = tokens[i]
            i += 1  # consume ';'

            clauses = _split_top_level_commas(stmt_body)
            kept_clauses: List[List[Tok]] = []
            for clause in clauses:
                if (
                    len(clause) == 3
                    and clause[0].kind == "IDENT"
                    and clause[1].kind == "KW"
                    and clause[1].value == "LITERALLY"
                    and clause[2].kind == "STRING"
                ):
                    macro_name = clause[0].value
                    rep_str = clause[2].value
                    rep_tokens = lex_xpl(
                        rep_str,
                        allow_eof_kw=False,
                        lines_override=[(clause[0].line, rep_str)],
                    )
                    if rep_tokens and rep_tokens[-1].kind == "EOF":
                        rep_tokens = rep_tokens[:-1]
                    macros[macro_name] = rep_tokens
                else:
                    kept_clauses.append(_expand_token_stream(clause, macros))

            if kept_clauses:
                out.append(dcl_tok)
                for c_idx, kc in enumerate(kept_clauses):
                    if c_idx > 0:
                        out.append(Tok("PUNC", ",", dcl_tok.line))
                    out.extend(kc)
                out.append(semi_tok)
            continue

        if tok.kind == "IDENT" and tok.value in macros:
            rep = [Tok(t.kind, t.value, tok.line) for t in macros[tok.value]]
            out.extend(_expand_token_stream(rep, macros, 1))
            i += 1
            continue

        out.append(tok)
        i += 1

    return out


# ----------------------------------------------------------------------
# AST Nodes
# ----------------------------------------------------------------------

@dataclass
class VarDeclItem:
    names: List[str]
    dims: List[Any]
    vtype: str  # FIXED, BIT, CHARACTER, FLOATING, LABEL
    bit_width: int
    initial_vals: Optional[List[Any]]
    line: int


@dataclass
class DeclareStmt:
    items: List[VarDeclItem]
    line: int


@dataclass
class ProcDeclStmt:
    name: str
    params: List[str]
    return_type: Optional[str]
    recursive: bool
    body: List[Any]
    line: int


@dataclass
class LabelStmt:
    name: str
    stmt: Any
    line: int


@dataclass
class EmptyStmt:
    line: int


@dataclass
class DoBlockStmt:
    body: List[Any]
    line: int


@dataclass
class DoWhileStmt:
    cond: Any
    body: List[Any]
    line: int


@dataclass
class DoLoopStmt:
    target: Any  # LValue
    start: Any
    limit: Any
    step: Optional[Any]
    body: List[Any]
    line: int


@dataclass
class DoCaseStmt:
    selector: Any
    cases: List[Any]
    line: int


@dataclass
class IfStmt:
    cond: Any
    then_stmt: Any
    else_stmt: Optional[Any]
    line: int


@dataclass
class CallStmt:
    name: str
    args: List[Any]
    line: int


@dataclass
class ReturnStmt:
    expr: Optional[Any]
    line: int


@dataclass
class GotoStmt:
    label: str
    line: int


@dataclass
class StopStmt:
    line: int


@dataclass
class OutputStmt:
    channel: Optional[Any]
    expr: Any
    line: int


@dataclass
class WritePortStmt:
    port: Any
    expr: Any
    line: int


@dataclass
class PrintStmt:
    exprs: List[Any]
    line: int


@dataclass
class InputStmt:
    targets: List[Any]
    line: int


@dataclass
class ByteAssignStmt:
    target: Any  # VarRef or SubscriptRef
    index: Any
    expr: Any
    line: int


@dataclass
class CoreAssignStmt:
    is_word: bool
    addr: Any
    expr: Any
    line: int


@dataclass
class AssignStmt:
    targets: List[Any]
    expr: Any
    line: int


@dataclass
class LitExpr:
    value: Any
    line: int


@dataclass
class VarRef:
    name: str
    line: int


@dataclass
class SubscriptRef:
    name: str
    indices: List[Any]
    line: int


@dataclass
class CallExpr:
    name: str
    args: List[Any]
    line: int


@dataclass
class ReadPortExpr:
    port: Any
    line: int


@dataclass
class InputExpr:
    channel: Optional[Any]
    line: int


@dataclass
class UnaryExpr:
    op: str
    operand: Any
    line: int


@dataclass
class BinExpr:
    op: str
    left: Any
    right: Any
    line: int


# ----------------------------------------------------------------------
# Parser
# ----------------------------------------------------------------------

TYPE_KEYWORDS = {"FIXED", "BIT", "CHARACTER", "FLOATING", "LABEL"}


class XplParser:
    def __init__(self, tokens: List[Tok]) -> None:
        self.tokens = tokens
        self.pos = 0

    def peek(self, offset: int = 0) -> Tok:
        idx = self.pos + offset
        return self.tokens[idx] if idx < len(self.tokens) else self.tokens[-1]

    def advance(self) -> Tok:
        t = self.peek()
        if t.kind != "EOF":
            self.pos += 1
        return t

    def match(self, kind: str, value: Any = None) -> Optional[Tok]:
        t = self.peek()
        if t.kind == kind and (value is None or t.value == value):
            self.pos += 1
            return t
        return None

    def expect(self, kind: str, value: Any = None, msg: Optional[str] = None) -> Tok:
        t = self.peek()
        if t.kind == kind and (value is None or t.value == value):
            self.pos += 1
            return t
        exp = msg if msg else (f"'{value}'" if value is not None else kind)
        raise XplError(f"syntax error: expected {exp}, got '{t.value}'", t.line)

    def parse_program(self) -> List[Any]:
        stmts: List[Any] = []
        while self.peek().kind != "EOF":
            stmts.append(self.parse_stmt())
        return stmts

    def parse_stmt(self) -> Any:
        t = self.peek()

        if t.kind == "PUNC" and t.value == ";":
            self.advance()
            return EmptyStmt(t.line)

        # Label or Procedure declaration: IDENT : ...
        if t.kind == "IDENT" and self.peek(1).kind == "PUNC" and self.peek(1).value == ":":
            lbl_tok = self.advance()
            self.advance()  # ':'
            if self.peek().kind == "KW" and self.peek().value == "PROCEDURE":
                return self.parse_procedure(lbl_tok.value, lbl_tok.line)
            if self.peek().kind == "EOF" or (self.peek().kind == "KW" and self.peek().value == "END"):
                return LabelStmt(lbl_tok.value, EmptyStmt(lbl_tok.line), lbl_tok.line)
            inner = self.parse_stmt()
            return LabelStmt(lbl_tok.value, inner, lbl_tok.line)

        if t.kind == "KW":
            kw = t.value
            if kw in ("DECLARE", "DCL"):
                return self.parse_declare()
            if kw == "DO":
                return self.parse_do()
            if kw == "IF":
                return self.parse_if()
            if kw == "CALL":
                return self.parse_call_stmt()
            if kw == "RETURN":
                return self.parse_return()
            if kw in ("GOTO", "GO"):
                return self.parse_goto()
            if kw in ("STOP", "EXIT"):
                self.advance()
                self.expect("PUNC", ";")
                return StopStmt(t.line)
            if kw == "OUTPUT":
                return self.parse_output()
            if kw == "WRITE":
                return self.parse_write()
            if kw == "PRINT":
                return self.parse_print()
            if kw == "INPUT":
                return self.parse_input()

        # BYTE(var, idx) = expr;
        if (
            t.kind == "IDENT"
            and t.value == "BYTE"
            and self.peek(1).kind == "PUNC"
            and self.peek(1).value == "("
        ):
            return self.parse_byte_assign()

        # COREWORD(addr) = expr; / COREBYTE(addr) = expr;
        if (
            t.kind == "IDENT"
            and t.value in ("COREWORD", "COREBYTE")
            and self.peek(1).kind == "PUNC"
            and self.peek(1).value == "("
        ):
            return self.parse_core_assign()

        if t.kind == "IDENT":
            return self.parse_assign()

        raise XplError(f"unexpected token '{t.value}' in statement", t.line)

    def parse_declare(self) -> DeclareStmt:
        dcl_tok = self.advance()
        items: List[VarDeclItem] = []
        while True:
            ln = self.peek().line
            names: List[str] = []
            if self.match("PUNC", "("):
                while True:
                    ntok = self.expect("IDENT", msg="identifier in DECLARE list")
                    names.append(ntok.value)
                    if not self.match("PUNC", ","):
                        break
                self.expect("PUNC", ")")
            else:
                ntok = self.expect("IDENT", msg="identifier in DECLARE")
                names.append(ntok.value)

            dims: List[Any] = []
            if self.match("PUNC", "("):
                while True:
                    dims.append(self.parse_expr())
                    if not self.match("PUNC", ","):
                        break
                self.expect("PUNC", ")")

            vtype = "FIXED"
            bit_width = 32
            if self.peek().kind == "KW" and self.peek().value in TYPE_KEYWORDS:
                vtype = self.advance().value
                if vtype == "BIT" and self.match("PUNC", "("):
                    w_tok = self.expect("INT", msg="bit width")
                    bit_width = int(w_tok.value)
                    self.expect("PUNC", ")")

            initial_vals: Optional[List[Any]] = None
            if self.peek().kind == "KW" and self.peek().value in ("INITIAL", "DATA"):
                self.advance()
                self.expect("PUNC", "(")
                initial_vals = []
                if not (self.peek().kind == "PUNC" and self.peek().value == ")"):
                    while True:
                        initial_vals.append(self.parse_expr())
                        if not self.match("PUNC", ","):
                            break
                self.expect("PUNC", ")")

            items.append(
                VarDeclItem(
                    names=names,
                    dims=dims,
                    vtype=vtype,
                    bit_width=bit_width,
                    initial_vals=initial_vals,
                    line=ln,
                )
            )
            if not self.match("PUNC", ","):
                break

        self.expect("PUNC", ";")
        return DeclareStmt(items=items, line=dcl_tok.line)

    def _consume_end(self, expected_name: Optional[str] = None) -> None:
        end_tok = self.expect("KW", "END")
        if self.peek().kind == "IDENT":
            end_lbl = self.advance().value
            if expected_name is not None and end_lbl != expected_name:
                raise XplError(
                    f"END label '{end_lbl}' does not match '{expected_name}'",
                    end_tok.line,
                )
        self.expect("PUNC", ";")

    def parse_procedure(self, name: str, line: int) -> ProcDeclStmt:
        self.expect("KW", "PROCEDURE")
        params: List[str] = []
        if self.match("PUNC", "("):
            if not (self.peek().kind == "PUNC" and self.peek().value == ")"):
                while True:
                    params.append(self.expect("IDENT", msg="parameter name").value)
                    if not self.match("PUNC", ","):
                        break
            self.expect("PUNC", ")")

        return_type: Optional[str] = None
        recursive = False
        while self.peek().kind == "KW" and self.peek().value in (
            "FIXED", "BIT", "CHARACTER", "FLOATING", "RECURSIVE"
        ):
            kw = self.advance().value
            if kw == "RECURSIVE":
                recursive = True
            else:
                return_type = kw
                if kw == "BIT" and self.match("PUNC", "("):
                    self.expect("INT", msg="bit width")
                    self.expect("PUNC", ")")
        self.expect("PUNC", ";")

        body: List[Any] = []
        while self.peek().kind != "EOF" and not (
            self.peek().kind == "KW" and self.peek().value == "END"
        ):
            body.append(self.parse_stmt())
        self._consume_end(name)
        return ProcDeclStmt(
            name=name,
            params=params,
            return_type=return_type,
            recursive=recursive,
            body=body,
            line=line,
        )

    def parse_do(self) -> Any:
        do_tok = self.advance()
        if self.match("PUNC", ";"):
            body: List[Any] = []
            while self.peek().kind != "EOF" and not (
                self.peek().kind == "KW" and self.peek().value == "END"
            ):
                body.append(self.parse_stmt())
            self._consume_end()
            return DoBlockStmt(body=body, line=do_tok.line)

        if self.match("KW", "WHILE"):
            cond = self.parse_expr()
            self.expect("PUNC", ";")
            body = []
            while self.peek().kind != "EOF" and not (
                self.peek().kind == "KW" and self.peek().value == "END"
            ):
                body.append(self.parse_stmt())
            self._consume_end()
            return DoWhileStmt(cond=cond, body=body, line=do_tok.line)

        if self.match("KW", "CASE"):
            selector = self.parse_expr()
            self.expect("PUNC", ";")
            cases: List[Any] = []
            while self.peek().kind != "EOF" and not (
                self.peek().kind == "KW" and self.peek().value == "END"
            ):
                cases.append(self.parse_stmt())
            self._consume_end()
            return DoCaseStmt(selector=selector, cases=cases, line=do_tok.line)

        # Iterative DO: DO var = start TO limit [BY step];
        target = self.parse_lvalue()
        self.expect("OP", "=")
        start = self.parse_expr()
        limit = None
        step = None
        while self.peek().kind == "KW" and self.peek().value in ("TO", "BY"):
            kw = self.advance().value
            if kw == "TO":
                limit = self.parse_expr()
            else:
                step = self.parse_expr()
        if limit is None:
            raise XplError("expected TO in iterative DO", do_tok.line)
        self.expect("PUNC", ";")

        body = []
        while self.peek().kind != "EOF" and not (
            self.peek().kind == "KW" and self.peek().value == "END"
        ):
            body.append(self.parse_stmt())
        self._consume_end()
        return DoLoopStmt(
            target=target,
            start=start,
            limit=limit,
            step=step,
            body=body,
            line=do_tok.line,
        )

    def parse_if(self) -> IfStmt:
        if_tok = self.advance()
        cond = self.parse_expr()
        self.expect("KW", "THEN")
        then_stmt = self.parse_stmt()
        else_stmt: Optional[Any] = None
        if self.match("KW", "ELSE"):
            else_stmt = self.parse_stmt()
        return IfStmt(cond=cond, then_stmt=then_stmt, else_stmt=else_stmt, line=if_tok.line)

    def parse_call_stmt(self) -> CallStmt:
        call_tok = self.advance()
        name = self.expect("IDENT", msg="procedure name").value
        args: List[Any] = []
        if self.match("PUNC", "("):
            if not (self.peek().kind == "PUNC" and self.peek().value == ")"):
                while True:
                    args.append(self.parse_expr())
                    if not self.match("PUNC", ","):
                        break
            self.expect("PUNC", ")")
        self.expect("PUNC", ";")
        return CallStmt(name=name, args=args, line=call_tok.line)

    def parse_return(self) -> ReturnStmt:
        ret_tok = self.advance()
        expr = None
        if not (self.peek().kind == "PUNC" and self.peek().value == ";"):
            expr = self.parse_expr()
        self.expect("PUNC", ";")
        return ReturnStmt(expr=expr, line=ret_tok.line)

    def parse_goto(self) -> GotoStmt:
        gt_tok = self.advance()
        if gt_tok.value == "GO":
            self.expect("KW", "TO")
        lbl = self.expect("IDENT", msg="label name").value
        self.expect("PUNC", ";")
        return GotoStmt(label=lbl, line=gt_tok.line)

    def parse_output(self) -> OutputStmt:
        out_tok = self.advance()
        channel = None
        if self.match("PUNC", "("):
            channel = self.parse_expr()
            self.expect("PUNC", ")")
        self.expect("OP", "=")
        expr = self.parse_expr()
        self.expect("PUNC", ";")
        return OutputStmt(channel=channel, expr=expr, line=out_tok.line)

    def parse_write(self) -> WritePortStmt:
        wr_tok = self.advance()
        self.expect("PUNC", "(")
        port = self.parse_expr()
        self.expect("PUNC", ")")
        self.expect("OP", "=")
        expr = self.parse_expr()
        self.expect("PUNC", ";")
        return WritePortStmt(port=port, expr=expr, line=wr_tok.line)

    def parse_print(self) -> PrintStmt:
        pr_tok = self.advance()
        exprs: List[Any] = []
        if not (self.peek().kind == "PUNC" and self.peek().value == ";"):
            while True:
                exprs.append(self.parse_expr())
                if not self.match("PUNC", ","):
                    break
        self.expect("PUNC", ";")
        return PrintStmt(exprs=exprs, line=pr_tok.line)

    def parse_input(self) -> InputStmt:
        in_tok = self.advance()
        targets: List[Any] = []
        while True:
            targets.append(self.parse_lvalue())
            if not self.match("PUNC", ","):
                break
        self.expect("PUNC", ";")
        return InputStmt(targets=targets, line=in_tok.line)

    def parse_byte_assign(self) -> ByteAssignStmt:
        b_tok = self.advance()
        self.expect("PUNC", "(")
        target = self.parse_lvalue()
        self.expect("PUNC", ",")
        index = self.parse_expr()
        self.expect("PUNC", ")")
        self.expect("OP", "=")
        expr = self.parse_expr()
        self.expect("PUNC", ";")
        return ByteAssignStmt(target=target, index=index, expr=expr, line=b_tok.line)

    def parse_core_assign(self) -> CoreAssignStmt:
        c_tok = self.advance()
        self.expect("PUNC", "(")
        addr = self.parse_expr()
        self.expect("PUNC", ")")
        self.expect("OP", "=")
        expr = self.parse_expr()
        self.expect("PUNC", ";")
        return CoreAssignStmt(is_word=(c_tok.value == "COREWORD"), addr=addr, expr=expr, line=c_tok.line)

    def parse_lvalue(self) -> Any:
        ntok = self.expect("IDENT", msg="variable name")
        if self.match("PUNC", "("):
            indices: List[Any] = []
            while True:
                indices.append(self.parse_expr())
                if not self.match("PUNC", ","):
                    break
            self.expect("PUNC", ")")
            return SubscriptRef(name=ntok.value, indices=indices, line=ntok.line)
        return VarRef(name=ntok.value, line=ntok.line)

    def parse_assign(self) -> AssignStmt:
        ln = self.peek().line
        targets: List[Any] = [self.parse_lvalue()]
        while self.match("PUNC", ","):
            targets.append(self.parse_lvalue())
        self.expect("OP", "=")
        expr = self.parse_expr()
        self.expect("PUNC", ";")
        return AssignStmt(targets=targets, expr=expr, line=ln)

    # Expression precedence:
    # 1. |, OR, XOR
    # 2. &, AND
    # 3. ~, NOT (unary)
    # 4. =, ~=, <, <=, >, >=
    # 5. ||
    # 6. +, -
    # 7. *, /, MOD
    # 8. unary +, -
    # 9. primary

    def parse_expr(self) -> Any:
        return self.parse_or()

    def parse_or(self) -> Any:
        left = self.parse_and()
        while True:
            t = self.peek()
            if (t.kind == "OP" and t.value == "|") or (t.kind == "KW" and t.value in ("OR", "XOR")):
                op = "XOR" if (t.kind == "KW" and t.value == "XOR") else "|"
                self.advance()
                right = self.parse_and()
                left = BinExpr(op, left, right, t.line)
            else:
                break
        return left

    def parse_and(self) -> Any:
        left = self.parse_not()
        while True:
            t = self.peek()
            if (t.kind == "OP" and t.value == "&") or (t.kind == "KW" and t.value == "AND"):
                self.advance()
                right = self.parse_not()
                left = BinExpr("&", left, right, t.line)
            else:
                break
        return left

    def parse_not(self) -> Any:
        t = self.peek()
        if (t.kind == "OP" and t.value == "~") or (t.kind == "KW" and t.value == "NOT"):
            self.advance()
            return UnaryExpr("~", self.parse_not(), t.line)
        return self.parse_rel()

    def parse_rel(self) -> Any:
        left = self.parse_concat()
        t = self.peek()
        if t.kind == "OP" and t.value in ("=", "~=", "<", "<=", ">", ">="):
            self.advance()
            right = self.parse_concat()
            return BinExpr(t.value, left, right, t.line)
        return left

    def parse_concat(self) -> Any:
        left = self.parse_add()
        while self.peek().kind == "OP" and self.peek().value == "||":
            op_tok = self.advance()
            right = self.parse_add()
            left = BinExpr("||", left, right, op_tok.line)
        return left

    def parse_add(self) -> Any:
        left = self.parse_mul()
        while self.peek().kind == "OP" and self.peek().value in ("+", "-"):
            op_tok = self.advance()
            right = self.parse_mul()
            left = BinExpr(op_tok.value, left, right, op_tok.line)
        return left

    def parse_mul(self) -> Any:
        left = self.parse_unary()
        while True:
            t = self.peek()
            if (t.kind == "OP" and t.value in ("*", "/")) or (t.kind == "KW" and t.value == "MOD"):
                self.advance()
                right = self.parse_unary()
                left = BinExpr(t.value, left, right, t.line)
            else:
                break
        return left

    def parse_unary(self) -> Any:
        t = self.peek()
        if t.kind == "OP" and t.value in ("+", "-"):
            self.advance()
            return UnaryExpr(t.value, self.parse_unary(), t.line)
        return self.parse_primary()

    def parse_primary(self) -> Any:
        t = self.peek()
        if t.kind in ("INT", "REAL", "STRING"):
            self.advance()
            return LitExpr(t.value, t.line)

        if t.kind == "PUNC" and t.value == "(":
            self.advance()
            expr = self.parse_expr()
            self.expect("PUNC", ")")
            return expr

        if t.kind == "KW" and t.value == "READ":
            self.advance()
            self.expect("PUNC", "(")
            port = self.parse_expr()
            self.expect("PUNC", ")")
            return ReadPortExpr(port=port, line=t.line)

        if t.kind == "KW" and t.value == "INPUT":
            self.advance()
            ch = None
            if self.match("PUNC", "("):
                ch = self.parse_expr()
                self.expect("PUNC", ")")
            return InputExpr(channel=ch, line=t.line)

        if t.kind == "KW" and t.value in ("FIXED", "FLOATING") and self.peek(1).kind == "PUNC" and self.peek(1).value == "(":
            self.advance()
            self.expect("PUNC", "(")
            args = [self.parse_expr()]
            self.expect("PUNC", ")")
            return CallExpr(name=t.value, args=args, line=t.line)

        if t.kind == "IDENT":
            self.advance()
            if self.match("PUNC", "("):
                args: List[Any] = []
                if not (self.peek().kind == "PUNC" and self.peek().value == ")"):
                    while True:
                        args.append(self.parse_expr())
                        if not self.match("PUNC", ","):
                            break
                self.expect("PUNC", ")")
                return CallExpr(name=t.value, args=args, line=t.line)
            return VarRef(name=t.value, line=t.line)

        raise XplError(f"unexpected token '{t.value}' in expression", t.line)


# ----------------------------------------------------------------------
# Runtime & Interpreter
# ----------------------------------------------------------------------

@dataclass
class _VarSlot:
    value: Any
    vtype: str  # FIXED, BIT, CHARACTER, FLOATING, LABEL
    bit_width: int = 32


@dataclass
class _ArraySlot:
    dims: List[int]  # upper bounds (0..d inclusive)
    data: List[Any]
    vtype: str
    bit_width: int = 32


class _Scope:
    def __init__(self, parent: Optional["_Scope"] = None) -> None:
        self.parent = parent
        self.vars: Dict[str, _VarSlot] = {}
        self.arrays: Dict[str, _ArraySlot] = {}
        self.procs: Dict[str, ProcDeclStmt] = {}
        self.labels: Dict[str, int] = {}

    def find_var(self, name: str) -> Optional[_VarSlot]:
        s: Optional[_Scope] = self
        while s is not None:
            if name in s.vars:
                return s.vars[name]
            s = s.parent
        return None

    def find_array(self, name: str) -> Optional[_ArraySlot]:
        s: Optional[_Scope] = self
        while s is not None:
            if name in s.arrays:
                return s.arrays[name]
            s = s.parent
        return None

    def find_proc(self, name: str) -> Optional[Tuple[ProcDeclStmt, "_Scope"]]:
        s: Optional[_Scope] = self
        while s is not None:
            if name in s.procs:
                return s.procs[name], s
            s = s.parent
        return None


def _default_val(vtype: str) -> Any:
    if vtype == "CHARACTER":
        return ""
    if vtype == "FLOATING":
        return 0.0
    return 0


def _coerce_val(val: Any, vtype: str, bit_width: int = 32) -> Any:
    if vtype == "CHARACTER":
        return str(val)
    if vtype == "FLOATING":
        if isinstance(val, str):
            try:
                return float(val)
            except ValueError:
                return 0.0
        return float(val)
    if vtype == "BIT":
        iv = int(val) if not isinstance(val, str) else (int(val) if val.isdigit() else 0)
        if bit_width > 0 and bit_width <= 64:
            mask = (1 << bit_width) - 1
            return iv & mask
        return iv
    # FIXED or LABEL
    if isinstance(val, float):
        return int(val)
    if isinstance(val, str):
        try:
            return int(float(val))
        except ValueError:
            return 0
    return int(val)


def _is_true(val: Any) -> bool:
    if isinstance(val, str):
        return len(val) > 0
    if isinstance(val, float):
        return val != 0.0
    return (int(val) & 1) != 0


def _xpl_str(val: Any) -> str:
    if isinstance(val, float):
        if abs(val) < 1e-12:
            val = 0.0
        return f"{val:.6g}"
    return str(val)


DDS_PORT_TIMBRES = (
    "KLANG", "SING", "WIND", "BELL", "BRASS", "ORGAN", "CHIME", "SYNCLAV"
)

BUILTIN_NAMES = {
    "SUBSTR", "BYTE", "LENGTH", "SHL", "SHR", "ABS", "MIN", "MAX",
    "COREWORD", "COREBYTE", "DATE", "TIME", "CHR",
    "FIXED", "FLOATING", "STRING", "OCTAL", "HEX",
    "SIN", "COS", "TAN", "ATN", "ARCTAN", "EXP", "LOG", "LN",
    "SQR", "SQRT", "INT", "RND", "RANDOM",
    "OPEN", "CLOSE", "MORE",
}


class XplInterpreter:
    """Executes DXPL / XPL / Scientific XPL programs."""

    MAX_RECURSION = 500
    MAX_STEPS = 500_000

    def __init__(
        self,
        term: Terminal,
        input_fn: Optional[Callable[[str], str]] = None,
        fs: Any = None,
        user: Any = None,
        current_catalog: Any = None,
        current_catalog_path: str = "",
    ) -> None:
        self.term = term
        self.input_fn = input_fn if input_fn is not None else (lambda p="? ": term.readline(p, force_tty=True))
        self.fs = fs
        self.user = user
        self.current_catalog = current_catalog
        self.current_catalog_path = current_catalog_path
        self.steps = 0
        self.call_depth = 0
        self.input_tokens: List[str] = []
        self.core_mem: Dict[int, int] = {}
        self.file_channels: Dict[int, Dict[str, Any]] = {}
        self.dds_events: List[Any] = []
        self.dac_samples: List[float] = []
        # Virtual ABLE / DDS hardware ports
        self.ports: Dict[int, int] = {
            0: 1,      # ABLE console status ready
            1: 0,      # DDS voice register
            2: 440,    # DDS frequency register (Hz)
            3: 0,      # DDS timbre / FM index register
            4: 0,      # DDS envelope gate
            # Dedicated ABLE/DDS Audio Bridge (ports 50..58):
            50: 1,     # Voice (1..16)
            51: 440,   # Frequency Hz (0 = rest)
            52: 250,   # Duration ms
            53: 0,     # Timbre preset ID (0..7)
            54: 0,     # FM index * 10 (0 = preset default)
            55: 0,     # Modulator ratio * 100 (0 = preset default)
            56: 0,     # Gate (1 = queue note, 0 = clear note/DAC buffers)
            57: 0,     # Direct 12-bit signed DAC sample (-2048..2047)
            58: 0,     # Render & play (1 = render+play if TTY, 2 = render silent; READ(58) = samples)
        }

    def run(self, source: str) -> None:
        raw_tokens = lex_xpl(source)
        expanded = expand_literally(raw_tokens)
        parser = XplParser(expanded)
        stmts = parser.parse_program()

        global_scope = _Scope(None)
        self.steps = 0
        self.call_depth = 0
        try:
            self._exec_stmt_list(stmts, global_scope)
        except _StopSignal:
            return
        except _ReturnSignal:
            return
        except _GotoSignal as g:
            raise XplError(f"undefined label '{g.label}'", g.line_no)
        except KeyboardInterrupt:
            raise DTSSInterrupt()
        finally:
            self._flush_all_channels()

    def _flush_channel(self, ch: int) -> None:
        """Flush an open write/append DTSS catalog file channel to disk."""
        entry = self.file_channels.get(ch)
        if not entry or entry.get("mode") not in ("W", "A"):
            return
        if self.fs is None or self.user is None or self.current_catalog is None:
            return
        from dtss.fs import DTSSFile

        fname = entry["name"]
        lines = entry["lines"]
        content = "\n".join(lines) + ("\n" if lines else "")
        dtss_file = DTSSFile(
            name=fname,
            content=content,
            system="DATA",
            unprotected="RWAL",
            protected="RWAL",
            owner_user=self.user.user_number,
        )
        dtss_file.touch_modified()
        self.current_catalog.entries[fname] = dtss_file
        self.fs.save_disk()

    def _flush_all_channels(self) -> None:
        """Flush all open write channels and close every active channel."""
        for ch in list(self.file_channels.keys()):
            self._flush_channel(ch)
        self.file_channels.clear()

    def _dds_queue_note(self) -> None:
        """Queue one DDS note event from virtual hardware ports 50..55."""
        from dtss.music import ScriptEvent, TIMBRE_PRESETS

        voice = max(1, min(16, int(self.ports.get(50, 1))))
        freq_hz = max(0.0, float(self.ports.get(51, 0)))
        dur_ms = max(10, min(10_000, int(self.ports.get(52, 250))))
        preset_idx = int(self.ports.get(53, 0)) % len(DDS_PORT_TIMBRES)
        patch = copy.deepcopy(TIMBRE_PRESETS[DDS_PORT_TIMBRES[preset_idx]])
        fm_idx_x10 = int(self.ports.get(54, 0))
        if fm_idx_x10 > 0:
            patch.fm_index = fm_idx_x10 / 10.0
        mod_x100 = int(self.ports.get(55, 0))
        if mod_x100 > 0:
            patch.mod_ratio = mod_x100 / 100.0
        self.dds_events.append(
            ScriptEvent(
                voice=voice,
                pitch_token=f"{freq_hz:.1f}HZ" if freq_hz > 0.0 else "R",
                freq_hz=freq_hz,
                rhythm_token=f"{dur_ms}MS",
                duration_sec=dur_ms / 1000.0,
                timbre=patch,
            )
        )

    def _dds_render_audio(self, *, play: bool) -> None:
        """Synthesize queued DDS events or raw 12-bit DAC samples to DXPL_OUT.wav."""
        from dtss.music import ScriptScore, synthesize_score, write_wav

        audio_dir = (
            (self.fs.data_dir / "audio")
            if self.fs is not None
            else (Path.home() / ".dtss" / "audio")
        )
        out_path = audio_dir / "DXPL_OUT.wav"

        if self.dds_events:
            sr = 22050
            score = ScriptScore(
                title="DXPL DDS OUTPUT",
                events=list(self.dds_events),
            )
            samples, _ = synthesize_score(score, sample_rate=sr)
            write_wav(samples, out_path, sample_rate=sr)
        elif self.dac_samples:
            sr = 8000
            samples = list(self.dac_samples)
            write_wav(samples, out_path, sample_rate=sr)
        else:
            self.ports[58] = 0
            self.term.writeln("DXPL DDS PORT(58): NO QUEUED NOTES OR DAC SAMPLES.")
            return

        self.ports[58] = len(samples)
        dur = len(samples) / sr
        self.term.writeln(
            f"DXPL DDS AUDIO RENDERED: {len(samples)} SAMPLES ({dur:.2f} SEC, {sr} HZ) -> {out_path}"
        )
        if play and self.term.interactive and not os.environ.get("DTSS_NO_HOST_AUDIO"):
            player = (
                shutil.which("afplay")
                or shutil.which("aplay")
                or shutil.which("paplay")
            )
            if player:
                try:
                    subprocess.run([player, str(out_path)], check=False)
                except KeyboardInterrupt:
                    self.term.writeln("\nSTOP")

    def _tick(self) -> None:
        self.steps += 1
        if self.steps > self.MAX_STEPS:
            raise XplError("execution step limit exceeded")

    def _exec_stmt_list(self, stmts: List[Any], scope: _Scope, *, register_decls: bool = True) -> None:
        # Pre-register procedures and labels at this block level so forward calls/gotos work
        if register_decls:
            for idx, st in enumerate(stmts):
                inner = st
                while isinstance(inner, LabelStmt):
                    scope.labels[inner.name] = idx
                    inner = inner.stmt
                if isinstance(inner, ProcDeclStmt):
                    scope.procs[inner.name] = inner

        i = 0
        n = len(stmts)
        while i < n:
            try:
                self._exec_stmt(stmts[i], scope)
                i += 1
            except _GotoSignal as g:
                if g.label in scope.labels:
                    i = scope.labels[g.label]
                else:
                    raise

    def _exec_stmt(self, stmt: Any, scope: _Scope) -> None:
        self._tick()

        if isinstance(stmt, EmptyStmt) or isinstance(stmt, ProcDeclStmt):
            return

        if isinstance(stmt, LabelStmt):
            self._exec_stmt(stmt.stmt, scope)
            return

        if isinstance(stmt, DeclareStmt):
            self._exec_declare(stmt, scope)
            return

        if isinstance(stmt, DoBlockStmt):
            self._exec_stmt_list(stmt.body, scope, register_decls=False)
            return

        if isinstance(stmt, DoWhileStmt):
            while _is_true(self._eval_expr(stmt.cond, scope)):
                self._tick()
                self._exec_stmt_list(stmt.body, scope, register_decls=False)
            return

        if isinstance(stmt, DoLoopStmt):
            start_val = self._eval_expr(stmt.start, scope)
            limit_val = self._eval_expr(stmt.limit, scope)
            step_val = self._eval_expr(stmt.step, scope) if stmt.step is not None else 1
            self._assign_lvalue(stmt.target, start_val, scope)
            while True:
                self._tick()
                cur = self._eval_lvalue(stmt.target, scope)
                if step_val >= 0:
                    if cur > limit_val:
                        break
                else:
                    if cur < limit_val:
                        break
                self._exec_stmt_list(stmt.body, scope, register_decls=False)
                cur = self._eval_lvalue(stmt.target, scope)
                self._assign_lvalue(stmt.target, cur + step_val, scope)
            return

        if isinstance(stmt, DoCaseStmt):
            idx = int(self._eval_expr(stmt.selector, scope))
            if 0 <= idx < len(stmt.cases):
                self._exec_stmt(stmt.cases[idx], scope)
            return

        if isinstance(stmt, IfStmt):
            if _is_true(self._eval_expr(stmt.cond, scope)):
                self._exec_stmt(stmt.then_stmt, scope)
            elif stmt.else_stmt is not None:
                self._exec_stmt(stmt.else_stmt, scope)
            return

        if isinstance(stmt, CallStmt):
            self._call_proc(stmt.name, stmt.args, scope, stmt.line, expect_value=False)
            return

        if isinstance(stmt, ReturnStmt):
            val = self._eval_expr(stmt.expr, scope) if stmt.expr is not None else None
            raise _ReturnSignal(val)

        if isinstance(stmt, GotoStmt):
            raise _GotoSignal(stmt.label, stmt.line)

        if isinstance(stmt, StopStmt):
            raise _StopSignal()

        if isinstance(stmt, OutputStmt):
            ch = int(self._eval_expr(stmt.channel, scope)) if stmt.channel is not None else 0
            text = _xpl_str(self._eval_expr(stmt.expr, scope))
            if ch >= 1 and ch in self.file_channels and self.file_channels[ch]["mode"] in ("W", "A"):
                self.file_channels[ch]["lines"].append(text)
            else:
                self.term.writeln(text)
            return

        if isinstance(stmt, WritePortStmt):
            port = int(self._eval_expr(stmt.port, scope))
            val = int(self._eval_expr(stmt.expr, scope))
            self.ports[port] = val
            if port == 56:
                if val == 0:
                    self.dds_events.clear()
                    self.dac_samples.clear()
                else:
                    self._dds_queue_note()
            elif port == 57:
                if len(self.dac_samples) < 240_000:
                    self.dac_samples.append(max(-1.0, min(1.0, float(val) / 2048.0)))
            elif port == 58 and val in (1, 2):
                self._dds_render_audio(play=(val == 1))
            return

        if isinstance(stmt, PrintStmt):
            if not stmt.exprs:
                self.term.writeln("")
                return
            parts = [_xpl_str(self._eval_expr(e, scope)) for e in stmt.exprs]
            self.term.writeln(" ".join(parts))
            return

        if isinstance(stmt, InputStmt):
            for tgt in stmt.targets:
                val = self._read_next_input(tgt, scope)
                self._assign_lvalue(tgt, val, scope)
            return

        if isinstance(stmt, ByteAssignStmt):
            s = str(self._eval_lvalue(stmt.target, scope))
            idx = int(self._eval_expr(stmt.index, scope))
            if idx < 0:
                raise XplError("negative BYTE index", stmt.line)
            ch_val = chr(int(self._eval_expr(stmt.expr, scope)) & 0xFF)
            if idx >= len(s):
                s = s + (" " * (idx - len(s))) + ch_val
            else:
                s = s[:idx] + ch_val + s[idx + 1:]
            self._assign_lvalue(stmt.target, s, scope)
            return

        if isinstance(stmt, CoreAssignStmt):
            addr = int(self._eval_expr(stmt.addr, scope))
            val = int(self._eval_expr(stmt.expr, scope))
            self.core_mem[addr] = val if stmt.is_word else (val & 0xFF)
            return

        if isinstance(stmt, AssignStmt):
            val = self._eval_expr(stmt.expr, scope)
            for tgt in stmt.targets:
                self._assign_lvalue(tgt, val, scope)
            return

        raise XplError("unknown statement", getattr(stmt, "line", 1))

    def _exec_declare(self, stmt: DeclareStmt, scope: _Scope) -> None:
        for item in stmt.items:
            inits: Optional[List[Any]] = None
            if item.initial_vals is not None:
                inits = [self._eval_expr(e, scope) for e in item.initial_vals]

            if item.dims:
                bounds = [int(self._eval_expr(d, scope)) for d in item.dims]
                if any(b < 0 for b in bounds):
                    raise XplError("negative array bound", item.line)
                total = 1
                for b in bounds:
                    total *= (b + 1)
                if total > 200_000:
                    raise XplError("array size exceeds memory limit", item.line)
                for name in item.names:
                    data = [_default_val(item.vtype) for _ in range(total)]
                    if inits:
                        for k, iv in enumerate(inits[:total]):
                            data[k] = _coerce_val(iv, item.vtype, item.bit_width)
                    scope.arrays[name] = _ArraySlot(
                        dims=bounds,
                        data=data,
                        vtype=item.vtype,
                        bit_width=item.bit_width,
                    )
            else:
                for idx, name in enumerate(item.names):
                    # If declared in a procedure body matching a formal parameter,
                    # preserve the passed argument while setting its type!
                    if name in scope.vars and inits is None:
                        slot = scope.vars[name]
                        slot.vtype = item.vtype
                        slot.bit_width = item.bit_width
                        slot.value = _coerce_val(slot.value, item.vtype, item.bit_width)
                        continue
                    val = _default_val(item.vtype)
                    if inits:
                        src_v = inits[idx] if idx < len(inits) else inits[-1]
                        val = _coerce_val(src_v, item.vtype, item.bit_width)
                    scope.vars[name] = _VarSlot(
                        value=val,
                        vtype=item.vtype,
                        bit_width=item.bit_width,
                    )

    def _read_next_input(self, tgt: Any, scope: _Scope) -> Any:
        # Determine target type if declared
        vtype = "FIXED"
        if isinstance(tgt, VarRef):
            slot = scope.find_var(tgt.name)
            if slot is not None:
                vtype = slot.vtype
        elif isinstance(tgt, SubscriptRef):
            arr = scope.find_array(tgt.name)
            if arr is not None:
                vtype = arr.vtype

        if vtype == "CHARACTER":
            if self.input_tokens:
                line = " ".join(self.input_tokens)
                self.input_tokens.clear()
                return line
            return self.input_fn("? ")

        while not self.input_tokens:
            raw = self.input_fn("? ")
            parts = [p for p in re.split(r"[\s,]+", raw.strip()) if p]
            if parts:
                self.input_tokens.extend(parts)
            else:
                self.input_tokens.append("0")
        tok = self.input_tokens.pop(0)
        try:
            return float(tok) if vtype == "FLOATING" else int(float(tok))
        except ValueError:
            return tok

    def _flat_index(self, arr: _ArraySlot, idx_exprs: List[Any], scope: _Scope, line: int) -> int:
        if len(idx_exprs) != len(arr.dims):
            raise XplError(
                f"subscript count mismatch (expected {len(arr.dims)}, got {len(idx_exprs)})",
                line,
            )
        idxs = [int(self._eval_expr(e, scope)) for e in idx_exprs]
        flat = 0
        for val, upper in zip(idxs, arr.dims):
            if val < 0 or val > upper:
                raise XplError(f"subscript {val} out of bounds (0..{upper})", line)
            flat = flat * (upper + 1) + val
        return flat

    def _eval_lvalue(self, tgt: Any, scope: _Scope) -> Any:
        if isinstance(tgt, VarRef):
            slot = scope.find_var(tgt.name)
            if slot is None:
                # Auto-declare implicit FIXED variable on read/loop if needed? No, XPL requires DECLARE,
                # except loop vars are sometimes undeclared in short snippets — raise clear error if missing.
                raise XplError(f"undeclared identifier '{tgt.name}'", tgt.line)
            return slot.value
        if isinstance(tgt, SubscriptRef):
            arr = scope.find_array(tgt.name)
            if arr is None:
                raise XplError(f"undeclared array '{tgt.name}'", tgt.line)
            flat = self._flat_index(arr, tgt.indices, scope, tgt.line)
            return arr.data[flat]
        raise XplError("invalid assignment target", getattr(tgt, "line", 1))

    def _assign_lvalue(self, tgt: Any, val: Any, scope: _Scope) -> None:
        if isinstance(tgt, VarRef):
            slot = scope.find_var(tgt.name)
            if slot is None:
                # Allow implicit FIXED local if assigned directly? In XPL, declarations are standard,
                # so let's auto-create FIXED if undeclared ONLY for loop vars or keep strict?
                # Wait: raising on undeclared catches bugs, unless user expects implicit; XPL always DECLARE's.
                raise XplError(f"undeclared variable '{tgt.name}'", tgt.line)
            slot.value = _coerce_val(val, slot.vtype, slot.bit_width)
            return
        if isinstance(tgt, SubscriptRef):
            arr = scope.find_array(tgt.name)
            if arr is None:
                raise XplError(f"undeclared array '{tgt.name}'", tgt.line)
            flat = self._flat_index(arr, tgt.indices, scope, tgt.line)
            arr.data[flat] = _coerce_val(val, arr.vtype, arr.bit_width)
            return
        raise XplError("invalid assignment target", getattr(tgt, "line", 1))

    def _eval_expr(self, expr: Any, scope: _Scope) -> Any:
        if isinstance(expr, LitExpr):
            return expr.value

        if isinstance(expr, ReadPortExpr):
            port = int(self._eval_expr(expr.port, scope))
            return self.ports.get(port, 0)

        if isinstance(expr, InputExpr):
            ch = int(self._eval_expr(expr.channel, scope)) if expr.channel is not None else 0
            if ch == 0:
                try:
                    return self.input_fn("? ")
                except EOFError:
                    return ""
            entry = self.file_channels.get(ch)
            if entry is None or entry.get("mode") != "R":
                raise XplError(f"channel {ch} is not open for reading", expr.line)
            pos = entry["pos"]
            if pos >= len(entry["lines"]):
                return ""
            entry["pos"] = pos + 1
            return entry["lines"][pos]

        if isinstance(expr, VarRef):
            if expr.name in ("DATE", "TIME", "RND", "RANDOM"):
                return self._call_builtin(expr.name, [], scope, expr.line)
            slot = scope.find_var(expr.name)
            if slot is not None:
                return slot.value
            proc_found = scope.find_proc(expr.name)
            if proc_found is not None:
                return self._call_proc(expr.name, [], scope, expr.line, expect_value=True)
            raise XplError(f"undeclared identifier '{expr.name}'", expr.line)

        if isinstance(expr, CallExpr):
            # Could be array subscript, builtin, or procedure call
            arr = scope.find_array(expr.name)
            if arr is not None:
                flat = self._flat_index(arr, expr.args, scope, expr.line)
                return arr.data[flat]
            if expr.name in BUILTIN_NAMES:
                return self._call_builtin(expr.name, expr.args, scope, expr.line)
            if scope.find_proc(expr.name) is not None:
                return self._call_proc(expr.name, expr.args, scope, expr.line, expect_value=True)
            raise XplError(f"undeclared function or array '{expr.name}'", expr.line)

        if isinstance(expr, UnaryExpr):
            v = self._eval_expr(expr.operand, scope)
            if expr.op == "~":
                if isinstance(v, float):
                    return 0 if v != 0.0 else 1
                return ~int(v)
            if expr.op == "-":
                return -v
            return +v

        if isinstance(expr, BinExpr):
            op = expr.op
            l = self._eval_expr(expr.left, scope)
            r = self._eval_expr(expr.right, scope)

            if op == "||":
                return _xpl_str(l) + _xpl_str(r)
            if op == "|":
                if isinstance(l, float) or isinstance(r, float):
                    return 1 if (_is_true(l) or _is_true(r)) else 0
                return int(l) | int(r)
            if op == "XOR":
                return int(l) ^ int(r)
            if op == "&":
                if isinstance(l, float) or isinstance(r, float):
                    return 1 if (_is_true(l) and _is_true(r)) else 0
                return int(l) & int(r)
            if op == "=":
                return 1 if l == r else 0
            if op == "~=":
                return 1 if l != r else 0
            if op == "<":
                return 1 if l < r else 0
            if op == "<=":
                return 1 if l <= r else 0
            if op == ">":
                return 1 if l > r else 0
            if op == ">=":
                return 1 if l >= r else 0
            if op == "+":
                if isinstance(l, str) or isinstance(r, str):
                    return _xpl_str(l) + _xpl_str(r)
                return l + r
            if op == "-":
                return l - r
            if op == "*":
                return l * r
            if op == "/":
                if isinstance(l, float) or isinstance(r, float):
                    if float(r) == 0.0:
                        raise XplError("division by zero", expr.line)
                    return float(l) / float(r)
                ri = int(r)
                if ri == 0:
                    raise XplError("division by zero", expr.line)
                return int(int(l) / ri)
            if op == "MOD":
                ri = int(r)
                if ri == 0:
                    raise XplError("modulo by zero", expr.line)
                return int(l) % ri

        raise XplError("invalid expression", getattr(expr, "line", 1))

    def _call_proc(
        self,
        name: str,
        arg_exprs: List[Any],
        caller_scope: _Scope,
        line: int,
        *,
        expect_value: bool,
    ) -> Any:
        if name in BUILTIN_NAMES:
            return self._call_builtin(name, arg_exprs, caller_scope, line)

        found = caller_scope.find_proc(name)
        if found is None:
            raise XplError(f"undeclared procedure '{name}'", line)
        proc, def_scope = found

        if len(arg_exprs) != len(proc.params):
            raise XplError(
                f"procedure '{name}' expects {len(proc.params)} argument(s), got {len(arg_exprs)}",
                line,
            )

        self.call_depth += 1
        if self.call_depth > self.MAX_RECURSION:
            raise XplError(f"maximum recursion depth exceeded in '{name}'", line)

        arg_vals = [self._eval_expr(a, caller_scope) for a in arg_exprs]
        proc_scope = _Scope(def_scope)
        for pname, pval in zip(proc.params, arg_vals):
            vtype = "FLOATING" if isinstance(pval, float) else ("CHARACTER" if isinstance(pval, str) else "FIXED")
            proc_scope.vars[pname] = _VarSlot(value=pval, vtype=vtype)

        ret_val: Any = _default_val(proc.return_type or "FIXED")
        try:
            self._exec_stmt_list(proc.body, proc_scope)
        except _ReturnSignal as r:
            if r.value is not None:
                ret_val = (
                    _coerce_val(r.value, proc.return_type)
                    if proc.return_type
                    else r.value
                )
        finally:
            self.call_depth -= 1

        return ret_val

    def _call_builtin(
        self,
        name: str,
        arg_exprs: List[Any],
        scope: _Scope,
        line: int,
    ) -> Any:
        args = [self._eval_expr(a, scope) for a in arg_exprs]

        if name == "SUBSTR":
            if len(args) not in (2, 3):
                raise XplError("SUBSTR expects 2 or 3 arguments", line)
            s = str(args[0])
            start = int(args[1])
            if start < 0:
                raise XplError("negative SUBSTR start index", line)
            if len(args) == 2:
                return s[start:]
            length = max(0, int(args[2]))
            return s[start:start + length]

        if name == "BYTE":
            if len(args) not in (1, 2):
                raise XplError("BYTE expects 1 or 2 arguments", line)
            s = str(args[0])
            idx = int(args[1]) if len(args) == 2 else 0
            if idx < 0 or idx >= len(s):
                raise XplError(f"BYTE index {idx} out of range (0..{max(0, len(s) - 1)})", line)
            return ord(s[idx])

        if name == "LENGTH":
            if len(args) != 1:
                raise XplError("LENGTH expects 1 argument", line)
            return len(str(args[0]))

        if name == "SHL":
            if len(args) != 2:
                raise XplError("SHL expects 2 arguments", line)
            return int(args[0]) << int(args[1])

        if name == "SHR":
            if len(args) != 2:
                raise XplError("SHR expects 2 arguments", line)
            val = int(args[0])
            shift = int(args[1])
            return (val >> shift) if val >= 0 else ((val & 0xFFFFFFFF) >> shift)

        if name == "ABS":
            if len(args) != 1:
                raise XplError("ABS expects 1 argument", line)
            return abs(args[0])

        if name == "MIN":
            if not args:
                raise XplError("MIN expects at least 1 argument", line)
            return min(args)

        if name == "MAX":
            if not args:
                raise XplError("MAX expects at least 1 argument", line)
            return max(args)

        if name == "COREWORD":
            if len(args) != 1:
                raise XplError("COREWORD expects 1 argument", line)
            return self.core_mem.get(int(args[0]), 0)

        if name == "COREBYTE":
            if len(args) != 1:
                raise XplError("COREBYTE expects 1 argument", line)
            return self.core_mem.get(int(args[0]), 0) & 0xFF

        if name == "DATE":
            now = datetime.datetime.now()
            return (now.year % 100) * 1000 + now.timetuple().tm_yday

        if name == "TIME":
            now = datetime.datetime.now()
            return (
                (now.hour * 3600 + now.minute * 60 + now.second) * 100
                + now.microsecond // 10000
            )

        if name == "CHR":
            if len(args) != 1:
                raise XplError("CHR expects 1 argument", line)
            return chr(int(args[0]) & 0xFF)

        if name == "FIXED":
            if len(args) != 1:
                raise XplError("FIXED expects 1 argument", line)
            return _coerce_val(args[0], "FIXED")

        if name == "FLOATING":
            if len(args) != 1:
                raise XplError("FLOATING expects 1 argument", line)
            return _coerce_val(args[0], "FLOATING")

        if name == "STRING":
            if len(args) != 1:
                raise XplError("STRING expects 1 argument", line)
            return _xpl_str(args[0])

        if name == "OCTAL":
            if len(args) != 1:
                raise XplError("OCTAL expects 1 argument", line)
            iv = int(args[0])
            return ("-" + oct(-iv)[2:]) if iv < 0 else oct(iv)[2:]

        if name == "HEX":
            if len(args) != 1:
                raise XplError("HEX expects 1 argument", line)
            iv = int(args[0])
            return ("-" + format(-iv, "X")) if iv < 0 else format(iv, "X")

        # Scientific XPL floating math built-ins
        if name == "SIN":
            return math.sin(float(args[0]))
        if name == "COS":
            return math.cos(float(args[0]))
        if name == "TAN":
            return math.tan(float(args[0]))
        if name in ("ATN", "ARCTAN"):
            return math.atan(float(args[0]))
        if name == "EXP":
            return math.exp(float(args[0]))
        if name in ("LOG", "LN"):
            fv = float(args[0])
            if fv <= 0:
                raise XplError("logarithm of non-positive value", line)
            return math.log(fv)
        if name in ("SQR", "SQRT"):
            fv = float(args[0])
            if fv < 0:
                raise XplError("square root of negative value", line)
            return math.sqrt(fv)
        if name == "INT":
            return int(math.floor(float(args[0])))
        if name in ("RND", "RANDOM"):
            return random.random()

        if name == "OPEN":
            if len(args) not in (2, 3):
                raise XplError("OPEN expects 2 or 3 arguments: OPEN(ch, filename[, mode])", line)
            ch = int(args[0])
            if ch < 1:
                raise XplError("OPEN channel number must be >= 1", line)
            fname_raw = str(args[1]).strip()
            mode = (str(args[2]).strip().upper()[:1] or "R") if len(args) == 3 else "R"
            if mode not in ("R", "W", "A"):
                raise XplError(f"invalid OPEN mode '{args[2]}' (use 'R', 'W', or 'A')", line)
            if self.fs is None or self.user is None or self.current_catalog is None:
                raise XplError("DTSS filesystem unavailable", line)

            if ch in self.file_channels:
                self._flush_channel(ch)
                self.file_channels.pop(ch, None)

            if mode == "R":
                res = self.fs.resolve_treename(
                    self.user, self.current_catalog, self.current_catalog_path, fname_raw
                )
                if res is None or res.file is None:
                    raise XplError(f"file '{fname_raw.upper()}' is not available", line)
                ok, _, err = self.fs.check_file_access(self.user, res, "FILE_READ")
                if not ok:
                    raise XplError(err or f"access denied to '{fname_raw.upper()}'", line)
                self.file_channels[ch] = {
                    "mode": "R",
                    "name": res.file.name,
                    "lines": res.file.content.splitlines(),
                    "pos": 0,
                }
                return 1

            from dtss.fs import validate_filename

            fname = fname_raw.upper().split()[0] if fname_raw else ""
            if not validate_filename(fname):
                raise XplError(f"illegal DTSS file name '{fname}'", line)
            if getattr(self.current_catalog, "is_library", False) and not getattr(self.user, "is_librarian", False):
                raise XplError("cannot write to library catalog", line)
            lines: List[str] = []
            if mode == "A" and fname in self.current_catalog.entries:
                lines = self.current_catalog.entries[fname].content.splitlines()
            self.file_channels[ch] = {
                "mode": mode,
                "name": fname,
                "lines": lines,
                "pos": 0,
            }
            return 1

        if name == "CLOSE":
            if len(args) != 1:
                raise XplError("CLOSE expects 1 argument: CLOSE(ch)", line)
            ch = int(args[0])
            if ch not in self.file_channels:
                return 0
            self._flush_channel(ch)
            self.file_channels.pop(ch, None)
            return 1

        if name == "MORE":
            if len(args) != 1:
                raise XplError("MORE expects 1 argument: MORE(ch)", line)
            ch = int(args[0])
            entry = self.file_channels.get(ch)
            if entry is None or entry.get("mode") != "R":
                return 0
            return 1 if entry["pos"] < len(entry["lines"]) else 0

        raise XplError(f"unknown built-in '{name}'", line)


def compile_xpl(source: str) -> Dict[str, Any]:
    """Validate DXPL/XPL syntax and return a compiled DTSS OBJECT representation."""
    raw_tokens = lex_xpl(source)
    expanded = expand_literally(raw_tokens)
    stmts = XplParser(expanded).parse_program()
    return {
        "system": "DXPL",
        "source": source,
        "statements": len(stmts),
    }
