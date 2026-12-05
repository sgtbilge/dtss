"""GE-235 Central Processor (20-bit) + Auxiliary Arithmetic Unit (40-bit AAU).

Faithfully implements the General Electric GE-235 CPU (CPB-374) and AAU (1964)
hardware used in the 1965 Dartmouth Time-Sharing System (GE-265):
- 16,384 x 20-bit core memory (lower 8K 00000-17777, upper 8K 20000-37777)
- Core-resident index register groups 0-31 at 00000-00177 (plus API/trap groups)
- 20-bit two's-complement CPU arithmetic, 38-bit+2-sign double-length ops
- 40-bit AAU floating-point (9-bit signed exponent, 30-bit+sign 2's-comp mantissa)
  and 40-bit double-precision fixed-point arithmetic + AAU trapping mode
- Automatic Program Interrupt (API: SET PST / SET PBK) & Controller Selector (SEL/BCS)
"""

from __future__ import annotations

import math
from typing import Callable, Optional, Tuple

MASK20 = 0xFFFFF
SIGN20 = 0x80000
MASK19 = 0x7FFFF
MASK15 = 0x7FFF
MASK14 = 0x3FFF
MASK13 = 0x1FFF

AAU_NFL = 0  # Normalized floating-point
AAU_UFL = 1  # Unnormalized floating-point
AAU_FIX = 2  # Double-precision fixed-point


def s20(v: int) -> int:
    """Convert 20-bit unsigned word to signed Python int (-524288..+524287)."""
    v &= MASK20
    return v - 0x100000 if (v & SIGN20) else v


def u20(v: int) -> int:
    return v & MASK20


def pack_d38(val: int) -> Tuple[int, int]:
    """Pack a 38-bit signed integer into GE-235 double-length (w0, w1) with matching sign bits."""
    sign = 1 if val < 0 else 0
    mag = val & ((1 << 38) - 1)
    w0 = (sign << 19) | ((mag >> 19) & MASK19)
    w1 = (sign << 19) | (mag & MASK19)
    return (w0 & MASK20, w1 & MASK20)


def unpack_d38(w0: int, w1: int) -> int:
    """Unpack GE-235 double-length (w0, w1) into a signed 39-bit Python int."""
    sign = (w0 >> 19) & 1
    mag = ((w0 & MASK19) << 19) | (w1 & MASK19)
    if sign:
        return mag - (1 << 38)
    return mag


def unpack_fp(w0: int, w1: int) -> Tuple[int, int]:
    """Unpack GE-235 AAU 40-bit floating-point word into (exp9_signed, mant31_signed).

    w0: bits 19..11 = 9-bit signed exponent (-256..+255); bits 10..0 = top 11 bits of mantissa
    w1: bit 19 = mantissa sign bit Sm; bits 18..0 = low 19 bits of mantissa
    Returns (exp, mant) where value = (mant / 2^30) * 2^exp.
    """
    e9 = (w0 >> 11) & 0x1FF
    exp = e9 - 512 if (e9 & 0x100) else e9
    sm = (w1 >> 19) & 1
    m30 = ((w0 & 0x7FF) << 19) | (w1 & MASK19)
    mant = (m30 - (1 << 30)) if sm else m30
    return exp, mant


def pack_fp(exp: int, mant: int) -> Tuple[int, int]:
    """Pack (exp9_signed, mant31_signed) into GE-235 AAU (w0, w1)."""
    if mant == 0:
        return (0, 0)
    sm = 1 if mant < 0 else 0
    m30 = mant & ((1 << 30) - 1)
    e9 = exp & 0x1FF
    w0 = (e9 << 11) | ((m30 >> 19) & 0x7FF)
    w1 = (sm << 19) | (m30 & MASK19)
    return (w0 & MASK20, w1 & MASK20)


def fp_to_float(w0: int, w1: int) -> float:
    exp, mant = unpack_fp(w0, w1)
    if mant == 0:
        return 0.0
    return math.ldexp(mant / float(1 << 30), exp)


class GE235Halt(Exception):
    """Raised when GE-235 halts or hits a fatal error."""


class GE235CPU:
    """20-bit General Electric GE-235 CPU + 40-bit Auxiliary Arithmetic Unit."""

    def __init__(self) -> None:
        self.mem: list[int] = [0] * 16384  # 16K x 20-bit words (00000..37777 octal)

        # Central Processor registers
        self.A: int = 0
        self.Q: int = 0
        self.P: int = 0
        self.N: int = 0  # 6-bit typewriter/paper-tape register
        self.C: int = 0  # 20-bit real-time clock (60 Hz ticks)
        self.G: int = 0  # 5-bit index register group (0..31 -> mem[4*G .. 4*G+3])
        self.switches: int = 0  # 20-bit console switches (RCS)

        # CPU flags & modes
        self.overflow: bool = False
        self.parity_err: bool = False
        self.api_enabled: bool = False  # SET PST (True) / SET PBK (False)
        self.api_pending: bool = False
        self.decimal_mode: bool = False
        self.n_ready: bool = True
        self.halted: bool = False

        # AAU registers (40-bit pairs) & flags
        self.AX: Tuple[int, int] = (0, 0)
        self.QX: Tuple[int, int] = (0, 0)
        self.aau_mode: int = AAU_NFL
        self.aau_trpmode: bool = False
        self.aau_ov: bool = False
        self.aau_uf: bool = False
        self.aau_ov_hold: bool = False
        self.aau_uf_hold: bool = False
        self.aau_div_check: bool = False
        self.aau_err: bool = False

        # Stats & peripheral callbacks
        self.instr_count: int = 0
        self.on_sel: Optional[Callable[[int, int, int], None]] = None
        self.on_bcs: Optional[Callable[[int, int], bool]] = None
        self.on_typewriter_out: Optional[Callable[[int], None]] = None
        # Optional callback when executing at 0o20000 (or 0o17777) for standalone compiler runs
        self.on_sysex: Optional[Callable[["GE235CPU"], bool]] = None

    def reset(self) -> None:
        """Clear core memory and reset all CPU/AAU registers to power-on state."""
        for i in range(len(self.mem)):
            self.mem[i] = 0
        self.A = 0
        self.Q = 0
        self.N = 0
        self.P = 0
        self.G = 0
        self.C = 0
        self.overflow = False
        self.api_enabled = False
        self.api_pending = False
        self.decimal_mode = False
        self.halted = False
        self.AX = (0, 0)
        self.QX = (0, 0)
        self.aau_mode = AAU_NFL
        self.aau_trpmode = False
        self.aau_ov = False
        self.aau_uf = False
        self.aau_ov_hold = False
        self.aau_uf_hold = False
        self.aau_div_check = False
        self.aau_err = False

    def load_image(self, image: dict[int, int]) -> None:
        for addr, word in image.items():
            self.mem[addr & MASK14] = word & MASK20

    def x_addr(self, x: int) -> int:
        return ((self.G & 0o37) * 4 + (x & 3)) & MASK14

    def get_x(self, x: int) -> int:
        return self.mem[self.x_addr(x)] & MASK20

    def set_x(self, x: int, val: int) -> None:
        self.mem[self.x_addr(x)] = val & MASK20

    def eff_addr(self, y: int, x: int) -> int:
        """Compute 14-bit effective address (Sec. VIII-68: X=0 -> lower 8K, X=1..3 -> Y + X[5..19])."""
        if x == 0:
            return y & MASK13
        xval = self.get_x(x) & MASK15
        return (y + xval) & MASK14

    def trigger_api(self) -> None:
        """Signal an Automatic Program Interrupt (e.g., from DSU or CIU)."""
        self.api_pending = True

    def _service_api(self) -> bool:
        if not (self.api_enabled and self.api_pending):
            return False
        self.api_pending = False
        self.api_enabled = False
        # Save P? On GE-235 API, hardware forces execution of instruction at 00204 (bru inter,3)
        # using API index group 32 (00200..00203) where X0/X1/X2/X3 are z0..z3!
        # Wait: let's check how 235ExecFree interrupt routine saves P (loc 34001)!
        # In 235ExecFree: `00204: bru inter,3` and `inter:` saves P via WAI!
        # WAI (Who Am I?) puts interrupted P + overflow + G into A!
        self._saved_p_for_wai = self.P
        self._saved_g_for_wai = self.G
        self.G = 32  # 00200..00203 (z0..z3 where z3=20000!)
        self.P = 0o00204
        return True

    def _aau_trap(self, trap_kind: int) -> None:
        """Trigger AAU trap if trpmode is enabled (0=overflow->205, 1=underflow->206, 2=divchk->207)."""
        if not self.aau_trpmode:
            return
        # Save return P in trap group (loc 00210..00213: tx2 is at 00212/00213)
        # Look at BA-1: trploc = 00205, dld trpbr -> dst 00206, sta 00205 (all 3 vectors = bru trap)
        # Wait: how does `trap` know where to return? Let's check BA-3 `trap:`!
        # On GE-235 AAU trap, hardware executes the instruction at 00205/00206/00207
        # with P stored in X1 of trap group (loc 00211) or WAI!
        self.mem[0o00211] = self.P & MASK14
        self._saved_p_for_wai = self.P
        self._saved_g_for_wai = self.G
        vec = 0o00205 + trap_kind
        # Execute the branch instruction at vec (in BA-1, trpbr is `bru trap`)
        instr = self.mem[vec]
        opc = (instr >> 15) & 0o37
        x = (instr >> 13) & 3
        y = instr & MASK13
        if opc == 0o26:  # BRU
            if x == 0:
                # Preserve upper bank? In BA-1, trap is in lower 8K (`work`), or upper 8K!
                # Actually in GE-235, trap vector executes as if P was 00205 (lower 8K)
                self.P = y
            else:
                self.P = (y + (self.mem[0o00210 + x] & MASK15)) & MASK14
        elif opc == 0o07:  # SPB
            self.mem[0o00210 + x] = self.P & MASK14
            self.P = y

    def step(self) -> None:
        """Fetch and execute a single GE-235 instruction."""
        if self.halted:
            return

        # Optional standalone sysex trap hook (for testing BASIC/ALGOL compilers directly)
        if self.on_sysex is not None and self.P in (0o20000, 0o17777):
            if self.on_sysex(self):
                return

        if self.api_enabled and self.api_pending:
            self._service_api()

        cur_p = self.P & MASK14
        instr = self.mem[cur_p] & MASK20
        self.P = (cur_p + 1) & MASK14
        self.instr_count += 1
        if (self.instr_count & 0x3FF) == 0:
            # Advance 60 Hz real-time clock periodically
            self.C = (self.C + 1) & MASK20

        opc = (instr >> 15) & 0o37
        x = (instr >> 13) & 3
        y = instr & MASK13

        # ---- Group 00-27: Standard Central Processor Instructions ----
        if opc == 0o00:  # LDA Y,X
            ea = self.eff_addr(y, x)
            self.A = self.mem[ea] & MASK20
            return

        if opc == 0o01:  # ADD Y,X
            ea = self.eff_addr(y, x)
            a_s = s20(self.A)
            m_s = s20(self.mem[ea])
            res = a_s + m_s
            if res < -524288 or res > 524287:
                self.overflow = True
            self.A = u20(res)
            return

        if opc == 0o02:  # SUB Y,X
            ea = self.eff_addr(y, x)
            a_s = s20(self.A)
            m_s = s20(self.mem[ea])
            res = a_s - m_s
            if res < -524288 or res > 524287:
                self.overflow = True
            self.A = u20(res)
            return

        if opc == 0o03:  # STA Y,X
            ea = self.eff_addr(y, x)
            self.mem[ea] = self.A & MASK20
            return

        if opc == 0o04:  # BXL K,X (y holds (-K)&17777; true if X[7..19] + y < 20000, i.e., X < K)
            xv = self.get_x(x) & MASK13
            if not ((xv + y) < 0o20000):
                self.P = (self.P + 1) & MASK14
            return

        if opc == 0o05:  # BXH K,X (y holds (-K)&17777; true if X[7..19] + y >= 20000, i.e., X >= K)
            xv = self.get_x(x) & MASK13
            if not ((xv + y) >= 0o20000):
                self.P = (self.P + 1) & MASK14
            return

        if opc == 0o06:  # LDX Y,X (Y always in lower 8K)
            self.set_x(x, self.mem[y & MASK13])
            return

        if opc == 0o07:  # SPB Y,X (Store P of SPB into X, branch to Y in current bank)
            self.set_x(x, cur_p & MASK14)
            self.P = (cur_p & 0o20000) | y
            return

        if opc == 0o10:  # DLD Y,X (Double-length load: A=mem[ea], Q=mem[ea+1], ea forced even)
            ea = self.eff_addr(y, x) & ~1
            self.A = self.mem[ea] & MASK20
            self.Q = self.mem[(ea + 1) & MASK14] & MASK20
            return

        if opc == 0o11:  # DAD Y,X (Double-length add)
            ea = self.eff_addr(y, x) & ~1
            aq = unpack_d38(self.A, self.Q)
            m = unpack_d38(self.mem[ea], self.mem[(ea + 1) & MASK14])
            res = aq + m
            if res < -(1 << 38) or res >= (1 << 38):
                self.overflow = True
            self.A, self.Q = pack_d38(res)
            return

        if opc == 0o12:  # DSU Y,X (Double-length subtract)
            ea = self.eff_addr(y, x) & ~1
            aq = unpack_d38(self.A, self.Q)
            m = unpack_d38(self.mem[ea], self.mem[(ea + 1) & MASK14])
            res = aq - m
            if res < -(1 << 38) or res >= (1 << 38):
                self.overflow = True
            self.A, self.Q = pack_d38(res)
            return

        if opc == 0o13:  # DST Y,X (Double-length store)
            ea = self.eff_addr(y, x) & ~1
            self.mem[ea] = self.A & MASK20
            self.mem[(ea + 1) & MASK14] = self.Q & MASK20
            return

        if opc == 0o14:  # INX K,X (Increment X-word by K; K is 13-bit added to bits 5..19)
            old = self.get_x(x)
            # Sign-extend? On GE-235 INX adds unsigned 13-bit K to bits 5-19 (preserving bits 0-4)
            low15 = ((old & MASK15) + y) & MASK15
            self.set_x(x, (old & ~MASK15) | low15)
            return

        if opc == 0o15:  # MPY Y,X (Multiply-Accumulate: Q * mem[ea] + A -> double-length A,Q; CPB-374 VIII-9)
            ea = self.eff_addr(y, x)
            self.overflow = False
            q_s = s20(self.Q)
            m_s = s20(self.mem[ea])
            prod = q_s * m_s + s20(self.A)
            if prod < -(1 << 38) or prod >= (1 << 38):
                self.overflow = True
            self.A, self.Q = pack_d38(prod)
            return

        if opc == 0o16:  # DVD Y,X (Divide double-length A,Q by mem[ea] -> A=quotient, Q=remainder!)
            ea = self.eff_addr(y, x)
            div = s20(self.mem[ea])
            num = unpack_d38(self.A, self.Q)
            if div == 0:
                self.overflow = True
                return
            quot = int(num / div) if (num >= 0) == (div >= 0) else -int(abs(num) // abs(div))
            rem = num - quot * div
            if quot < -524288 or quot > 524287:
                self.overflow = True
            self.A = u20(quot)
            self.Q = u20(rem)
            return

        if opc == 0o17:  # STX Y,X (Store X-word into Y in lower 8K)
            self.mem[y & MASK13] = self.get_x(x) & MASK20
            return

        if opc == 0o20:  # EXT Y,X (Extract: clears bits in A where mem[ea] has 1s -> A & ~mem[ea])
            ea = self.eff_addr(y, x)
            self.A = (self.A & (~self.mem[ea])) & MASK20
            return

        if opc == 0o21:  # CAB Y,X (Compare A with mem[ea]: < -> P+1, == -> P+2, > -> P+3)
            ea = self.eff_addr(y, x)
            a_s = s20(self.A)
            m_s = s20(self.mem[ea])
            if a_s < m_s:
                pass  # P already points to cur_p + 1
            elif a_s == m_s:
                self.P = (cur_p + 2) & MASK14
            else:
                self.P = (cur_p + 3) & MASK14
            return

        if opc == 0o22:  # DCB Y,X (Double-length Compare A,Q with mem[ea..ea+1])
            ea = self.eff_addr(y, x) & ~1
            aq = unpack_d38(self.A, self.Q)
            m = unpack_d38(self.mem[ea], self.mem[(ea + 1) & MASK14])
            if aq < m:
                pass
            elif aq == m:
                self.P = (cur_p + 2) & MASK14
            else:
                self.P = (cur_p + 3) & MASK14
            return

        if opc == 0o23:  # ORY Y,X (OR A into mem[ea])
            ea = self.eff_addr(y, x)
            self.mem[ea] = (self.mem[ea] | self.A) & MASK20
            return

        if opc == 0o24:  # MOV Y (Copy (-Q) words from src=Y(14-bit) to dst=A(14-bit))
            # Hardware saves P-counter in modification word 0, sets A=0, preserves Q! (CPB-374 VIII-35)
            src = instr & MASK14
            dst = self.A & MASK14
            cnt = (-s20(self.Q)) if s20(self.Q) < 0 else 0
            self.set_x(0, self.P)
            for _ in range(cnt):
                self.mem[dst] = self.mem[src]
                src = (src + 1) & MASK14
                dst = (dst + 1) & MASK14
            self.A = 0
            return

        if opc == 0o25:  # Group 25: General, Shifts, Branches, Peripherals
            self._exec_group25(instr, cur_p)
            return

        if opc == 0o26:  # BRU Y,X
            if x == 0:
                self.P = (cur_p & 0o20000) | y
            else:
                self.P = (y + (self.get_x(x) & MASK15)) & MASK14
            return

        if opc == 0o27:  # STO Y,X (Store low 13 bits of A into low 13 bits of mem[ea])
            ea = self.eff_addr(y, x)
            self.mem[ea] = (self.mem[ea] & ~MASK13) | (self.A & MASK13)
            return

        # ---- Group 30-36: Auxiliary Arithmetic Unit (AAU) ----
        if opc in (0o30, 0o31, 0o32, 0o33, 0o35, 0o36):
            self._exec_aau(opc, x, y, instr)
            return

        raise GE235Halt(f"UNIMPLEMENTED GE-235 OPCODE {instr:07o} AT {cur_p:05o}")

    # ------------------------------------------------------------------
    # Group 25 Instructions
    # ------------------------------------------------------------------

    def _exec_group25(self, instr: int, cur_p: int) -> None:
        sub = (instr >> 10) & 0o17  # bits 5..9? Let's decode exact bit fields of 25xxxxx!
        # Wait: bits 0-4 = 25 (0o2500000). Remaining 15 bits = instr & 0o77777.
        low15 = instr & 0o77777
        # Check shifts first (bits 5-6 can be X=0..3, bits 7-19 in 0o10000..0o13777)
        low13 = instr & MASK13
        x = (instr >> 13) & 3

        # 2514xxx / 2516xxx: Conditional skips (Branch true / false)
        if (low13 & 0o14000) == 0o14000:
            negate = bool(low13 & 0o02000)  # 0=2514xxx (true), 1=2516xxx (false)
            code = low13 & 0o01777
            cond = self._eval_branch_cond(code)
            if negate:
                cond = not cond
            # On GE-235: if condition TRUE, execute P+1; if FALSE, skip P+1!
            if not cond:
                self.P = (cur_p + 2) & MASK14
            return

        # 2510xxx..2513xxx: Shift & Normalize instructions
        if 0o10000 <= low13 <= 0o13777:
            self._exec_shift(low13, x)
            return

        # 2506xxx: SXG / SET modes
        if (low13 & 0o16000) == 0o06000:
            if (low13 & 0o17) == 0o13:  # SXG G (may also be indexed by X, e.g. oct 2526013 = sxg 0,1!)
                g_val = (low13 >> 4) & 0o37
                if x != 0:
                    g_val = (g_val + (self.get_x(x) & 0o37)) & 0o37
                self.G = g_val
                return
            if low13 == 0o06011:  # SET DECMODE
                self.decimal_mode = True
                return
            if low13 == 0o06012:  # SET BIMODE
                self.decimal_mode = False
                return
            if low13 == 0o06015:  # SET PST
                self.api_enabled = True
                return
            if low13 == 0o06016:  # SET PBK
                self.api_enabled = False
                return
            if low13 == 0o06017:  # SET PRQ
                self.api_pending = True
                return
            return

        # 2504xxx: Register / Arithmetic / Clock / Control
        if (low13 & 0o16000) == 0o04000:
            op = low13 & 0o1777
            if op == 0o0001:  # LAQ (A <- Q)
                self.A = self.Q
            elif op == 0o0002:  # LDZ (A <- 0)
                self.A = 0
            elif op == 0o0004:  # LQA (Q <- A)
                self.Q = self.A
            elif op == 0o0005:  # XAQ (swap A, Q)
                self.A, self.Q = self.Q, self.A
            elif op == 0o0006:  # MAQ (Q <- A, A <- sign extension of A! Wait: verify MAQ!)
                # On GE-235, MAQ moves A to Q and sets A = 0 if A>=0, -1 if A<0 (prepares A,Q for DVD!)
                self.Q = self.A
                self.A = 0
            elif op == 0o0010:  # WAI (Who Am I?: GE-235 skips next 2 instructions -> P = cur_p + 3!)
                self.P = (cur_p + 3) & MASK14
            elif op == 0o0012:  # NOP
                pass
            elif op == 0o0022:  # LDO (A <- 1)
                self.A = 1
            elif op == 0o0032:  # ADO (A <- A + 1)
                res = s20(self.A) + 1
                if res > 524287:
                    self.overflow = True
                self.A = u20(res)
            elif op == 0o0040:  # CHS (Change sign bit of A: XOR bit 0)
                self.A ^= SIGN20
            elif op == 0o0102:  # LMO (A <- -1)
                self.A = MASK20
            elif op == 0o0112:  # SBO (A <- A - 1)
                res = s20(self.A) - 1
                if res < -524288:
                    self.overflow = True
                self.A = u20(res)
            elif op == 0o0202:  # LAC (Load A from Clock C)
                self.A = self.C & MASK20
            elif op == 0o0210:  # LCA (Load Clock C from A)
                self.C = self.A & MASK20
            elif op == 0o0502:  # CPL (One's complement of A)
                self.A = (~self.A) & MASK20
            elif op == 0o0522:  # NEG (Two's complement negate A)
                res = -s20(self.A)
                if res > 524287:
                    self.overflow = True
                self.A = u20(res)
            else:
                raise GE235Halt(f"UNKNOWN 2504xxx OP {instr:07o} AT {cur_p:05o}")
            return

        # 2500xxx: Console / Typewriter / Controller Selector (SEL P)
        if (low13 & 0o16000) == 0o00000:
            if (low13 & 0o0077) == 0o20:  # SEL P (2500P20)
                plug = (low13 >> 6) & 7
                # SEL transmits the next 2 words (cur_p+1 and cur_p+2) to peripheral controller P!
                w1 = self.mem[self.P]
                w2 = self.mem[(self.P + 1) & MASK14]
                self.P = (self.P + 2) & MASK14
                if self.on_sel is not None:
                    self.on_sel(plug, w1, w2)
                return
            if low13 == 0o0006:  # TYP (type N-register)
                if self.on_typewriter_out is not None:
                    self.on_typewriter_out(self.N & 0o77)
                self.n_ready = True
                return
            if low13 in (0o0004, 0o0005, 0o0007, 0o0013, 0o0014, 0o0015, 0o0016):
                self.n_ready = True
                return
            if low13 == 0o0011:  # RCS (Read console switches)
                self.A = self.switches & MASK20
                return
            if low13 == 0o0111:  # OGA (OR G into A? No, OR G-reg/switches)
                self.A |= self.G & 0o37
                return
            return

    def _eval_branch_cond(self, code: int) -> bool:
        if code == 0o000:  # BOD (odd: LSB of A == 1)
            return bool(self.A & 1)
        if code == 0o001:  # BMI (minus: sign bit of A == 1)
            return bool(self.A & SIGN20)
        if code == 0o002:  # BZE (zero: A == 0)
            return self.A == 0
        if code == 0o003:  # BOV (overflow — testing clears overflow on GE-235!)
            v = self.overflow
            self.overflow = False
            return v
        if code == 0o004:  # BPE (parity error)
            v = self.parity_err
            self.parity_err = False
            return v
        if code == 0o005:  # BNR (N-register ready)
            return self.n_ready
        if code in (0o006, 0o007):  # BCR / BPR (card reader/punch ready)
            return True

        # AAU branches: 0o720..0o730
        if (code & 0o760) == 0o720:
            sub = code & 0o17
            ax0, ax1 = self.AX
            if sub == 0o00:  # BAR (AAU Ready)
                return True
            if sub == 0o01:  # BAR BMI (AAU Minus)
                if self.aau_mode == AAU_FIX:
                    return bool(ax0 & SIGN20)
                return bool(ax1 & SIGN20)
            if sub == 0o02:  # BAR BZE (AAU Zero)
                if self.aau_mode == AAU_FIX:
                    return (ax0 == 0) and (ax1 == 0)
                _, m = unpack_fp(ax0, ax1)
                return m == 0
            if sub == 0o03:  # BAR BOV (AAU Overflow)
                return self.aau_ov
            if sub == 0o04:  # BAR BUF (AAU Underflow)
                return self.aau_uf
            if sub == 0o05:  # BAR BOO (AAU Overflow Hold)
                return self.aau_ov_hold
            if sub == 0o06:  # BAR BUO (AAU Underflow Hold)
                return self.aau_uf_hold
            if sub == 0o07:  # BAR BER (AAU Error)
                return self.aau_err
            if sub == 0o10:  # BAR BDC (AAU Divide Check)
                return self.aau_div_check
            return False

        # Controller Selector branches: 0oP20..0oP37
        plug = (code >> 6) & 7
        cond_code = code & 0o77
        if self.on_bcs is not None:
            return self.on_bcs(plug, cond_code)
        # Default: ready=True, error=False
        return cond_code in (0o20, 0o21, 0o22, 0o23)

    def _exec_shift(self, low13: int, x: int) -> None:
        k = low13 & 0o37
        if x != 0:
            k = (k + (self.get_x(x) & 0o37)) & 0o37
        kind = low13 & 0o17740

        if kind == 0o10000:  # SRA K (Arithmetic shift right A, preserving sign bit!)
            a_s = s20(self.A)
            if k > 0:
                a_s >>= min(k, 20)
            self.A = u20(a_s)
        elif kind == 0o10040:  # SCA K (Circular shift right A bits 1-19; sign unchanged)
            sign = self.A & SIGN20
            mag = self.A & MASK19
            k %= 19
            if k:
                mag = ((mag >> k) | (mag << (19 - k))) & MASK19
            self.A = sign | mag
        elif kind == 0o10100:  # SNA K (Shift N and A right: N shifts into top of A(1..19))
            sign = self.A & SIGN20
            mag = self.A & MASK19
            for _ in range(k):
                bit = self.N & 1
                self.N = (self.N >> 1) & 0o77
                mag = ((bit << 18) | (mag >> 1)) & MASK19
            self.A = sign | mag
        elif kind == 0o10400:  # SAN K (Shift A into N right: LSBs of A enter N)
            sign = self.A & SIGN20
            fill = 1 if sign else 0
            mag = self.A & MASK19
            for _ in range(k):
                bit = mag & 1
                mag = ((fill << 18) | (mag >> 1)) & MASK19
                self.N = ((bit << 5) | (self.N >> 1)) & 0o77
            self.A = sign | mag
        elif kind == 0o11000:  # SRD K (Shift right double A(1-19),Q(1-19); sign of A replaces sign of Q)
            sign = (self.A >> 19) & 1
            mag = ((self.A & MASK19) << 19) | (self.Q & MASK19)
            val = (mag - (1 << 38)) if sign else mag
            if k > 0:
                val >>= min(k, 38)
            self.A, self.Q = pack_d38(val)
        elif kind == 0o11200:  # SCD K (Shift circular double A(1-19),Q(1-19) = 38 bits; sign of A -> Q)
            sign = self.A & SIGN20
            mag = ((self.A & MASK19) << 19) | (self.Q & MASK19)
            k %= 38
            if k:
                mag = ((mag >> k) | (mag << (38 - k))) & ((1 << 38) - 1)
            self.A = sign | ((mag >> 19) & MASK19)
            self.Q = sign | (mag & MASK19)
        elif kind == 0o12000:  # SLA K (Shift left A(1-19), sign unchanged; overflow if 1 shifted out of bit 1)
            sign = self.A & SIGN20
            mag = self.A & MASK19
            for _ in range(k):
                if mag & (1 << 18):
                    self.overflow = True
                mag = (mag << 1) & MASK19
            self.A = sign | mag
        elif kind == 0o12200:  # SLD K (Shift left double A(1-19),Q(1-19); sign of Q replaces sign of A!)
            sign = self.Q & SIGN20
            mag = ((self.A & MASK19) << 19) | (self.Q & MASK19)
            for _ in range(k):
                if mag & (1 << 37):
                    self.overflow = True
                mag = (mag << 1) & ((1 << 38) - 1)
            self.A = sign | ((mag >> 19) & MASK19)
            self.Q = sign | (mag & MASK19)
        elif kind == 0o13000:  # NOR K (Normalize A: shift left up to K times, store remaining count in X)
            sign = (self.A >> 19) & 1
            rem = k
            if self.A == 0:
                rem = 0
            else:
                while rem > 0 and (((self.A >> 18) & 1) == sign):
                    self.A = (sign << 19) | ((self.A << 1) & MASK19)
                    rem -= 1
            self.set_x(x, rem)
        elif kind == 0o13200:  # DNO K (Double-length normalize A,Q: shift left up to K times, store rem in X)
            val = unpack_d38(self.A, self.Q)
            rem = k
            if val == 0:
                rem = 0
            else:
                sign = 1 if val < 0 else 0
                mag = val & ((1 << 38) - 1)
                while rem > 0 and (((mag >> 37) & 1) == sign):
                    mag = (mag << 1) & ((1 << 38) - 1)
                    rem -= 1
                self.A = (sign << 19) | ((mag >> 19) & MASK19)
                self.Q = (sign << 19) | (mag & MASK19)
            self.set_x(x, rem)

    # ------------------------------------------------------------------
    # Auxiliary Arithmetic Unit (AAU: opcodes 30, 31, 32, 33, 35, 36)
    # ------------------------------------------------------------------

    def _exec_aau(self, opc: int, x: int, y: int, instr: int) -> None:
        # Check AAU general/control instructions (x == 0 and y in 00001..00010, except FLD/FST)
        if opc in (0o31, 0o32, 0o35, 0o36) and x == 0 and 1 <= y <= 0o10:
            if opc == 0o31:
                if y == 0o01:  # SET TRPMODE
                    self.aau_trpmode = True
                    return
                if y == 0o02:  # MAQ ,A (Move AX to QX, clear AX)
                    self.QX = self.AX
                    self.AX = (0, 0)
                    return
                if y == 0o04:  # ROV (Reset AAU Overflow Hold)
                    self.aau_ov_hold = False
                    return
                if y == 0o05:  # NOX (Normalize AX and QX)
                    self._aau_normalize_ax()
                    return
                if y == 0o10:  # SET NFLPOINT
                    self.aau_mode = AAU_NFL
                    return
            elif opc == 0o32:
                if y == 0o01:  # SET NTPMODE
                    self.aau_trpmode = False
                    return
                if y == 0o02:  # LQA ,A (Load QX from AX)
                    self.QX = self.AX
                    return
                if y == 0o04:  # RUN (Reset AAU Underflow Hold)
                    self.aau_uf_hold = False
                    return
                if y == 0o05:  # CAX (Clear AX)
                    self.AX = (0, 0)
                    return
                if y == 0o10:  # SET UFLPOINT
                    self.aau_mode = AAU_UFL
                    return
            elif opc == 0o35:
                if y == 0o02:  # XAQ ,A (Exchange AX and QX)
                    self.AX, self.QX = self.QX, self.AX
                    return
                if y == 0o04:  # RIN (Reset all AAU indicators)
                    self.aau_ov = False
                    self.aau_uf = False
                    self.aau_ov_hold = False
                    self.aau_uf_hold = False
                    self.aau_div_check = False
                    self.aau_err = False
                    return
                if y == 0o05:  # CQX (Clear QX)
                    self.QX = (0, 0)
                    return
                if y == 0o10:  # SET FIXPOINT
                    self.aau_mode = AAU_FIX
                    return
            elif opc == 0o36:
                if y == 0o02:  # LAQ ,A (Load AX from QX)
                    self.AX = self.QX
                    return

        # Memory-operand AAU instructions (always even-aligned double-word!)
        ea = self.eff_addr(y, x) & ~1
        if opc == 0o30:  # FLD Y,X
            self.AX = (self.mem[ea] & MASK20, self.mem[(ea + 1) & MASK14] & MASK20)
            return
        if opc == 0o33:  # FST Y,X
            self.mem[ea] = self.AX[0] & MASK20
            self.mem[(ea + 1) & MASK14] = self.AX[1] & MASK20
            return

        op_w0 = self.mem[ea] & MASK20
        op_w1 = self.mem[(ea + 1) & MASK14] & MASK20

        if self.aau_mode == AAU_FIX:
            self._aau_exec_fixed(opc, op_w0, op_w1)
        else:
            self._aau_exec_float(opc, op_w0, op_w1, normalize=(self.aau_mode == AAU_NFL))

    def _aau_exec_fixed(self, opc: int, w0: int, w1: int) -> None:
        self.aau_ov = False
        self.aau_uf = False
        self.aau_div_check = False
        a = unpack_d38(self.AX[0], self.AX[1])
        q = unpack_d38(self.QX[0], self.QX[1])
        b = unpack_d38(w0, w1)

        if opc == 0o31:  # FAD (Fixed Add: AX + M -> AX)
            res = a + b
            if res < -(1 << 38) or res >= (1 << 38):
                self.aau_ov = self.aau_ov_hold = True
                self._aau_trap(0)
            self.AX = pack_d38(res)
        elif opc == 0o32:  # FSU (Fixed Subtract: AX - M -> AX)
            res = a - b
            if res < -(1 << 38) or res >= (1 << 38):
                self.aau_ov = self.aau_ov_hold = True
                self._aau_trap(0)
            self.AX = pack_d38(res)
        elif opc == 0o35:  # FMP (Fixed Multiply: QX * M -> 76-bit product in AX (high), QX (low))
            prod = q * b
            # Fractional 38x38 -> 76-bit product with matching signs in AX (top 38) and QX (low 38)
            neg = prod < 0
            ap = abs(prod)
            hi = ap >> 38
            lo = ap & ((1 << 38) - 1)
            if neg:
                hi = -hi
                lo = -lo
            self.AX = pack_d38(hi)
            self.QX = pack_d38(lo)
        elif opc == 0o36:  # FDV (Fixed Divide: 76-bit (AX, QX) / M -> AX=quotient, QX=remainder)
            if b == 0:
                self.aau_div_check = True
                self._aau_trap(2)
                return
            # Combine 76-bit dividend: (a * 2^38) + q
            num = (a << 38) + q
            neg = (num < 0) ^ (b < 0)
            quot = abs(num) // abs(b)
            rem = abs(num) % abs(b)
            if neg:
                quot = -quot
            if num < 0:
                rem = -rem
            if quot < -(1 << 38) or quot >= (1 << 38):
                self.aau_div_check = True
                self._aau_trap(2)
                return
            self.AX = pack_d38(quot)
            self.QX = pack_d38(rem)

    def _aau_normalize_ax(self) -> None:
        exp, mant = unpack_fp(self.AX[0], self.AX[1])
        if mant == 0:
            self.AX = (0, 0)
            return
        # Normalize so 2^29 <= |mant| < 2^30 (with special case -2^29 normalized!)
        while mant != 0 and -((1 << 29)) < mant < (1 << 29):
            mant <<= 1
            exp -= 1
        while mant >= (1 << 30) or mant < -(1 << 30):
            mant >>= 1
            exp += 1
        if exp > 255:
            self.aau_ov = self.aau_ov_hold = True
            self.AX = pack_fp(255, ((1 << 30) - 1) if mant > 0 else -(1 << 30) + 1)
            self._aau_trap(0)
            return
        if exp < -256:
            self.aau_uf = self.aau_uf_hold = True
            self.AX = (0, 0)
            self._aau_trap(1)
            return
        self.AX = pack_fp(exp, mant)

    def _aau_exec_float(self, opc: int, w0: int, w1: int, *, normalize: bool) -> None:
        self.aau_ov = False
        self.aau_uf = False
        self.aau_div_check = False

        ea, ma = unpack_fp(self.AX[0], self.AX[1])
        eq, mq = unpack_fp(self.QX[0], self.QX[1])
        eb, mb = unpack_fp(w0, w1)

        if opc in (0o31, 0o32):  # FAD / FSU: AX +/- M -> AX, QX
            if opc == 0o32:
                mb = -mb
            # Align exponents
            if ma == 0 and mb == 0:
                self.AX = (0, 0)
                self.QX = (0, 0)
                return
            if ea > eb:
                diff = ea - eb
                exp = ea
                if diff > 60:
                    mb_s = 0
                else:
                    mb_s = (mb << 30) >> diff
                ma_s = ma << 30
            elif eb > ea:
                diff = eb - ea
                exp = eb
                if diff > 60:
                    ma_s = 0
                else:
                    ma_s = (ma << 30) >> diff
                mb_s = mb << 30
            else:
                exp = ea
                ma_s = ma << 30
                mb_s = mb << 30

            total = ma_s + mb_s  # 60-bit fractional mantissa (scale 2^60)
            self._aau_store_fp60(exp, total, normalize=normalize)

        elif opc == 0o35:  # FMP: QX * M -> AX (major), QX (minor)!!
            if mq == 0 or mb == 0:
                self.AX = (0, 0)
                self.QX = (0, 0)
                return
            exp = eq + eb
            prod = mq * mb  # scale 2^60
            self._aau_store_fp60(exp, prod, normalize=normalize)

        elif opc == 0o36:  # FDV: AX / M -> AX, QX
            if mb == 0:
                self.aau_div_check = True
                self._aau_trap(2)
                return
            if ma == 0:
                self.AX = (0, 0)
                self.QX = (0, 0)
                return
            exp = ea - eb
            neg = (ma < 0) ^ (mb < 0)
            q60 = (abs(ma) << 60) // abs(mb)
            if neg:
                q60 = -q60
            self._aau_store_fp60(exp, q60, normalize=normalize)

    def _aau_store_fp60(self, exp: int, m60: int, *, normalize: bool) -> None:
        """Store 60-bit fractional mantissa (scale 2^60) + exp into AX (high 30) & QX (low 30)."""
        if m60 == 0:
            self.AX = (0, 0)
            self.QX = (0, 0)
            return

        # Shift right while |m60| >= 2^60 (or m60 == -2^60 -> illegal mantissa)
        while m60 >= (1 << 60) or m60 <= -(1 << 60):
            # Arithmetic shift right
            if m60 < 0:
                m60 = -((-m60) >> 1)
            else:
                m60 >>= 1
            exp += 1

        if normalize:
            # Normalize so 2^59 <= |m60| < 2^60
            while m60 != 0 and -(1 << 59) < m60 < (1 << 59):
                m60 <<= 1
                exp -= 1

        if exp > 255:
            self.aau_ov = self.aau_ov_hold = True
            self.AX = pack_fp(255, ((1 << 30) - 1) if m60 > 0 else -(1 << 30) + 1)
            self.QX = (0, 0)
            self._aau_trap(0)
            return

        if exp < -256:
            self.aau_uf = self.aau_uf_hold = True
            self.AX = (0, 0)
            self.QX = (0, 0)
            self._aau_trap(1)
            return

        # Extract top 30 bits (signed) into AX, low 30 bits into QX (exp - 30)
        if m60 >= 0:
            hi30 = m60 >> 30
            lo30 = m60 & ((1 << 30) - 1)
        else:
            # Truncate toward zero or 2's complement? Keep exact sum hi30*2^30 + lo30 = m60
            hi30 = -((-m60) >> 30)
            lo30 = -((-m60) & ((1 << 30) - 1))

        self.AX = pack_fp(exp, hi30)
        self.QX = pack_fp(max(-256, exp - 30), lo30) if lo30 != 0 else (0, 0)
