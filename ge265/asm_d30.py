"""Datanet-30 18-bit General Assembly Program (GAP) Assembler.

Assembles the 1965 Dartmouth Time-Sharing System Datanet-30 Executive
(``ge265/src1965/D30Exec.txt``) into an 18-bit core image (16K words,
00000-37777 octal) following GE Datanet-30 Reference Manual CPB-302.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from .bcd import ASCII_TO_BCD, BCD_SPACE

MASK18 = 0o777777
MASK14 = 0o37777
MASK10 = 0o1777
MASK9 = 0o777
MASK7 = 0o177

# ---------------------------------------------------------------------------
# Datanet-30 6-bit Memory-Addressing Opcodes (bits 18-13 -> << 12)
# ---------------------------------------------------------------------------

MEM_OPS: Dict[str, int] = {
    # Branch (10-17)
    "BRU": 0o10, "BRS": 0o11, "BZE": 0o12, "BNZ": 0o13,
    "BPL": 0o14, "BMI": 0o15, "BEV": 0o16, "BOD": 0o17,
    # Special Load (20-26)
    "LDC": 0o20, "LDD": 0o21, "LDZ": 0o22, "LDQ": 0o23,
    "LDT": 0o25, "LDF": 0o26,
    # Special Store / RMW (30-37)
    "STC": 0o30, "STD": 0o31, "STZ": 0o32, "CMM": 0o33,
    "ADO": 0o34, "SBO": 0o35, "STF": 0o36, "AMD": 0o37,
    # A-Register Load / ALU (40-46)
    "LDA": 0o40, "CMA": 0o41, "AMA": 0o42, "NMA": 0o43,
    "RMA": 0o44, "XMA": 0o45, "AAZ": 0o46,
    # A-Register Store / RMW (50-57)
    "STA": 0o50, "CAM": 0o51, "AAM": 0o52, "NAM": 0o53,
    "RAM": 0o54, "XAM": 0o55, "NAZ": 0o56, "XAZ": 0o57,
    # B-Register Load / ALU (60-66)
    "LDB": 0o60, "CMB": 0o61, "AMB": 0o62, "NMB": 0o63,
    "RMB": 0o64, "XMB": 0o65, "ABZ": 0o66,
    # B-Register Store / RMW (70-77)
    "STB": 0o70, "CBM": 0o71, "ABM": 0o72, "NBM": 0o73,
    "RBM": 0o74, "XBM": 0o75, "NBZ": 0o76, "XBZ": 0o77,
}

# C-Register Immediate Opcodes (bits 18-10, 7-bit immediate in bits 7-1)
CREG_OPS: Dict[str, int] = {
    "AIC": 0o010000,
    "PIC": 0o011000,
    "NCZ": 0o012000,
    "XCZ": 0o014000,
}

# Internal/External Status & Function Drivers (bits 18-11, 10-bit line mask in bits 10-1)
FUNC_OPS: Dict[str, int] = {
    "NIS": 0o020000,
    "NES": 0o022000,
    "DIF": 0o024000,
    "DEF": 0o026000,
}

# Register Transfer Opcodes (bits 18-11, 10-bit FROM/TO mask in bits 10-1)
REG_OPS: Dict[str, int] = {
    "SL1": 0o040000, "SR1": 0o042000, "SL6": 0o044000, "SR6": 0o046000,
    "CL1": 0o050000, "CR1": 0o052000, "CL6": 0o054000, "CR6": 0o056000,
    "TRA": 0o060000, "TRC": 0o062000, "BCO": 0o064000, "BC1": 0o066000,
    "SLS": 0o070000, "SRS": 0o072000,
}

FROM_BITS: Dict[str, int] = {
    "A": 1 << 9,  # bit 10
    "B": 1 << 8,  # bit 9
    "C": 1 << 7,  # bit 8
    "Q": 1 << 6,  # bit 7
    "R": 1 << 5,  # bit 6
    "S": 1 << 4,  # bit 5
    "0": 0,
}

TO_BITS: Dict[str, int] = {
    "A": 1 << 3,  # bit 4
    "B": 1 << 2,  # bit 3
    "C": 1 << 1,  # bit 2
    "T": 1 << 0,  # bit 1
    "Z": 0,
}

# Indirect Pointer Pseudo-Ops (bits 18-16 = index register, bits 14-1 = address)
IND_OPS: Dict[str, int] = {
    "IND": 0o000000,
    "INA": 0o100000,
    "INB": 0o200000,
    "INC": 0o300000,
}

# Listing / No-emit pseudo-ops
NOOP_PSEUDOS = {"REM", "STL", "TTL", "EJT", "SPC", "TCD"}


@dataclass
class D30AsmLine:
    lineno: int
    raw: str
    label: Optional[str]
    op: str
    arg: str
    addr: int = 0


@dataclass
class D30AsmResult:
    memory: Dict[int, int] = field(default_factory=dict)
    symbols: Dict[str, int] = field(default_factory=dict)
    entry: int = 0
    errors: List[str] = field(default_factory=list)


def _encode_reg_operand(arg: str) -> int:
    """Encode FROM,TO register transfer operand (stripping GAP '&' markers)."""
    cleaned = arg.replace("&", "").replace(" ", "").upper()
    if "," in cleaned:
        frm, to = cleaned.split(",", 1)
    else:
        frm, to = cleaned, "Z"
    bits = 0
    for ch in frm:
        if ch not in FROM_BITS:
            raise ValueError(f"invalid FROM register {ch!r} in {arg!r}")
        bits |= FROM_BITS[ch]
    for ch in to:
        if ch not in TO_BITS:
            raise ValueError(f"invalid TO register {ch!r} in {arg!r}")
        bits |= TO_BITS[ch]
    return bits


def _encode_func_operand(arg: str) -> int:
    """Encode NIS/NES/DIF/DEF digit string: digit 1..9 -> bit (d-1), digit 0 -> bit 9."""
    s = arg.strip()
    if not s:
        return 0
    mask = 0
    for ch in s:
        if ch == "0":
            mask |= 1 << 9
        elif "1" <= ch <= "9":
            mask |= 1 << (ord(ch) - ord("1"))
        else:
            raise ValueError(f"invalid function line {ch!r} in {arg!r}")
    return mask


def _encode_alf_d30(raw_arg: str) -> int:
    """Encode Datanet-30 ALF operand (3 DTSS 6-bit BCD chars, '&,' -> ',')."""
    # Unescape GAP literal comma escape '&,' -> ','
    s = raw_arg.replace("&,", ",")
    s = (s.upper() + "   ")[:3]
    c0 = ASCII_TO_BCD.get(s[0], BCD_SPACE)
    c1 = ASCII_TO_BCD.get(s[1], BCD_SPACE)
    c2 = ASCII_TO_BCD.get(s[2], BCD_SPACE)
    return (c0 << 12) | (c1 << 6) | c2


def _u18(val: int) -> int:
    return val & MASK18


class Datanet30Assembler:
    """Two-pass assembler for Datanet-30 18-bit GAP source code."""

    def assemble(self, text: str, filename: str = "D30Exec.txt") -> D30AsmResult:
        parsed = self._parse_lines(text)
        symbols: Dict[str, int] = {}
        errors: List[str] = []

        # ---- Pass 1: assign addresses and collect symbol definitions ----
        loc = 0
        for item in parsed:
            op = item.op
            if op in NOOP_PSEUDOS or op == "END":
                item.addr = loc
                continue

            if op == "ORG":
                val = self._eval_expr(item.arg, symbols, loc, base=10)
                loc = val & MASK14
                item.addr = loc
                if item.label:
                    symbols[item.label] = loc
                continue

            if op == "LOC":
                val = self._eval_expr(item.arg, symbols, loc, base=8)
                loc = val & MASK14
                item.addr = loc
                if item.label:
                    symbols[item.label] = loc
                continue

            if op == "EQU":
                val = self._eval_expr(item.arg, symbols, loc, base=10)
                if item.label:
                    symbols[item.label] = val & MASK18
                item.addr = loc
                continue

            if op == "EQO":
                val = self._eval_expr(item.arg, symbols, loc, base=8)
                if item.label:
                    symbols[item.label] = val & MASK18
                item.addr = loc
                continue

            if op == "DDC":
                # Datanet-30 LDD/STD/AMD require even alignment for DDC!
                if loc & 1:
                    loc = (loc + 1) & MASK14
                item.addr = loc
                if item.label:
                    symbols[item.label] = loc
                loc = (loc + 2) & MASK14
                continue

            item.addr = loc
            if item.label:
                symbols[item.label] = loc

            if op == "BSS":
                cnt = self._eval_expr(item.arg, symbols, loc, base=10)
                loc = (loc + cnt) & MASK14
            elif op in ("SL3", "SR3"):
                loc = (loc + 3) & MASK14
            elif op in ("SLD", "SRD"):
                cnt = self._eval_expr(item.arg, symbols, loc, base=10)
                loc = (loc + 2 * cnt) & MASK14
            else:
                loc = (loc + 1) & MASK14

        # ---- Pass 2: emit 18-bit words ----
        memory: Dict[int, int] = {}
        entry = 0

        for item in parsed:
            op = item.op
            addr = item.addr
            if op in NOOP_PSEUDOS or op in ("ORG", "LOC", "EQU", "EQO", "BSS"):
                continue

            if op == "END":
                if item.arg.strip():
                    try:
                        entry = self._eval_expr(item.arg, symbols, addr, base=10) & MASK14
                    except Exception as exc:
                        errors.append(f"{filename}:{item.lineno}: END {item.arg} -> {exc}")
                continue

            try:
                words = self._emit(item, symbols)
            except Exception as exc:
                errors.append(
                    f"{filename}:{item.lineno} ({addr:05o}): {op} {item.arg} -> {exc}"
                )
                continue

            for offset, w in enumerate(words):
                memory[(addr + offset) & MASK14] = w & MASK18

        return D30AsmResult(memory=memory, symbols=symbols, entry=entry, errors=errors)

    def _parse_lines(self, text: str) -> List[D30AsmLine]:
        result: List[D30AsmLine] = []
        for lineno, raw in enumerate(text.splitlines(), 1):
            stripped = raw.strip()
            if not stripped or stripped.startswith(("!", "*")):
                continue

            # Split off '!' comment while keeping ALF text intact
            code = raw.split("!", 1)[0].rstrip("\r\n")
            if not code.strip():
                continue

            label: Optional[str] = None
            rest = code
            # Check for label followed by ':' (making sure ':' isn't inside ALF argument)
            # In D30Exec, label is at column 0: `LABEL:OP\tARG`
            m_lbl = re.match(r"^([A-Za-z0-9$_.#@]+):(.*)$", code)
            if m_lbl:
                label = m_lbl.group(1).upper()
                rest = m_lbl.group(2)

            rest_l = rest.lstrip(" \t")
            if not rest_l:
                continue

            m_op = re.match(r"^([A-Za-z0-9]+)(?:([ \t])(.*))?$", rest_l)
            if not m_op:
                continue
            op = m_op.group(1).upper()
            arg_raw = m_op.group(3) if m_op.group(3) is not None else ""

            if op == "ALF":
                # Preserve significant leading/internal spaces in ALF operand!
                arg = arg_raw
            else:
                arg = arg_raw.strip()

            result.append(D30AsmLine(lineno=lineno, raw=raw, label=label, op=op, arg=arg))
        return result

    def _eval_expr(self, expr: str, symbols: Dict[str, int], loc: int, base: int = 10) -> int:
        s = expr.strip()
        if not s:
            return 0
        # Tokenize into + / - terms
        tokens = re.findall(r"[+-]?[^+-]+", s.replace(" ", ""))
        total = 0
        for tok in tokens:
            sign = 1
            if tok.startswith("+"):
                tok = tok[1:]
            elif tok.startswith("-"):
                sign = -1
                tok = tok[1:]
            if not tok:
                continue
            if tok == "*":
                val = loc
            elif tok.isdigit():
                val = int(tok, base)
            else:
                key = tok.upper()
                if key not in symbols:
                    raise KeyError(f"undefined symbol {key!r}")
                val = symbols[key]
            total += sign * val
        return total

    def _emit(self, item: D30AsmLine, symbols: Dict[str, int]) -> List[int]:
        op = item.op
        arg = item.arg
        addr = item.addr

        # Data pseudo-ops
        if op == "OCT":
            s = arg.strip()
            if s.startswith("-"):
                # Datanet-30 GAP OCT -xxx sets bit 18 (sign-magnitude: 0o400000 | xxx)
                mag = self._eval_expr(s[1:], symbols, addr, base=8)
                return [0o400000 | (mag & 0o377777)]
            val = self._eval_expr(s, symbols, addr, base=8)
            return [_u18(val)]
        if op == "DEC":
            val = self._eval_expr(arg, symbols, addr, base=10)
            return [_u18(val)]
        if op == "DDC":
            val = self._eval_expr(arg, symbols, addr, base=10)
            v36 = val & ((1 << 36) - 1)
            return [(v36 >> 18) & MASK18, v36 & MASK18]
        if op == "ALF":
            return [_encode_alf_d30(arg)]

        # Indirect address pointers
        if op in IND_OPS:
            target = self._eval_expr(arg, symbols, addr, base=10) & MASK14
            return [IND_OPS[op] | target]

        # Special fixed / immediate ops
        if op == "HLT":
            val = self._eval_expr(arg, symbols, addr, base=8) if arg else 0
            return [val & MASK10]
        if op == "SEL":
            return [0o024100]  # DIF 7
        if op == "SCN":
            val = self._eval_expr(arg, symbols, addr, base=10) if arg else 1
            return [0o030000 | (val & MASK7)]
        if op == "CSR":
            val = self._eval_expr(arg, symbols, addr, base=10) if arg else 0
            return [0o032000 | (val & MASK7)]

        # C-register immediate ops (AIC, PIC, NCZ, XCZ)
        if op in CREG_OPS:
            val = self._eval_expr(arg, symbols, addr, base=10)
            return [CREG_OPS[op] | (val & MASK7)]

        # Status / Function drivers (NIS, NES, DIF, DEF)
        if op in FUNC_OPS:
            return [FUNC_OPS[op] | _encode_func_operand(arg)]

        # Register transfers
        if op in REG_OPS:
            return [REG_OPS[op] | _encode_reg_operand(arg)]

        # Multi-word shift macros
        if op in ("SL3", "SR3"):
            base_op = REG_OPS["SL1"] if op == "SL3" else REG_OPS["SR1"]
            cleaned = arg.replace("&", "").replace(" ", "").upper()
            frm, to = cleaned.split(",", 1) if "," in cleaned else (cleaned, "Z")
            w1 = base_op | _encode_reg_operand(f"{frm},{to}")
            w2 = base_op | _encode_reg_operand(f"{to},{to}")
            return [w1, w2, w2]

        if op == "SLD":
            cnt = self._eval_expr(arg, symbols, addr, base=10)
            # SLS A,A (071010) + SL1 B,B (040404) repeated cnt times
            w_sls = REG_OPS["SLS"] | _encode_reg_operand("A,A")
            w_sl1 = REG_OPS["SL1"] | _encode_reg_operand("B,B")
            out: List[int] = []
            for _ in range(cnt):
                out.extend([w_sls, w_sl1])
            return out

        if op == "SRD":
            cnt = self._eval_expr(arg, symbols, addr, base=10)
            # SRS B,B (072404) + SR1 A,A (043010) repeated cnt times
            w_srs = REG_OPS["SRS"] | _encode_reg_operand("B,B")
            w_sr1 = REG_OPS["SR1"] | _encode_reg_operand("A,A")
            out = []
            for _ in range(cnt):
                out.extend([w_srs, w_sr1])
            return out

        # Memory-addressing instructions
        if op in MEM_OPS:
            return [self._encode_mem_op(op, arg, addr, symbols)]

        raise ValueError(f"unknown opcode {op!r}")

    def _encode_mem_op(self, op: str, arg: str, addr: int, symbols: Dict[str, int]) -> int:
        opc = MEM_OPS[op]
        indirect = False
        s = arg.strip()
        # Indirect addressing: ',X' or trailing ','
        if s.upper().endswith(",X"):
            indirect = True
            s = s[:-2].strip()
        elif s.endswith(","):
            indirect = True
            s = s[:-1].strip()

        is_channel_table = s.startswith("$")
        target = self._eval_expr(s, symbols, addr, base=10) & MASK14

        if is_channel_table:
            if target & 0o17:
                raise ValueError(f"channel table {s!r} at {target:05o} not multiple of 16")
            if target >= 0o20000:
                raise ValueError(f"channel table {s!r} at {target:05o} >= 8192")
            mode = 0o3
            partial = (target >> 4) & MASK9
        else:
            # Effective P during address calculation is (addr + 1)
            next_p = (addr + 1) & MASK14
            cur_bank = next_p & 0o36000  # 1024-word program bank
            if (target & 0o36000) == cur_bank:
                # Same 1024-word program bank: mode 0 (first 512) or mode 1 (second 512)
                mode = 0o1 if (target & 0o1000) else 0o0
                partial = target & MASK9
            elif target < 0o1000:
                # Common Data Bank (00000-00777)
                mode = 0o2
                partial = target & MASK9
            else:
                raise ValueError(
                    f"target {s!r} ({target:05o}) outside bank {cur_bank:05o} and common bank"
                )

        if indirect:
            mode |= 0o4

        return (opc << 12) | (mode << 9) | partial
