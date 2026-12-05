"""Dartmouth ALGOL 60 Interpreter (Stephen J. Garland, Sept 1964 / Mar 1965 spec).

Directly implements the language described in Bitsavers `196409_ALGOL.pdf`:
- 1-5 digit DTSS line numbers stripped with line-number mapping for error reports
- Transliterated operators: +, -, *, /, \\ (integer div), ^ / ↑ (power),
  =, =/ or /=, <, <=, >, >=, :=, $ (base-10 exponent, e.g., 14$-7)
- Logical operators: TRUE, FALSE, NOT, AND, OR, IMPLY, EQUIV
- Block structure (BEGIN..END), local INTEGER/REAL/BOOLEAN/ARRAY/SWITCH/PROCEDURE/DATA
- Recursion, VALUE and reference parameters, typed function procedures
- Full ALGOL 60 FOR loops (expr, STEP..UNTIL, WHILE) and conditional expressions
- Dartmouth DATA / READATA and PRINT (15-char tab zones, "" tab/CR suppression)
- Built-in procedures: SIN, COS, ARCTAN, LN, EXP, SQRT, ABS, SIGN, ENTIER, RANDOM
- Authentic Dartmouth ALGOL runtime & compile error messages.
"""

from __future__ import annotations

import math
import random
import re
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional, Tuple, Union

from dtss.tty import Terminal


class AlgolError(Exception):
    """Compile-time or runtime error in Dartmouth ALGOL."""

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


KEYWORDS = {
    "BEGIN", "END", "INTEGER", "REAL", "BOOLEAN", "ARRAY", "SWITCH",
    "PROCEDURE", "VALUE", "LABEL", "DATA", "OWN", "STRING",
    "IF", "THEN", "ELSE", "FOR", "STEP", "UNTIL", "WHILE", "DO",
    "GOTO", "COMMENT", "TRUE", "FALSE", "AND", "OR", "NOT", "IMPLY", "EQUIV",
}


# ----------------------------------------------------------------------
# Lexer
# ----------------------------------------------------------------------

@dataclass
class Tok:
    kind: str  # KW, IDENT, INT, REAL, STRING, OP, PUNC, EOF
    value: Any
    line: int


def preprocess_dtss_lines(source: str) -> List[Tuple[int, str]]:
    """Strip 1-5 digit DTSS line numbers while remembering each line's number."""
    out: List[Tuple[int, str]] = []
    for idx, raw in enumerate(source.splitlines(), 1):
        m = re.match(r"^\s*(\d{1,5})(?:\s(.*)|)$", raw)
        if m:
            out.append((int(m.group(1)), m.group(2) if m.group(2) is not None else ""))
        else:
            out.append((idx, raw))
    return out


def lex_algol(source: str) -> List[Tok]:
    """Tokenize Dartmouth ALGOL source (handling COMMENT and END-comments)."""
    lines = preprocess_dtss_lines(source)
    tokens: List[Tok] = []
    # Flatten with line markers so multi-line strings and comments work smoothly
    chars: List[Tuple[str, int]] = []
    for lnum, text in lines:
        for ch in text:
            chars.append((ch, lnum))
        chars.append(("\n", lnum))

    n = len(chars)
    i = 0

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

        # String literal "..."
        if ch == '"':
            i += 1
            buf: List[str] = []
            while i < n and peek() != '"':
                if peek() == "\n":
                    buf.append(" ")
                    i += 1
                else:
                    buf.append(peek())
                    i += 1
            if i >= n:
                raise AlgolError("spurious quote", ln)
            i += 1  # closing "
            tokens.append(Tok("STRING", "".join(buf), ln))
            continue

        # Number: digits, optional ., optional $ or E exponent
        if ch.isdigit() or (ch == "." and i + 1 < n and peek(1).isdigit()):
            buf = []
            is_real = False
            while i < n and peek().isdigit():
                buf.append(peek())
                i += 1
            if i < n and peek() == ".":
                is_real = True
                buf.append(".")
                i += 1
                while i < n and peek().isdigit():
                    buf.append(peek())
                    i += 1
            if i < n and peek() in ("$", "E", "e"):
                is_real = True
                buf.append("E")
                i += 1
                if i < n and peek() in ("+", "-"):
                    buf.append(peek())
                    i += 1
                if i >= n or not peek().isdigit():
                    raise AlgolError("illegal constant format", ln)
                while i < n and peek().isdigit():
                    buf.append(peek())
                    i += 1
            num_s = "".join(buf)
            try:
                if is_real:
                    tokens.append(Tok("REAL", float(num_s), ln))
                else:
                    tokens.append(Tok("INT", int(num_s), ln))
            except ValueError:
                raise AlgolError("illegal constant format", ln)
            continue

        # Identifier or keyword
        if ch.isalpha():
            buf = []
            while i < n and (peek().isalnum() or peek() == "_"):
                buf.append(peek())
                i += 1
            word = "".join(buf).upper()
            if word == "COMMENT":
                # Skip until ';'
                while i < n and peek() != ";":
                    i += 1
                if i < n and peek() == ";":
                    i += 1
                continue
            if word == "GO":
                # Allow "GO TO" as alias for GOTO
                j = i
                while j < n and chars[j][0] in " \t\r\n":
                    j += 1
                if j + 1 < n and chars[j][0].upper() == "T" and chars[j + 1][0].upper() == "O":
                    if j + 2 >= n or not chars[j + 2][0].isalnum():
                        i = j + 2
                        tokens.append(Tok("KW", "GOTO", ln))
                        continue
            if word in KEYWORDS:
                tokens.append(Tok("KW", word, ln))
                if word == "END":
                    # ALGOL 60 END comment: ignore tokens/text until ';', 'END', or 'ELSE'
                    while i < n:
                        while i < n and peek() in " \t\r\n":
                            i += 1
                        if i >= n or peek() == ";":
                            break
                        if peek().isalpha():
                            j = i
                            wbuf = []
                            while j < n and chars[j][0].isalnum():
                                wbuf.append(chars[j][0])
                                j += 1
                            nxt_w = "".join(wbuf).upper()
                            if nxt_w in ("END", "ELSE"):
                                break
                            i = j
                        else:
                            i += 1
            else:
                if len(word) > 30:
                    raise AlgolError("identifier too long", ln)
                tokens.append(Tok("IDENT", word, ln))
            continue

        # Multi-character operators
        two = ch + (peek(1) if i + 1 < n else "")
        if two in (":=", "<=", ">=", "=/", "/=", "<>", "**"):
            op = "/=" if two in ("=/", "/=", "<>") else ("^" if two == "**" else two)
            tokens.append(Tok("OP", op, ln))
            i += 2
            continue

        if ch in "+-*/\\^↑=<>":
            op = "^" if ch == "↑" else ch
            tokens.append(Tok("OP", op, ln))
            i += 1
            continue

        if ch in "()[]:,;":
            tokens.append(Tok("PUNC", ch, ln))
            i += 1
            continue

        raise AlgolError(f"illegal character '{ch}'", ln)

    last_ln = lines[-1][0] if lines else 1
    tokens.append(Tok("EOF", None, last_ln))
    return tokens


# ----------------------------------------------------------------------
# AST Nodes
# ----------------------------------------------------------------------

@dataclass
class BlockNode:
    decls: List[Any]
    stmts: List[Any]
    line: int


@dataclass
class VarDecl:
    vtype: str  # INTEGER, REAL, BOOLEAN
    names: List[str]
    line: int


@dataclass
class ArrayDecl:
    vtype: str
    items: List[Tuple[str, List[Tuple[Any, Any]]]]  # (name, [(lo_expr, hi_expr), ...])
    line: int


@dataclass
class DataDecl:
    name: str
    values: List[Any]
    line: int


@dataclass
class SwitchDecl:
    name: str
    labels: List[str]
    line: int


@dataclass
class ProcDecl:
    ret_type: Optional[str]  # None, INTEGER, REAL, BOOLEAN
    name: str
    params: List[str]
    value_params: List[str]
    body: Any
    line: int


@dataclass
class LabeledStmt:
    label: str
    stmt: Any
    line: int


@dataclass
class AssignStmt:
    targets: List[Any]  # VarRef or SubscriptRef
    expr: Any
    line: int


@dataclass
class GotoStmt:
    target: Any  # string label or SubscriptRef (switch)
    line: int


@dataclass
class IfStmt:
    cond: Any
    then_stmt: Any
    else_stmt: Optional[Any]
    line: int


@dataclass
class ForElemExpr:
    expr: Any


@dataclass
class ForElemStep:
    start: Any
    step: Any
    until: Any


@dataclass
class ForElemWhile:
    expr: Any
    cond: Any


@dataclass
class ForStmt:
    var: Any  # VarRef or SubscriptRef
    elems: List[Any]
    body: Any
    line: int


@dataclass
class CallStmt:
    name: str
    args: List[Any]
    line: int


@dataclass
class EmptyStmt:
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


@dataclass
class CondExpr:
    cond: Any
    then_expr: Any
    else_expr: Any
    line: int


# ----------------------------------------------------------------------
# Parser
# ----------------------------------------------------------------------

class AlgolParser:
    def __init__(self, tokens: List[Tok]) -> None:
        self.toks = tokens
        self.pos = 0

    def peek(self, off: int = 0) -> Tok:
        idx = min(self.pos + off, len(self.toks) - 1)
        return self.toks[idx]

    def consume(self) -> Tok:
        t = self.toks[self.pos]
        self.pos += 1
        return t

    def match_kw(self, kw: str) -> bool:
        if self.peek().kind == "KW" and self.peek().value == kw:
            self.consume()
            return True
        return False

    def expect_kw(self, kw: str) -> Tok:
        t = self.peek()
        if t.kind == "KW" and t.value == kw:
            return self.consume()
        raise AlgolError(f"error -- suspect missing '{kw.lower()}'", t.line)

    def match_punc(self, ch: str) -> bool:
        if self.peek().kind == "PUNC" and self.peek().value == ch:
            self.consume()
            return True
        return False

    def expect_punc(self, ch: str) -> Tok:
        t = self.peek()
        if t.kind == "PUNC" and t.value == ch:
            return self.consume()
        raise AlgolError(f"error -- suspect missing {ch}", t.line)

    def parse_program(self) -> Any:
        node = self.parse_statement()
        while self.match_punc(";"):
            pass
        if self.peek().kind != "EOF":
            raise AlgolError("program incomplete", self.peek().line)
        return node

    def _is_decl_start(self) -> bool:
        t = self.peek()
        return t.kind == "KW" and t.value in (
            "INTEGER", "REAL", "BOOLEAN", "ARRAY", "SWITCH", "PROCEDURE", "DATA", "OWN"
        )

    def parse_block(self) -> BlockNode:
        tok = self.expect_kw("BEGIN")
        decls: List[Any] = []
        stmts: List[Any] = []

        # Parse declarations and statements (Dartmouth ALGOL allows DATA anywhere in a block!)
        while True:
            if self.peek().kind == "EOF":
                raise AlgolError("program incomplete", self.peek().line)
            if self.match_kw("END"):
                break
            if self._is_decl_start():
                decls.append(self.parse_decl())
            else:
                stmts.append(self.parse_statement())
            if self.match_punc(";"):
                continue
            if self.peek().kind == "KW" and self.peek().value == "END":
                continue
            raise AlgolError("illegal symbol after expression", self.peek().line)

        return BlockNode(decls=decls, stmts=stmts, line=tok.line)

    def parse_decl(self) -> Any:
        t = self.peek()
        if self.match_kw("OWN"):
            # Accept OWN gracefully
            pass
        if self.match_kw("DATA"):
            name_tok = self.consume()
            if name_tok.kind != "IDENT":
                raise AlgolError("illegal declaration", name_tok.line)
            if self.peek().kind != "OP" or self.peek().value != ":=":
                raise AlgolError("illegal declaration", self.peek().line)
            self.consume()
            vals: List[Any] = []
            while True:
                vals.append(self._parse_data_literal())
                if not self.match_punc(","):
                    break
            return DataDecl(name=name_tok.value, values=vals, line=t.line)

        if self.match_kw("SWITCH"):
            name_tok = self.consume()
            if self.peek().kind != "OP" or self.peek().value != ":=":
                raise AlgolError("illegal declaration", self.peek().line)
            self.consume()
            labels: List[str] = []
            while True:
                lt = self.consume()
                labels.append(str(lt.value))
                if not self.match_punc(","):
                    break
            return SwitchDecl(name=name_tok.value, labels=labels, line=t.line)

        vtype: Optional[str] = None
        if self.peek().kind == "KW" and self.peek().value in ("INTEGER", "REAL", "BOOLEAN"):
            vtype = self.consume().value

        if self.match_kw("ARRAY"):
            arr_type = vtype or "REAL"
            items: List[Tuple[str, List[Tuple[Any, Any]]]] = []
            while True:
                names: List[str] = []
                while True:
                    nt = self.consume()
                    if nt.kind != "IDENT":
                        raise AlgolError("illegal declaration", nt.line)
                    names.append(nt.value)
                    if self.match_punc("["):
                        break
                    self.expect_punc(",")
                bounds: List[Tuple[Any, Any]] = []
                while True:
                    lo = self.parse_expr()
                    if not self.match_punc(":"):
                        raise AlgolError("no colon in bound pair", self.peek().line)
                    hi = self.parse_expr()
                    bounds.append((lo, hi))
                    if not self.match_punc(","):
                        break
                self.expect_punc("]")
                for nm in names:
                    items.append((nm, bounds))
                if not self.match_punc(","):
                    break
            return ArrayDecl(vtype=arr_type, items=items, line=t.line)

        if self.match_kw("PROCEDURE"):
            return self._parse_proc_decl(vtype, t.line)

        if vtype is not None:
            names = []
            while True:
                nt = self.consume()
                if nt.kind != "IDENT":
                    raise AlgolError("illegal declaration", nt.line)
                names.append(nt.value)
                if not self.match_punc(","):
                    break
            return VarDecl(vtype=vtype, names=names, line=t.line)

        raise AlgolError("illegal declaration", t.line)

    def _parse_data_literal(self) -> Any:
        t = self.peek()
        sign = 1
        if t.kind == "OP" and t.value in ("+", "-"):
            if t.value == "-":
                sign = -1
            self.consume()
            t = self.peek()
        if t.kind == "INT":
            self.consume()
            return sign * int(t.value)
        if t.kind == "REAL":
            self.consume()
            return sign * float(t.value)
        if t.kind == "KW" and t.value in ("TRUE", "FALSE"):
            self.consume()
            return t.value == "TRUE"
        raise AlgolError("illegal constant format", t.line)

    def _parse_proc_decl(self, ret_type: Optional[str], line: int) -> ProcDecl:
        name_tok = self.consume()
        if name_tok.kind != "IDENT":
            raise AlgolError("illegal declaration", name_tok.line)
        params: List[str] = []
        if self.match_punc("("):
            if not self.match_punc(")"):
                while True:
                    pt = self.consume()
                    params.append(pt.value)
                    if self.match_punc(")"):
                        break
                    if self.match_punc(","):
                        continue
                    # ALGOL 60 parameter delimiter: )letter_string:(
                    if self.peek().kind == "PUNC" and self.peek().value == ")":
                        self.consume()
                        while self.peek().kind == "IDENT":
                            self.consume()
                        self.expect_punc(":")
                        self.expect_punc("(")
                        continue
                    raise AlgolError("error -- suspect missing )", self.peek().line)
        self.expect_punc(";")

        value_params: List[str] = []
        # Optional VALUE specification
        if self.match_kw("VALUE"):
            while True:
                vt = self.consume()
                value_params.append(vt.value)
                if not self.match_punc(","):
                    break
            self.expect_punc(";")

        # Optional parameter type specifications (INTEGER x, y; REAL ARRAY a; etc.)
        while self.peek().kind == "KW" and self.peek().value in (
            "INTEGER", "REAL", "BOOLEAN", "ARRAY", "LABEL", "SWITCH", "PROCEDURE", "STRING"
        ):
            while self.peek().kind != "EOF" and not (self.peek().kind == "PUNC" and self.peek().value == ";"):
                self.consume()
            self.expect_punc(";")

        body = self.parse_statement()
        return ProcDecl(
            ret_type=ret_type,
            name=name_tok.value,
            params=params,
            value_params=value_params,
            body=body,
            line=line,
        )

    def parse_statement(self) -> Any:
        t = self.peek()
        if t.kind == "EOF" or (t.kind == "PUNC" and t.value == ";") or (t.kind == "KW" and t.value in ("END", "ELSE")):
            return EmptyStmt(t.line)

        # Label prefix: IDENT ':' statement
        if t.kind == "IDENT" and self.peek(1).kind == "PUNC" and self.peek(1).value == ":":
            lbl = self.consume().value
            self.consume()  # ':'
            stmt = self.parse_statement()
            return LabeledStmt(label=lbl, stmt=stmt, line=t.line)

        if t.kind == "KW" and t.value == "BEGIN":
            return self.parse_block()

        if self.match_kw("IF"):
            cond = self.parse_expr()
            self.expect_kw("THEN")
            then_s = self.parse_statement()
            else_s = None
            if self.match_kw("ELSE"):
                else_s = self.parse_statement()
            return IfStmt(cond=cond, then_stmt=then_s, else_stmt=else_s, line=t.line)

        if self.match_kw("FOR"):
            var = self._parse_lvalue()
            if self.peek().kind != "OP" or self.peek().value != ":=":
                raise AlgolError("error in for statement", self.peek().line)
            self.consume()
            elems: List[Any] = []
            while True:
                e1 = self.parse_expr()
                if self.match_kw("STEP"):
                    e2 = self.parse_expr()
                    self.expect_kw("UNTIL")
                    e3 = self.parse_expr()
                    elems.append(ForElemStep(e1, e2, e3))
                elif self.match_kw("WHILE"):
                    cond = self.parse_expr()
                    elems.append(ForElemWhile(e1, cond))
                else:
                    elems.append(ForElemExpr(e1))
                if not self.match_punc(","):
                    break
            self.expect_kw("DO")
            body = self.parse_statement()
            return ForStmt(var=var, elems=elems, body=body, line=t.line)

        if self.match_kw("GOTO"):
            nt = self.consume()
            if nt.kind != "IDENT":
                raise AlgolError("illegal label", nt.line)
            if self.match_punc("["):
                idx = self.parse_expr()
                self.expect_punc("]")
                return GotoStmt(target=SubscriptRef(nt.value, [idx], nt.line), line=t.line)
            return GotoStmt(target=nt.value, line=t.line)

        # Assignment or Procedure Call
        if t.kind == "IDENT":
            # Look ahead to distinguish assignment vs procedure call
            save = self.pos
            lhs = self._parse_lvalue()
            if self.peek().kind == "OP" and self.peek().value == ":=":
                targets = [lhs]
                while self.peek().kind == "OP" and self.peek().value == ":=":
                    self.consume()
                    # Check if another chained assignment target follows
                    save2 = self.pos
                    if self.peek().kind == "IDENT":
                        try:
                            cand = self._parse_lvalue()
                            if self.peek().kind == "OP" and self.peek().value == ":=":
                                targets.append(cand)
                                continue
                        except AlgolError:
                            pass
                    self.pos = save2
                    expr = self.parse_expr()
                    return AssignStmt(targets=targets, expr=expr, line=t.line)
                raise AlgolError("trouble", t.line)
            # Not assignment -> restore and parse procedure call
            self.pos = save
            name = self.consume().value
            args: List[Any] = []
            if self.match_punc("("):
                if not self.match_punc(")"):
                    while True:
                        args.append(self.parse_expr())
                        if not self.match_punc(","):
                            break
                    self.expect_punc(")")
            return CallStmt(name=name, args=args, line=t.line)

        raise AlgolError("trouble", t.line)

    def _parse_lvalue(self) -> Any:
        nt = self.consume()
        if nt.kind != "IDENT":
            raise AlgolError("illegal left part variable", nt.line)
        if self.match_punc("["):
            idxs: List[Any] = []
            while True:
                idxs.append(self.parse_expr())
                if not self.match_punc(","):
                    break
            self.expect_punc("]")
            return SubscriptRef(name=nt.value, indices=idxs, line=nt.line)
        return VarRef(name=nt.value, line=nt.line)

    # ---- Expressions (full ALGOL 60 precedence!) ----

    def parse_expr(self) -> Any:
        if self.match_kw("IF"):
            ln = self.toks[self.pos - 1].line
            cond = self.parse_expr()
            self.expect_kw("THEN")
            t_e = self.parse_simple_expr()
            self.expect_kw("ELSE")
            e_e = self.parse_expr()
            return CondExpr(cond=cond, then_expr=t_e, else_expr=e_e, line=ln)
        return self.parse_simple_expr()

    def parse_simple_expr(self) -> Any:
        return self._parse_equiv()

    def _parse_equiv(self) -> Any:
        left = self._parse_imply()
        while self.match_kw("EQUIV"):
            ln = self.toks[self.pos - 1].line
            left = BinExpr("EQUIV", left, self._parse_imply(), ln)
        return left

    def _parse_imply(self) -> Any:
        left = self._parse_or()
        while self.match_kw("IMPLY"):
            ln = self.toks[self.pos - 1].line
            left = BinExpr("IMPLY", left, self._parse_or(), ln)
        return left

    def _parse_or(self) -> Any:
        left = self._parse_and()
        while self.match_kw("OR"):
            ln = self.toks[self.pos - 1].line
            left = BinExpr("OR", left, self._parse_and(), ln)
        return left

    def _parse_and(self) -> Any:
        left = self._parse_not()
        while self.match_kw("AND"):
            ln = self.toks[self.pos - 1].line
            left = BinExpr("AND", left, self._parse_not(), ln)
        return left

    def _parse_not(self) -> Any:
        if self.match_kw("NOT"):
            ln = self.toks[self.pos - 1].line
            if self.peek().kind == "KW" and self.peek().value == "NOT":
                raise AlgolError("two nots", self.peek().line)
            return UnaryExpr("NOT", self._parse_rel(), ln)
        return self._parse_rel()

    def _parse_rel(self) -> Any:
        left = self._parse_add()
        if self.peek().kind == "OP" and self.peek().value in ("=", "/=", "<", "<=", ">", ">="):
            op_tok = self.consume()
            right = self._parse_add()
            if self.peek().kind == "OP" and self.peek().value in ("=", "/=", "<", "<=", ">", ">="):
                raise AlgolError("two relations together", self.peek().line)
            return BinExpr(op_tok.value, left, right, op_tok.line)
        return left

    def _parse_add(self) -> Any:
        if self.peek().kind == "OP" and self.peek().value in ("+", "-"):
            op_tok = self.consume()
            left: Any = UnaryExpr(op_tok.value, self._parse_mul(), op_tok.line)
        else:
            left = self._parse_mul()
        while self.peek().kind == "OP" and self.peek().value in ("+", "-"):
            op_tok = self.consume()
            left = BinExpr(op_tok.value, left, self._parse_mul(), op_tok.line)
        return left

    def _parse_mul(self) -> Any:
        left = self._parse_pow()
        while self.peek().kind == "OP" and self.peek().value in ("*", "/", "\\"):
            op_tok = self.consume()
            left = BinExpr(op_tok.value, left, self._parse_pow(), op_tok.line)
        return left

    def _parse_pow(self) -> Any:
        left = self._parse_primary()
        while self.peek().kind == "OP" and self.peek().value == "^":
            op_tok = self.consume()
            left = BinExpr("^", left, self._parse_primary(), op_tok.line)
        return left

    def _parse_primary(self) -> Any:
        t = self.peek()
        if t.kind in ("INT", "REAL", "STRING"):
            self.consume()
            return LitExpr(t.value, t.line)
        if t.kind == "KW" and t.value in ("TRUE", "FALSE"):
            self.consume()
            return LitExpr(t.value == "TRUE", t.line)
        if self.match_punc("("):
            e = self.parse_expr()
            self.expect_punc(")")
            return e
        if t.kind == "IDENT":
            self.consume()
            if self.match_punc("["):
                idxs: List[Any] = []
                while True:
                    idxs.append(self.parse_expr())
                    if not self.match_punc(","):
                        break
                self.expect_punc("]")
                return SubscriptRef(t.value, idxs, t.line)
            if self.match_punc("("):
                args: List[Any] = []
                if not self.match_punc(")"):
                    while True:
                        args.append(self.parse_expr())
                        if not self.match_punc(","):
                            break
                    self.expect_punc(")")
                return CallExpr(t.value, args, t.line)
            return VarRef(t.value, t.line)
        raise AlgolError("illegal symbol sequence", t.line)


# ----------------------------------------------------------------------
# Runtime Environment & Interpreter
# ----------------------------------------------------------------------

@dataclass
class AlgolArray:
    name: str
    vtype: str
    bounds: List[Tuple[int, int]]
    data: Dict[Tuple[int, ...], Any] = field(default_factory=dict)

    def _default(self) -> Any:
        if self.vtype == "BOOLEAN":
            return False
        return 0 if self.vtype == "INTEGER" else 0.0

    def get(self, idx: Tuple[int, ...], line: int) -> Any:
        if len(idx) != len(self.bounds):
            raise AlgolError("incorrect number of subscripts", line)
        for k, (lo, hi) in zip(idx, self.bounds):
            if k < lo or k > hi:
                raise AlgolError("subscript out of bounds", line)
        return self.data.get(idx, self._default())

    def set(self, idx: Tuple[int, ...], val: Any, line: int) -> None:
        if len(idx) != len(self.bounds):
            raise AlgolError("incorrect number of subscripts", line)
        for k, (lo, hi) in zip(idx, self.bounds):
            if k < lo or k > hi:
                raise AlgolError("subscript out of bounds", line)
        if self.vtype == "INTEGER":
            val = int(round(float(val)))
        elif self.vtype == "REAL":
            val = float(val)
        elif self.vtype == "BOOLEAN":
            val = bool(val)
        self.data[idx] = val


@dataclass
class AlgolDataBlock:
    name: str
    values: List[Any]
    ptr: int = 0


@dataclass
class RefBinding:
    """Reference binding for non-VALUE procedure parameters."""
    getter: Callable[[], Any]
    setter: Callable[[Any], None]


class Env:
    def __init__(self, parent: Optional["Env"] = None) -> None:
        self.parent = parent
        self.vars: Dict[str, Tuple[str, Any]] = {}  # name -> (type, value)
        self.refs: Dict[str, RefBinding] = {}
        self.arrays: Dict[str, AlgolArray] = {}
        self.data_blocks: Dict[str, AlgolDataBlock] = {}
        self.switches: Dict[str, List[str]] = {}
        self.procs: Dict[str, Tuple[ProcDecl, "Env"]] = {}

    def lookup_var(self, name: str, line: int) -> Any:
        if name in self.refs:
            return self.refs[name].getter()
        if name in self.vars:
            return self.vars[name][1]
        if self.parent is not None:
            return self.parent.lookup_var(name, line)
        raise AlgolError(f"undefined symbol '{name}'", line)

    def assign_var(self, name: str, val: Any, line: int) -> None:
        if name in self.refs:
            self.refs[name].setter(val)
            return
        if name in self.vars:
            vt = self.vars[name][0]
            if vt == "INTEGER":
                val = int(round(float(val)))
            elif vt == "REAL":
                val = float(val)
            elif vt == "BOOLEAN":
                val = bool(val)
            self.vars[name] = (vt, val)
            return
        if self.parent is not None:
            self.parent.assign_var(name, val, line)
            return
        raise AlgolError(f"undefined symbol '{name}'", line)

    def lookup_array(self, name: str, line: int) -> AlgolArray:
        if name in self.arrays:
            return self.arrays[name]
        if self.parent is not None:
            return self.parent.lookup_array(name, line)
        raise AlgolError(f"undefined array '{name}'", line)

    def lookup_data(self, name: str, line: int) -> AlgolDataBlock:
        if name in self.data_blocks:
            return self.data_blocks[name]
        if self.parent is not None:
            return self.parent.lookup_data(name, line)
        raise AlgolError("data block name missing", line)

    def lookup_switch(self, name: str, line: int) -> List[str]:
        if name in self.switches:
            return self.switches[name]
        if self.parent is not None:
            return self.parent.lookup_switch(name, line)
        raise AlgolError("undefined label in program", line)

    def lookup_proc(self, name: str) -> Optional[Tuple[ProcDecl, "Env"]]:
        if name in self.procs:
            return self.procs[name]
        if self.parent is not None:
            return self.parent.lookup_proc(name)
        return None


def compile_algol(source: str) -> Dict[str, Any]:
    """Validate ALGOL syntax for the COMPILE command."""
    toks = lex_algol(source)
    AlgolParser(toks).parse_program()
    return {"source": source}


class AlgolInterpreter:
    """Executes parsed Dartmouth ALGOL 60 programs."""

    MAX_STEPS = 500_000

    def __init__(
        self,
        term: Terminal,
        input_fn: Optional[Callable[[str], str]] = None,
    ) -> None:
        self.term = term
        self.input_fn = input_fn if input_fn is not None else (lambda p="? ": term.readline(p))
        self.steps = 0

    def run(self, source: str) -> None:
        toks = lex_algol(source)
        ast = AlgolParser(toks).parse_program()
        root_env = Env()
        try:
            self._exec_stmt(ast, root_env)
        except _GotoSignal as g:
            raise AlgolError("undefined label in program", g.line_no)

    def _tick(self, line: int) -> None:
        self.steps += 1
        if self.steps > self.MAX_STEPS:
            raise AlgolError("execution time limit exceeded", line)

    def _exec_block(self, block: BlockNode, parent_env: Env) -> None:
        env = Env(parent_env)
        for d in block.decls:
            if isinstance(d, VarDecl):
                default = False if d.vtype == "BOOLEAN" else (0 if d.vtype == "INTEGER" else 0.0)
                for nm in d.names:
                    env.vars[nm] = (d.vtype, default)
            elif isinstance(d, ArrayDecl):
                for nm, b_exprs in d.items:
                    bounds: List[Tuple[int, int]] = []
                    for lo_e, hi_e in b_exprs:
                        lo = int(round(float(self._eval_expr(lo_e, env))))
                        hi = int(round(float(self._eval_expr(hi_e, env))))
                        if hi < lo:
                            raise AlgolError("upper bound less than lower bound", d.line)
                        bounds.append((lo, hi))
                    env.arrays[nm] = AlgolArray(nm, d.vtype, bounds)
            elif isinstance(d, DataDecl):
                env.data_blocks[d.name] = AlgolDataBlock(d.name, list(d.values))
            elif isinstance(d, SwitchDecl):
                env.switches[d.name] = list(d.labels)
            elif isinstance(d, ProcDecl):
                env.procs[d.name] = (d, env)

        # Build label -> statement index map for this block
        label_map: Dict[str, int] = {}
        for idx, st in enumerate(block.stmts):
            cur = st
            while isinstance(cur, LabeledStmt):
                label_map[cur.label] = idx
                cur = cur.stmt

        i = 0
        while i < len(block.stmts):
            try:
                self._exec_stmt(block.stmts[i], env)
                i += 1
            except _GotoSignal as g:
                if g.label in label_map:
                    i = label_map[g.label]
                else:
                    raise

    def _exec_stmt(self, stmt: Any, env: Env) -> None:
        self._tick(getattr(stmt, "line", 1))
        if isinstance(stmt, EmptyStmt):
            return
        if isinstance(stmt, LabeledStmt):
            self._exec_stmt(stmt.stmt, env)
            return
        if isinstance(stmt, BlockNode):
            self._exec_block(stmt, env)
            return
        if isinstance(stmt, AssignStmt):
            val = self._eval_expr(stmt.expr, env)
            for tgt in stmt.targets:
                self._assign_target(tgt, val, env)
            return
        if isinstance(stmt, GotoStmt):
            if isinstance(stmt.target, str):
                raise _GotoSignal(stmt.target, stmt.line)
            if isinstance(stmt.target, SubscriptRef):
                sw = env.lookup_switch(stmt.target.name, stmt.line)
                idx = int(round(float(self._eval_expr(stmt.target.indices[0], env))))
                if 1 <= idx <= len(sw):
                    raise _GotoSignal(sw[idx - 1], stmt.line)
                return
            return
        if isinstance(stmt, IfStmt):
            cond = self._eval_expr(stmt.cond, env)
            if not isinstance(cond, bool):
                raise AlgolError("non-boolean expression following \"if\"", stmt.line)
            if cond:
                self._exec_stmt(stmt.then_stmt, env)
            elif stmt.else_stmt is not None:
                self._exec_stmt(stmt.else_stmt, env)
            return
        if isinstance(stmt, ForStmt):
            for elem in stmt.elems:
                if isinstance(elem, ForElemExpr):
                    val = self._eval_expr(elem.expr, env)
                    self._assign_target(stmt.var, val, env)
                    self._exec_stmt(stmt.body, env)
                elif isinstance(elem, ForElemStep):
                    cur = self._eval_expr(elem.start, env)
                    self._assign_target(stmt.var, cur, env)
                    while True:
                        self._tick(stmt.line)
                        step = float(self._eval_expr(elem.step, env))
                        until = float(self._eval_expr(elem.until, env))
                        v = float(self._eval_lvalue(stmt.var, env))
                        if (v - until) * (1.0 if step >= 0 else -1.0) > 1e-12:
                            break
                        self._exec_stmt(stmt.body, env)
                        step = float(self._eval_expr(elem.step, env))
                        v = self._eval_lvalue(stmt.var, env)
                        nxt = v + (int(step) if isinstance(v, int) and step == int(step) else step)
                        self._assign_target(stmt.var, nxt, env)
                elif isinstance(elem, ForElemWhile):
                    while True:
                        self._tick(stmt.line)
                        val = self._eval_expr(elem.expr, env)
                        self._assign_target(stmt.var, val, env)
                        cond = self._eval_expr(elem.cond, env)
                        if not cond:
                            break
                        self._exec_stmt(stmt.body, env)
            return
        if isinstance(stmt, CallStmt):
            self._call_procedure(stmt.name, stmt.args, env, stmt.line, expect_value=False)
            return
        raise AlgolError("trouble", getattr(stmt, "line", 1))

    def _eval_lvalue(self, tgt: Any, env: Env) -> Any:
        if isinstance(tgt, VarRef):
            return env.lookup_var(tgt.name, tgt.line)
        if isinstance(tgt, SubscriptRef):
            arr = env.lookup_array(tgt.name, tgt.line)
            idxs = tuple(int(round(float(self._eval_expr(e, env)))) for e in tgt.indices)
            return arr.get(idxs, tgt.line)
        raise AlgolError("illegal left part variable", tgt.line)

    def _assign_target(self, tgt: Any, val: Any, env: Env) -> None:
        if isinstance(tgt, VarRef):
            env.assign_var(tgt.name, val, tgt.line)
            return
        if isinstance(tgt, SubscriptRef):
            arr = env.lookup_array(tgt.name, tgt.line)
            idxs = tuple(int(round(float(self._eval_expr(e, env)))) for e in tgt.indices)
            arr.set(idxs, val, tgt.line)
            return
        raise AlgolError("illegal left part variable", tgt.line)

    def _call_procedure(
        self,
        name: str,
        args: List[Any],
        env: Env,
        line: int,
        *,
        expect_value: bool,
    ) -> Any:
        # Built-in Dartmouth ALGOL I/O procedures (page 3 of 196409_ALGOL.pdf)
        if name == "PRINT":
            self._builtin_print(args, env)
            return None
        if name == "READATA":
            if len(args) < 2 or not isinstance(args[0], VarRef):
                raise AlgolError("data block name missing", line)
            blk = env.lookup_data(args[0].name, line)
            for tgt in args[1:]:
                if blk.ptr >= len(blk.values):
                    raise AlgolError("out of data", line)
                val = blk.values[blk.ptr]
                blk.ptr += 1
                self._assign_target(tgt, val, env)
            return None
        if name == "INPUT":
            for tgt in args:
                raw = self.input_fn("? ").strip()
                if raw.upper() in ("TRUE", "FALSE"):
                    val: Any = raw.upper() == "TRUE"
                elif "." in raw or "E" in raw.upper() or "$" in raw:
                    val = float(raw.replace("$", "E"))
                else:
                    val = int(raw)
                self._assign_target(tgt, val, env)
            return None

        # Built-in mathematical functions (page 4 of 196409_ALGOL.pdf)
        if name == "RANDOM":
            return random.random()
        if name in ("SIN", "COS", "ARCTAN", "LN", "EXP", "SQRT", "ABS", "SIGN", "ENTIER"):
            if len(args) != 1:
                raise AlgolError("error in procedure call", line)
            x = float(self._eval_expr(args[0], env))
            if name == "SIN":
                return math.sin(x)
            if name == "COS":
                return math.cos(x)
            if name == "ARCTAN":
                return math.atan(x)
            if name == "LN":
                if x <= 0:
                    raise AlgolError(f"ln of {x:g}", line)
                return math.log(x)
            if name == "EXP":
                return math.exp(x)
            if name == "SQRT":
                if x < 0:
                    raise AlgolError(f"sqrt of {x:g}", line)
                return math.sqrt(x)
            if name == "ABS":
                return abs(x)
            if name == "SIGN":
                return 1 if x > 0 else (-1 if x < 0 else 0)
            if name == "ENTIER":
                return int(math.floor(x))

        # User-defined procedure
        found = env.lookup_proc(name)
        if found is None:
            raise AlgolError(f"undefined procedure '{name}'", line)
        decl, def_env = found
        if len(args) != len(decl.params):
            raise AlgolError("error in procedure call", line)

        call_env = Env(def_env)
        if decl.ret_type is not None:
            default = False if decl.ret_type == "BOOLEAN" else (0 if decl.ret_type == "INTEGER" else 0.0)
            call_env.vars[decl.name] = (decl.ret_type, default)

        for pname, aexpr in zip(decl.params, args):
            if pname in decl.value_params:
                val = self._eval_expr(aexpr, env)
                vt = "BOOLEAN" if isinstance(val, bool) else ("INTEGER" if isinstance(val, int) else "REAL")
                call_env.vars[pname] = (vt, val)
            else:
                # Call-by-name / reference (supports arrays, variables, or expressions)
                if isinstance(aexpr, VarRef):
                    # Could be array or variable
                    try:
                        arr = env.lookup_array(aexpr.name, line)
                        call_env.arrays[pname] = arr
                        continue
                    except AlgolError:
                        pass
                    call_env.refs[pname] = RefBinding(
                        getter=lambda e=aexpr, ce=env: self._eval_lvalue(e, ce),
                        setter=lambda v, e=aexpr, ce=env: self._assign_target(e, v, ce),
                    )
                elif isinstance(aexpr, SubscriptRef):
                    call_env.refs[pname] = RefBinding(
                        getter=lambda e=aexpr, ce=env: self._eval_lvalue(e, ce),
                        setter=lambda v, e=aexpr, ce=env: self._assign_target(e, v, ce),
                    )
                else:
                    call_env.refs[pname] = RefBinding(
                        getter=lambda e=aexpr, ce=env: self._eval_expr(e, ce),
                        setter=lambda v: (_ for _ in ()).throw(AlgolError("illegal left part variable", line)),
                    )

        self._exec_stmt(decl.body, call_env)
        if expect_value:
            if decl.ret_type is None:
                raise AlgolError(f"procedure '{name}' returns no value", line)
            return call_env.vars[decl.name][1]
        return None

    def _builtin_print(self, args: List[Any], env: Env) -> None:
        """Dartmouth ALGOL PRINT (page 3 of 196409_ALGOL.pdf):
        - Tabs to next 15-char field unless already at field start or preceded by ""
        - Trailing "" suppresses carriage return
        - Strings wrap to next line if they won't fit on current line
        """
        suppress_cr = False
        suppress_next_tab = False

        for idx, arg in enumerate(args):
            is_last = idx == len(args) - 1
            if isinstance(arg, LitExpr) and isinstance(arg.value, str):
                s = arg.value
                if s == "":
                    if is_last:
                        suppress_cr = True
                    else:
                        suppress_next_tab = True
                    continue
                if self.term.column > 0 and self.term.column + len(s) > self.term.margin:
                    self.term.writeln("")
                self.term.write(s)
                suppress_next_tab = False
                continue

            val = self._eval_expr(arg, env)
            if not suppress_next_tab:
                col = self.term.column
                if col % 15 != 0:
                    nxt = ((col // 15) + 1) * 15
                    if nxt >= self.term.margin:
                        self.term.writeln("")
                    else:
                        self.term.write(" " * (nxt - col))
            suppress_next_tab = False

            if isinstance(val, bool):
                self.term.write(" TRUE " if val else " FALSE ")
            elif isinstance(val, int):
                self.term.write(f" {val} " if val >= 0 else f"{val} ")
            else:
                fv = float(val)
                if abs(fv) < 1e-12:
                    fv = 0.0
                s = f"{fv:.6g}"
                self.term.write(f" {s} " if fv >= 0 else f"{s} ")

        if not suppress_cr:
            self.term.writeln("")

    def _eval_expr(self, expr: Any, env: Env) -> Any:
        if isinstance(expr, LitExpr):
            return expr.value
        if isinstance(expr, VarRef):
            # Could be zero-arg procedure (like RANDOM or user procedure)
            if expr.name == "RANDOM":
                return random.random()
            if env.lookup_proc(expr.name) is not None and expr.name not in env.vars and expr.name not in env.refs:
                return self._call_procedure(expr.name, [], env, expr.line, expect_value=True)
            return env.lookup_var(expr.name, expr.line)
        if isinstance(expr, SubscriptRef):
            arr = env.lookup_array(expr.name, expr.line)
            idxs = tuple(int(round(float(self._eval_expr(e, env)))) for e in expr.indices)
            return arr.get(idxs, expr.line)
        if isinstance(expr, CallExpr):
            return self._call_procedure(expr.name, expr.args, env, expr.line, expect_value=True)
        if isinstance(expr, CondExpr):
            c = self._eval_expr(expr.cond, env)
            if not isinstance(c, bool):
                raise AlgolError("non-boolean expression following \"if\"", expr.line)
            return self._eval_expr(expr.then_expr if c else expr.else_expr, env)
        if isinstance(expr, UnaryExpr):
            v = self._eval_expr(expr.operand, env)
            if expr.op == "NOT":
                return not bool(v)
            if expr.op == "-":
                return -v
            return +v
        if isinstance(expr, BinExpr):
            l = self._eval_expr(expr.left, env)
            r = self._eval_expr(expr.right, env)
            op = expr.op
            if op == "AND":
                return bool(l) and bool(r)
            if op == "OR":
                return bool(l) or bool(r)
            if op == "IMPLY":
                return (not bool(l)) or bool(r)
            if op == "EQUIV":
                return bool(l) == bool(r)
            if op == "=":
                return l == r
            if op == "/=":
                return l != r
            if op == "<":
                return l < r
            if op == "<=":
                return l <= r
            if op == ">":
                return l > r
            if op == ">=":
                return l >= r
            if op == "+":
                return l + r
            if op == "-":
                return l - r
            if op == "*":
                return l * r
            if op == "/":
                if float(r) == 0.0:
                    raise AlgolError("division by zero", expr.line)
                return float(l) / float(r)
            if op == "\\":
                # ALGOL 60 integer division ÷ (truncating toward zero)
                ri = int(r)
                if ri == 0:
                    raise AlgolError("division by zero", expr.line)
                return int(int(l) / ri)
            if op == "^":
                try:
                    if isinstance(l, int) and isinstance(r, int) and r >= 0:
                        return int(l ** r)
                    if float(l) < 0 and float(r) != int(float(r)):
                        raise AlgolError(f"{l}^{r}", expr.line)
                    return float(l) ** float(r)
                except AlgolError:
                    raise
                except Exception:
                    raise AlgolError(f"{l}^{r}", expr.line)
        raise AlgolError("trouble", getattr(expr, "line", 1))
