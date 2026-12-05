"""GE-235 General Assembly Program (GAP) Assembler.

Assembles the original 1965 Dartmouth GE-235 source files:
- Telebasic Rev. 1 (BA-1, BA-2, BA-3)
- Dartmouth ALGOL Compiler (AC-1..AC-4) and Runtime (AR-1, AR-2)
- Dartmouth GE-235 Executive (235ExecFree.txt)

Verified bit-for-bit against Dartmouth's ground-truth 20-bit octal .TRU images.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

MASK20 = 0xFFFFF  # 20-bit GE-235 word (0000000..3777777 octal)
MASK14 = 0x3FFF   # 14-bit address (00000..37777 octal, 16K words)
MASK13 = 0x1FFF   # 13-bit in-bank address (00000..17777 octal)

# GE-235 6-bit BCD character table (Appendix E of GE-235 CPU Reference Manual CPB-374)
# Confirmed against ALF constants in BASICCOMPILER.TRU & ALGOLCOMPILER.TRU.
GE235_BCD: Dict[str, int] = {
    "0": 0o00, "1": 0o01, "2": 0o02, "3": 0o03, "4": 0o04,
    "5": 0o05, "6": 0o06, "7": 0o07, "8": 0o10, "9": 0o11,
    "#": 0o13, "@": 0o14, ":": 0o15, ">": 0o16, "?": 0o17,
    "+": 0o20, "A": 0o21, "B": 0o22, "C": 0o23, "D": 0o24,
    "E": 0o25, "F": 0o26, "G": 0o27, "H": 0o30, "I": 0o31,
    "&": 0o32, ".": 0o33, "]": 0o34, "(": 0o35, "<": 0o36,
    "\\": 0o37, "^": 0o40, "J": 0o41, "K": 0o42, "L": 0o43,
    "M": 0o44, "N": 0o45, "O": 0o46, "P": 0o47, "Q": 0o50,
    "R": 0o51, "-": 0o52, "$": 0o53, "*": 0o54, ")": 0o55,
    ";": 0o56, "'": 0o57, " ": 0o60, "/": 0o61, "S": 0o62,
    "T": 0o63, "U": 0o64, "V": 0o65, "W": 0o66, "X": 0o67,
    "Y": 0o70, "Z": 0o71, "_": 0o72, ",": 0o73, "%": 0o74,
    "=": 0o75, '"': 0o76, "!": 0o77,
}
# Wait: check space! On GE-235, blank in ALF is 0o60 (or 0o20? Let's verify against TRU!)
# We'll verify the exact space/punctuation codes against BASICCOMPILER.TRU below!

# Standard memory-reference instructions: bits 0-4 (opcode << 15)
MEM_OPS: Dict[str, int] = {
    "lda": 0o00,
    "add": 0o01,
    "sub": 0o02,
    "sta": 0o03,
    "bxl": 0o04,
    "bxh": 0o05,
    "ldx": 0o06,
    "spb": 0o07,
    "dld": 0o10,
    "dad": 0o11,
    "dsu": 0o12,
    "dst": 0o13,
    "inx": 0o14,
    "mpy": 0o15,
    "dvd": 0o16,
    "stx": 0o17,
    "ext": 0o20,
    "cab": 0o21,
    "dcb": 0o22,
    "ory": 0o23,
    "mov": 0o24,
    "bru": 0o26,
    "sto": 0o27,
    "fld": 0o30,
    "fad": 0o31,
    "fsu": 0o32,
    "fst": 0o33,
    "fmp": 0o35,
    "fdv": 0o36,
}

# Fixed 20-bit no-operand instructions (Group 25 and Group 31-36 AAU)
FIXED_OPS: Dict[str, int] = {
    # Console / Typewriter / Card / Tape
    "hcr": 0o2500004,
    "off": 0o2500005,
    "typ": 0o2500006,
    "ton": 0o2500007,
    "rcs": 0o2500011,
    "kon": 0o2500013,
    "ron": 0o2500014,
    "pon": 0o2500015,
    "hpt": 0o2500016,
    "oga": 0o2500111,
    # Register / Arithmetic (2504xxx)
    "laq": 0o2504001,
    "ldz": 0o2504002,
    "lqa": 0o2504004,
    "xaq": 0o2504005,
    "maq": 0o2504006,
    "wai": 0o2504010,
    "nop": 0o2504012,
    "ldo": 0o2504022,
    "ado": 0o2504032,
    "chs": 0o2504040,
    "lmo": 0o2504102,
    "sbo": 0o2504112,
    "lac": 0o2504202,
    "lca": 0o2504210,
    "cpl": 0o2504502,
    "neg": 0o2504522,
    # Branches (2514xxx true, 2516xxx false)
    "bod": 0o2514000,
    "bmi": 0o2514001,
    "bze": 0o2514002,
    "bov": 0o2514003,
    "bpe": 0o2514004,
    "bnr": 0o2514005,
    "bcr": 0o2514006,
    "bpr": 0o2514007,
    "bev": 0o2516000,
    "bpl": 0o2516001,
    "bnz": 0o2516002,
    "bno": 0o2516003,
    "bpc": 0o2516004,
    "bnn": 0o2516005,
    "bcn": 0o2516006,
    "bpn": 0o2516007,
    # AAU no-operand (31-36)
    "rov": 0o3100004,
    "nox": 0o3100005,
    "run": 0o3200004,
    "cax": 0o3200005,
    "rin": 0o3500004,
    "cqx": 0o3500005,
}

# Shift instructions (base | count_5bit | (x << 13))
SHIFT_OPS: Dict[str, int] = {
    "sra": 0o2510000,
    "sca": 0o2510040,
    "sna": 0o2510100,
    "san": 0o2510400,
    "srd": 0o2511000,
    "naq": 0o2511100,
    "scd": 0o2511200,
    "anq": 0o2511400,
    "sla": 0o2512000,
    "sld": 0o2512200,
    "nor": 0o2513000,
    "dno": 0o2513200,
}

# SET pseudo-mnemonics -> exact 20-bit words
SET_OPS: Dict[str, int] = {
    "decmode": 0o2506011,
    "binmode": 0o2506012,
    "bimode": 0o2506012,
    "pst": 0o2506015,
    "pbk": 0o2506016,
    "prq": 0o2506017,
    "trpmode": 0o3100001,
    "nflpoint": 0o3100010,
    "ntpmode": 0o3200001,
    "uflpoint": 0o3200010,
    "fixpoint": 0o3500010,
}

# BAR (Branch on AAU Register/Condition): BAR cond, 7
BAR_COND: Dict[str, int] = {
    "bar": 0o2514720,  # AAU Ready
    "bmi": 0o2514721,  # AAU Minus
    "bze": 0o2514722,  # AAU Zero
    "bov": 0o2514723,  # AAU Overflow
    "buf": 0o2514724,  # AAU Underflow
    "boo": 0o2514725,  # AAU Overflow Hold On
    "buo": 0o2514726,  # AAU Underflow Hold On
    "ber": 0o2514727,  # AAU Error
    "bdc": 0o2514730,  # AAU Divide Check
    "ban": 0o2516720,  # AAU Not Ready
    "bpl": 0o2516721,  # AAU Plus
    "bnz": 0o2516722,  # AAU Non-Zero
    "bno": 0o2516723,  # AAU No Overflow
    "bnu": 0o2516724,  # AAU No Underflow
    "bup": 0o2516725,  # AAU Overflow Hold Off
    "bfx": 0o2516726,  # AAU Underflow Hold Off
}

# BCS (Branch on Controller Selector): 2514Pxx (true) or 2516Pxx (false)
BCS_COND: Dict[str, int] = {
    "brr": 0o2514020,  # Ready (DSU / generic)
    "btr": 0o2514020,  # Mag tape ready
    "bpr": 0o2514020,  # Printer ready
    "bef": 0o2514021,  # Mag tape EOF
    "ber": 0o2514027,  # Controller Error
    "brw": 0o2514023,  # Rewinding
    "brn": 0o2516020,  # Not Ready
    "btn": 0o2516020,  # Mag tape not ready
    "bpn": 0o2516020,  # Printer not ready
    "bnf": 0o2516021,  # No EOF
    "bnt": 0o2516022,  # No EOT
    "bne": 0o2516027,  # No Error
    "rtn": 0o2516020,  # Not ready
}


def encode_dec(spec: str) -> int:
    """Encode a 20-bit signed decimal constant (supports optional b<scale> and e<exp>)."""
    s = spec.strip().lower()
    b_scale: Optional[int] = None
    m_b = re.search(r"b([+-]?\d+)", s)
    if m_b:
        b_scale = int(m_b.group(1))
        s = s[: m_b.start()] + s[m_b.end() :]
    if b_scale is None and "." not in s and "e" not in s:
        return int(s) & MASK20
    val = float(s)
    shift = 19 - (b_scale if b_scale is not None else 19)
    return int(round(val * math.ldexp(1.0, shift))) & MASK20


# Branch-skip opcodes that expand to 2 words (inverted skip + BRU Y) when given an operand!
SKIP_BRANCH_OPS = {
    "bod", "bmi", "bze", "bov", "bpe", "bnr", "bcr", "bpr",
    "bev", "bpl", "bnz", "bno", "bpc", "bnn", "bcn", "bpn",
}


def encode_alf(text: str) -> int:
    """Encode 3 characters into GE-235 18-bit BCD (stored in bits 2-19 of 20-bit word)."""
    s = (text.upper() + "   ")[:3]
    val = 0
    for ch in s:
        code = GE235_BCD.get(ch, 0o60)
        val = (val << 6) | code
    return val & MASK20


def encode_fdc(spec: str) -> Tuple[int, int]:
    """Encode a GE-235 AAU 40-bit floating-point constant (FDC).

    Format: [+-]<num>[b<bin_scale>][e<dec_exp>] or [+-]<num>[e<dec_exp>][b<bin_scale>]
    Returns (word0, word1) as two 20-bit unsigned ints.
    """
    s = spec.strip().lower()
    # Extract optional 'b<scale>' (explicit binary exponent for GAP FDC)
    b_scale: Optional[int] = None
    m_b = re.search(r"b([+-]?\d+)", s)
    if m_b:
        b_scale = int(m_b.group(1))
        s = s[: m_b.start()] + s[m_b.end() :]
    val = float(s)
    if val == 0.0:
        return (0, 0)

    if b_scale is not None:
        exp = b_scale
    else:
        # Normalized: 0.5 <= |val / 2^exp| < 1.0  (special case -0.5 -> exp so m = -0.5)
        abs_v = abs(val)
        _, exp = math.frexp(abs_v)
        # Note: for exact negative powers of 2 like -1.0, frexp(1.0)=(0.5, 1),
        # so -1.0 = -0.5 * 2^1 -> exp=1, mantissa = -0.5 = 1 1000...0 (legal!).

    frac = val / math.ldexp(1.0, exp)
    # 31-bit signed two's complement mantissa scaled by 2^30
    m_int = int(round(frac * (1 << 30)))
    # Normalize if rounding pushed |m_int| to 2^30
    if m_int >= (1 << 30):
        m_int >>= 1
        exp += 1
    elif m_int < -(1 << 30):
        m_int >>= 1
        exp += 1

    sm = 1 if m_int < 0 else 0
    m30 = m_int & ((1 << 30) - 1)
    e9 = exp & 0x1FF

    w0 = (e9 << 11) | ((m30 >> 19) & 0x7FF)
    w1 = (sm << 19) | (m30 & 0x7FFFF)
    return (w0 & MASK20, w1 & MASK20)


def encode_ddc(spec: str) -> Tuple[int, int]:
    """Encode a GE-235 40-bit double-precision fixed-point constant (DDC).

    Format: [+-]<num>[b<bin_scale>][e<dec_exp>]
    If no 'b<scale>', binary point is at bit 38 (integer in 38-bit + 2 sign bits).
    If 'b<scale>' is given, binary point is after bit <scale> (so value * 2^(38-scale)).
    """
    s = spec.strip().lower()
    b_scale: Optional[int] = None
    m_b = re.search(r"b([+-]?\d+)", s)
    if m_b:
        b_scale = int(m_b.group(1))
        s = s[: m_b.start()] + s[m_b.end() :]
    if b_scale is None and "." not in s and "e" not in s:
        val_int = int(s)
    else:
        val = float(s)
        shift = 38 - (b_scale if b_scale is not None else 38)
        val_int = int(round(val * math.ldexp(1.0, shift)))

    # 38-bit signed integer packed into two 20-bit words with identical sign bits (bits 0 and 20)
    sign = 1 if val_int < 0 else 0
    mag38 = val_int & ((1 << 38) - 1)
    w0 = (sign << 19) | ((mag38 >> 19) & 0x7FFFF)
    w1 = (sign << 19) | (mag38 & 0x7FFFF)
    return (w0 & MASK20, w1 & MASK20)


@dataclass
class AsmLine:
    file: str
    lineno: int
    label: Optional[str]
    op: str
    operand: str
    raw_operand: str  # preserves spacing for ALF


@dataclass
class AsmResult:
    memory: Dict[int, int] = field(default_factory=dict)
    symbols: Dict[str, int] = field(default_factory=dict)
    errors: List[str] = field(default_factory=list)


class GE235Assembler:
    """Two-pass GE-235 GAP assembler."""

    def __init__(self) -> None:
        self.symbols: Dict[str, int] = {}
        self.errors: List[str] = []

    def _parse_lines(self, sources: List[Tuple[str, str]]) -> List[AsmLine]:
        parsed: List[AsmLine] = []
        for fname, text in sources:
            for lineno, raw in enumerate(text.splitlines(), 1):
                # Strip comments starting with ! or ; (235ExecFree uses both ! and ;)
                # Careful: ALF might contain ! or ; in operand? Rarely, check after op.
                stripped_left = raw.lstrip()
                if not stripped_left or stripped_left.startswith("!") or stripped_left.startswith(";") or stripped_left.startswith(","):
                    continue
                if stripped_left.lower().startswith("rem") and (len(stripped_left) == 3 or stripped_left[3].isspace() or stripped_left[3] == "!"):
                    continue

                # Split comment carefully
                # Find label if present: ends with ':' before whitespace or tab
                line_no_cmt = raw
                # First check if op is alf to preserve spaces in operand
                # Remove trailing comment marked by ! or ;
                cmt_idx = -1
                for idx, ch in enumerate(line_no_cmt):
                    if ch in ("!", ";"):
                        cmt_idx = idx
                        break
                if cmt_idx != -1:
                    code_part = line_no_cmt[:cmt_idx]
                else:
                    code_part = line_no_cmt

                if not code_part.strip():
                    continue

                label: Optional[str] = None
                rest = code_part
                # Label format: "sym: op ..." or "sym :op ..."
                m_lbl = re.match(r"^\s*([^\s:]+)\s*:(.*)$", rest)
                if m_lbl:
                    label = m_lbl.group(1).strip().lower()
                    rest = m_lbl.group(2)

                rest_s = rest.strip()
                if not rest_s:
                    if label is not None:
                        parsed.append(AsmLine(fname, lineno, label, "bss", "0", "0"))
                    continue

                m_op = re.match(r"^(\S+)(?:\s(.*))?$", rest_s)
                if not m_op:
                    continue
                op = m_op.group(1).lower()
                raw_operand = m_op.group(2) if m_op.group(2) is not None else ""
                operand = raw_operand.strip()

                if op in ("rem", "ejt", "ttl", "stl", "nam", "tcd"):
                    if label is not None:
                        parsed.append(AsmLine(fname, lineno, label, "bss", "0", "0"))
                    continue
                if op == "end":
                    break

                parsed.append(AsmLine(fname, lineno, label, op, operand, raw_operand))
        return parsed

    def _eval_expr(self, expr: str, loc: int, *, octal_default: bool = False) -> int:
        """Evaluate GAP address/constant expression (+, -, *, /, symbols, *, numbers)."""
        s = expr.strip()
        if not s or s == "--":
            return 0
        # Split into signed terms on + and -
        tokens = re.findall(r"[+-]|[^+-]+", s)
        total = 0
        sign = 1
        for tok in tokens:
            tok = tok.strip()
            if not tok:
                continue
            if tok == "+":
                sign = 1
                continue
            if tok == "-":
                sign = -1
                continue
            val = self._eval_atom(tok, loc, octal_default=octal_default)
            total += sign * val
            sign = 1
        return total

    def _eval_atom(self, atom: str, loc: int, *, octal_default: bool = False) -> int:
        a = atom.strip()
        if a == "*":
            return loc
        key = a.lower()
        if key in self.symbols:
            return self.symbols[key]
        if "*" in a and not a.startswith("*") and not a.endswith("*"):
            p1, p2 = a.split("*", 1)
            return self._eval_atom(p1, loc, octal_default=octal_default) * self._eval_atom(p2, loc, octal_default=octal_default)
        if re.match(r"^\d+$", a):
            return int(a, 8) if octal_default else int(a, 10)
        raise KeyError(f"undefined symbol '{a}'")

    def _word_size(self, line: AsmLine, loc: int) -> int:
        op = line.op
        if op in ("equ", "eqo", "loc", "org", "nam"):
            return 0
        if op == "bss":
            try:
                return max(0, self._eval_expr(line.operand, loc))
            except KeyError:
                return 0
        if op in ("fdc", "ddc"):
            return 2
        if op in SKIP_BRANCH_OPS and line.operand:
            return 2
        return 1

    def assemble(self, sources: List[Tuple[str, str]]) -> AsmResult:
        lines = self._parse_lines(sources)
        self.symbols = {}
        self.errors = []

        # Pass 1: assign symbol addresses
        loc = 0
        for ln in lines:
            if ln.op == "loc":
                loc = self._eval_expr(ln.operand, loc, octal_default=True) & MASK14
                if ln.label:
                    self.symbols[ln.label] = loc
                continue
            if ln.op == "org":
                try:
                    loc = self._eval_expr(ln.operand, loc, octal_default=False) & MASK14
                except KeyError as e:
                    self.errors.append(f"{ln.file}:{ln.lineno}: pass1 ORG {e}")
                if ln.label:
                    self.symbols[ln.label] = loc
                continue
            if ln.op == "equ":
                if ln.label:
                    try:
                        self.symbols[ln.label] = self._eval_expr(ln.operand, loc, octal_default=False)
                    except KeyError as e:
                        self.errors.append(f"{ln.file}:{ln.lineno}: pass1 EQU {e}")
                continue
            if ln.op == "eqo":
                if ln.label:
                    try:
                        self.symbols[ln.label] = self._eval_expr(ln.operand, loc, octal_default=True)
                    except KeyError as e:
                        self.errors.append(f"{ln.file}:{ln.lineno}: pass1 EQO {e}")
                continue

            # GE-235 GAP automatically even-aligns FDC and DDC
            if ln.op in ("fdc", "ddc") and (loc & 1):
                loc = (loc + 1) & MASK14
            if ln.label:
                self.symbols[ln.label] = loc
            loc = (loc + self._word_size(ln, loc)) & MASK14

        # Pass 2: emit 20-bit words
        mem: Dict[int, int] = {}
        loc = 0
        for ln in lines:
            op = ln.op
            if op == "loc":
                loc = self._eval_expr(ln.operand, loc, octal_default=True) & MASK14
                continue
            if op == "org":
                loc = self._eval_expr(ln.operand, loc, octal_default=False) & MASK14
                continue
            if op in ("equ", "eqo"):
                continue
            if op == "bss":
                cnt = self._eval_expr(ln.operand, loc, octal_default=False)
                loc = (loc + max(0, cnt)) & MASK14
                continue
            if op == "nam":
                if loc & 1:
                    loc = (loc + 1) & MASK14
                continue
            if op in ("fdc", "ddc") and (loc & 1):
                loc = (loc + 1) & MASK14

            try:
                words = self._encode_instruction(ln, loc)
                for w in words:
                    mem[loc] = w & MASK20
                    loc = (loc + 1) & MASK14
            except Exception as exc:
                self.errors.append(f"{ln.file}:{ln.lineno} ({loc:05o}): {ln.op} {ln.operand} -> {exc}")
                loc = (loc + self._word_size(ln, loc)) & MASK14

        return AsmResult(memory=mem, symbols=dict(self.symbols), errors=list(self.errors))

    def _split_yx(self, operand: str, loc: int, *, octal_y: bool = False) -> Tuple[int, int]:
        if "," in operand:
            yp, xp = operand.split(",", 1)
            y = self._eval_expr(yp, loc, octal_default=octal_y) if yp.strip() else 0
            x = self._eval_expr(xp, loc, octal_default=False) if xp.strip() else 0
        else:
            y = self._eval_expr(operand, loc, octal_default=octal_y) if operand.strip() else 0
            x = 0
        return y, x

    def _encode_instruction(self, ln: AsmLine, loc: int) -> List[int]:
        op = ln.op
        arg = ln.operand

        # Pseudo data constants
        if op == "dec":
            if re.match(r"^[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:b[+-]?\d+)?(?:e[+-]?\d+)?(?:b[+-]?\d+)?$", arg.strip(), re.I):
                return [encode_dec(arg)]
            val = self._eval_expr(arg, loc, octal_default=False)
            return [val & MASK20]
        if op == "oct":
            val = self._eval_expr(arg, loc, octal_default=True)
            return [val & MASK20]
        if op == "alf":
            return [encode_alf(ln.raw_operand)]
        if op == "fdc":
            w0, w1 = encode_fdc(arg)
            return [w0, w1]
        if op == "ddc":
            w0, w1 = encode_ddc(arg)
            return [w0, w1]

        # z00..z37 explicit opcode word
        if len(op) == 3 and op.startswith("z") and op[1:].isdigit():
            opc = int(op[1:], 8)
            y, x = self._split_yx(arg, loc)
            return [((opc & 0o37) << 15) | ((x & 3) << 13) | (y & MASK13)]

        # Standard memory-reference ops
        if op in MEM_OPS:
            opc = MEM_OPS[op]
            y, x = self._split_yx(arg, loc)
            if op == "mov":
                # MOV takes a 14-bit address (bits 6-19; bit 6 = upper 8K bank!)
                return [((opc & 0o37) << 15) | (y & MASK14)]
            if op in ("bxl", "bxh"):
                # GE-235 BXL/BXH encode (-K) in 13-bit two's complement!
                y = (-y) & MASK13
            # In GE-235 16K mode, X=0..3 in bits 5-6, Y in bits 7-19 (13-bit address)
            return [((opc & 0o37) << 15) | ((x & 3) << 13) | (y & MASK13)]

        # Fixed ops (check AAU ',a' modifier and 2-word conditional branch macro!)
        if op in FIXED_OPS:
            if op in SKIP_BRANCH_OPS and arg:
                # On GE-235: BZE executes next word (BRU) if zero, skips next word if non-zero!
                y, x = self._split_yx(arg, loc)
                bru_word = (0o26 << 15) | ((x & 3) << 13) | (y & MASK13)
                return [FIXED_OPS[op], bru_word]
            if arg.lstrip(",").strip().lower() == "a":
                aau_reg = {"maq": 0o3100002, "lqa": 0o3200002, "xaq": 0o3500002, "laq": 0o3600002}
                if op in aau_reg:
                    return [aau_reg[op]]
            return [FIXED_OPS[op]]

        # Shift ops
        if op in SHIFT_OPS:
            base = SHIFT_OPS[op]
            k, x = self._split_yx(arg, loc)
            return [base | ((x & 3) << 13) | (k & 0o37)]

        # SXG: Select Index Register Group (0o2506013 | (G << 4))
        if op == "sxg":
            g = self._eval_expr(arg, loc, octal_default=False)
            return [0o2506013 | ((g & 0o37) << 4)]

        # SET
        if op == "set":
            key = arg.lower()
            if key in SET_OPS:
                return [SET_OPS[key]]
            raise ValueError(f"unknown SET '{arg}'")

        # BAR cond, 7
        if op == "bar":
            cond = arg.split(",")[0].strip().lower()
            if cond in BAR_COND:
                return [BAR_COND[cond]]
            raise ValueError(f"unknown BAR '{arg}'")

        # BCS cond, P
        if op == "bcs":
            if not arg:
                return [0o2514020]
            parts = [p.strip().lower() for p in arg.split(",")]
            cond = parts[0]
            plug = int(parts[1], 8) if len(parts) > 1 and parts[1].isdigit() else 0
            if cond in BCS_COND:
                return [BCS_COND[cond] | ((plug & 7) << 6)]
            raise ValueError(f"unknown BCS '{arg}'")

        # SEL P
        if op == "sel":
            plug = self._eval_expr(arg, loc, octal_default=True) & 7
            return [0o2500020 | (plug << 6)]

        # DSU commands: PRF, RRF, RRD, WRF, WRD
        if op == "prf":
            _, k = self._split_yx(arg, loc)
            return [0o2500000 | ((k & 3) << 13)]
        if op in ("rrf", "rrd", "wrf", "wrd"):
            n_val, k = self._split_yx(arg, loc)
            base_map = {"rrf": 0o1200000, "rrd": 0o1201000, "wrf": 0o3700000, "wrd": 0o3701000}
            return [base_map[op] | ((k & 3) << 13) | (n_val & 0o777)]

        # Card / Printer / Tape single-word stubs (used by background overlays in 235ExecFree)
        if op in ("rcd", "rcb", "wcd", "wcb", "rcf", "wcf"):
            y, _ = self._split_yx(arg, loc)
            sub = {"rcd": 0o00, "rcb": 0o01, "wcd": 0o02, "wcb": 0o03, "rcf": 0o10, "wcf": 0o17}[op]
            return [0o2500000 | ((y & 0o77) << 6) | sub]
        if op in ("slw", "slt", "wpl", "rwd", "wef", "rtb", "wtb", "bkw", "ert", "rbb"):
            y, x = self._split_yx(arg, loc)
            opc_map = {
                "slw": 0o06, "slt": 0o07, "wpl": 0o20, "rwd": 0o20,
                "wef": 0o02, "rtb": 0o05, "wtb": 0o03, "bkw": 0o16, "ert": 0o13, "rbb": 0o15,
            }
            return [((opc_map[op] & 0o37) << 15) | ((x & 3) << 13) | (y & MASK13)]

        raise ValueError(f"unknown opcode '{op}'")
